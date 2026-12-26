using System.Diagnostics;
using System.Text.Json;
using Marfagenez.Workbench;

Environment.SetEnvironmentVariable("MZF_ACTOR", "system");
var repoRoot = FindRepoRoot();
var exePath = Path.Combine(repoRoot, "src", "Marfagenez.Workbench", "bin", "Release", "net10.0", "win-x64", "Marfagenez.Workbench.exe");
if (!File.Exists(exePath)) throw new FileNotFoundException("Workbench exe not built", exePath);
var kgDir = Path.Combine(repoRoot, "marfagenez1", "kg");
var outPath = ParseOutPath(args) ?? Path.Combine(Path.GetTempPath(), "mzf-stress-metrics.json");
var root = Path.Combine(Path.GetTempPath(), "mzf-stress-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
var db = Path.Combine(root, "workbench.db");
var checks = 0;
var failures = new List<string>();
var timings = new Dictionary<string, List<double>>();

try
{
    Check("init", Run("init", "--db", db) == 0);
    var noActor = RunProcess(exePath, new[] { "goal", "add", "No actor", "--db", db }, new Dictionary<string, string> { ["MZF_ACTOR"] = "" });
    Check("mutation without actor rejected", noActor.code == 1 && Contains(noActor.output, "explicit actor required"));
    foreach (var (id, role) in new[] { ("cab-main", "main"), ("cab-math", "mathematician"), ("cab-lit", "literature"), ("cab-lab", "lab") })
        Check("cabinet " + id, Run("cabinet", "create", id, "--role", role, "--id", id, "--db", db) == 0);
    Check("goal", Run("goal", "add", "Stress cycle", "--id", "g-stress", "--priority", "1", "--db", db) == 0);
    Check("work race", Run("work", "add", "Race claim", "--id", "w-race", "--role", "mathematician", "--goal", "g-stress", "--db", db) == 0);
    Check("work stale", Run("work", "add", "Stale lease", "--id", "w-stale", "--role", "mathematician", "--goal", "g-stress", "--db", db) == 0);
    Check("work kill", Run("work", "add", "Crash before commit", "--id", "w-kill", "--role", "mathematician", "--goal", "g-stress", "--db", db) == 0);
    Check("work mcp", Run("work", "add", "MCP claim", "--id", "w-mcp", "--role", "mathematician", "--goal", "g-stress", "--db", db) == 0);
    Check("work handoff", Run("work", "add", "Handoff work", "--id", "w-handoff", "--role", "mathematician", "--goal", "g-stress", "--db", db) == 0);
    Check("work claim handoff", Run("work", "claim", "w-handoff", "--cabinet", "cab-math", "--db", db) == 0);
    Check("work handoff to second math", Run("work", "handoff", "w-handoff", "--from", "cab-math", "--to", "cab-math2", "--db", db) == 1);
    Check("create second math", Run("cabinet", "create", "Math 2", "--role", "mathematician", "--id", "cab-math2", "--db", db) == 0);
    Check("work handoff to math2", Run("work", "handoff", "w-handoff", "--from", "cab-math", "--to", "cab-math2", "--db", db) == 0);

    Check("invalid math kind", Run("math", "add", "not_a_kind", "x", "--db", db) == 1);
    Check("invalid math relation", Run("math", "link", "missing-a", "not_a_rel", "missing-b", "--db", db) == 1);
    Check("permission math cannot lit", Run("lit", "work", "add", "Wrong writer", "--cabinet", "cab-math", "--db", db) == 1);
    Check("permission lit cannot math", Run("math", "add", "definition", "Wrong writer", "--cabinet", "cab-lit", "--db", db) == 1);
    Check("permission math cannot resource", Run("resource", "add", "bad-res", "--kind", "cpu", "--model", "X", "--cabinet", "cab-math", "--db", db) == 1);

    var badDb = Path.Combine(root, "bad.db");
    Check("bad db init", Run("init", "--db", badDb) == 0);
    Check("bad math add 1", Run("math", "add", "definition", "A", "--id", "a", "--db", badDb) == 0);
    Check("bad math add 2", Run("math", "add", "formula", "B", "--id", "b", "--db", badDb) == 0);
    Check("accepted edge without provenance rejected", Run("math", "link", "a", "depends_on", "b", "--status", "accepted", "--db", badDb) == 1);
    Check("accepted edge with provenance accepted", Run("math", "link", "a", "depends_on", "b", "--status", "accepted", "--rationale", "explicit source", "--provenance", "{\"source\":\"stress\"}", "--db", badDb) == 0);
    Check("math validate accepts evidenced edge", Run("math", "validate", "--db", badDb) == 0);

    var badImportDir = Path.Combine(root, "bad-kg");
    Directory.CreateDirectory(badImportDir);
    File.WriteAllText(Path.Combine(badImportDir, "definitions.jsonl"), "{\"id\":\"BAD-1\",\"kind\":\"definition\",\"text\":\"valid\"}\n{not-json}\n");
    var badImportDb = Path.Combine(root, "bad-import.db");
    Check("bad import db init", Run("init", "--db", badImportDb) == 0);
    Check("malformed JSONL import fails", Run("math", "import-kg", badImportDir, "--db", badImportDb) == 1);
    Check("malformed JSONL import rolled back", Contains(RunOut("math", "list", "--db", badImportDb), "[]"));

    Check("math definition", Run("math", "add", "definition", "A bounded organization maintains itself.", "--id", "s-def", "--db", db) == 0);
    Check("math formula", Run("math", "add", "formula", "dN/dt = birth - death", "--id", "s-form", "--db", db) == 0);
    Check("math claim", Run("math", "add", "claim", "Persistence needs non-negative net reproduction.", "--id", "s-claim", "--db", db) == 0);
    Check("math link", Run("math", "link", "s-form", "uses", "s-def", "--status", "candidate", "--db", db) == 0);

    var fullImport = RunOut("math", "import-kg", kgDir, "--limit", "400", "--db", db);
    Check("full kg import nodes", Contains(fullImport, "\"inserted_nodes\": 153"));
    Check("full kg import edges", Contains(fullImport, "\"inserted_edges\": 88"));
    var reimport = RunOut("math", "import-kg", kgDir, "--limit", "400", "--db", db);
    Check("kg reimport idempotent nodes", Contains(reimport, "\"inserted_nodes\": 0"));
    Check("kg reimport idempotent edges", Contains(reimport, "\"inserted_edges\": 0"));
    Check("math validate after import", Run("math", "validate", "--db", db) == 0);

    Check("lit work add", Run("lit", "work", "add", "Stress paper", "--id", "w-stress-paper", "--year", "2026", "--doi", "10.1234/stress", "--db", db) == 0);
    Check("lit stance add", Run("lit", "stance", "add", "w-stress-paper", "claim", "s-claim", "supports", "limits applicability", "--quote", "Stress quote", "--locator", "p.1", "--db", db) == 0);
    Check("lit validate", Run("lit", "validate", "--db", db) == 0);

    Check("resource cpu", Run("resource", "add", "stress-cpu", "--kind", "cpu", "--model", "CPU", "--db", db) == 0);
    Check("resource gpu unavailable", Run("resource", "add", "stress-gpu", "--kind", "gpu", "--model", "GPU", "--availability", "unavailable", "--db", db) == 0);
    Check("experiment big", Run("experiment", "add", "Stress big run", "--id", "x-stress-big", "--requester", "cab-lab", "--size", "big", "--db", db) == 0);
    Check("plan unavailable rejected", Run("experiment", "plan", "x-stress-big", "--resource", "stress-gpu", "--engine", "python", "--rationale", "no", "--db", db) == 1);
    var planOut = RunOut("experiment", "plan", "x-stress-big", "--resource", "stress-cpu", "--engine", "python", "--rationale", "CPU available", "--db", db);
    var planId = ExtractJsonString(planOut, "id");
    Check("plan cpu", planId is not null);
    Check("big start no optimization rejected", planId is not null && Run("experiment", "start", planId, "--db", db) == 1);
    Check("optimization", Run("experiment", "optimize", "x-stress-big", "--kind", "batch", "--description", "Reduce batch", "--expected-saving", "2x", "--db", db) == 0);
    var startOut = RunOut("experiment", "start", planId!, "--db", db);
    var runId = ExtractJsonString(startOut, "run_id");
    Check("big start after optimization", runId is not null);
    Check("run finish", runId is not null && Run("experiment", "finish", runId, "--status", "success", "--db", db) == 0);
    Check("experiment validate", Run("experiment", "validate", "--db", db) == 0);
    Check("runner experiment", Run("experiment", "add", "Runner smoke", "--id", "x-runner", "--requester", "cab-lab", "--size", "small", "--db", db) == 0);
    var runnerPlanOut = RunOut("experiment", "plan", "x-runner", "--resource", "stress-cpu", "--engine", "cmd", "--rationale", "runner smoke", "--db", db);
    var runnerPlanId = ExtractJsonString(runnerPlanOut, "id");
    Check("runner rejects invalid env json", Run("experiment", "run", runnerPlanId!, "--command", "cmd.exe", "--env-json", "{", "--db", db) == 1);
    var runnerInput = Path.Combine(root, "runner-input.txt");
    File.WriteAllText(runnerInput, "runner-input\n");
    var runnerInputSha = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(runnerInput))).ToLowerInvariant();
    var runnerOut = RunOut("experiment", "run", runnerPlanId!, "--command", "cmd.exe", "--args-json", "[\"/c\",\"echo runner-ok\"]", "--timeout-seconds", "15", "--engine", "python", "--tool-version", "Python 3.14", "--protocol", "stress-v1", "--env-json", "{\"PYTHONHASHSEED\":\"0\"}", "--seeds-json", "{\"seed\":42}", "--input-hashes-json", "{\"runner-input.txt\":\"" + runnerInputSha + "\"}", "--working-dir", root, "--db", db);
    Check("experiment run real process", Contains(runnerOut, "stdout_sha256") && Contains(runnerOut, "success") && Contains(runnerOut, "\"engine\": \"python\"") && Contains(runnerOut, "Python 3.14"));
    Check("experiment runs engine metadata", Contains(RunOut("experiment", "runs", "--db", db), "\"engine\": \"python\"") && Contains(RunOut("experiment", "runs", "--db", db), "stress-v1"));
    Check("runner validate", Run("experiment", "validate", "--db", db) == 0);

    var raceArgs = Enumerable.Range(0, 8).Select(_ => new[] { "work", "claim", "w-race", "--cabinet", "cab-math", "--db", db }).ToList();
    var raceResults = RunProcessesParallel(exePath, raceArgs);
    var winners = raceResults.Count(r => r.code == 0);
    Check("concurrent claim exactly one winner", winners == 1);
    Check("concurrent claim work running", Contains(RunOut("work", "show", "w-race", "--db", db), "\"status\": \"running\""));

    var messageArgs = Enumerable.Range(0, 8).Select(_ => new[] { "msg", "send", "cab-main", "Race message", "--from", "cab-math", "--key", "race-key", "--db", db }).ToList();
    RunProcessesParallel(exePath, messageArgs);
    var inbox = RunOut("msg", "inbox", "cab-main", "--db", db);
    Check("concurrent duplicate message one copy", CountOccurrences(inbox, "Race message") == 1);

    Check("claim stale short", Run("work", "claim", "w-stale", "--cabinet", "cab-math", "--lease-seconds", "1", "--db", db) == 0);
    Thread.Sleep(1200);
    Check("stale listed", Contains(RunOut("work", "stale", "--db", db), "w-stale"));
    Check("requeue stale", Contains(RunOut("work", "requeue-stale", "--db", db), "\"requeued\": 1"));
    Check("claim after stale requeue", Run("work", "claim", "w-stale", "--cabinet", "cab-math", "--db", db) == 0);

    Check("artifact put", Contains(RunOut("artifact", "put", Path.Combine(repoRoot, "README.md"), "--kind", "readme", "--db", db), "\"ok\": true"));
    var artifactList = RunOut("artifact", "list", "--db", db);
    var artifactSha = ExtractJsonString(artifactList, "sha256");
    Check("artifact verify", artifactSha is not null && Run("artifact", "verify", artifactSha, "--db", db) == 0);
    Check("artifact get missing", Run("artifact", "get", "0000000000000000000000000000000000000000000000000000000000000000", "--out", Path.Combine(root, "none.bin"), "--db", db) == 1);
    Check("event verify", Run("event", "verify", "--db", db) == 0);

    var killedClaim = RunProcess(exePath, new[] { "work", "claim", "w-kill", "--cabinet", "cab-math", "--db", db }, new Dictionary<string, string> { ["MZF_TEST_FAILPOINT"] = "work_claim_before_commit" });
    Check("kill during claim is detected", killedClaim.code != 0);
    Check("kill during claim rolled back", Contains(RunOut("work", "show", "w-kill", "--db", db), "\"status\": \"queued\"") && Contains(RunOut("work", "show", "w-kill", "--db", db), "\"attempt_no\": 0"));
    Check("event chain after claim kill", Run("event", "verify", "--db", db) == 0);

    var killDb = Path.Combine(root, "kill-artifact.db");
    Check("kill artifact db init", Run("init", "--db", killDb) == 0);
    var killFile = Path.Combine(root, "kill-artifact.txt");
    File.WriteAllText(killFile, "crash after move before db commit");
    var killedArtifact = RunProcess(exePath, new[] { "artifact", "put", killFile, "--db", killDb }, new Dictionary<string, string> { ["MZF_TEST_FAILPOINT"] = "artifact_after_move_before_commit" });
    Check("kill during artifact is detected", killedArtifact.code != 0);
    Check("kill during artifact leaves no db row", Contains(RunOut("artifact", "list", "--db", killDb), "[]"));
    Check("artifact audit reports orphan cas", Contains(RunOut("artifact", "audit", "--db", killDb), "orphan_cas_files"));

    var mcpInput = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{}}\n{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/list\",\"params\":{}}\n{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_goal_list\",\"arguments\":{}}}\n{\"jsonrpc\":\"2.0\",\"id\":4,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_work_claim\",\"arguments\":{\"id\":\"w-mcp\"}}}\n{\"jsonrpc\":\"2.0\",\"id\":5,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_health\",\"arguments\":{}}}\n{\"jsonrpc\":\"2.0\",\"id\":6,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_system_brief\",\"arguments\":{}}}\n{\"jsonrpc\":\"2.0\",\"id\":7,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_context_bundle\",\"arguments\":{\"tier\":\"t0\",\"token_budget\":100}}}\n{\"jsonrpc\":\"2.0\",\"id\":8,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_graph_conflicts\",\"arguments\":{}}}\n{\"jsonrpc\":\"2.0\",\"id\":9,\"method\":\"tools/call\",\"params\":{\"name\":\"mzf_graph_impact\",\"arguments\":{\"object_id\":\"goal:g-stress\"}}}\n";
    var mcp = RunProcessWithInput(exePath, new[] { "mcp", "--db", db, "--cabinet", "cab-math" }, mcpInput);
    Check("mcp initialize", mcp.code == 0 && Contains(mcp.output, "\"protocolVersion\""));
    Check("mcp tools list", Contains(mcp.output, "mzf_context_bundle") && Contains(mcp.output, "mzf_work_list"));
    Check("mcp goal list", Contains(mcp.output, "g-stress"));
    Check("mcp work claim", Contains(mcp.output, "w-mcp") && Contains(mcp.output, "attempt_no"));
    Check("mcp health", Contains(mcp.output, "event_hash_chain_valid"));
    Check("mcp system brief", Contains(mcp.output, "open_goals"));
    Check("mcp context tier budget", Contains(mcp.output, "omitted_sections") && Contains(mcp.output, "has_more"));
    Check("mcp graph read tools", Contains(mcp.output, "conflicts") && Contains(mcp.output, "affected"));
    var digest = RunProcess(exePath, new[] { "map-digest", "--workspace", repoRoot, "--max-items", "5" });
    Check("map digest", digest.code == 0 && Contains(digest.output, "\"freshness_state\"") && Contains(digest.output, "\"coverage_state\"") && Contains(digest.output, "\"snapshot_id\""));

    var externalBootstrap = RunProcess(exePath, new[] { "bootstrap", "--cabinet", "cab-main", "--db", db });
    Check("new process bootstrap", externalBootstrap.code == 0 && Contains(externalBootstrap.output, "g-stress"));

    Measure("status", () => Run("status", "--db", db), 30);
    Measure("goal_list", () => Run("goal", "list", "--db", db), 30);
    Measure("work_list", () => Run("work", "list", "--db", db), 30);
    Measure("bootstrap", () => Run("bootstrap", "--cabinet", "cab-main", "--db", db), 20);
    Measure("msg_inbox", () => Run("msg", "inbox", "cab-main", "--db", db), 20);

    var status = RunOut("status", "--db", db);
    var counts = ParseCounts(status);
    var casBytes = SumDirectory(Path.Combine(root, "cas"));
    var dbBytes = new FileInfo(db).Length;
    var walBytes = File.Exists(db + "-wal") ? new FileInfo(db + "-wal").Length : 0;
    var report = new
    {
        generated_at = DateTimeOffset.UtcNow.ToString("O"),
        checks,
        failures,
        concurrency = new { claim_workers = 8, claim_winners = winners, duplicate_message_workers = 8, duplicate_message_copies = CountOccurrences(inbox, "Race message") },
        timings_ms = timings.ToDictionary(pair => pair.Key, pair => new { count = pair.Value.Count, p50 = Percentile(pair.Value, 0.50), p95 = Percentile(pair.Value, 0.95), max = pair.Value.Max() }),
        sizes = new { db_bytes = dbBytes, wal_bytes = walBytes, cas_bytes = casBytes },
        counts
    };
    Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
    File.WriteAllText(outPath, JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
    Console.WriteLine($"[PASS] {checks} stress checks; failures={failures.Count}; report={outPath}");
    if (failures.Count > 0)
    {
        Console.WriteLine("FAILURES: " + string.Join("; ", failures));
        return 1;
    }
    return 0;
}
finally
{
    try { Directory.Delete(root, true); } catch { }
}

void Check(string name, bool condition)
{
    checks++;
    if (condition) { Console.WriteLine("[PASS] " + name); return; }
    failures.Add(name);
    Console.WriteLine("[FAIL] " + name);
}

void Measure(string name, Action action, int count)
{
    var values = new List<double>();
    for (var i = 0; i < count; i++)
    {
        var sw = Stopwatch.StartNew();
        action();
        sw.Stop();
        values.Add(sw.Elapsed.TotalMilliseconds);
    }
    timings[name] = values;
}

int Run(params string[] args) => RunWithOutput(args).code;
string RunOut(params string[] args) => RunWithOutput(args).output;

(int code, string output) RunWithOutput(string[] args)
{
    var oldOut = Console.Out;
    var oldError = Console.Error;
    using var sw = new StringWriter();
    using var ew = new StringWriter();
    Console.SetOut(sw);
    Console.SetError(ew);
    try
    {
        var code = WorkbenchCli.Run(args);
        return (code, sw.ToString() + ew.ToString());
    }
    finally
    {
        Console.SetOut(oldOut);
        Console.SetError(oldError);
    }
}

(int code, string output) RunProcess(string exe, string[] args, Dictionary<string, string>? environment = null)
{
    var psi = new ProcessStartInfo(exe)
    {
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        UseShellExecute = false,
        CreateNoWindow = true
    };
    foreach (var arg in args) psi.ArgumentList.Add(arg);
    if (environment is not null)
        foreach (var pair in environment) psi.Environment[pair.Key] = pair.Value;
    using var process = Process.Start(psi) ?? throw new InvalidOperationException("process failed to start");
    var stdout = process.StandardOutput.ReadToEnd();
    var stderr = process.StandardError.ReadToEnd();
    process.WaitForExit(30000);
    if (!process.HasExited) { process.Kill(true); throw new TimeoutException("child process timed out"); }
    return (process.ExitCode, stdout + stderr);
}

(int code, string output) RunProcessWithInput(string exe, string[] args, string input)
{
    var psi = new ProcessStartInfo(exe)
    {
        RedirectStandardInput = true,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        UseShellExecute = false,
        CreateNoWindow = true
    };
    foreach (var arg in args) psi.ArgumentList.Add(arg);
    using var process = Process.Start(psi) ?? throw new InvalidOperationException("process failed to start");
    process.StandardInput.Write(input);
    process.StandardInput.Close();
    var stdout = process.StandardOutput.ReadToEnd();
    var stderr = process.StandardError.ReadToEnd();
    process.WaitForExit(30000);
    if (!process.HasExited) { process.Kill(true); throw new TimeoutException("process timed out"); }
    return (process.ExitCode, stdout + stderr);
}

List<(int code, string output)> RunProcessesParallel(string exe, List<string[]> argumentSets)
{
    var processes = new List<(Process process, Task<string> stdout, Task<string> stderr)>();
    foreach (var args in argumentSets)
    {
        var psi = new ProcessStartInfo(exe)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        foreach (var arg in args) psi.ArgumentList.Add(arg);
        var process = Process.Start(psi) ?? throw new InvalidOperationException("process failed to start");
        processes.Add((process, process.StandardOutput.ReadToEndAsync(), process.StandardError.ReadToEndAsync()));
    }
    var results = new List<(int code, string output)>();
    foreach (var item in processes)
    {
        if (!item.process.WaitForExit(30000)) { item.process.Kill(true); throw new TimeoutException("parallel process timed out"); }
        results.Add((item.process.ExitCode, item.stdout.GetAwaiter().GetResult() + item.stderr.GetAwaiter().GetResult()));
        item.process.Dispose();
    }
    return results;
}

string? ExtractJsonString(string json, string property)
{
    using var document = JsonDocument.Parse(json);
    if (document.RootElement.ValueKind == JsonValueKind.Array)
    {
        foreach (var element in document.RootElement.EnumerateArray())
            if (element.TryGetProperty(property, out var value) && value.ValueKind == JsonValueKind.String) return value.GetString();
        return null;
    }
    return document.RootElement.TryGetProperty(property, out var single) && single.ValueKind == JsonValueKind.String ? single.GetString() : null;
}

Dictionary<string, long> ParseCounts(string statusJson)
{
    using var document = JsonDocument.Parse(statusJson);
    var result = new Dictionary<string, long>();
    foreach (var property in document.RootElement.EnumerateObject())
        if (property.Value.ValueKind == JsonValueKind.Number) result[property.Name] = property.Value.GetInt64();
    return result;
}

int CountOccurrences(string text, string needle)
{
    var count = 0;
    var index = 0;
    while ((index = text.IndexOf(needle, index, StringComparison.Ordinal)) >= 0) { count++; index += needle.Length; }
    return count;
}

double Percentile(List<double> values, double percentile)
{
    var sorted = values.OrderBy(v => v).ToList();
    if (sorted.Count == 0) return 0;
    var index = (int)Math.Ceiling(percentile * sorted.Count) - 1;
    return sorted[Math.Clamp(index, 0, sorted.Count - 1)];
}

long SumDirectory(string path) => Directory.Exists(path) ? Directory.GetFiles(path).Sum(file => new FileInfo(file).Length) : 0;

string? ParseOutPath(string[] arguments)
{
    for (var i = 0; i < arguments.Length; i++)
        if (arguments[i] == "--out" && i + 1 < arguments.Length) return Path.GetFullPath(arguments[i + 1]);
    return null;
}

string FindRepoRoot()
{
    var directory = new DirectoryInfo(AppContext.BaseDirectory);
    while (directory is not null)
    {
        if (Directory.Exists(Path.Combine(directory.FullName, "marfagenez1", "kg"))) return directory.FullName;
        directory = directory.Parent;
    }
    throw new DirectoryNotFoundException("repo root not found");
}

bool Contains(string output, string needle) => output.Contains(needle, StringComparison.OrdinalIgnoreCase);
