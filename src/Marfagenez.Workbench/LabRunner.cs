using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int ExperimentRun(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment run <plan-id> --command FILE [--args-json JSON_ARRAY] [--timeout-seconds N] [--working-dir DIR]");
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
        var workingDirectory = options.GetValueOrDefault("working-dir") ?? Environment.CurrentDirectory;
        var engine = options.GetValueOrDefault("engine") ?? Convert.ToString(plan[4]) ?? "unknown";
        var toolVersion = options.GetValueOrDefault("tool-version");
        var protocol = options.GetValueOrDefault("protocol");
        var envJson = options.GetValueOrDefault("env-json") ?? "{}";
        var seedsJson = options.GetValueOrDefault("seeds-json") ?? "{}";
        var inputHashesJson = options.GetValueOrDefault("input-hashes-json") ?? "{}";
        EnsureJson(envJson, "--env-json");
        EnsureJson(seedsJson, "--seeds-json");
        EnsureJson(inputHashesJson, "--input-hashes-json");
        var runId = "r-" + Guid.NewGuid().ToString("N")[..8];
        var startedAt = Now();
        using (var transaction = BeginWrite(connection))
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO run_manifest(id,experiment_id,plan_id,resource_id,started_at,exit_status,created_at,engine,tool_version,env_json,seeds_json,input_hashes_json,protocol) VALUES(@id,@exp,@plan,@res,@now,'running',@now,@engine,@tool,@env,@seeds,@inputs,@protocol)";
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
        var stopwatch = Stopwatch.StartNew();
        string stdout = "";
        string stderr = "";
        var exitCode = -1;
        var success = false;
        var limitation = "";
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
            using var process = Process.Start(psi) ?? throw new InvalidOperationException("runner could not start the command");
            var stdoutTask = process.StandardOutput.ReadToEndAsync();
            var stderrTask = process.StandardError.ReadToEndAsync();
            if (!process.WaitForExit(timeoutSeconds * 1000))
            {
                try { process.Kill(entireProcessTree: true); } catch { }
                process.WaitForExit(5000);
                limitation = "timeout";
            }
            stdout = stdoutTask.GetAwaiter().GetResult();
            stderr = stderrTask.GetAwaiter().GetResult();
            if (process.HasExited)
            {
                exitCode = process.ExitCode;
                success = limitation.Length == 0 && exitCode == 0;
            }
        }
        catch (Exception exception)
        {
            stderr = exception.Message;
            limitation = "runner_exception";
        }
        stopwatch.Stop();
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var stdoutBytes = Encoding.UTF8.GetBytes(stdout);
        var stderrBytes = Encoding.UTF8.GetBytes(stderr);
        var stdoutSha = StoreCasBytes(home, stdoutBytes);
        var stderrSha = StoreCasBytes(home, stderrBytes);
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
            stdout_bytes = stdoutBytes.LongLength,
            stderr_sha256 = stderrSha,
            stderr_bytes = stderrBytes.LongLength,
            limitation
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
            InsertArtifactRow(connection, transaction, stdoutSha, stdoutBytes.LongLength, "run-stdout", runId + "/stdout.txt");
            InsertArtifactRow(connection, transaction, stderrSha, stderrBytes.LongLength, "run-stderr", runId + "/stderr.txt");
            LogEvent(connection, "experiment.finished", JsonSerializer.Serialize(new { run = runId, status }), transaction);
            transaction.Commit();
        }
        WriteJson(new { ok = success, run_id = runId, status, exit_code = exitCode, engine, tool_version = toolVersion, duration_ms = stopwatch.ElapsedMilliseconds, stdout_sha256 = stdoutSha, stderr_sha256 = stderrSha, limitation });
        return success ? 0 : 1;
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
