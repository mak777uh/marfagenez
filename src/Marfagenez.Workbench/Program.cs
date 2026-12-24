using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static class Program
{
    public static int Main(string[] args) => WorkbenchCli.Run(args);
}

public static class WorkbenchCli
{
    private sealed record GoalRowData(
        string id, string title, string type, int priority, string status,
        string deps_json, string? source, string created_at, string updated_at);

    private sealed record ProjectGoalData(
        string title, string statement, string levels_json, string source_refs, string updated_at);

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    private static readonly HashSet<string> Verdicts = new(StringComparer.OrdinalIgnoreCase)
    {
        "accept", "modify", "reject", "defer", "verify", "not_applicable"
    };

    public static int Run(string[] args)
    {
        if (args.Length == 0 || args[0] is "help" or "--help" or "-h")
        {
            PrintHelp();
            return 0;
        }

        var command = args[0].ToLowerInvariant();
        var rest = args.Skip(1).ToArray();
        var (options, positional) = Parse(rest);
        var dbPath = options.TryGetValue("db", out var requested)
            ? Path.GetFullPath(requested)
            : DefaultDbPath();

        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(dbPath)!);
            using var connection = Open(dbPath);
            EnsureSchema(connection);
            EnsureProjectGoal(connection);

            return command switch
            {
                "init" => Init(connection, dbPath),
                "status" => Status(connection, dbPath),
                "audit" => AuditCommand(connection, positional, options),
                "goal" => GoalCommand(connection, positional, options),
                "decision" => DecisionCommand(connection, positional, options),
                "project-goal" => ProjectGoalCommand(connection, positional, options),
                "bootstrap" => Bootstrap(connection, options),
                "cabinet" => CabinetCommand(connection, positional, options),
                "work" => WorkCommand(connection, positional, options),
                "msg" => MessageCommand(connection, positional, options),
                "artifact" => ArtifactCommand(connection, positional, options),
                "checkpoint" => CheckpointCommand(connection, positional, options),
                "event" => EventCommand(connection, positional),
                _ => Unknown(command)
            };
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine($"error: {exception.Message}");
            return 1;
        }
    }

    private static int Init(SqliteConnection connection, string dbPath)
    {
        WriteJson(new { ok = true, db = dbPath, schema_version = 1 });
        return 0;
    }

    private static int Status(SqliteConnection connection, string dbPath)
    {
        WriteJson(new
        {
            ok = true,
            db = dbPath,
            audits = Scalar(connection, "SELECT COUNT(*) FROM audit"),
            audit_blocks = Scalar(connection, "SELECT COUNT(*) FROM audit_block"),
            dispositions = Scalar(connection, "SELECT COUNT(*) FROM disposition"),
            goals = Scalar(connection, "SELECT COUNT(*) FROM goal"),
            decisions = Scalar(connection, "SELECT COUNT(*) FROM decision"),
            project_goal = Scalar(connection, "SELECT COUNT(*) FROM project_goal"),
            cabinets = Scalar(connection, "SELECT COUNT(*) FROM cabinet"),
            work_items = Scalar(connection, "SELECT COUNT(*) FROM work_item"),
            messages = Scalar(connection, "SELECT COUNT(*) FROM message"),
            artifacts = Scalar(connection, "SELECT COUNT(*) FROM artifact"),
            checkpoints = Scalar(connection, "SELECT COUNT(*) FROM checkpoint"),
            events = Scalar(connection, "SELECT COUNT(*) FROM event")
        });
        return 0;
    }

    private static int AuditCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("audit");
        return args[0].ToLowerInvariant() switch
        {
            "ingest" => AuditIngest(connection, args.Skip(1).ToList(), options),
            "list" => AuditList(connection),
            "blocks" => AuditBlocks(connection, args.Skip(1).ToList()),
            "dispose" => AuditDispose(connection, args.Skip(1).ToList(), options),
            "coverage" => AuditCoverage(connection, args.Skip(1).ToList()),
            "close" => AuditClose(connection, args.Skip(1).ToList()),
            _ => Unknown("audit " + args[0])
        };
    }

    private static int AuditIngest(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit ingest <path> [--id ID] [--title TITLE]");
        var path = Path.GetFullPath(args[0]);
        if (!File.Exists(path)) throw new FileNotFoundException("audit file not found", path);
        var text = File.ReadAllText(path);
        var sha = Sha256(text);
        var auditId = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied)
            ? supplied
            : sha[..12];
        var existing = QuerySingle(connection,
            "SELECT id, sha256, (SELECT COUNT(*) FROM audit_block b WHERE b.audit_id=a.id) FROM audit a WHERE id=@id OR sha256=@sha",
            cmd => { cmd.Parameters.AddWithValue("@id", auditId); cmd.Parameters.AddWithValue("@sha", sha); });
        if (existing is not null)
        {
            WriteJson(new { ok = true, existing = true, audit_id = existing[0], sha256 = existing[1], blocks = existing[2] });
            return 0;
        }

        var title = options.TryGetValue("title", out var t) && !string.IsNullOrWhiteSpace(t)
            ? t
            : FirstHeading(text) ?? Path.GetFileNameWithoutExtension(path);
        var now = Now();
        using var transaction = connection.BeginTransaction();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO audit(id, source_path, sha256, title, raw_text, imported_at) VALUES(@id,@path,@sha,@title,@raw,@now)";
            cmd.Parameters.AddWithValue("@id", auditId);
            cmd.Parameters.AddWithValue("@path", path);
            cmd.Parameters.AddWithValue("@sha", sha);
            cmd.Parameters.AddWithValue("@title", title);
            cmd.Parameters.AddWithValue("@raw", text);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }

        var ordinal = 0;
        var blocks = 0;
        var lineNumber = 0;
        foreach (var line in text.Replace("\r\n", "\n").Split('\n'))
        {
            lineNumber++;
            if (!IsSubstantiveLine(line)) continue;
            ordinal++;
            blocks++;
            var blockId = $"{auditId}-b{ordinal:D4}";
            var trimmed = line.Trim();
            using var cmd = connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO audit_block(id,audit_id,ordinal,line_start,line_end,text_sha256,text) VALUES(@id,@audit,@ordinal,@line,@line,@sha,@text)";
            cmd.Parameters.AddWithValue("@id", blockId);
            cmd.Parameters.AddWithValue("@audit", auditId);
            cmd.Parameters.AddWithValue("@ordinal", ordinal);
            cmd.Parameters.AddWithValue("@line", lineNumber);
            cmd.Parameters.AddWithValue("@sha", Sha256(trimmed));
            cmd.Parameters.AddWithValue("@text", trimmed);
            cmd.ExecuteNonQuery();
        }
        transaction.Commit();
        WriteJson(new { ok = true, existing = false, audit_id = auditId, sha256 = sha, blocks, title });
        return 0;
    }

    private static int AuditList(SqliteConnection connection)
    {
        var rows = QueryAll(connection,
            "SELECT a.id, a.title, a.sha256, (SELECT COUNT(*) FROM audit_block b WHERE b.audit_id=a.id), (SELECT COUNT(*) FROM disposition d JOIN audit_block b2 ON b2.id=d.block_id WHERE b2.audit_id=a.id), (SELECT closed_at FROM audit_closure c WHERE c.audit_id=a.id) FROM audit a ORDER BY imported_at",
            null);
        WriteJson(rows.Select(r => new
        {
            audit_id = r[0], title = r[1], sha256 = r[2], blocks = r[3], dispositions = r[4], closed_at = r[5] is DBNull ? null : r[5]
        }).ToList());
        return 0;
    }

    private static int AuditBlocks(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit blocks <audit-id>");
        var rows = QueryAll(connection,
            "SELECT id, ordinal, line_start, text, (SELECT verdict FROM disposition d WHERE d.block_id=b.id) FROM audit_block b WHERE audit_id=@id ORDER BY ordinal",
            cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        WriteJson(rows.Select(r => new { block_id = r[0], ordinal = r[1], line = r[2], text = r[3], verdict = r[4] is DBNull ? null : r[4] }).ToList());
        return 0;
    }

    private static int AuditDispose(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: audit dispose <block-id> <verdict> --rationale TEXT");
        var blockId = args[0];
        var verdict = args[1].ToLowerInvariant();
        if (!Verdicts.Contains(verdict)) throw new ArgumentException("verdict must be accept|modify|reject|defer|verify|not_applicable");
        if (!options.TryGetValue("rationale", out var rationale) || string.IsNullOrWhiteSpace(rationale))
            throw new ArgumentException("--rationale is required");
        var exists = Scalar(connection, "SELECT COUNT(*) FROM audit_block WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", blockId));
        if (exists == 0) throw new ArgumentException("audit block not found: " + blockId);
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO disposition(block_id,verdict,rationale,created_at) VALUES(@id,@v,@r,@now) ON CONFLICT(block_id) DO UPDATE SET verdict=excluded.verdict, rationale=excluded.rationale, created_at=excluded.created_at";
        cmd.Parameters.AddWithValue("@id", blockId);
        cmd.Parameters.AddWithValue("@v", verdict);
        cmd.Parameters.AddWithValue("@r", rationale);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        WriteJson(new { ok = true, block_id = blockId, verdict, rationale });
        return 0;
    }

    private static int AuditCoverage(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit coverage <audit-id>");
        var auditId = args[0];
        var total = Scalar(connection, "SELECT COUNT(*) FROM audit_block WHERE audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var covered = Scalar(connection, "SELECT COUNT(*) FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE b.audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var missing = QueryAll(connection,
            "SELECT b.id, b.ordinal, b.text FROM audit_block b LEFT JOIN disposition d ON d.block_id=b.id WHERE b.audit_id=@id AND d.block_id IS NULL ORDER BY b.ordinal",
            cmd => cmd.Parameters.AddWithValue("@id", auditId));
        WriteJson(new { audit_id = auditId, total, covered, missing = total - covered, missing_blocks = missing.Select(m => new { block_id = m[0], ordinal = m[1], text = m[2] }).ToList() });
        return missing.Count == 0 ? 0 : 1;
    }

    private static int AuditClose(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit close <audit-id>");
        var auditId = args[0];
        var total = Scalar(connection, "SELECT COUNT(*) FROM audit_block WHERE audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var covered = Scalar(connection, "SELECT COUNT(*) FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE b.audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        if (total == 0) throw new ArgumentException("audit has no blocks or does not exist");
        if (covered != total) throw new InvalidOperationException($"cannot close: {total - covered} blocks without disposition");
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO audit_closure(audit_id,closed_at,total,covered) VALUES(@id,@now,@total,@covered) ON CONFLICT(audit_id) DO UPDATE SET closed_at=excluded.closed_at,total=excluded.total,covered=excluded.covered";
        cmd.Parameters.AddWithValue("@id", auditId);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@total", total);
        cmd.Parameters.AddWithValue("@covered", covered);
        cmd.ExecuteNonQuery();
        WriteJson(new { ok = true, audit_id = auditId, closed = true, total, covered });
        return 0;
    }

    private static int GoalCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("goal");
        return args[0].ToLowerInvariant() switch
        {
            "add" => GoalAdd(connection, args.Skip(1).ToList(), options),
            "list" => GoalList(connection, options),
            "next" => GoalNext(connection),
            "reorder" => GoalReorder(connection, args.Skip(1).ToList()),
            "done" => GoalSetStatus(connection, args.Skip(1).ToList(), "done"),
            "set-status" => GoalSetStatus(connection, args.Skip(1).ToList(), null),
            _ => Unknown("goal " + args[0])
        };
    }

    private static int GoalAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: goal add <title> [--type TYPE] [--priority N] [--deps id1,id2] [--source TEXT]");
        var title = args[0];
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "g-" + Guid.NewGuid().ToString("N")[..8];
        var type = options.TryGetValue("type", out var t) ? t : "task";
        var priority = options.TryGetValue("priority", out var p) && int.TryParse(p, out var parsed) ? parsed : 100;
        var deps = options.TryGetValue("deps", out var d) ? d.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries) : Array.Empty<string>();
        var source = options.TryGetValue("source", out var s) ? s : null;
        var now = Now();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO goal(id,title,type,priority,status,deps_json,source,created_at,updated_at) VALUES(@id,@title,@type,@priority,'open',@deps,@source,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@title", title);
        cmd.Parameters.AddWithValue("@type", type);
        cmd.Parameters.AddWithValue("@priority", priority);
        cmd.Parameters.AddWithValue("@deps", JsonSerializer.Serialize(deps));
        cmd.Parameters.AddWithValue("@source", (object?)source ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        WriteJson(new { ok = true, id, title, type, priority, status = "open", deps });
        return 0;
    }

    private static int GoalList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var includeAll = options.ContainsKey("all");
        var rows = QueryAll(connection,
            includeAll
                ? "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal ORDER BY priority, created_at"
                : "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal WHERE status='open' ORDER BY priority, created_at",
            null);
        WriteJson(rows.Select(GoalFromRow).ToList());
        return 0;
    }

    private static int GoalNext(SqliteConnection connection)
    {
        var allGoals = QueryAll(connection,
            "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal ORDER BY priority, created_at",
            null).Select(GoalFromRow).ToList();
        var byId = allGoals.ToDictionary(g => g.id, StringComparer.Ordinal);
        var ready = allGoals.Where(g => g.status == "open").FirstOrDefault(g =>
        {
            var deps = JsonSerializer.Deserialize<string[]>(g.deps_json) ?? Array.Empty<string>();
            return deps.All(dep => byId.TryGetValue(dep, out var depGoal) && depGoal.status == "done");
        });
        if (ready is null) WriteJson(new { ok = true, next = (object?)null });
        else WriteJson(new { ok = true, next = ready });
        return 0;
    }

    private static int GoalReorder(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 2 || !int.TryParse(args[1], out var priority)) throw new ArgumentException("usage: goal reorder <id> <priority>");
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "UPDATE goal SET priority=@p, updated_at=@now WHERE id=@id";
        cmd.Parameters.AddWithValue("@p", priority);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        if (cmd.ExecuteNonQuery() == 0) throw new ArgumentException("goal not found");
        WriteJson(new { ok = true, id = args[0], priority });
        return 0;
    }

    private static int GoalSetStatus(SqliteConnection connection, List<string> args, string? status)
    {
        if (args.Count < 1) throw new ArgumentException("usage: goal set-status <id> <status> | goal done <id>");
        var id = args[0];
        status ??= args.Count > 1 ? args[1] : throw new ArgumentException("status required");
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "UPDATE goal SET status=@s, updated_at=@now WHERE id=@id";
        cmd.Parameters.AddWithValue("@s", status);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", id);
        if (cmd.ExecuteNonQuery() == 0) throw new ArgumentException("goal not found");
        WriteJson(new { ok = true, id, status });
        return 0;
    }

    private static int DecisionCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("decision");
        if (args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var rows = QueryAll(connection, "SELECT id,context,decision,rationale,links,created_at FROM decision ORDER BY created_at", null);
            WriteJson(rows.Select(r => new { id = r[0], context = r[1], decision = r[2], rationale = r[3], links = r[4], created_at = r[5] }).ToList());
            return 0;
        }
        if (args[0].Equals("add", StringComparison.OrdinalIgnoreCase))
        {
            if (args.Count != 2) throw new ArgumentException("usage: decision add <decision> [--context TEXT] [--rationale TEXT] [--links TEXT]");
            var id = "d-" + Guid.NewGuid().ToString("N")[..8];
            var now = Now();
            using var cmd = connection.CreateCommand();
            cmd.CommandText = "INSERT INTO decision(id,context,decision,rationale,links,created_at) VALUES(@id,@context,@decision,@rationale,@links,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@context", options.GetValueOrDefault("context") ?? "");
            cmd.Parameters.AddWithValue("@decision", args[1]);
            cmd.Parameters.AddWithValue("@rationale", options.GetValueOrDefault("rationale") ?? "");
            cmd.Parameters.AddWithValue("@links", options.GetValueOrDefault("links") ?? "");
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
            WriteJson(new { ok = true, id, decision = args[1], created_at = now });
            return 0;
        }
        return Unknown("decision " + args[0]);
    }

    private static int ProjectGoalCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("show", StringComparison.OrdinalIgnoreCase))
        {
            WriteJson(ProjectGoal(connection));
            return 0;
        }
        if (!args[0].Equals("set", StringComparison.OrdinalIgnoreCase))
            return Unknown("project-goal " + args[0]);
        var current = ProjectGoal(connection);
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "UPDATE project_goal SET title=@title, statement=@statement, levels_json=@levels, source_refs=@sources, updated_at=@now WHERE id=1";
        cmd.Parameters.AddWithValue("@title", options.GetValueOrDefault("title") ?? current.title);
        cmd.Parameters.AddWithValue("@statement", options.GetValueOrDefault("statement") ?? current.statement);
        cmd.Parameters.AddWithValue("@levels", options.GetValueOrDefault("levels") ?? current.levels_json);
        cmd.Parameters.AddWithValue("@sources", options.GetValueOrDefault("sources") ?? current.source_refs);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        WriteJson(ProjectGoal(connection));
        return 0;
    }

    private static int CabinetCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var rows = QueryAll(connection, "SELECT id,name,role_profile,workspace_path,created_at FROM cabinet ORDER BY created_at", null);
            WriteJson(rows.Select(r => new { id = r[0], name = r[1], role_profile = r[2], workspace_path = r[3], created_at = r[4] }).ToList());
            return 0;
        }
        if (!args[0].Equals("create", StringComparison.OrdinalIgnoreCase))
            return Unknown("cabinet " + args[0]);
        if (args.Count != 2) throw new ArgumentException("usage: cabinet create <name> [--role ROLE] [--workspace PATH] [--id ID]");
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "cab-" + Guid.NewGuid().ToString("N")[..8];
        var role = options.GetValueOrDefault("role") ?? "worker";
        var home = Path.GetDirectoryName(connection.DataSource) ?? Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        var workspace = options.TryGetValue("workspace", out var ws) && !string.IsNullOrWhiteSpace(ws)
            ? Path.GetFullPath(ws)
            : Path.Combine(home, "workspaces", id);
        Directory.CreateDirectory(workspace);
        var now = Now();
        using (var cmd = connection.CreateCommand())
        {
            cmd.CommandText = "INSERT INTO cabinet(id,name,role_profile,workspace_path,created_at) VALUES(@id,@name,@role,@ws,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@name", args[1]);
            cmd.Parameters.AddWithValue("@role", role);
            cmd.Parameters.AddWithValue("@ws", workspace);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        var invites = Path.Combine(home, "invites");
        Directory.CreateDirectory(invites);
        var invitePath = Path.Combine(invites, id + ".json");
        File.WriteAllText(invitePath, JsonSerializer.Serialize(new { cabinet_id = id, role_profile = role, workspace_path = workspace, db = connection.DataSource, issued_at = now }, JsonOptions));
        LogEvent(connection, "cabinet.created", JsonSerializer.Serialize(new { id, role, workspace }));
        WriteJson(new { ok = true, id, name = args[1], role_profile = role, workspace_path = workspace, invite = invitePath });
        return 0;
    }

    private static int WorkCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("work");
        return args[0].ToLowerInvariant() switch
        {
            "add" => WorkAdd(connection, args.Skip(1).ToList(), options),
            "list" => WorkList(connection, options),
            "show" => WorkShow(connection, args.Skip(1).ToList()),
            "next" => WorkNext(connection, options),
            "claim" => WorkClaim(connection, args.Skip(1).ToList(), options),
            "heartbeat" => WorkHeartbeat(connection, args.Skip(1).ToList()),
            "done" => WorkSetStatus(connection, args.Skip(1).ToList(), "done"),
            "fail" => WorkSetStatus(connection, args.Skip(1).ToList(), "failed"),
            "cancel" => WorkSetStatus(connection, args.Skip(1).ToList(), "cancelled"),
            _ => Unknown("work " + args[0])
        };
    }

    private static int WorkAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work add <title> --role ROLE [--goal GOAL] [--id ID]");
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "w-" + Guid.NewGuid().ToString("N")[..8];
        var role = options.GetValueOrDefault("role") ?? throw new ArgumentException("--role is required");
        var goal = options.GetValueOrDefault("goal");
        var now = Now();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO work_item(id,goal_id,title,role,status,created_at,updated_at) VALUES(@id,@goal,@title,@role,'queued',@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@goal", (object?)goal ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@title", args[0]);
        cmd.Parameters.AddWithValue("@role", role);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "work.added", JsonSerializer.Serialize(new { id, goal, role }));
        WriteJson(new { ok = true, id, title = args[0], role, goal_id = goal, status = "queued" });
        return 0;
    }

    private static int WorkList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var role = options.GetValueOrDefault("role");
        var status = options.GetValueOrDefault("status");
        var rows = QueryAll(connection,
            "SELECT w.id,w.title,w.role,w.status,w.owner_cabinet,w.attempt_no,w.goal_id,w.created_at FROM work_item w WHERE (@role IS NULL OR w.role=@role) AND (@status IS NULL OR w.status=@status) ORDER BY w.created_at",
            cmd => { cmd.Parameters.AddWithValue("@role", (object?)role ?? DBNull.Value); cmd.Parameters.AddWithValue("@status", (object?)status ?? DBNull.Value); });
        WriteJson(rows.Select(r => new { id = r[0], title = r[1], role = r[2], status = r[3], owner_cabinet = r[4], attempt_no = r[5], goal_id = r[6], created_at = r[7] }).ToList());
        return 0;
    }

    private static int WorkShow(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work show <id>");
        var row = QuerySingle(connection, "SELECT id,title,role,status,owner_cabinet,attempt_no,lease_until,goal_id,created_at,updated_at FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (row is null) throw new ArgumentException("work item not found");
        WriteJson(new { id = row[0], title = row[1], role = row[2], status = row[3], owner_cabinet = row[4], attempt_no = row[5], lease_until = row[6], goal_id = row[7], created_at = row[8], updated_at = row[9] });
        return 0;
    }

    private static int WorkNext(SqliteConnection connection, Dictionary<string, string> options)
    {
        var role = options.GetValueOrDefault("role");
        var row = QuerySingle(connection,
            "SELECT w.id,w.title,w.role,w.status,w.goal_id FROM work_item w LEFT JOIN goal g ON g.id=w.goal_id WHERE w.status='queued' AND (@role IS NULL OR w.role=@role) ORDER BY COALESCE(g.priority,100), w.created_at LIMIT 1",
            cmd => cmd.Parameters.AddWithValue("@role", (object?)role ?? DBNull.Value));
        if (row is null) WriteJson(new { ok = true, next = (object?)null });
        else WriteJson(new { ok = true, next = new { id = row[0], title = row[1], role = row[2], status = row[3], goal_id = row[4] } });
        return 0;
    }

    private static int WorkClaim(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work claim <id> --cabinet CABINET_ID");
        var id = args[0];
        var cabinet = options.GetValueOrDefault("cabinet") ?? throw new ArgumentException("--cabinet is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet)) == 0)
            throw new ArgumentException("cabinet not found");
        var now = Now();
        var lease = DateTimeOffset.UtcNow.AddMinutes(10).ToString("O");
        using var transaction = connection.BeginTransaction();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status='running', owner_cabinet=@cab, attempt_no=attempt_no+1, lease_until=@lease, updated_at=@now WHERE id=@id AND status='queued'";
            cmd.Parameters.AddWithValue("@cab", cabinet);
            cmd.Parameters.AddWithValue("@lease", lease);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.Parameters.AddWithValue("@id", id);
            if (cmd.ExecuteNonQuery() != 1) throw new InvalidOperationException("work item is not claimable (missing or already claimed)");
        }
        var number = Convert.ToInt32(QuerySingle(connection, "SELECT attempt_no FROM work_item WHERE id=@id", cmd => { cmd.Transaction = transaction; cmd.Parameters.AddWithValue("@id", id); })![0]);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO attempt(id,work_item_id,cabinet_id,number,started_at,status) VALUES(@id,@work,@cab,@num,@now,'running')";
            cmd.Parameters.AddWithValue("@id", $"{id}-a{number:D3}");
            cmd.Parameters.AddWithValue("@work", id);
            cmd.Parameters.AddWithValue("@cab", cabinet);
            cmd.Parameters.AddWithValue("@num", number);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        transaction.Commit();
        LogEvent(connection, "work.claimed", JsonSerializer.Serialize(new { id, cabinet, attempt = number }));
        WriteJson(new { ok = true, id, cabinet, attempt_no = number, status = "running", lease_until = lease });
        return 0;
    }

    private static int WorkHeartbeat(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work heartbeat <id>");
        var lease = DateTimeOffset.UtcNow.AddMinutes(10).ToString("O");
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "UPDATE work_item SET lease_until=@lease, updated_at=@now WHERE id=@id AND status='running'";
        cmd.Parameters.AddWithValue("@lease", lease);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("work item not running");
        WriteJson(new { ok = true, id = args[0], lease_until = lease });
        return 0;
    }

    private static int WorkSetStatus(SqliteConnection connection, List<string> args, string status)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work " + status + " <id>");
        using var transaction = connection.BeginTransaction();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status=@s, updated_at=@now WHERE id=@id";
            cmd.Parameters.AddWithValue("@s", status);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", args[0]);
            if (cmd.ExecuteNonQuery() == 0) throw new ArgumentException("work item not found");
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE attempt SET ended_at=@now, status=@s WHERE work_item_id=@id AND ended_at IS NULL";
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@s", status);
            cmd.Parameters.AddWithValue("@id", args[0]);
            cmd.ExecuteNonQuery();
        }
        transaction.Commit();
        LogEvent(connection, "work.status", JsonSerializer.Serialize(new { id = args[0], status }));
        WriteJson(new { ok = true, id = args[0], status });
        return 0;
    }

    private static int MessageCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("msg");
        return args[0].ToLowerInvariant() switch
        {
            "send" => MessageSend(connection, args.Skip(1).ToList(), options),
            "inbox" => MessageInbox(connection, args.Skip(1).ToList(), options),
            "ack" => MessageAck(connection, args.Skip(1).ToList(), options),
            _ => Unknown("msg " + args[0])
        };
    }

    private static int MessageSend(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: msg send <to> <body> --from CABINET [--type TYPE] [--thread THREAD] [--key KEY]");
        var from = options.GetValueOrDefault("from") ?? throw new ArgumentException("--from is required");
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "m-" + Guid.NewGuid().ToString("N")[..8];
        var key = options.GetValueOrDefault("key") ?? id;
        var now = Now();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO message(id,thread,type,sender,recipient,body,idempotency_key,created_at) VALUES(@id,@thread,@type,@from,@to,@body,@key,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@thread", (object?)options.GetValueOrDefault("thread") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@type", options.GetValueOrDefault("type") ?? "message");
        cmd.Parameters.AddWithValue("@from", from);
        cmd.Parameters.AddWithValue("@to", args[0]);
        cmd.Parameters.AddWithValue("@body", args[1]);
        cmd.Parameters.AddWithValue("@key", key);
        cmd.Parameters.AddWithValue("@now", now);
        try { cmd.ExecuteNonQuery(); }
        catch (SqliteException exception) when (exception.SqliteErrorCode == 19)
        {
            WriteJson(new { ok = true, duplicate = true, key });
            return 0;
        }
        LogEvent(connection, "message.sent", JsonSerializer.Serialize(new { id, from, to = args[0], key }));
        WriteJson(new { ok = true, id, from, to = args[0], body = args[1], thread = options.GetValueOrDefault("thread"), type = options.GetValueOrDefault("type") ?? "message" });
        return 0;
    }

    private static int MessageInbox(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: msg inbox <cabinet> [--all]");
        var all = options.ContainsKey("all");
        var rows = QueryAll(connection,
            all ? "SELECT id,thread,type,sender,recipient,body,created_at,acked_at FROM message WHERE recipient=@to ORDER BY created_at"
                : "SELECT id,thread,type,sender,recipient,body,created_at,acked_at FROM message WHERE recipient=@to AND acked_at IS NULL ORDER BY created_at",
            cmd => cmd.Parameters.AddWithValue("@to", args[0]));
        WriteJson(rows.Select(r => new { id = r[0], thread = r[1], type = r[2], sender = r[3], recipient = r[4], body = r[5], created_at = r[6], acked_at = r[7] }).ToList());
        return 0;
    }

    private static int MessageAck(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: msg ack <id> --cabinet CABINET");
        var cabinet = options.GetValueOrDefault("cabinet") ?? throw new ArgumentException("--cabinet is required");
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "UPDATE message SET acked_at=@now WHERE id=@id AND recipient=@cab AND acked_at IS NULL";
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        cmd.Parameters.AddWithValue("@cab", cabinet);
        if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("message not found for recipient or already acked");
        WriteJson(new { ok = true, id = args[0], cabinet });
        return 0;
    }

    private static int ArtifactCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("artifact");
        return args[0].ToLowerInvariant() switch
        {
            "put" => ArtifactPut(connection, args.Skip(1).ToList(), options),
            "list" => ArtifactList(connection),
            "get" => ArtifactGet(connection, args.Skip(1).ToList(), options),
            _ => Unknown("artifact " + args[0])
        };
    }

    private static int ArtifactPut(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: artifact put <path> [--kind TYPE]");
        var path = Path.GetFullPath(args[0]);
        if (!File.Exists(path)) throw new FileNotFoundException("artifact file not found", path);
        var bytes = File.ReadAllBytes(path);
        var sha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var cas = Path.Combine(home, "cas");
        Directory.CreateDirectory(cas);
        var target = Path.Combine(cas, sha);
        if (!File.Exists(target))
        {
            var temp = target + ".tmp-" + Guid.NewGuid().ToString("N");
            File.WriteAllBytes(temp, bytes);
            File.Move(temp, target, overwrite: false);
        }
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT OR IGNORE INTO artifact(sha256,size,kind,original_path,created_at) VALUES(@sha,@size,@kind,@path,@now)";
        cmd.Parameters.AddWithValue("@sha", sha);
        cmd.Parameters.AddWithValue("@size", bytes.LongLength);
        cmd.Parameters.AddWithValue("@kind", options.GetValueOrDefault("kind") ?? "file");
        cmd.Parameters.AddWithValue("@path", path);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "artifact.put", JsonSerializer.Serialize(new { sha256 = sha, size = bytes.LongLength }));
        WriteJson(new { ok = true, sha256 = sha, size = bytes.LongLength, cas_path = target });
        return 0;
    }

    private static int ArtifactList(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT sha256,size,kind,original_path,created_at FROM artifact ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { sha256 = r[0], size = r[1], kind = r[2], original_path = r[3], created_at = r[4] }).ToList());
        return 0;
    }

    private static int ArtifactGet(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: artifact get <sha256> --out PATH");
        var sha = args[0];
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var source = Path.Combine(home, "cas", sha);
        if (!File.Exists(source)) throw new FileNotFoundException("artifact not found", source);
        var outPath = options.GetValueOrDefault("out") ?? throw new ArgumentException("--out is required");
        File.Copy(source, Path.GetFullPath(outPath), overwrite: true);
        WriteJson(new { ok = true, sha256 = sha, out_path = Path.GetFullPath(outPath) });
        return 0;
    }

    private static int CheckpointCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("checkpoint");
        if (args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var cabinet = options.GetValueOrDefault("cabinet");
            var rows = QueryAll(connection,
                "SELECT id,cabinet_id,work_item_id,summary,cursor,created_at FROM checkpoint WHERE (@cab IS NULL OR cabinet_id=@cab) ORDER BY created_at",
                cmd => cmd.Parameters.AddWithValue("@cab", (object?)cabinet ?? DBNull.Value));
            WriteJson(rows.Select(r => new { id = r[0], cabinet_id = r[1], work_item_id = r[2], summary = r[3], cursor = r[4], created_at = r[5] }).ToList());
            return 0;
        }
        if (!args[0].Equals("add", StringComparison.OrdinalIgnoreCase)) return Unknown("checkpoint " + args[0]);
        var cab = options.GetValueOrDefault("cabinet") ?? throw new ArgumentException("--cabinet is required");
        var summary = options.GetValueOrDefault("summary") ?? throw new ArgumentException("--summary is required");
        var id = "chk-" + Guid.NewGuid().ToString("N")[..8];
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO checkpoint(id,cabinet_id,work_item_id,summary,cursor,created_at) VALUES(@id,@cab,@work,@summary,@cursor,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@cab", cab);
        cmd.Parameters.AddWithValue("@work", (object?)options.GetValueOrDefault("work-item") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@summary", summary);
        cmd.Parameters.AddWithValue("@cursor", (object?)options.GetValueOrDefault("cursor") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "checkpoint.added", JsonSerializer.Serialize(new { id, cabinet = cab }));
        WriteJson(new { ok = true, id, cabinet = cab, work_item = options.GetValueOrDefault("work-item") });
        return 0;
    }

    private static int EventCommand(SqliteConnection connection, List<string> args)
    {
        if (args.Count > 0 && !args[0].Equals("list", StringComparison.OrdinalIgnoreCase)) return Unknown("event " + args[0]);
        var rows = QueryAll(connection, "SELECT seq,type,payload,prev_hash,hash,created_at FROM event ORDER BY seq", null);
        WriteJson(rows.Select(r => new { seq = r[0], type = r[1], payload = r[2], prev_hash = r[3], hash = r[4], created_at = r[5] }).ToList());
        return 0;
    }

    private static void LogEvent(SqliteConnection connection, string type, string payload)
    {
        var prev = QuerySingle(connection, "SELECT hash FROM event ORDER BY seq DESC LIMIT 1", null);
        var prevHash = prev is null ? "" : (string)prev[0]!;
        var now = Now();
        var hash = Sha256(prevHash + "|" + type + "|" + payload + "|" + now);
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO event(type,payload,prev_hash,hash,created_at) VALUES(@type,@payload,@prev,@hash,@now)";
        cmd.Parameters.AddWithValue("@type", type);
        cmd.Parameters.AddWithValue("@payload", payload);
        cmd.Parameters.AddWithValue("@prev", prevHash);
        cmd.Parameters.AddWithValue("@hash", hash);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
    }

    private static int Bootstrap(SqliteConnection connection, Dictionary<string, string> options)
    {
        var role = options.GetValueOrDefault("role") ?? "worker";
        var cabinetId = options.GetValueOrDefault("cabinet");
        object?[]? cabinetRow = null;
        if (!string.IsNullOrWhiteSpace(cabinetId))
        {
            cabinetRow = QuerySingle(connection, "SELECT id,name,role_profile,workspace_path FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinetId));
            if (cabinetRow is null) throw new ArgumentException("cabinet not found");
            role = (string)cabinetRow[2]!;
        }
        var goals = QueryAll(connection,
            "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal WHERE status='open' ORDER BY priority, created_at",
            null).Select(GoalFromRow).ToList();
        var workRows = QueryAll(connection,
            "SELECT id,title,role,status,owner_cabinet,attempt_no,goal_id FROM work_item WHERE (@cab IS NOT NULL AND owner_cabinet=@cab) OR role=@role ORDER BY created_at",
            cmd => { cmd.Parameters.AddWithValue("@cab", (object?)cabinetId ?? DBNull.Value); cmd.Parameters.AddWithValue("@role", role); });
        var inboxRows = string.IsNullOrWhiteSpace(cabinetId) ? new List<object?[]>() : QueryAll(connection,
            "SELECT id,type,sender,body,created_at FROM message WHERE recipient=@cab AND acked_at IS NULL ORDER BY created_at",
            cmd => cmd.Parameters.AddWithValue("@cab", cabinetId));
        WriteJson(new
        {
            ok = true,
            role,
            cabinet = cabinetRow is null ? null : new { id = cabinetRow[0], name = cabinetRow[1], role_profile = cabinetRow[2], workspace_path = cabinetRow[3] },
            project_goal = ProjectGoal(connection),
            goals,
            work_items = workRows.Select(r => new { id = r[0], title = r[1], role = r[2], status = r[3], owner_cabinet = r[4], attempt_no = r[5], goal_id = r[6] }).ToList(),
            inbox = inboxRows.Select(r => new { id = r[0], type = r[1], sender = r[2], body = r[3], created_at = r[4] }).ToList(),
            can_read_goals = true,
            can_edit_goals = role.Equals("main", StringComparison.OrdinalIgnoreCase),
            can_propose_goals = true,
            note = "Все роли видят главную цель проекта и открытую очередь Main. Редактировать очередь может только Main; остальные предлагают изменения сообщением/предложением."
        });
        return 0;
    }

    private static GoalRowData GoalFromRow(object?[] row) => new(
        (string)row[0]!, (string)row[1]!, (string)row[2]!, Convert.ToInt32(row[3]),
        (string)row[4]!, (string)row[5]!, row[6] is DBNull ? null : (string)row[6]!,
        (string)row[7]!, (string)row[8]!);

    private static ProjectGoalData ProjectGoal(SqliteConnection connection)
    {
        var row = QuerySingle(connection, "SELECT title, statement, levels_json, source_refs, updated_at FROM project_goal WHERE id=1", null)
            ?? throw new InvalidOperationException("project goal missing");
        return new ProjectGoalData((string)row[0]!, (string)row[1]!, (string)row[2]!, (string)row[3]!, (string)row[4]!);
    }

    private static void EnsureProjectGoal(SqliteConnection connection)
    {
        var count = Scalar(connection, "SELECT COUNT(*) FROM project_goal");
        if (count != 0) return;
        var statement = "Исследовать, какие условия позволяют искусственной организации поддерживать себя, воспроизводиться, эволюционировать и порождать открытую эволюцию; одновременно проверять, насколько эти механизмы дают полезную работу на реальных задачах и улучшают её со временем.";
        var levels = new[]
        {
            new { id = "L1", title = "Сохранение", question = "Какие минимальные условия позволяют организации поддерживать себя в потоке вещества и энергии, который она не контролирует, так, чтобы остановка потока означала распад?" },
            new { id = "L2", title = "Воспроизводство", question = "Какие условия позволяют организации произвести другую организацию из собственного наследуемого описания, причём потомок собирает себя сам и платит за это?" },
            new { id = "L3", title = "Эволюция организации", question = "Какие условия делают различия наследуемых описаний причиной различий в воспроизводстве без внешней функции приспособленности?" },
            new { id = "L4", title = "Открытая эволюция", question = "Какие условия позволяют системе порождать новые способы организации, которые сами становятся источником дальнейших изменений?" }
        };
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "INSERT INTO project_goal(id,title,statement,levels_json,source_refs,updated_at) VALUES(1,@title,@statement,@levels,@sources,@now)";
        cmd.Parameters.AddWithValue("@title", "Эволюционирующая организация и практическая полезность");
        cmd.Parameters.AddWithValue("@statement", statement);
        cmd.Parameters.AddWithValue("@levels", JsonSerializer.Serialize(levels, JsonOptions));
        cmd.Parameters.AddWithValue("@sources", "marfagenez1/GOAL.md; audits/2026-12-24-audit-round-4-disposition.md; GOAL-QUEUE.md");
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
    }

    private static string DefaultDbPath()
    {
        var root = Environment.GetEnvironmentVariable("MARFAGENEZ_HOME")
            ?? Environment.GetEnvironmentVariable("MZF_HOME")
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".marfagenez");
        return Path.Combine(root, "workbench.db");
    }

    private static SqliteConnection Open(string dbPath)
    {
        var builder = new SqliteConnectionStringBuilder { DataSource = dbPath, Mode = SqliteOpenMode.ReadWriteCreate, Cache = SqliteCacheMode.Shared };
        var connection = new SqliteConnection(builder.ToString());
        connection.Open();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;";
        cmd.ExecuteNonQuery();
        return connection;
    }

    private static void EnsureSchema(SqliteConnection connection)
    {
        using var cmd = connection.CreateCommand();
        cmd.CommandText = """
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(
                id TEXT PRIMARY KEY, source_path TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL, raw_text TEXT NOT NULL, imported_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit_block(
                id TEXT PRIMARY KEY, audit_id TEXT NOT NULL REFERENCES audit(id), ordinal INTEGER NOT NULL,
                line_start INTEGER NOT NULL, line_end INTEGER NOT NULL, text_sha256 TEXT NOT NULL, text TEXT NOT NULL,
                UNIQUE(audit_id, ordinal));
            CREATE TABLE IF NOT EXISTS disposition(
                block_id TEXT PRIMARY KEY REFERENCES audit_block(id), verdict TEXT NOT NULL CHECK(verdict IN ('accept','modify','reject','defer','verify','not_applicable')),
                rationale TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit_closure(
                audit_id TEXT PRIMARY KEY REFERENCES audit(id), closed_at TEXT NOT NULL, total INTEGER NOT NULL, covered INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS goal(
                id TEXT PRIMARY KEY, title TEXT NOT NULL, type TEXT NOT NULL, priority INTEGER NOT NULL,
                status TEXT NOT NULL, deps_json TEXT NOT NULL, source TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS decision(
                id TEXT PRIMARY KEY, context TEXT NOT NULL, decision TEXT NOT NULL, rationale TEXT NOT NULL,
                links TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS project_goal(
                id INTEGER PRIMARY KEY CHECK(id=1), title TEXT NOT NULL, statement TEXT NOT NULL,
                levels_json TEXT NOT NULL, source_refs TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS event(
                seq INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, payload TEXT NOT NULL,
                prev_hash TEXT, hash TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cabinet(
                id TEXT PRIMARY KEY, name TEXT NOT NULL, role_profile TEXT NOT NULL,
                workspace_path TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS work_item(
                id TEXT PRIMARY KEY, goal_id TEXT REFERENCES goal(id), title TEXT NOT NULL,
                role TEXT NOT NULL, status TEXT NOT NULL, owner_cabinet TEXT REFERENCES cabinet(id),
                attempt_no INTEGER NOT NULL DEFAULT 0, lease_until TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempt(
                id TEXT PRIMARY KEY, work_item_id TEXT NOT NULL REFERENCES work_item(id),
                cabinet_id TEXT NOT NULL REFERENCES cabinet(id), number INTEGER NOT NULL,
                started_at TEXT NOT NULL, ended_at TEXT, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS message(
                id TEXT PRIMARY KEY, thread TEXT, type TEXT NOT NULL, sender TEXT NOT NULL,
                recipient TEXT NOT NULL, body TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL, acked_at TEXT);
            CREATE TABLE IF NOT EXISTS artifact(
                sha256 TEXT PRIMARY KEY, size INTEGER NOT NULL, kind TEXT NOT NULL,
                original_path TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS checkpoint(
                id TEXT PRIMARY KEY, cabinet_id TEXT NOT NULL REFERENCES cabinet(id),
                work_item_id TEXT REFERENCES work_item(id), summary TEXT NOT NULL, cursor TEXT,
                created_at TEXT NOT NULL);
            """;
        cmd.ExecuteNonQuery();
    }

    private static bool IsSubstantiveLine(string line)
    {
        var trimmed = line.Trim();
        if (trimmed.Length == 0) return false;
        if (trimmed.StartsWith("#")) return false;
        if (trimmed.StartsWith("```")) return false;
        if (trimmed.StartsWith("|---") || trimmed.StartsWith("| ---") || trimmed.StartsWith("|:---")) return false;
        if (trimmed.StartsWith("<!--")) return false;
        return true;
    }

    private static string? FirstHeading(string text)
    {
        foreach (var line in text.Replace("\r\n", "\n").Split('\n'))
        {
            var trimmed = line.Trim();
            if (trimmed.StartsWith("#")) return trimmed.TrimStart('#').Trim();
        }
        return null;
    }

    private static (Dictionary<string, string> options, List<string> positional) Parse(string[] args)
    {
        var options = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var positional = new List<string>();
        for (var i = 0; i < args.Length; i++)
        {
            var arg = args[i];
            if (arg.StartsWith("--", StringComparison.Ordinal))
            {
                var key = arg[2..];
                if (key.Length == 0) { positional.Add(arg); continue; }
                if (key.Contains('=')) { var parts = key.Split('=', 2); options[parts[0]] = parts[1]; continue; }
                if (i + 1 < args.Length && !args[i + 1].StartsWith("--", StringComparison.Ordinal)) { options[key] = args[++i]; }
                else options[key] = "true";
            }
            else positional.Add(arg);
        }
        return (options, positional);
    }

    private static long Scalar(SqliteConnection connection, string sql, Action<SqliteCommand>? bind = null)
    {
        using var cmd = connection.CreateCommand();
        cmd.CommandText = sql;
        bind?.Invoke(cmd);
        return Convert.ToInt64(cmd.ExecuteScalar());
    }

    private static object?[]? QuerySingle(SqliteConnection connection, string sql, Action<SqliteCommand>? bind)
    {
        var table = QueryTable(connection, sql, bind);
        return table.Rows.Count == 0 ? null : table.Rows[0].ItemArray;
    }

    private static List<object?[]> QueryAll(SqliteConnection connection, string sql, Action<SqliteCommand>? bind)
    {
        var table = QueryTable(connection, sql, bind);
        return table.Rows.Cast<System.Data.DataRow>().Select(row => row.ItemArray).ToList();
    }

    private static System.Data.DataTable QueryTable(SqliteConnection connection, string sql, Action<SqliteCommand>? bind)
    {
        using var cmd = connection.CreateCommand();
        cmd.CommandText = sql;
        bind?.Invoke(cmd);
        using var reader = cmd.ExecuteReader();
        var table = new System.Data.DataTable();
        table.Load(reader);
        return table;
    }

    private static string Sha256(string text)
    {
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text))).ToLowerInvariant();
    }

    private static string Now() => DateTimeOffset.UtcNow.ToString("O");

    private static void WriteJson(object value) => Console.WriteLine(JsonSerializer.Serialize(value, JsonOptions));

    private static int Unknown(string command)
    {
        Console.Error.WriteLine($"Unknown command: {command}");
        PrintHelp();
        return 2;
    }

    private static void PrintHelp()
    {
        Console.WriteLine("""
            mzf — Marfagenez Workbench v0
            Usage:
              mzf init|status [--db PATH]
              mzf audit ingest <path> [--id ID] [--title TITLE]
              mzf audit list
              mzf audit blocks <audit-id>
              mzf audit dispose <block-id> <accept|modify|reject|defer|verify|not_applicable> --rationale TEXT
              mzf audit coverage <audit-id>
              mzf audit close <audit-id>
              mzf goal add <title> [--type TYPE] [--priority N] [--deps id1,id2] [--source TEXT]
              mzf goal list [--all]
              mzf goal next
              mzf goal reorder <id> <priority>
              mzf goal done <id>
              mzf goal set-status <id> <status>
              mzf decision add <decision> [--context TEXT] [--rationale TEXT] [--links TEXT]
              mzf decision list
              mzf project-goal show|set [--title TEXT] [--statement TEXT] [--levels JSON] [--sources TEXT]
              mzf bootstrap [--role main|mathematician|literature|lab|worker]
              mzf cabinet create <name> [--role ROLE] [--workspace PATH] [--id ID] | mzf cabinet list
              mzf work add <title> --role ROLE [--goal GOAL] [--id ID] | mzf work list [--role ROLE] [--status STATUS]
              mzf work next [--role ROLE] | mzf work claim <id> --cabinet CABINET | mzf work heartbeat <id>
              mzf work done|fail|cancel <id>
              mzf msg send <to> <body> --from CABINET [--type TYPE] [--thread THREAD] [--key KEY]
              mzf msg inbox <cabinet> [--all] | mzf msg ack <id> --cabinet CABINET
              mzf artifact put <path> [--kind TYPE] | mzf artifact list | mzf artifact get <sha> --out PATH
              mzf checkpoint add --cabinet CABINET --summary TEXT [--work-item ID] [--cursor CURSOR] | mzf checkpoint list [--cabinet CABINET]
              mzf event list
            Data root: %USERPROFILE%\.marfagenez (override MARFAGENEZ_HOME/MZF_HOME or --db).
            """);
    }
}
