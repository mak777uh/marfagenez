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
            project_goal = Scalar(connection, "SELECT COUNT(*) FROM project_goal")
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

    private static int Bootstrap(SqliteConnection connection, Dictionary<string, string> options)
    {
        var role = options.GetValueOrDefault("role") ?? "worker";
        var goals = QueryAll(connection,
            "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal WHERE status='open' ORDER BY priority, created_at",
            null).Select(GoalFromRow).ToList();
        WriteJson(new
        {
            ok = true,
            role,
            project_goal = ProjectGoal(connection),
            goals,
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
            Data root: %USERPROFILE%\.marfagenez (override MARFAGENEZ_HOME/MZF_HOME or --db).
            """);
    }
}
