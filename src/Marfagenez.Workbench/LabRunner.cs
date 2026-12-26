using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Marfagenez.Harness.Acp;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private sealed class OutputLimitExceededException : Exception
    {
        public OutputLimitExceededException(long limit) : base("process output exceeded " + limit + " bytes") { }
    }

    private static int ExperimentRun(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment run <plan-id> --command FILE [--args-json JSON_ARRAY] [--timeout-seconds N] [--working-dir DIR] [--max-output-bytes N]");
        RequireExplicitActor(connection, options);
        RequireRoleActor(connection, options, "lab");
        var planId = args[0];
        var commandFile = options.GetValueOrDefault("command") ?? throw new ArgumentException("--command is required");
        var plan = QuerySingle(connection, "SELECT p.experiment_id,p.resource_id,e.size,r.availability,p.engine FROM experiment_plan p JOIN experiment_spec e ON e.id=p.experiment_id JOIN resource_profile r ON r.id=p.resource_id WHERE p.id=@id", cmd => cmd.Parameters.AddWithValue("@id", planId));
        if (plan is null) throw new ArgumentException("plan not found");
        var experimentId = (string)plan[0]!;
        var size = (string)plan[2]!;
        if (string.Equals(plan[3] as string, "unavailable", StringComparison.OrdinalIgnoreCase)) throw new InvalidOperationException("resource is unavailable");
        if (size == "big" && Scalar(connection, "SELECT COUNT(*) FROM optimization_attempt WHERE experiment_id=@id", cmd => cmd.Parameters.AddWithValue("@id", experimentId)) == 0)
            throw new InvalidOperationException("big experiment requires at least one recorded optimization attempt before start");
        if (Scalar(connection, "SELECT COUNT(*) FROM run_manifest WHERE plan_id=@id", cmd => cmd.Parameters.AddWithValue("@id", planId)) != 0)
            throw new InvalidOperationException("plan already has a run");
        var argumentList = new List<string>();
        if (options.TryGetValue("args-json", out var argsJson))
        {
            using var argsDocument = JsonDocument.Parse(argsJson);
            if (argsDocument.RootElement.ValueKind != JsonValueKind.Array) throw new ArgumentException("--args-json must be a JSON array of strings");
            foreach (var element in argsDocument.RootElement.EnumerateArray())
                argumentList.Add(element.ValueKind == JsonValueKind.String ? element.GetString()! : element.GetRawText());
        }
        var timeoutSeconds = int.TryParse(options.GetValueOrDefault("timeout-seconds"), out var parsedTimeout) && parsedTimeout > 0 ? parsedTimeout : 60;
        var maxOutputBytes = 64L * 1024 * 1024;
        if (options.TryGetValue("max-output-bytes", out var rawMax) && (!long.TryParse(rawMax, out maxOutputBytes) || maxOutputBytes < 1))
            throw new ArgumentException("--max-output-bytes must be a positive integer");
        var workingDirectory = Path.GetFullPath(options.GetValueOrDefault("working-dir") ?? Environment.CurrentDirectory);
        if (!Directory.Exists(workingDirectory)) throw new DirectoryNotFoundException("working directory not found: " + workingDirectory);
        var engine = options.GetValueOrDefault("engine") ?? Convert.ToString(plan[4]) ?? "unknown";
        var toolVersion = options.GetValueOrDefault("tool-version");
        var protocol = options.GetValueOrDefault("protocol");
        var envJson = options.GetValueOrDefault("env-json") ?? "{}";
        var seedsJson = options.GetValueOrDefault("seeds-json") ?? "{}";
        var inputHashesJson = options.GetValueOrDefault("input-hashes-json") ?? "{}";
        EnsureJson(envJson, "--env-json");
        EnsureJson(seedsJson, "--seeds-json");
        EnsureJson(inputHashesJson, "--input-hashes-json");
        var envOverrides = ParseRunEnvironment(envJson);
        var inputHashes = ParseInputHashes(inputHashesJson, workingDirectory);
        VerifyInputHashes(inputHashes);
        var runId = "r-" + Guid.NewGuid().ToString("N")[..8];
        var startedAt = Now();
        using (var transaction = BeginWrite(connection))
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO run_manifest(id,experiment_id,plan_id,resource_id,started_at,exit_status,created_at,engine,tool_version,env_json,seeds_json,input_hashes_json,protocol,command_file) VALUES(@id,@exp,@plan,@res,@now,'running',@now,@engine,@tool,@env,@seeds,@inputs,@protocol,@command)";
                cmd.Parameters.AddWithValue("@id", runId);
                cmd.Parameters.AddWithValue("@exp", experimentId);
                cmd.Parameters.AddWithValue("@plan", planId);
                cmd.Parameters.AddWithValue("@res", plan[1]!);
                cmd.Parameters.AddWithValue("@now", startedAt);
                cmd.Parameters.AddWithValue("@engine", engine);
                cmd.Parameters.AddWithValue("@tool", (object?)toolVersion ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@env", envJson);
                cmd.Parameters.AddWithValue("@seeds", seedsJson);
                cmd.Parameters.AddWithValue("@inputs", inputHashesJson);
                cmd.Parameters.AddWithValue("@protocol", (object?)protocol ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@command", commandFile);
                cmd.ExecuteNonQuery();
            }
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "UPDATE experiment_plan SET status='running', updated_at=@now WHERE id=@id";
                cmd.Parameters.AddWithValue("@now", startedAt);
                cmd.Parameters.AddWithValue("@id", planId);
                cmd.ExecuteNonQuery();
            }
            LogEvent(connection, "experiment.started", JsonSerializer.Serialize(new { run = runId, plan = planId }), transaction);
            transaction.Commit();
        }
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var tempDir = Path.Combine(home, "tmp");
        Directory.CreateDirectory(tempDir);
        var stdoutPath = Path.Combine(tempDir, runId + ".stdout.tmp");
        var stderrPath = Path.Combine(tempDir, runId + ".stderr.tmp");
        var stopwatch = Stopwatch.StartNew();
        var exitCode = -1;
        var success = false;
        var limitation = "";
        Process? process = null;
        WindowsJob? job = null;
        try
        {
            var psi = new ProcessStartInfo(commandFile)
            {
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true,
                WorkingDirectory = workingDirectory
            };
            foreach (var argument in argumentList) psi.ArgumentList.Add(argument);
            psi.Environment.Clear();
            foreach (var name in new[] { "SystemRoot", "WINDIR", "ComSpec", "PATHEXT", "PATH", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SystemDrive", "HOMEDRIVE", "HOMEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE" })
            {
                var value = Environment.GetEnvironmentVariable(name);
                if (value is not null) psi.Environment[name] = value;
            }
            foreach (var pair in envOverrides) psi.Environment[pair.Key] = pair.Value;
            psi.Environment["MZF_SEEDS_JSON"] = seedsJson;
            process = Process.Start(psi) ?? throw new InvalidOperationException("runner could not start the command");
            job = WindowsJob.CreateAndAssign(process);
            var processStartedUtc = process.StartTime.ToUniversalTime().ToString("O");
            using (var meta = BeginWrite(connection))
            {
                using (var cmd = connection.CreateCommand())
                {
                    cmd.Transaction = meta;
                    cmd.CommandText = "UPDATE run_manifest SET runner_pid=@pid, runner_process_start_utc=@start WHERE id=@id";
                    cmd.Parameters.AddWithValue("@pid", process.Id);
                    cmd.Parameters.AddWithValue("@start", processStartedUtc);
                    cmd.Parameters.AddWithValue("@id", runId);
                    cmd.ExecuteNonQuery();
                }
                LogEvent(connection, "experiment.runner_started", JsonSerializer.Serialize(new { run = runId, pid = process.Id, process_start_utc = processStartedUtc }), meta);
                meta.Commit();
            }
            async Task<long> DrainAsync(Stream input, string path)
            {
                await using var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read, 131072, FileOptions.Asynchronous | FileOptions.SequentialScan);
                var buffer = new byte[131072];
                long total = 0;
                while (true)
                {
                    var read = await input.ReadAsync(buffer).ConfigureAwait(false);
                    if (read == 0) break;
                    total += read;
                    if (total > maxOutputBytes) throw new OutputLimitExceededException(maxOutputBytes);
                    await output.WriteAsync(buffer.AsMemory(0, read)).ConfigureAwait(false);
                }
                await output.FlushAsync().ConfigureAwait(false);
                return total;
            }
            var stdoutTask = DrainAsync(process.StandardOutput.BaseStream, stdoutPath);
            var stderrTask = DrainAsync(process.StandardError.BaseStream, stderrPath);
            var deadline = DateTime.UtcNow.AddSeconds(timeoutSeconds);
            while (!process.HasExited)
            {
                if (stdoutTask.IsFaulted || stderrTask.IsFaulted)
                {
                    limitation = IsOutputLimitFailure(stdoutTask) || IsOutputLimitFailure(stderrTask) ? "output_limit_exceeded" : "output_stream_failed";
                    try { process.Kill(entireProcessTree: true); } catch { }
                    process.WaitForExit(5000);
                    break;
                }
                if (DateTime.UtcNow >= deadline)
                {
                    limitation = "timeout";
                    try { process.Kill(entireProcessTree: true); } catch { }
                    process.WaitForExit(5000);
                    break;
                }
                Thread.Sleep(50);
            }
            if (!process.HasExited)
            {
                try { process.Kill(entireProcessTree: true); } catch { }
                process.WaitForExit(5000);
            }
            try { Task.WaitAll(new Task[] { stdoutTask, stderrTask }, 5000); }
            catch (AggregateException aggregate)
            {
                if (limitation.Length == 0)
                    limitation = aggregate.Flatten().InnerExceptions.Any(e => e is OutputLimitExceededException) ? "output_limit_exceeded" : "output_stream_failed";
            }
            if (process.HasExited) exitCode = process.ExitCode;
            if (limitation.Length == 0)
            {
                try { VerifyInputHashes(inputHashes); }
                catch (Exception exception) { limitation = "input_mutated_after_run: " + exception.Message; }
            }
            success = limitation.Length == 0 && exitCode == 0;
        }
        catch (Exception exception)
        {
            limitation = "runner_exception";
            try { if (process is not null && !process.HasExited) process.Kill(entireProcessTree: true); } catch { }
            if (!File.Exists(stderrPath)) File.WriteAllText(stderrPath, exception.Message, new UTF8Encoding(false));
        }
        finally
        {
            job?.Dispose();
            process?.Dispose();
        }
        stopwatch.Stop();
        if (!File.Exists(stdoutPath)) File.WriteAllBytes(stdoutPath, Array.Empty<byte>());
        if (!File.Exists(stderrPath)) File.WriteAllBytes(stderrPath, Array.Empty<byte>());
        var stdoutSize = new FileInfo(stdoutPath).Length;
        var stderrSize = new FileInfo(stderrPath).Length;
        var (stdoutSha, storedStdoutSize) = StoreCasFile(home, stdoutPath);
        var (stderrSha, storedStderrSize) = StoreCasFile(home, stderrPath);
        var status = success ? "success" : "failed";
        var outputs = JsonSerializer.Serialize(new
        {
            command = commandFile,
            args = argumentList,
            engine,
            tool_version = toolVersion,
            protocol,
            env = envJson,
            seeds = seedsJson,
            input_hashes = inputHashesJson,
            exit_code = exitCode,
            duration_ms = stopwatch.ElapsedMilliseconds,
            stdout_sha256 = stdoutSha,
            stdout_bytes = stdoutSize,
            stderr_sha256 = stderrSha,
            stderr_bytes = stderrSize,
            limitation,
            environment_policy = "whitelist+env-json",
            seeds_env = "MZF_SEEDS_JSON",
            max_output_bytes = maxOutputBytes
        });
        var finishedAt = Now();
        using (var transaction = BeginWrite(connection))
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "UPDATE run_manifest SET finished_at=@now, actual_runtime=@rt, exit_status=@status, outputs_json=@out, limitations=@lim WHERE id=@id";
                cmd.Parameters.AddWithValue("@now", finishedAt);
                cmd.Parameters.AddWithValue("@rt", stopwatch.ElapsedMilliseconds + "ms");
                cmd.Parameters.AddWithValue("@status", status);
                cmd.Parameters.AddWithValue("@out", outputs);
                cmd.Parameters.AddWithValue("@lim", limitation.Length == 0 ? (object?)options.GetValueOrDefault("limitations") ?? DBNull.Value : limitation);
                cmd.Parameters.AddWithValue("@id", runId);
                cmd.ExecuteNonQuery();
            }
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "UPDATE experiment_plan SET status=@status, updated_at=@now WHERE id=@id";
                cmd.Parameters.AddWithValue("@status", status);
                cmd.Parameters.AddWithValue("@now", finishedAt);
                cmd.Parameters.AddWithValue("@id", planId);
                cmd.ExecuteNonQuery();
            }
            InsertArtifactRow(connection, transaction, stdoutSha, storedStdoutSize, "run-stdout", runId + "/stdout.txt");
            InsertArtifactRow(connection, transaction, stderrSha, storedStderrSize, "run-stderr", runId + "/stderr.txt");
            LogEvent(connection, "experiment.finished", JsonSerializer.Serialize(new { run = runId, status, limitation }), transaction);
            transaction.Commit();
        }
        WriteJson(new { ok = success, run_id = runId, status, exit_code = exitCode, engine, tool_version = toolVersion, duration_ms = stopwatch.ElapsedMilliseconds, stdout_sha256 = stdoutSha, stderr_sha256 = stderrSha, limitation });
        return success ? 0 : 1;
    }

    private static bool IsOutputLimitFailure(Task task)
        => task.Exception?.Flatten().InnerExceptions.Any(e => e is OutputLimitExceededException) == true;

    private static Dictionary<string, string> ParseRunEnvironment(string envJson)
    {
        var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        using var document = JsonDocument.Parse(envJson);
        if (document.RootElement.ValueKind != JsonValueKind.Object) throw new ArgumentException("--env-json must be a JSON object of string values");
        foreach (var property in document.RootElement.EnumerateObject())
        {
            if (string.IsNullOrWhiteSpace(property.Name) || property.Name.Contains('=') || property.Name.Contains('\0'))
                throw new ArgumentException("--env-json has an invalid environment variable name");
            if (string.Equals(property.Name, "MZF_SEEDS_JSON", StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException("--env-json cannot override reserved MZF_SEEDS_JSON");
            if (property.Value.ValueKind != JsonValueKind.String)
                throw new ArgumentException("--env-json values must be strings");
            var value = property.Value.GetString()!;
            if (value.Contains('\0')) throw new ArgumentException("--env-json value contains NUL");
            if (!result.TryAdd(property.Name, value)) throw new ArgumentException("--env-json has duplicate variable: " + property.Name);
        }
        return result;
    }

    private static List<(string Relative, string FullPath, string ExpectedSha)> ParseInputHashes(string inputHashesJson, string workingDirectory)
    {
        var result = new List<(string, string, string)>();
        using var document = JsonDocument.Parse(inputHashesJson);
        if (document.RootElement.ValueKind != JsonValueKind.Object) throw new ArgumentException("--input-hashes-json must be a JSON object of relative path -> SHA-256");
        foreach (var property in document.RootElement.EnumerateObject())
        {
            var relative = property.Name;
            if (string.IsNullOrWhiteSpace(relative) || Path.IsPathRooted(relative)) throw new ArgumentException("input hash path must be relative: " + relative);
            if (property.Value.ValueKind != JsonValueKind.String || !IsSha256Hex(property.Value.GetString()))
                throw new ArgumentException("input hash value must be 64-hex SHA-256 for " + relative);
            var full = Path.GetFullPath(Path.Combine(workingDirectory, relative));
            if (!full.StartsWith(workingDirectory.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException("input hash path must stay inside --working-dir: " + relative);
            result.Add((relative, full, property.Value.GetString()!.ToLowerInvariant()));
        }
        return result;
    }

    private static void VerifyInputHashes(List<(string Relative, string FullPath, string ExpectedSha)> inputs)
    {
        foreach (var input in inputs)
        {
            if (!File.Exists(input.FullPath)) throw new FileNotFoundException("runner input missing: " + input.Relative, input.FullPath);
            var actual = Sha256FileStreamed(input.FullPath);
            if (!string.Equals(actual, input.ExpectedSha, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("runner input SHA-256 mismatch: " + input.Relative + " expected " + input.ExpectedSha + " got " + actual);
        }
    }

    private static (string Sha, long Size) StoreCasFile(string home, string tempPath)
    {
        var sha = Sha256FileStreamed(tempPath);
        var size = new FileInfo(tempPath).Length;
        var cas = Path.Combine(home, "cas");
        Directory.CreateDirectory(cas);
        var target = Path.Combine(cas, sha);
        if (File.Exists(target)) File.Delete(tempPath);
        else File.Move(tempPath, target, overwrite: true);
        return (sha, size);
    }

    private static string StoreCasBytes(string home, byte[] bytes)
    {
        var sha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var cas = Path.Combine(home, "cas");
        Directory.CreateDirectory(cas);
        var target = Path.Combine(cas, sha);
        if (!File.Exists(target))
        {
            var temp = target + ".tmp-" + Guid.NewGuid().ToString("N");
            try
            {
                using (var stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.Write(bytes, 0, bytes.Length);
                    stream.Flush(flushToDisk: true);
                }
                File.Move(temp, target, overwrite: true);
            }
            finally
            {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }
        return sha;
    }

    private static void InsertArtifactRow(SqliteConnection connection, SqliteTransaction transaction, string sha, long size, string kind, string originalPath)
    {
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT OR IGNORE INTO artifact(sha256,size,kind,original_path,created_at) VALUES(@sha,@size,@kind,@path,@now)";
        cmd.Parameters.AddWithValue("@sha", sha);
        cmd.Parameters.AddWithValue("@size", size);
        cmd.Parameters.AddWithValue("@kind", kind);
        cmd.Parameters.AddWithValue("@path", originalPath);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
    }
}
