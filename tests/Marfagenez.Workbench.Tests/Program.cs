using Marfagenez.Workbench;

var root = Path.Combine(Path.GetTempPath(), "mzf-workbench-test-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
var db = Path.Combine(root, "workbench.db");
var auditFile = Path.Combine(root, "mini-audit.md");
File.WriteAllText(auditFile, "# Mini audit\n\n- First substantive claim.\n- Second substantive claim.\n");

var passed = 0;
try
{
    Check("init", Run("init", "--db", db) == 0);
    Check("project goal", Contains(RunOut("project-goal", "show", "--db", db), "Эволюционирующая организация"));
    Check("goal add root", Contains(RunOut("goal", "add", "Root", "--id", "g-root", "--priority", "10", "--db", db), "g-root"));
    Check("goal add child", Contains(RunOut("goal", "add", "Child", "--id", "g-child", "--priority", "5", "--deps", "g-root", "--db", db), "g-child"));
    Check("goal next respects deps", Contains(RunOut("goal", "next", "--db", db), "g-root"));
    var worker = RunOut("bootstrap", "--role", "mathematician", "--db", db);
    Check("worker sees project goal", Contains(worker, "Эволюционирующая организация"));
    Check("worker sees queue", Contains(worker, "g-root") && Contains(worker, "g-child"));
    Check("worker cannot edit goals", Contains(worker, "\"can_edit_goals\": false"));
    Check("main can edit goals", Contains(RunOut("bootstrap", "--role", "main", "--db", db), "\"can_edit_goals\": true"));
    Check("decision add", Contains(RunOut("decision", "add", "Use universal adapter", "--rationale", "owner decision", "--db", db), "Use universal adapter"));
    Check("decision list", Contains(RunOut("decision", "list", "--db", db), "Use universal adapter"));
    Check("audit ingest", Contains(RunOut("audit", "ingest", auditFile, "--id", "testaudit", "--db", db), "\"blocks\": 2"));
    Check("audit duplicate", Contains(RunOut("audit", "ingest", auditFile, "--id", "testaudit", "--db", db), "\"existing\": true"));
    Check("audit coverage missing", Run("audit", "coverage", "testaudit", "--db", db) == 1);
    Check("dispose 1", Run("audit", "dispose", "testaudit-b0001", "accept", "--rationale", "checked", "--db", db) == 0);
    Check("dispose 2", Run("audit", "dispose", "testaudit-b0002", "not_applicable", "--rationale", "meta", "--db", db) == 0);
    Check("audit coverage complete", Run("audit", "coverage", "testaudit", "--db", db) == 0);
    Check("audit close", Contains(RunOut("audit", "close", "testaudit", "--db", db), "\"closed\": true"));
    Check("goal done root", Run("goal", "done", "g-root", "--db", db) == 0);
    Check("goal next child after dependency", Contains(RunOut("goal", "next", "--db", db), "g-child"));
    Check("goal reorder", Run("goal", "reorder", "g-child", "1", "--db", db) == 0);
    Check("status", Contains(RunOut("status", "--db", db), "\"audits\": 1"));
}
finally
{
    try { Directory.Delete(root, true); } catch { }
}
Console.WriteLine($"[PASS] {passed} Workbench checks");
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

bool Contains(string output, string needle) =>
    output.Contains(needle, StringComparison.OrdinalIgnoreCase);
