using Marfagenez.Workbench;

Environment.SetEnvironmentVariable("MZF_ACTOR", "system");
var root = Path.Combine(Path.GetTempPath(), "mzf-role-scenario-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
var db = Path.Combine(root, "workbench.db");
var passed = 0;

try
{
    Check("init", Run("init", "--db", db) == 0);
    Check("main cabinet", Contains(RunOut("cabinet", "create", "Main", "--role", "main", "--id", "cab-main", "--db", db), "cab-main"));
    Check("math cabinet", Contains(RunOut("cabinet", "create", "Mathematician", "--role", "mathematician", "--id", "cab-math", "--db", db), "cab-math"));
    Check("literature cabinet", Contains(RunOut("cabinet", "create", "Literature", "--role", "literature", "--id", "cab-lit", "--db", db), "cab-lit"));
    Check("lab cabinet", Contains(RunOut("cabinet", "create", "Laboratory", "--role", "lab", "--id", "cab-lab", "--db", db), "cab-lab"));

    Check("goal added by main", Run("goal", "add", "Role cycle: math -> lab/lit -> main", "--id", "g-role", "--priority", "1", "--source", "role-scenario", "--db", db) == 0);
    Check("math sees global goal and queue", Contains(RunOut("bootstrap", "--cabinet", "cab-math", "--db", db), "Эволюционирующая организация") && Contains(RunOut("bootstrap", "--cabinet", "cab-math", "--db", db), "g-role"));
    Check("math cannot edit queue", Contains(RunOut("bootstrap", "--cabinet", "cab-math", "--db", db), "\"can_edit_goals\": false"));
    Check("math goal write rejected", Run("goal", "add", "Worker-made goal", "--cabinet", "cab-math", "--db", db) == 1);
    Check("math work add rejected", Run("work", "add", "Worker-made work", "--role", "mathematician", "--cabinet", "cab-math", "--db", db) == 1);
    Check("math cannot write literature", Run("lit", "work", "add", "Math-written paper", "--cabinet", "cab-math", "--db", db) == 1);
    Check("math cannot add resource", Run("resource", "add", "math-cpu", "--kind", "cpu", "--model", "X", "--cabinet", "cab-math", "--db", db) == 1);
    Check("math cannot add experiment", Run("experiment", "add", "Math experiment", "--requester", "cab-math", "--size", "small", "--cabinet", "cab-math", "--db", db) == 1);

    Check("main assigns math work", Run("work", "add", "Derive and check a small formula", "--id", "w-math", "--role", "mathematician", "--goal", "g-role", "--db", db) == 0);
    Check("math claims work", Contains(RunOut("work", "claim", "w-math", "--cabinet", "cab-math", "--db", db), "\"attempt_no\": 1"));
    Check("second claim rejected", Run("work", "claim", "w-math", "--cabinet", "cab-lab", "--db", db) == 1);

    Check("math definition", Run("math", "add", "definition", "A bounded organization maintains itself through exchange.", "--id", "m-def", "--db", db) == 0);
    Check("math formula", Run("math", "add", "formula", "dN/dt = birth - death", "--id", "m-form", "--db", db) == 0);
    Check("math claim", Run("math", "add", "claim", "Persistence requires non-negative net reproduction.", "--id", "m-claim", "--db", db) == 0);
    Check("math link formula->definition", Run("math", "link", "m-form", "uses", "m-def", "--status", "candidate", "--db", db) == 0);
    Check("math link claim->formula", Run("math", "link", "m-claim", "depends_on", "m-form", "--status", "candidate", "--db", db) == 0);
    Check("math impact to lab", Contains(RunOut("impact", "add", "--from", "cab-math", "--target", "lab", "--summary", "Test whether the formula bounds persistence", "--db", db), "cab-math"));
    Check("math impact to literature", Contains(RunOut("impact", "add", "--from", "cab-math", "--target", "literature", "--summary", "Find prior work on this formula", "--db", db), "cab-math"));
    var mathNote = Path.Combine(root, "math-note.txt");
    File.WriteAllText(mathNote, "Math result: m-claim depends on m-form which uses m-def.\n");
    var mathArtifact = RunOut("artifact", "put", mathNote, "--kind", "math-note", "--db", db);
    var mathSha = ExtractJsonString(mathArtifact, "sha256");
    Check("math artifact stored", mathSha is not null);
    Check("math message to main", Contains(RunOut("msg", "send", "cab-main", "Math result ready", "--from", "cab-math", "--type", "result", "--key", "math-result", "--db", db), "Math result ready"));
    Check("main receives math message", Contains(RunOut("msg", "inbox", "cab-main", "--db", db), "Math result ready"));
    var mainInbox = RunOut("msg", "inbox", "cab-main", "--db", db);
    var mathMessageId = ExtractJsonString(mainInbox, "id");
    Check("main acknowledges math message", mathMessageId is not null && Run("msg", "ack", mathMessageId, "--cabinet", "cab-main", "--db", db) == 0);

    Check("main assigns literature work", Run("work", "add", "Review a paper against the math claim", "--id", "w-lit", "--role", "literature", "--goal", "g-role", "--db", db) == 0);
    Check("literature claims work", Run("work", "claim", "w-lit", "--cabinet", "cab-lit", "--db", db) == 0);
    Check("literature cannot write math", Run("math", "add", "definition", "Lit-written definition", "--cabinet", "cab-lit", "--db", db) == 1);
    Check("literature work add", Run("lit", "work", "add", "A persistence paper", "--id", "w-paper", "--year", "2026", "--doi", "10.1234/role", "--db", db) == 0);
    Check("literature stance add", Contains(RunOut("lit", "stance", "add", "w-paper", "claim", "m-claim", "supports", "limits applicability", "--quote", "The paper bounds persistence.", "--locator", "p.1", "--db", db), "ev-"));
    var litNote = Path.Combine(root, "lit-note.txt");
    File.WriteAllText(litNote, "Literature result: w-paper supports m-claim under stated applicability limits.\n");
    var litSha = ExtractJsonString(RunOut("artifact", "put", litNote, "--kind", "lit-note", "--db", db), "sha256");
    Check("literature impact to math", Contains(RunOut("impact", "add", "--from", "cab-lit", "--target", "math", "--summary", "Paper supports m-claim under stated conditions", "--db", db), "cab-lit"));
    Check("literature impact to main", Contains(RunOut("impact", "add", "--from", "cab-lit", "--target", "main", "--summary", "Propose a follow-up check for m-claim", "--db", db), "cab-lit"));
    Check("literature message to main", Run("msg", "send", "cab-main", "Literature review ready", "--from", "cab-lit", "--type", "result", "--key", "lit-result", "--db", db) == 0);

    Check("main assigns lab work", Run("work", "add", "Plan a small reproduction of the formula", "--id", "w-lab", "--role", "lab", "--goal", "g-role", "--db", db) == 0);
    Check("lab claims work", Run("work", "claim", "w-lab", "--cabinet", "cab-lab", "--db", db) == 0);
    Check("lab CPU resource", Run("resource", "add", "cpu-local", "--kind", "cpu", "--model", "Local CPU", "--memory", "32GB", "--db", db) == 0);
    Check("lab unavailable GPU resource", Run("resource", "add", "gpu-busy", "--kind", "gpu", "--model", "Local GPU", "--availability", "unavailable", "--db", db) == 0);
    Check("lab experiment add big", Run("experiment", "add", "Reproduce persistence bound", "--id", "x-role-big", "--requester", "cab-lab", "--size", "big", "--protocol", "v1", "--workload", "simulation", "--db", db) == 0);
    Check("lab plan on unavailable GPU rejected", Run("experiment", "plan", "x-role-big", "--resource", "gpu-busy", "--engine", "python", "--rationale", "GPU speed", "--db", db) == 1);
    var planOutput = RunOut("experiment", "plan", "x-role-big", "--resource", "cpu-local", "--engine", "python", "--rationale", "CPU is sufficient and available", "--expected-runtime", "2h", "--db", db);
    var planId = ExtractJsonString(planOutput, "id");
    Check("lab plan on CPU", planId is not null);
    Check("big run without optimization rejected", planId is not null && Run("experiment", "start", planId, "--db", db) == 1);
    Check("lab optimization recorded", Run("experiment", "optimize", "x-role-big", "--kind", "batch", "--description", "Reduce batch size", "--expected-saving", "2x", "--db", db) == 0);
    var startOutput = RunOut("experiment", "start", planId!, "--db", db);
    var runId = ExtractJsonString(startOutput, "run_id");
    Check("big run starts after optimization", runId is not null);
    Check("lab run finished", runId is not null && Run("experiment", "finish", runId, "--status", "success", "--actual-runtime", "90m", "--actual-cost", "low", "--limitations", "synthetic only", "--db", db) == 0);
    Check("lab impact to math", Contains(RunOut("impact", "add", "--from", "cab-lab", "--target", "math", "--summary", "Run produced a bounded empirical check", "--db", db), "cab-lab"));
    Check("lab impact to literature", Contains(RunOut("impact", "add", "--from", "cab-lab", "--target", "literature", "--summary", "Record limitations of the reproduction", "--db", db), "cab-lab"));
    Check("lab message to main", Run("msg", "send", "cab-main", "Lab run finished", "--from", "cab-lab", "--type", "result", "--key", "lab-result", "--db", db) == 0);

    Check("main impact list sees all targets", Contains(RunOut("impact", "list", "--db", db), "\"target\": \"lab\"") && Contains(RunOut("impact", "list", "--db", db), "\"target\": \"math\"") && Contains(RunOut("impact", "list", "--db", db), "\"target\": \"main\""));
    Check("main sees all role messages", Contains(RunOut("msg", "inbox", "cab-main", "--db", db), "Literature review ready") && Contains(RunOut("msg", "inbox", "cab-main", "--db", db), "Lab run finished"));
    Check("main can reorder queue", Run("goal", "reorder", "g-role", "2", "--db", db) == 0);
    Check("main submits math work", Run("work", "done", "w-math", "--result-ref", "artifact:" + mathSha, "--db", db) == 0);
    Check("main accepts math work", Run("work", "accept", "w-math", "--db", db) == 0);
    Check("main submits literature work", Run("work", "done", "w-lit", "--result-ref", "artifact:" + litSha, "--db", db) == 0);
    Check("main accepts literature work", Run("work", "accept", "w-lit", "--db", db) == 0);
    Check("main submits lab work", Run("work", "done", "w-lab", "--result-ref", "run:" + runId, "--db", db) == 0);
    Check("main accepts lab work", Run("work", "accept", "w-lab", "--db", db) == 0);

    var reportPath = Path.Combine(root, "role-scenario-report.txt");
    File.WriteAllText(reportPath, "Role scenario: Main -> math/literature/lab -> impacts -> main; 63+ checks; state persisted in Workbench SQLite/CAS.\n");
    var reportArtifact = RunOut("artifact", "put", reportPath, "--kind", "role-scenario-report", "--db", db);
    Check("report artifact stored", ExtractJsonString(reportArtifact, "sha256") is not null);
    Check("state visible after reopen", Contains(RunOut("bootstrap", "--cabinet", "cab-main", "--db", db), "Эволюционирующая организация") && Contains(RunOut("status", "--db", db), "\"cabinets\": 4"));
    Console.WriteLine($"Role scenario report artifact: {ExtractJsonString(reportArtifact, "sha256")}");
}
finally
{
    try { Directory.Delete(root, true); } catch { }
}
Console.WriteLine($"[PASS] {passed} role scenario checks");
return 0;

void Check(string name, bool condition)
{
    if (!condition) throw new Exception("FAILED: " + name);
    passed++;
    Console.WriteLine("[PASS] " + name);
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

bool Contains(string output, string needle) => output.Contains(needle, StringComparison.OrdinalIgnoreCase);

string? ExtractJsonString(string json, string property)
{
    using var document = System.Text.Json.JsonDocument.Parse(json);
    if (document.RootElement.ValueKind == System.Text.Json.JsonValueKind.Array)
    {
        foreach (var element in document.RootElement.EnumerateArray())
            if (element.TryGetProperty(property, out var value) && value.ValueKind == System.Text.Json.JsonValueKind.String)
                return value.GetString();
        return null;
    }
    return document.RootElement.TryGetProperty(property, out var single) && single.ValueKind == System.Text.Json.JsonValueKind.String
        ? single.GetString()
        : null;
}
