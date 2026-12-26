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

public static partial class WorkbenchCli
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
        var explicitCabinet = options.GetValueOrDefault("cabinet");
        if (!string.IsNullOrWhiteSpace(explicitCabinet))
        {
            CurrentActorKind = "cabinet";
            CurrentActorId = explicitCabinet;
        }
        else if (options.ContainsKey("system") || string.Equals(Environment.GetEnvironmentVariable("MZF_ACTOR"), "system", StringComparison.OrdinalIgnoreCase))
        {
            CurrentActorKind = "system";
            CurrentActorId = "system";
        }
        else
        {
            CurrentActorKind = "anonymous";
            CurrentActorId = null;
        }
        if (command == "capabilities") return Capabilities();
        if (command == "restore") return RestoreCommand(positional, options);
        if (command == "code") return Marfagenez.CodeIntelligence.Program.Main(rest);
        if (command == "mcp") return RunMcpServer(rest.ToList(), options);
        if (command == "map-digest") return MapDigestCommand(positional, options);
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
                "backup" => BackupCommand(connection, positional, options),
                "audit" => AuditCommand(connection, positional, options),
                "goal" => GoalCommand(connection, positional, options),
                "decision" => DecisionCommand(connection, positional, options),
                "project-goal" => ProjectGoalCommand(connection, positional, options),
                "bootstrap" => Bootstrap(connection, options),
                "context-bundle" => ContextBundleCommand(connection, positional, options),
                "cabinet" => CabinetCommand(connection, positional, options),
                "work" => WorkCommand(connection, positional, options),
                "msg" => MessageCommand(connection, positional, options),
                "artifact" => ArtifactCommand(connection, positional, options),
                "checkpoint" => CheckpointCommand(connection, positional, options),
                "event" => EventCommand(connection, positional, options),
                "adapter" => AdapterCommand(connection, positional, options),
                "math" => MathCommand(connection, positional, options),
                "lit" => LiteratureCommand(connection, positional, options),
                "resource" => ResourceCommand(connection, positional, options),
                "experiment" => ExperimentCommand(connection, positional, options),
                "impact" => ImpactCommand(connection, positional, options),
                "link" => LinkCommand(connection, positional, options),
                "system" => SystemCommand(connection, positional, options),
                "health" => HealthCommand(connection, positional, options),
                "freshness" => FreshnessCommand(connection, positional, options),
                "sci" => SciCommand(connection, positional, options),
                "graph" => GraphCommand(connection, positional, options),
                "knowledge" => KnowledgeCommand(connection, positional, options),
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
        WriteJson(new { ok = true, db = dbPath, schema_version = CurrentSchemaVersion });
        return 0;
    }

    private static int Capabilities()
    {
        WriteJson(new
        {
            protocol = "mzf-v0",
        schema_version = CurrentSchemaVersion,
            transports = new[] { "cli", "mcp_stdio" },
            future_transports = new[] { "acp", "api" },
            bootstrap = "mzf bootstrap --cabinet <cabinet-id>",
            roles = new[] { "main", "mathematician", "literature", "lab", "worker" },
            commands = new[]
            {
                "capabilities", "init", "status", "backup", "restore", "code", "map-digest", "mcp", "context-bundle", "audit", "goal", "decision", "project-goal", "bootstrap",
                "cabinet", "work", "msg", "artifact", "checkpoint", "event", "adapter", "math", "lit",
                "resource", "experiment", "impact", "link", "system", "health", "freshness", "sci", "graph", "knowledge"
            },
            state = "SQLite + CAS; state is independent of the harness connection",
            identity = "cabinet id + role profile; invite file/env; no login to Marfagenez required",
            provider_auth = "belongs to the harness/provider, not to Workbench",
            rule = "Any harness can call the CLI; no harness name is hardcoded in the core"
        });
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
            "history" => AuditHistory(connection, args.Skip(1).ToList()),
            "dispose" => AuditDispose(connection, args.Skip(1).ToList(), options),
            "coverage" => AuditCoverage(connection, args.Skip(1).ToList()),
            "close" => AuditClose(connection, args.Skip(1).ToList(), options),
            _ => Unknown("audit " + args[0])
        };
    }

    private static int AuditIngest(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit ingest <path> [--id ID] [--title TITLE]");
        RequireExplicitActor(connection, options);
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
        using var transaction = BeginWrite(connection);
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
        foreach (var parsed in ParseAuditBlocks(text))
        {
            ordinal++;
            blocks++;
            var blockId = $"{auditId}-b{ordinal:D4}";
            using var cmd = connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO audit_block(id,audit_id,ordinal,line_start,line_end,text_sha256,text) VALUES(@id,@audit,@ordinal,@lineStart,@lineEnd,@sha,@text)";
            cmd.Parameters.AddWithValue("@id", blockId);
            cmd.Parameters.AddWithValue("@audit", auditId);
            cmd.Parameters.AddWithValue("@ordinal", ordinal);
            cmd.Parameters.AddWithValue("@lineStart", parsed.LineStart);
            cmd.Parameters.AddWithValue("@lineEnd", parsed.LineEnd);
            cmd.Parameters.AddWithValue("@sha", Sha256(parsed.Text));
            cmd.Parameters.AddWithValue("@text", parsed.Text);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "audit.ingested", JsonSerializer.Serialize(new { audit_id = auditId, sha256 = sha, blocks }), transaction);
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
        if (args.Count != 2) throw new ArgumentException("usage: audit dispose <block-id> <verdict> --rationale TEXT [--followup-kind goal|work_item|decision] [--followup-ref ID] [--followup-owner CABINET] [--revisit-condition TEXT]");
        RequireExplicitActor(connection, options);
        var blockId = args[0];
        var verdict = args[1].ToLowerInvariant();
        if (!Verdicts.Contains(verdict)) throw new ArgumentException("verdict must be accept|modify|reject|defer|verify|not_applicable");
        if (!options.TryGetValue("rationale", out var rationale) || string.IsNullOrWhiteSpace(rationale))
            throw new ArgumentException("--rationale is required");
        var followupKind = options.GetValueOrDefault("followup-kind");
        var followupRef = options.GetValueOrDefault("followup-ref");
        var followupOwner = options.GetValueOrDefault("followup-owner");
        var revisitCondition = options.GetValueOrDefault("revisit-condition");
        if (verdict is "accept" or "modify")
        {
            if (string.IsNullOrWhiteSpace(followupKind) || string.IsNullOrWhiteSpace(followupRef))
                throw new ArgumentException("accept|modify requires --followup-kind and --followup-ref");
            if (followupKind is not ("goal" or "work_item" or "decision")) throw new ArgumentException("followup-kind must be goal|work_item|decision");
            if (ObjectSources.TryGetValue(followupKind, out var source))
            {
                var count = Scalar(connection, $"SELECT COUNT(*) FROM {source.Table} WHERE {source.Column}=@id", cmd => cmd.Parameters.AddWithValue("@id", followupRef));
                if (count == 0) throw new ArgumentException("followup target not found: " + followupKind + ":" + followupRef);
            }
        }
        else if (verdict == "defer")
        {
            if (string.IsNullOrWhiteSpace(followupOwner) || string.IsNullOrWhiteSpace(revisitCondition))
                throw new ArgumentException("defer requires --followup-owner and --revisit-condition");
        }
        var exists = Scalar(connection, "SELECT COUNT(*) FROM audit_block WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", blockId));
        if (exists == 0) throw new ArgumentException("audit block not found: " + blockId);
        var auditId = QuerySingle(connection, "SELECT audit_id FROM audit_block WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", blockId))![0] as string;
        if (Scalar(connection, "SELECT COUNT(*) FROM audit_closure WHERE audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId!)) != 0)
            throw new InvalidOperationException("audit is closed; dispositions are immutable");
        using var transaction = BeginWrite(connection);
        var now = Now();
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO disposition(block_id,verdict,rationale,created_at,followup_kind,followup_ref,followup_owner,revisit_condition) VALUES(@id,@v,@r,@now,@fk,@fr,@fo,@rc) ON CONFLICT(block_id) DO UPDATE SET verdict=excluded.verdict, rationale=excluded.rationale, created_at=excluded.created_at, followup_kind=excluded.followup_kind, followup_ref=excluded.followup_ref, followup_owner=excluded.followup_owner, revisit_condition=excluded.revisit_condition";
        cmd.Parameters.AddWithValue("@id", blockId);
        cmd.Parameters.AddWithValue("@v", verdict);
        cmd.Parameters.AddWithValue("@r", rationale);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.Parameters.AddWithValue("@fk", (object?)followupKind ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@fr", (object?)followupRef ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@fo", (object?)followupOwner ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@rc", (object?)revisitCondition ?? DBNull.Value);
        cmd.ExecuteNonQuery();
        using (var history = connection.CreateCommand())
        {
            history.Transaction = transaction;
            history.CommandText = "INSERT INTO disposition_history(block_id,verdict,rationale,created_at,followup_kind,followup_ref,followup_owner,revisit_condition) VALUES(@id,@v,@r,@now,@fk,@fr,@fo,@rc)";
            history.Parameters.AddWithValue("@id", blockId);
            history.Parameters.AddWithValue("@v", verdict);
            history.Parameters.AddWithValue("@r", rationale);
            history.Parameters.AddWithValue("@now", now);
            history.Parameters.AddWithValue("@fk", (object?)followupKind ?? DBNull.Value);
            history.Parameters.AddWithValue("@fr", (object?)followupRef ?? DBNull.Value);
            history.Parameters.AddWithValue("@fo", (object?)followupOwner ?? DBNull.Value);
            history.Parameters.AddWithValue("@rc", (object?)revisitCondition ?? DBNull.Value);
            history.ExecuteNonQuery();
        }
        LogEvent(connection, "audit.disposed", JsonSerializer.Serialize(new { block_id = blockId, verdict, followup_kind = followupKind, followup_ref = followupRef }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, block_id = blockId, verdict, rationale, followup_kind = followupKind, followup_ref = followupRef });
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
        var followupSql = "SELECT d.block_id, b.ordinal, d.verdict, d.followup_kind, d.followup_ref, d.followup_owner, d.revisit_condition FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE b.audit_id=@id AND (d.verdict IN ('accept','modify','defer'))";
        var followupRows = QueryAll(connection, followupSql, cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var followupMissing = followupRows.Where(r =>
        {
            var verdict = Convert.ToString(r[2]);
            if (verdict == "defer") return string.IsNullOrWhiteSpace(Convert.ToString(r[5])) || string.IsNullOrWhiteSpace(Convert.ToString(r[6]));
            return string.IsNullOrWhiteSpace(Convert.ToString(r[3])) || string.IsNullOrWhiteSpace(Convert.ToString(r[4]));
        }).ToList();
        var followupCovered = followupRows.Count - followupMissing.Count;
        WriteJson(new
        {
            audit_id = auditId, total, covered, missing = total - covered,
            missing_blocks = missing.Select(m => new { block_id = m[0], ordinal = m[1], text = m[2] }).ToList(),
            followup_required = followupRows.Count, followup_covered = followupCovered, followup_missing = followupMissing.Count,
            followup_missing_blocks = followupMissing.Select(r => new { block_id = r[0], ordinal = r[1], verdict = r[2] }).ToList()
        });
        return missing.Count == 0 && followupMissing.Count == 0 ? 0 : 1;
    }

    private static int AuditClose(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit close <audit-id>");
        RequireExplicitActor(connection, options);
        var auditId = args[0];
        var total = Scalar(connection, "SELECT COUNT(*) FROM audit_block WHERE audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var covered = Scalar(connection, "SELECT COUNT(*) FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE b.audit_id=@id", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var followupRows = QueryAll(connection, "SELECT d.verdict,d.followup_kind,d.followup_ref,d.followup_owner,d.revisit_condition FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE b.audit_id=@id AND d.verdict IN ('accept','modify','defer')", cmd => cmd.Parameters.AddWithValue("@id", auditId));
        var followupMissing = followupRows.Where(r =>
        {
            var verdict = Convert.ToString(r[0]);
            if (verdict == "defer") return string.IsNullOrWhiteSpace(Convert.ToString(r[3])) || string.IsNullOrWhiteSpace(Convert.ToString(r[4]));
            return string.IsNullOrWhiteSpace(Convert.ToString(r[1])) || string.IsNullOrWhiteSpace(Convert.ToString(r[2]));
        }).Count();
        if (total == 0) throw new ArgumentException("audit has no blocks or does not exist");
        if (covered != total) throw new InvalidOperationException($"cannot close: {total - covered} blocks without disposition");
        if (followupMissing != 0) throw new InvalidOperationException($"cannot close: {followupMissing} accepted/modified/deferred findings without follow-up");
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO audit_closure(audit_id,closed_at,total,covered) VALUES(@id,@now,@total,@covered) ON CONFLICT(audit_id) DO UPDATE SET closed_at=excluded.closed_at,total=excluded.total,covered=excluded.covered";
        cmd.Parameters.AddWithValue("@id", auditId);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@total", total);
        cmd.Parameters.AddWithValue("@covered", covered);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "audit.closed", JsonSerializer.Serialize(new { audit_id = auditId, total, covered, followup_required = followupRows.Count, followup_covered = followupRows.Count - followupMissing }), transaction);
        transaction.Commit();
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
            "export-md" => GoalExportCommand(connection, options),
            "reorder" => GoalReorder(connection, args.Skip(1).ToList(), options),
            "done" => GoalSetStatus(connection, args.Skip(1).ToList(), "done", options),
                "set-status" => GoalSetStatus(connection, args.Skip(1).ToList(), null, options),
                "remap-deps" => GoalRemapDeps(connection, args.Skip(1).ToList(), options),
                "update" => GoalUpdate(connection, args.Skip(1).ToList(), options),
                _ => Unknown("goal " + args[0])
        };
    }

    private static void RequireMainActor(SqliteConnection connection, Dictionary<string, string> options)
    {
        if (!options.TryGetValue("cabinet", out var cabinet) || string.IsNullOrWhiteSpace(cabinet))
        {
            if (options.ContainsKey("system") || string.Equals(Environment.GetEnvironmentVariable("MZF_ACTOR"), "system", StringComparison.OrdinalIgnoreCase)) return;
            throw new InvalidOperationException("explicit actor required: --cabinet CABINET or --system / MZF_ACTOR=system");
        }
        var row = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
        if (row is null) throw new ArgumentException("actor cabinet not found");
        if (!string.Equals((string)row[0]!, "main", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("only Main may edit the goal queue; workers may send a proposal to Main");
    }

    private static void RequireExplicitActor(Dictionary<string, string> options)
    {
        if (options.ContainsKey("cabinet") || options.ContainsKey("system") ||
            string.Equals(Environment.GetEnvironmentVariable("MZF_ACTOR"), "system", StringComparison.OrdinalIgnoreCase)) return;
        throw new InvalidOperationException("explicit actor required: --cabinet CABINET or --system / MZF_ACTOR=system");
    }

    private static void RequireExplicitActor(SqliteConnection connection, Dictionary<string, string> options)
    {
        RequireExplicitActor(options);
        if (options.TryGetValue("cabinet", out var cabinet) && !string.IsNullOrWhiteSpace(cabinet) &&
            Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet)) == 0)
            throw new ArgumentException("actor cabinet not found: " + cabinet);
    }

    private static void RequireRoleActor(SqliteConnection connection, Dictionary<string, string> options, params string[] allowedRoles)
    {
        if (!options.TryGetValue("cabinet", out var cabinet) || string.IsNullOrWhiteSpace(cabinet))
        {
            if (options.ContainsKey("system") || string.Equals(Environment.GetEnvironmentVariable("MZF_ACTOR"), "system", StringComparison.OrdinalIgnoreCase)) return;
            throw new InvalidOperationException("explicit actor required: --cabinet CABINET or --system / MZF_ACTOR=system");
        }
        var row = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
        if (row is null) throw new ArgumentException("actor cabinet not found");
        var role = (string)row[0]!;
        if (string.Equals(role, "main", StringComparison.OrdinalIgnoreCase)) return;
        if (!allowedRoles.Any(allowed => string.Equals(allowed, role, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException($"cabinet role {role} is not allowed; required one of: main,{string.Join(",", allowedRoles)}");
    }

    // V1 scientific mutations never accept the legacy system actor or anonymous callers.
    // Unlike RequireRoleActor, Main is not implicitly allowed unless listed in allowedRoles.
    private static string RequireV1Actor(SqliteConnection connection, Dictionary<string, string> options, params string[] allowedRoles)
    {
        if (options.ContainsKey("system") || string.Equals(Environment.GetEnvironmentVariable("MZF_ACTOR"), "system", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("--system / MZF_ACTOR=system is forbidden for V1 scientific operations; use an explicit --cabinet");
        if (!options.TryGetValue("cabinet", out var cabinet) || string.IsNullOrWhiteSpace(cabinet))
            throw new InvalidOperationException("explicit --cabinet CABINET is required for V1 scientific operations");
        var row = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet))
            ?? throw new ArgumentException("actor cabinet not found: " + cabinet);
        var role = Convert.ToString(row[0]) ?? "";
        if (!allowedRoles.Any(allowed => string.Equals(allowed, role, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException($"cabinet role {role} is not allowed for this V1 operation; required one of: {string.Join(",", allowedRoles)}");
        return cabinet;
    }

    private static int GoalAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: goal add <title> [--type TYPE] [--priority N] [--deps id1,id2] [--source TEXT]");
        RequireMainActor(connection, options);
        var title = args[0];
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "g-" + Guid.NewGuid().ToString("N")[..8];
        var type = options.TryGetValue("type", out var t) ? t : "task";
        var priority = options.TryGetValue("priority", out var p) && int.TryParse(p, out var parsed) ? parsed : 100;
        var deps = options.TryGetValue("deps", out var d) ? d.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries) : Array.Empty<string>();
        foreach (var dep in deps)
        {
            if (string.Equals(dep, id, StringComparison.Ordinal)) throw new ArgumentException("goal cannot depend on itself");
            if (Scalar(connection, "SELECT COUNT(*) FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", dep)) == 0)
                throw new ArgumentException("dependency goal not found: " + dep);
            if (GoalReaches(connection, dep, id)) throw new ArgumentException("dependency would create a cycle: " + dep);
        }
        var source = options.TryGetValue("source", out var s) ? s : null;
        var now = Now();
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO goal(id,title,type,priority,status,deps_json,source,created_at,updated_at) VALUES(@id,@title,@type,@priority,'open',@deps,@source,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@title", title);
        cmd.Parameters.AddWithValue("@type", type);
        cmd.Parameters.AddWithValue("@priority", priority);
        cmd.Parameters.AddWithValue("@deps", JsonSerializer.Serialize(deps));
        cmd.Parameters.AddWithValue("@source", (object?)source ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "goal.added", JsonSerializer.Serialize(new { id, type, priority }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, title, type, priority, status = "open", deps });
        return 0;
    }

    private static bool GoalReaches(SqliteConnection connection, string from, string target)
    {
        var visited = new HashSet<string>(StringComparer.Ordinal);
        var queue = new Queue<string>();
        queue.Enqueue(from);
        while (queue.Count > 0)
        {
            var current = queue.Dequeue();
            if (!visited.Add(current)) continue;
            if (string.Equals(current, target, StringComparison.Ordinal)) return true;
            var deps = QuerySingle(connection, "SELECT deps_json FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", current));
            if (deps is null) continue;
            foreach (var next in JsonSerializer.Deserialize<string[]>((string)deps[0]!) ?? Array.Empty<string>())
                if (!visited.Contains(next)) queue.Enqueue(next);
        }
        return false;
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

    private static int GoalRemapDeps(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: goal remap-deps <goal-id> --deps id1,id2");
        RequireMainActor(connection, options);
        var id = args[0];
        if (Scalar(connection, "SELECT COUNT(*) FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", id)) == 0)
            throw new ArgumentException("goal not found: " + id);
        if (!options.TryGetValue("deps", out var rawDeps))
            throw new ArgumentException("--deps is required (pass --deps '' to clear dependencies)");
        var deps = rawDeps.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Distinct(StringComparer.Ordinal).ToArray();
        foreach (var dep in deps)
        {
            if (string.Equals(dep, id, StringComparison.Ordinal))
                throw new ArgumentException("goal cannot depend on itself");
            if (Scalar(connection, "SELECT COUNT(*) FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", dep)) == 0)
                throw new ArgumentException("dependency goal not found: " + dep);
            if (GoalReaches(connection, dep, id))
                throw new ArgumentException("goal dependency would create a cycle: " + dep);
        }
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE goal SET deps_json=@deps, updated_at=@now WHERE id=@id";
            cmd.Parameters.AddWithValue("@deps", JsonSerializer.Serialize(deps));
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", id);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "goal.deps.remapped", JsonSerializer.Serialize(new { id, deps }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, deps });
        return 0;
    }

    private static int GoalUpdate(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: goal update <id> [--title TEXT] [--source TEXT] [--type TYPE]");
        RequireMainActor(connection, options);
        var id = args[0];
        var existing = QuerySingle(connection, "SELECT title,type,source FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", id))
            ?? throw new ArgumentException("goal not found: " + id);
        var title = options.TryGetValue("title", out var newTitle) ? RequireNonEmptyText(newTitle, "--title") : Convert.ToString(existing[0]);
        var type = options.TryGetValue("type", out var newType) ? RequireNonEmptyText(newType, "--type") : Convert.ToString(existing[1]);
        var source = options.TryGetValue("source", out var newSource) ? RequireNonEmptyText(newSource, "--source") : existing[2] as string;
        if (!options.ContainsKey("title") && !options.ContainsKey("type") && !options.ContainsKey("source"))
            throw new ArgumentException("goal update requires at least one of --title, --source, --type");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE goal SET title=@title, type=@type, source=@source, updated_at=@now WHERE id=@id";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@title", title!);
            cmd.Parameters.AddWithValue("@type", type!);
            cmd.Parameters.AddWithValue("@source", (object?)source ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "goal.updated", JsonSerializer.Serialize(new { id, title, type, source }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, title, type, source });
        return 0;
    }

    private static int GoalReorder(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || !int.TryParse(args[1], out var priority)) throw new ArgumentException("usage: goal reorder <id> <priority>");
        RequireMainActor(connection, options);
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "UPDATE goal SET priority=@p, updated_at=@now WHERE id=@id";
        cmd.Parameters.AddWithValue("@p", priority);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        if (cmd.ExecuteNonQuery() == 0) throw new ArgumentException("goal not found");
        LogEvent(connection, "goal.reordered", JsonSerializer.Serialize(new { id = args[0], priority }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[0], priority });
        return 0;
    }

    private static int GoalSetStatus(SqliteConnection connection, List<string> args, string? status, Dictionary<string, string> options)
    {
        if (args.Count < 1) throw new ArgumentException("usage: goal set-status <id> <status> | goal done <id>");
        RequireMainActor(connection, options);
        var id = args[0];
        status ??= args.Count > 1 ? args[1] : throw new ArgumentException("status required");
        if (status is not ("open" or "in_progress" or "done" or "blocked" or "cancelled" or "superseded" or "archived"))
            throw new ArgumentException("invalid goal status");
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "UPDATE goal SET status=@s, updated_at=@now WHERE id=@id";
        cmd.Parameters.AddWithValue("@s", status);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", id);
        if (cmd.ExecuteNonQuery() == 0) throw new ArgumentException("goal not found");
        LogEvent(connection, "goal.status", JsonSerializer.Serialize(new { id, status }), transaction);
        transaction.Commit();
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
            RequireMainActor(connection, options);
            var id = "d-" + Guid.NewGuid().ToString("N")[..8];
            var now = Now();
            using var transaction = BeginWrite(connection);
            using var cmd = connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO decision(id,context,decision,rationale,links,created_at) VALUES(@id,@context,@decision,@rationale,@links,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@context", options.GetValueOrDefault("context") ?? "");
            cmd.Parameters.AddWithValue("@decision", args[1]);
            cmd.Parameters.AddWithValue("@rationale", options.GetValueOrDefault("rationale") ?? "");
            cmd.Parameters.AddWithValue("@links", options.GetValueOrDefault("links") ?? "");
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
            LogEvent(connection, "decision.added", JsonSerializer.Serialize(new { id }), transaction);
            transaction.Commit();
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
        RequireMainActor(connection, options);
        var current = ProjectGoal(connection);
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "UPDATE project_goal SET title=@title, statement=@statement, levels_json=@levels, source_refs=@sources, updated_at=@now WHERE id=1";
        cmd.Parameters.AddWithValue("@title", options.GetValueOrDefault("title") ?? current.title);
        cmd.Parameters.AddWithValue("@statement", options.GetValueOrDefault("statement") ?? current.statement);
        cmd.Parameters.AddWithValue("@levels", options.GetValueOrDefault("levels") ?? current.levels_json);
        cmd.Parameters.AddWithValue("@sources", options.GetValueOrDefault("sources") ?? current.source_refs);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "project_goal.set", "{}", transaction);
        transaction.Commit();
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
        RequireExplicitActor(connection, options);
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "cab-" + Guid.NewGuid().ToString("N")[..8];
        var role = options.GetValueOrDefault("role") ?? "worker";
        var home = Path.GetDirectoryName(connection.DataSource) ?? Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        var workspace = options.TryGetValue("workspace", out var ws) && !string.IsNullOrWhiteSpace(ws)
            ? Path.GetFullPath(ws)
            : Path.Combine(home, "workspaces", id);
        Directory.CreateDirectory(workspace);
        var now = Now();
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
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
        LogEvent(connection, "cabinet.created", JsonSerializer.Serialize(new { id, role, workspace }), transaction);
        transaction.Commit();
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
            "heartbeat" => WorkHeartbeat(connection, args.Skip(1).ToList(), options),
            "stale" => WorkStale(connection),
            "requeue-stale" => WorkRequeueStale(connection),
            "release" => WorkRelease(connection, args.Skip(1).ToList(), options),
            "handoff" => WorkHandoff(connection, args.Skip(1).ToList(), options),
            "done" => WorkSubmit(connection, args.Skip(1).ToList(), options),
            "submit" => WorkSubmit(connection, args.Skip(1).ToList(), options),
            "accept" => WorkAccept(connection, args.Skip(1).ToList(), options),
            "fail" => WorkSetStatus(connection, args.Skip(1).ToList(), "failed", options),
            "cancel" => WorkSetStatus(connection, args.Skip(1).ToList(), "cancelled", options),
            _ => Unknown("work " + args[0])
        };
    }

    private static int WorkAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work add <title> --role ROLE [--goal GOAL] [--id ID]");
        RequireMainActor(connection, options);
        RequireNonEmptyText(args[0], "title");
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "w-" + Guid.NewGuid().ToString("N")[..8];
        var role = options.GetValueOrDefault("role") ?? throw new ArgumentException("--role is required");
        var goal = options.GetValueOrDefault("goal");
        var acceptance = options.GetValueOrDefault("acceptance");
        var now = Now();
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO work_item(id,goal_id,title,role,status,acceptance_criteria,created_at,updated_at) VALUES(@id,@goal,@title,@role,'queued',@acceptance,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@goal", (object?)goal ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@title", args[0]);
        cmd.Parameters.AddWithValue("@role", role);
        cmd.Parameters.AddWithValue("@acceptance", (object?)acceptance ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "work.added", JsonSerializer.Serialize(new { id, goal, role }), transaction);
        transaction.Commit();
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
        var row = QuerySingle(connection, "SELECT id,title,role,status,owner_cabinet,attempt_no,lease_until,goal_id,created_at,updated_at,acceptance_criteria,result_ref,accepted_at FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (row is null) throw new ArgumentException("work item not found");
        WriteJson(new { id = row[0], title = row[1], role = row[2], status = row[3], owner_cabinet = row[4], attempt_no = row[5], lease_until = row[6], goal_id = row[7], created_at = row[8], updated_at = row[9], acceptance_criteria = row[10], result_ref = row[11], accepted_at = row[12] });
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
        var cabinetRole = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
        if (cabinetRole is null) throw new ArgumentException("cabinet not found");
        var workRole = QuerySingle(connection, "SELECT role FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (workRole is null) throw new ArgumentException("work item not found");
        if (!string.Equals((string)cabinetRole[0]!, "main", StringComparison.OrdinalIgnoreCase) &&
            !string.Equals((string)cabinetRole[0]!, (string)workRole[0]!, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("cabinet role cannot claim this work item");
        var now = Now();
        var leaseSeconds = 600;
        if (options.TryGetValue("lease-seconds", out var leaseValue) && (!int.TryParse(leaseValue, out leaseSeconds) || leaseSeconds <= 0))
            throw new ArgumentException("--lease-seconds must be a positive integer");
        var lease = DateTimeOffset.UtcNow.AddSeconds(leaseSeconds).ToString("O");
        using var transaction = BeginWrite(connection);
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
        TestFailpoint("work_claim_before_commit");
        LogEvent(connection, "work.claimed", JsonSerializer.Serialize(new { id, cabinet, attempt = number }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, cabinet, attempt_no = number, status = "running", lease_until = lease });
        return 0;
    }

    private static int WorkHeartbeat(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work heartbeat <id> [--cabinet CABINET] [--lease-seconds N]");
        RequireExplicitActor(connection, options);
        var leaseSeconds = 600;
        if (options.TryGetValue("lease-seconds", out var leaseValue) && (!int.TryParse(leaseValue, out leaseSeconds) || leaseSeconds <= 0))
            throw new ArgumentException("--lease-seconds must be a positive integer");
        var lease = DateTimeOffset.UtcNow.AddSeconds(leaseSeconds).ToString("O");
        var work = QuerySingle(connection, "SELECT owner_cabinet,status FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (work is null) throw new ArgumentException("work item not found");
        if ((string)work[1]! != "running") throw new InvalidOperationException("work item not running");
        if (options.TryGetValue("cabinet", out var cabinet) && !string.IsNullOrWhiteSpace(cabinet))
        {
            var actor = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
            if (actor is null) throw new ArgumentException("actor cabinet not found");
            var isMain = string.Equals((string)actor[0]!, "main", StringComparison.OrdinalIgnoreCase);
            if (!isMain && !string.Equals(work[0] as string, cabinet, StringComparison.Ordinal))
                throw new InvalidOperationException("only the current owner or Main may heartbeat this work item");
        }
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "UPDATE work_item SET lease_until=@lease, updated_at=@now WHERE id=@id AND status='running'";
        cmd.Parameters.AddWithValue("@lease", lease);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("work item not running");
        LogEvent(connection, "work.heartbeat", JsonSerializer.Serialize(new { id = args[0], lease_until = lease }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[0], lease_until = lease });
        return 0;
    }

    private static int WorkStale(SqliteConnection connection)
    {
        var now = Now();
        var rows = QueryAll(connection,
            "SELECT id,title,role,owner_cabinet,attempt_no,lease_until FROM work_item WHERE status='running' AND lease_until IS NOT NULL AND lease_until < @now ORDER BY lease_until",
            cmd => cmd.Parameters.AddWithValue("@now", now));
        WriteJson(rows.Select(r => new { id = r[0], title = r[1], role = r[2], owner_cabinet = r[3], attempt_no = r[4], lease_until = r[5] }).ToList());
        return 0;
    }

    private static int WorkRequeueStale(SqliteConnection connection)
    {
        var now = Now();
        var ids = QueryAll(connection, "SELECT id FROM work_item WHERE status='running' AND lease_until IS NOT NULL AND lease_until < @now", cmd => cmd.Parameters.AddWithValue("@now", now))
            .Select(r => (string)r[0]!).ToList();
        if (ids.Count == 0)
        {
            WriteJson(new { ok = true, requeued = 0, ids = ids });
            return 0;
        }
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE attempt SET ended_at=@now, status='stale' WHERE ended_at IS NULL AND work_item_id IN (SELECT id FROM work_item WHERE status='running' AND lease_until IS NOT NULL AND lease_until < @now)";
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status='queued', owner_cabinet=NULL, lease_until=NULL, updated_at=@now WHERE status='running' AND lease_until IS NOT NULL AND lease_until < @now";
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "work.requeued_stale", JsonSerializer.Serialize(new { ids }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, requeued = ids.Count, ids });
        return 0;
    }

    private static int WorkRelease(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work release <id> --cabinet CABINET");
        var id = args[0];
        var cabinet = options.GetValueOrDefault("cabinet") ?? throw new ArgumentException("--cabinet is required");
        var now = Now();
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status='queued', owner_cabinet=NULL, lease_until=NULL, updated_at=@now WHERE id=@id AND status='running' AND owner_cabinet=@cab";
            cmd.Parameters.AddWithValue("@now", now);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@cab", cabinet);
            if (cmd.ExecuteNonQuery() != 1) throw new InvalidOperationException("work item is not running under this cabinet");
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE attempt SET ended_at=@now, status='released' WHERE work_item_id=@id AND ended_at IS NULL";
            cmd.Parameters.AddWithValue("@now", now);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "work.released", JsonSerializer.Serialize(new { id, cabinet }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, cabinet, status = "queued" });
        return 0;
    }

    private static int WorkHandoff(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work handoff <id> --from CABINET --to CABINET");
        var id = args[0];
        var from = options.GetValueOrDefault("from") ?? throw new ArgumentException("--from is required");
        var to = options.GetValueOrDefault("to") ?? throw new ArgumentException("--to is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", from)) == 0) throw new ArgumentException("source cabinet not found");
        var toRow = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", to));
        if (toRow is null) throw new ArgumentException("target cabinet not found");
        var workRow = QuerySingle(connection, "SELECT role,status FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (workRow is null) throw new ArgumentException("work item not found");
        var targetRole = (string)toRow[0]!;
        var workRole = (string)workRow[0]!;
        if (!string.Equals(targetRole, "main", StringComparison.OrdinalIgnoreCase) && !string.Equals(targetRole, workRole, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("target cabinet role cannot accept this work item");
        var now = Now();
        var lease = DateTimeOffset.UtcNow.AddMinutes(10).ToString("O");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET owner_cabinet=@to, lease_until=@lease, updated_at=@now WHERE id=@id AND status='running' AND owner_cabinet=@from";
            cmd.Parameters.AddWithValue("@to", to);
            cmd.Parameters.AddWithValue("@lease", lease);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@from", from);
            if (cmd.ExecuteNonQuery() != 1) throw new InvalidOperationException("work item is not running under the source cabinet");
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE attempt SET ended_at=@now, status='handed_off' WHERE work_item_id=@id AND ended_at IS NULL";
            cmd.Parameters.AddWithValue("@now", now);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.ExecuteNonQuery();
            cmd.Parameters.Clear();
            cmd.CommandText = "UPDATE work_item SET attempt_no=attempt_no+1 WHERE id=@id";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "SELECT attempt_no, owner_cabinet FROM work_item WHERE id=@id";
            cmd.Parameters.AddWithValue("@id", id);
            using var reader = cmd.ExecuteReader();
            reader.Read();
            var nextAttempt = reader.GetInt32(0);
            var owner = reader.GetString(1);
            reader.Close();
            using var insert = connection.CreateCommand();
            insert.Transaction = transaction;
            insert.CommandText = "INSERT INTO attempt(id,work_item_id,cabinet_id,number,started_at,status) VALUES(@id,@work,@cab,@num,@now,'running')";
            insert.Parameters.AddWithValue("@id", $"{id}-a{nextAttempt:D3}");
            insert.Parameters.AddWithValue("@work", id);
            insert.Parameters.AddWithValue("@cab", owner);
            insert.Parameters.AddWithValue("@num", nextAttempt);
            insert.Parameters.AddWithValue("@now", now);
            insert.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO message(id,thread,type,sender,recipient,body,idempotency_key,created_at) VALUES(@id,@thread,'handoff',@from,@to,@body,@key,@now)";
            cmd.Parameters.AddWithValue("@id", "m-" + Guid.NewGuid().ToString("N")[..8]);
            cmd.Parameters.AddWithValue("@thread", id);
            cmd.Parameters.AddWithValue("@from", from);
            cmd.Parameters.AddWithValue("@to", to);
            cmd.Parameters.AddWithValue("@body", $"Handoff of work item {id}");
            cmd.Parameters.AddWithValue("@key", "handoff-" + id + "-" + now);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "work.handed_off", JsonSerializer.Serialize(new { id, from, to }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, from_cabinet = from, to_cabinet = to, status = "running", lease_until = lease });
        return 0;
    }

    private static int WorkSetStatus(SqliteConnection connection, List<string> args, string status, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work " + status + " <id>");
        RequireExplicitActor(connection, options);
        var work = QuerySingle(connection, "SELECT owner_cabinet,status FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (work is null) throw new ArgumentException("work item not found");
        if ((string)work[1]! != "running") throw new InvalidOperationException("only a running work item can be completed, failed or cancelled");
        if (options.TryGetValue("cabinet", out var cabinet) && !string.IsNullOrWhiteSpace(cabinet))
        {
            var actor = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
            if (actor is null) throw new ArgumentException("actor cabinet not found");
            var isMain = string.Equals((string)actor[0]!, "main", StringComparison.OrdinalIgnoreCase);
            if (!isMain && !string.Equals(work[0] as string, cabinet, StringComparison.Ordinal))
                throw new InvalidOperationException("only the current owner or Main may change this work item");
        }
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status=@s, owner_cabinet=NULL, lease_until=NULL, result_ref=COALESCE(@result,result_ref), updated_at=@now WHERE id=@id AND status='running'";
            cmd.Parameters.AddWithValue("@s", status);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", args[0]);
            cmd.Parameters.AddWithValue("@result", (object?)options.GetValueOrDefault("result-ref") ?? DBNull.Value);
            if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("work item is no longer running");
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
        LogEvent(connection, "work.status", JsonSerializer.Serialize(new { id = args[0], status }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[0], status });
        return 0;
    }

    private static int WorkSubmit(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work done|submit <id> --result-ref REF");
        RequireExplicitActor(connection, options);
        var resultRef = options.GetValueOrDefault("result-ref");
        if (string.IsNullOrWhiteSpace(resultRef)) throw new ArgumentException("--result-ref is required when submitting a work item");
        var work = QuerySingle(connection, "SELECT owner_cabinet,status FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (work is null) throw new ArgumentException("work item not found");
        if ((string)work[1]! != "running") throw new InvalidOperationException("only a running work item can be submitted");
        if (options.TryGetValue("cabinet", out var cabinet) && !string.IsNullOrWhiteSpace(cabinet))
        {
            var actor = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
            if (actor is null) throw new ArgumentException("actor cabinet not found");
            var isMain = string.Equals((string)actor[0]!, "main", StringComparison.OrdinalIgnoreCase);
            if (!isMain && !string.Equals(work[0] as string, cabinet, StringComparison.Ordinal))
                throw new InvalidOperationException("only the current owner or Main may submit this work item");
        }
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status='submitted', owner_cabinet=NULL, lease_until=NULL, result_ref=@result, updated_at=@now WHERE id=@id AND status='running'";
            cmd.Parameters.AddWithValue("@result", resultRef);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", args[0]);
            if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("work item is no longer running");
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE attempt SET ended_at=@now, status='submitted' WHERE work_item_id=@id AND ended_at IS NULL";
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", args[0]);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "work.submitted", JsonSerializer.Serialize(new { id = args[0], result_ref = resultRef }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[0], status = "submitted", result_ref = resultRef });
        return 0;
    }

    private static int WorkAccept(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: work accept <id> [--rationale TEXT]");
        RequireMainActor(connection, options);
        var work = QuerySingle(connection, "SELECT status,result_ref FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (work is null) throw new ArgumentException("work item not found");
        if (!string.Equals(work[0] as string, "submitted", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("only a submitted work item can be accepted");
        if (string.IsNullOrWhiteSpace(work[1] as string)) throw new InvalidOperationException("work item has no result_ref");
        var resolvedResult = ResolveWorkResultRef(connection, Convert.ToString(work[1])!);
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE work_item SET status='done', accepted_at=@now, updated_at=@now WHERE id=@id AND status='submitted'";
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", args[0]);
            if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("work item is no longer submitted");
        }
        LogEvent(connection, "work.accepted", JsonSerializer.Serialize(new { id = args[0], result_ref = work[1], result_kind = resolvedResult.Kind, result_id = resolvedResult.Id, rationale = options.GetValueOrDefault("rationale") }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[0], status = "done", accepted = true, result_ref = work[1], result_kind = resolvedResult.Kind, result_id = resolvedResult.Id });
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
        RequireExplicitActor(connection, options);
        var from = options.GetValueOrDefault("from") ?? throw new ArgumentException("--from is required");
        if (options.TryGetValue("cabinet", out var actorCabinet) && !string.IsNullOrWhiteSpace(actorCabinet) &&
            !string.Equals(actorCabinet, from, StringComparison.Ordinal))
            throw new InvalidOperationException("msg send --from must match --cabinet");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", from)) == 0)
            throw new ArgumentException("sender cabinet not found");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0])) == 0)
            throw new ArgumentException("recipient cabinet not found");
        var id = options.TryGetValue("id", out var supplied) && !string.IsNullOrWhiteSpace(supplied) ? supplied : "m-" + Guid.NewGuid().ToString("N")[..8];
        var localKey = options.GetValueOrDefault("key") ?? id;
        var storedKey = from + "\u001f" + localKey;
        var messageType = options.GetValueOrDefault("type") ?? "message";
        var thread = options.GetValueOrDefault("thread");
        var now = Now();
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO message(id,thread,type,sender,recipient,body,idempotency_key,created_at) VALUES(@id,@thread,@type,@from,@to,@body,@key,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@thread", (object?)thread ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@type", messageType);
        cmd.Parameters.AddWithValue("@from", from);
        cmd.Parameters.AddWithValue("@to", args[0]);
        cmd.Parameters.AddWithValue("@body", args[1]);
        cmd.Parameters.AddWithValue("@key", storedKey);
        cmd.Parameters.AddWithValue("@now", now);
        try { cmd.ExecuteNonQuery(); }
        catch (SqliteException exception) when (exception.SqliteErrorCode == 19)
        {
            transaction.Rollback();
            var existing = QuerySingle(connection,
                "SELECT id,sender,recipient,body,type,COALESCE(thread,'') FROM message WHERE idempotency_key=@stored OR (sender=@from AND instr(idempotency_key, char(31))=0 AND idempotency_key=@local) ORDER BY CASE WHEN idempotency_key=@stored THEN 0 ELSE 1 END LIMIT 1",
                cmd => { cmd.Parameters.AddWithValue("@stored", storedKey); cmd.Parameters.AddWithValue("@from", from); cmd.Parameters.AddWithValue("@local", localKey); });
            if (existing is not null &&
                string.Equals(Convert.ToString(existing[1]), from, StringComparison.Ordinal) &&
                string.Equals(Convert.ToString(existing[2]), args[0], StringComparison.Ordinal) &&
                string.Equals(Convert.ToString(existing[3]), args[1], StringComparison.Ordinal) &&
                string.Equals(Convert.ToString(existing[4]), messageType, StringComparison.Ordinal) &&
                string.Equals(Convert.ToString(existing[5]), thread ?? "", StringComparison.Ordinal))
            {
                WriteJson(new { ok = true, duplicate = true, id = existing[0], from, to = args[0], key = localKey });
                return 0;
            }
            if (existing is not null)
                throw new InvalidOperationException("idempotency key already belongs to a different message from this sender: " + localKey);
            throw new InvalidOperationException("message insert violated a uniqueness constraint: " + exception.Message);
        }
        if (options.TryGetValue("cabinet", out var eventCabinet) && !string.IsNullOrWhiteSpace(eventCabinet))
        {
            CurrentActorKind = "cabinet";
            CurrentActorId = eventCabinet;
        }
        else
        {
            CurrentActorKind = "system";
            CurrentActorId = "system";
        }
        LogEvent(connection, "message.sent", JsonSerializer.Serialize(new { id, from, to = args[0], key = localKey }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, from, to = args[0], body = args[1], thread, type = messageType, key = localKey });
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
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "UPDATE message SET acked_at=@now WHERE id=@id AND recipient=@cab AND acked_at IS NULL";
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.Parameters.AddWithValue("@id", args[0]);
        cmd.Parameters.AddWithValue("@cab", cabinet);
        if (cmd.ExecuteNonQuery() == 0) throw new InvalidOperationException("message not found for recipient or already acked");
        LogEvent(connection, "message.acked", JsonSerializer.Serialize(new { id = args[0], cabinet }), transaction);
        transaction.Commit();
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
            "verify" => ArtifactVerify(connection, args.Skip(1).ToList()),
            "audit" => ArtifactAudit(connection, args.Skip(1).ToList(), options),
            _ => Unknown("artifact " + args[0])
        };
    }

    private static int ArtifactPut(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: artifact put <path> [--kind TYPE]");
        RequireExplicitActor(connection, options);
        var path = Path.GetFullPath(args[0]);
        if (!File.Exists(path)) throw new FileNotFoundException("artifact file not found", path);
        var sha = Sha256FileStreamed(path);
        var artifactSize = new FileInfo(path).Length;
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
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
                    using var input = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 131072, FileOptions.SequentialScan);
                    input.CopyTo(stream, 131072);
                    stream.Flush(flushToDisk: true);
                }
                var copiedSha = Sha256FileStreamed(temp);
                if (!string.Equals(copiedSha, sha, StringComparison.Ordinal))
                    throw new InvalidDataException("artifact file changed while copying to CAS; retry from a stable snapshot");
                TestFailpoint("artifact_after_temp_before_move");
                File.Move(temp, target, overwrite: true);
            }
            finally
            {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }
        TestFailpoint("artifact_after_move_before_commit");
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT OR IGNORE INTO artifact(sha256,size,kind,original_path,created_at) VALUES(@sha,@size,@kind,@path,@now)";
        cmd.Parameters.AddWithValue("@sha", sha);
        cmd.Parameters.AddWithValue("@size", artifactSize);
        cmd.Parameters.AddWithValue("@kind", options.GetValueOrDefault("kind") ?? "file");
        cmd.Parameters.AddWithValue("@path", path);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "artifact.put", JsonSerializer.Serialize(new { sha256 = sha, size = artifactSize }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, sha256 = sha, size = artifactSize, cas_path = target });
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
        RequireArtifactSha(sha);
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var source = Path.Combine(home, "cas", sha);
        if (!File.Exists(source)) throw new FileNotFoundException("artifact not found", source);
        VerifyArtifactHash(source, sha);
        var outPath = options.GetValueOrDefault("out") ?? throw new ArgumentException("--out is required");
        File.Copy(source, Path.GetFullPath(outPath), overwrite: true);
        WriteJson(new { ok = true, sha256 = sha, out_path = Path.GetFullPath(outPath) });
        return 0;
    }

    private static int ArtifactVerify(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: artifact verify <sha256>");
        var sha = args[0];
        RequireArtifactSha(sha);
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var source = Path.Combine(home, "cas", sha);
        var row = QuerySingle(connection, "SELECT sha256,size FROM artifact WHERE sha256=@sha", cmd => cmd.Parameters.AddWithValue("@sha", sha));
        if (row is null) throw new ArgumentException("artifact row not found");
        if (!File.Exists(source)) throw new FileNotFoundException("artifact file not found", source);
        var size = VerifyArtifactHash(source, sha);
        if (size != Convert.ToInt64(row[1])) throw new InvalidDataException("artifact size mismatch");
        WriteJson(new { ok = true, sha256 = sha, size });
        return 0;
    }

    private static void RequireArtifactSha(string sha)
    {
        if (sha.Length != 64 || sha.Any(ch => !Uri.IsHexDigit(ch))) throw new ArgumentException("artifact sha256 must be 64 hex characters");
    }

    private static long VerifyArtifactHash(string path, string expectedSha)
    {
        var actual = Sha256FileStreamed(path);
        if (!string.Equals(actual, expectedSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"artifact hash mismatch: expected {expectedSha}, got {actual}");
        return new FileInfo(path).Length;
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
        RequireExplicitActor(connection, options);
        var summary = options.GetValueOrDefault("summary") ?? throw new ArgumentException("--summary is required");
        RequireNonEmptyText(summary, "--summary");
        var workItem = options.GetValueOrDefault("work-item");
        if (!string.IsNullOrWhiteSpace(workItem))
        {
            var workRow = QuerySingle(connection, "SELECT owner_cabinet,status FROM work_item WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", workItem))
                ?? throw new ArgumentException("work item not found: " + workItem);
            var actorRole = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cab));
            var isMain = actorRole is not null && string.Equals(Convert.ToString(actorRole[0]), "main", StringComparison.OrdinalIgnoreCase);
            if (!isMain && (!string.Equals(Convert.ToString(workRow[1]), "running", StringComparison.Ordinal) || !string.Equals(workRow[0] as string, cab, StringComparison.Ordinal)))
                throw new InvalidOperationException("only the current owner or Main may checkpoint this work item");
        }
        var id = "chk-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO checkpoint(id,cabinet_id,work_item_id,summary,cursor,created_at) VALUES(@id,@cab,@work,@summary,@cursor,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@cab", cab);
        cmd.Parameters.AddWithValue("@work", (object?)options.GetValueOrDefault("work-item") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@summary", summary);
        cmd.Parameters.AddWithValue("@cursor", (object?)options.GetValueOrDefault("cursor") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "checkpoint.added", JsonSerializer.Serialize(new { id, cabinet = cab }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, cabinet = cab, work_item = options.GetValueOrDefault("work-item") });
        return 0;
    }

    private static int EventCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT seq,type,payload,prev_hash,hash,created_at,hash_version,payload_sha256,actor_kind,actor_id,aggregate_kind,aggregate_id,aggregate_revision,correlation_id,causation_id,idempotency_key FROM event ORDER BY seq", null);
        if (args.Count > 0 && args[0].Equals("verify", StringComparison.OrdinalIgnoreCase))
        {
            var invalid = VerifyEventChain(connection);
            WriteJson(new { ok = invalid is null, valid = invalid is null, count = rows.Count, first_invalid = invalid });
            return invalid is null ? 0 : 1;
        }
        if (args.Count > 0 && args[0].Equals("validate", StringComparison.OrdinalIgnoreCase)) return EventValidateCommand(connection);
        if (args.Count > 0 && args[0].Equals("replay", StringComparison.OrdinalIgnoreCase)) return EventReplay(connection);
        if (args.Count > 0 && args[0].Equals("check-projection", StringComparison.OrdinalIgnoreCase)) return EventReplay(connection);
        if (args.Count > 0 && args[0].Equals("rebuild", StringComparison.OrdinalIgnoreCase)) return EventRebuild(connection, args.Skip(1).ToList(), options);
        if (args.Count > 0 && !args[0].Equals("list", StringComparison.OrdinalIgnoreCase)) return Unknown("event " + args[0]);
        var after = long.TryParse(options.GetValueOrDefault("after"), out var parsedAfter) ? parsedAfter : 0;
        var limit = int.TryParse(options.GetValueOrDefault("limit"), out var parsedLimit) && parsedLimit > 0 ? parsedLimit : int.MaxValue;
        var typeFilter = options.GetValueOrDefault("type");
        var visibleRows = rows.Where(r => Convert.ToInt64(r[0]) > after &&
            (string.IsNullOrWhiteSpace(typeFilter) || string.Equals(Convert.ToString(r[1]), typeFilter, StringComparison.OrdinalIgnoreCase))).Take(limit);
        WriteJson(visibleRows.Select(r => new { seq = r[0], type = r[1], payload = r[2], prev_hash = r[3], hash = r[4], created_at = r[5], hash_version = r[6], actor_kind = r[8], actor_id = r[9], aggregate_kind = r[10], aggregate_id = r[11], aggregate_revision = r[12] }).ToList());
        return 0;
    }

    private static SqliteTransaction BeginWrite(SqliteConnection connection)
        => connection.BeginTransaction(System.Data.IsolationLevel.Serializable, deferred: false);

    private static void LogEvent(SqliteConnection connection, string type, string payload, SqliteTransaction? transaction = null)
    {
        if (transaction is null)
        {
            using var own = BeginWrite(connection);
            LogEventCore(connection, own, type, payload);
            own.Commit();
            return;
        }
        LogEventCore(connection, transaction, type, payload);
    }

    private static void LogEventCore(SqliteConnection connection, SqliteTransaction transaction, string type, string payload)
    {
        string prevHash;
        using (var prevCmd = connection.CreateCommand())
        {
            prevCmd.Transaction = transaction;
            prevCmd.CommandText = "SELECT hash FROM event ORDER BY seq DESC LIMIT 1";
            prevHash = prevCmd.ExecuteScalar() as string ?? "";
        }
        var now = Now();
        var aggregate = EventAggregate(connection, transaction, type, payload);
        var hash = EventHashV2(prevHash, type, payload, now, CurrentActorKind, CurrentActorId, aggregate.Kind, aggregate.Id,
            aggregate.Revision, null, null, null);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO event(type,payload,prev_hash,hash,created_at,hash_version,payload_sha256,actor_kind,actor_id,aggregate_kind,aggregate_id,aggregate_revision) VALUES(@type,@payload,@prev,@hash,@now,2,@payloadSha,@actorKind,@actorId,@aggregateKind,@aggregateId,@aggregateRevision)";
        cmd.Parameters.AddWithValue("@type", type);
        cmd.Parameters.AddWithValue("@payload", payload);
        cmd.Parameters.AddWithValue("@prev", prevHash);
        cmd.Parameters.AddWithValue("@hash", hash);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.Parameters.AddWithValue("@payloadSha", Sha256(payload));
        cmd.Parameters.AddWithValue("@actorKind", (object?)CurrentActorKind ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@actorId", (object?)CurrentActorId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@aggregateKind", (object?)aggregate.Kind ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@aggregateId", (object?)aggregate.Id ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@aggregateRevision", (object?)aggregate.Revision ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }

    private static int AdapterCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var rows = QueryAll(connection, "SELECT id,name,transports_json,status,version,notes,created_at,updated_at FROM harness_profile ORDER BY created_at", null);
            WriteJson(rows.Select(r => new { id = r[0], name = r[1], transports = r[2], status = r[3], version = r[4], notes = r[5], created_at = r[6], updated_at = r[7] }).ToList());
            return 0;
        }
        if (args[0].Equals("show", StringComparison.OrdinalIgnoreCase))
        {
            if (args.Count != 2) throw new ArgumentException("usage: adapter show <id>");
            var row = QuerySingle(connection, "SELECT id,name,transports_json,status,version,notes,created_at,updated_at FROM harness_profile WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[1]));
            if (row is null) throw new ArgumentException("harness profile not found");
            WriteJson(new { id = row[0], name = row[1], transports = row[2], status = row[3], version = row[4], notes = row[5], created_at = row[6], updated_at = row[7] });
            return 0;
        }
        if (!args[0].Equals("add", StringComparison.OrdinalIgnoreCase)) return Unknown("adapter " + args[0]);
        if (args.Count != 2) throw new ArgumentException("usage: adapter add <name> [--id ID] [--transports mcp,cli,acp,api] [--status candidate] [--version VERSION] [--notes TEXT]");
        RequireExplicitActor(connection, options);
        var id = options.GetValueOrDefault("id") ?? "h-" + Guid.NewGuid().ToString("N")[..8];
        var transports = (options.GetValueOrDefault("transports") ?? "mcp,cli").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var now = Now();
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO harness_profile(id,name,transports_json,status,version,notes,created_at,updated_at) VALUES(@id,@name,@transports,@status,@version,@notes,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@name", args[1]);
        cmd.Parameters.AddWithValue("@transports", JsonSerializer.Serialize(transports));
        cmd.Parameters.AddWithValue("@status", options.GetValueOrDefault("status") ?? "candidate");
        cmd.Parameters.AddWithValue("@version", (object?)options.GetValueOrDefault("version") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@notes", (object?)options.GetValueOrDefault("notes") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "adapter.added", JsonSerializer.Serialize(new { id, name = args[1], transports }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, name = args[1], transports, status = options.GetValueOrDefault("status") ?? "candidate" });
        return 0;
    }

    private static int MathCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("math");
        return args[0].ToLowerInvariant() switch
        {
            "add" => MathAdd(connection, args.Skip(1).ToList(), options),
            "list" => MathList(connection, options),
            "show" => MathShow(connection, args.Skip(1).ToList()),
            "link" => MathLink(connection, args.Skip(1).ToList(), options),
            "edges" => MathEdges(connection),
            "import-kg" => MathImportKg(connection, args.Skip(1).ToList(), options),
            "validate" => MathValidate(connection),
            "concept" => MathConceptCommand(connection, args.Skip(1).ToList(), options),
            "assertion" => MathAssertionCommand(connection, args.Skip(1).ToList(), options),
            "definition" => MathDefinitionCommand(connection, args.Skip(1).ToList(), options),
            "edge" => MathEdgeCommand(connection, args.Skip(1).ToList(), options),
            "formalization" => MathFormalizationCommand(connection, args.Skip(1).ToList(), options),
            "waiver" => MathWaiverCommand(connection, args.Skip(1).ToList(), options),
            "proof" => MathProofCommand(connection, args.Skip(1).ToList(), options),
                "accept" => MathV1Accept(connection, args.Skip(1).ToList(), options),
                "revoke" => MathV1Revoke(connection, args.Skip(1).ToList(), options),
                "v1" => MathV1Query(connection, args.Skip(1).ToList(), options),
            _ => Unknown("math " + args[0])
        };
    }

    private static int MathAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: math add <kind> <canonical_text> [--id ID] [--lifecycle imported_unverified]");
        RequireRoleActor(connection, options, "mathematician");
        RequireNonEmptyText(args[1], "canonical_text");
        var kind = args[0].ToLowerInvariant();
        if (kind is not ("definition" or "formula" or "claim" or "assumption" or "counterexample" or "proof" or "question"))
            throw new ArgumentException("kind must be definition|formula|claim|assumption|counterexample|proof|question");
        var lifecycle = options.GetValueOrDefault("lifecycle") ?? "imported_unverified";
        if (lifecycle is not ("candidate" or "imported_unverified" or "active" or "quarantined" or "superseded" or "orphan"))
            throw new ArgumentException("invalid lifecycle status");
        var formal = options.GetValueOrDefault("formal") ?? "none";
        if (formal is not ("none" or "stated"))
            throw new ArgumentException("math add can only set formal to none|stated; lean_checked requires a verified proof");
        var computational = options.GetValueOrDefault("computational") ?? "untested";
        if (computational is not ("untested" or "reproduced" or "failed" or "unknown"))
            throw new ArgumentException("invalid computational status");
        var empirical = options.GetValueOrDefault("empirical") ?? "none";
        if (empirical is not ("none" or "supported" or "bounded" or "refuted"))
            throw new ArgumentException("invalid empirical status");
        var literature = options.GetValueOrDefault("literature") ?? "unlinked";
        if (literature is not ("unlinked" or "extracted" or "inspected"))
            throw new ArgumentException("invalid literature status");
        var dataJson = options.GetValueOrDefault("data") ?? "{}";
        var provenanceJson = options.GetValueOrDefault("provenance") ?? "{}";
        try { using var dataDoc = JsonDocument.Parse(dataJson); } catch (JsonException) { throw new ArgumentException("--data must be valid JSON"); }
        try { using var provenanceDoc = JsonDocument.Parse(provenanceJson); } catch (JsonException) { throw new ArgumentException("--provenance must be valid JSON"); }
        var id = options.GetValueOrDefault("id") ?? "m-" + Guid.NewGuid().ToString("N")[..8];
        var now = Now();
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO math_node(id,kind,canonical_text,data_json,provenance_json,lifecycle,formal_status,computational_status,empirical_status,literature_status,created_at,updated_at) VALUES(@id,@kind,@text,@data,@prov,@lifecycle,@formal,@comp,@emp,@lit,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@kind", kind);
        cmd.Parameters.AddWithValue("@text", args[1]);
        cmd.Parameters.AddWithValue("@data", dataJson);
        cmd.Parameters.AddWithValue("@prov", provenanceJson);
        cmd.Parameters.AddWithValue("@lifecycle", lifecycle);
        cmd.Parameters.AddWithValue("@formal", formal);
        cmd.Parameters.AddWithValue("@comp", computational);
        cmd.Parameters.AddWithValue("@emp", empirical);
        cmd.Parameters.AddWithValue("@lit", literature);
        cmd.Parameters.AddWithValue("@now", now);
        cmd.ExecuteNonQuery();
        LogEvent(connection, "math.added", JsonSerializer.Serialize(new { id, kind }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, kind, lifecycle });
        return 0;
    }

    private static int MathList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var kind = options.GetValueOrDefault("kind");
        var lifecycle = options.GetValueOrDefault("lifecycle");
        var rows = QueryAll(connection,
            "SELECT id,kind,canonical_text,lifecycle,formal_status,computational_status,empirical_status,literature_status FROM math_node WHERE (@kind IS NULL OR kind=@kind) AND (@lifecycle IS NULL OR lifecycle=@lifecycle) ORDER BY created_at",
            cmd => { cmd.Parameters.AddWithValue("@kind", (object?)kind ?? DBNull.Value); cmd.Parameters.AddWithValue("@lifecycle", (object?)lifecycle ?? DBNull.Value); });
        WriteJson(rows.Select(r => new { id = r[0], kind = r[1], canonical_text = r[2], lifecycle = r[3], formal_status = r[4], computational_status = r[5], empirical_status = r[6], literature_status = r[7] }).ToList());
        return 0;
    }

    private static int MathShow(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: math show <id>");
        var row = QuerySingle(connection, "SELECT id,kind,canonical_text,data_json,provenance_json,lifecycle,formal_status,computational_status,empirical_status,literature_status,created_at,updated_at FROM math_node WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (row is null) throw new ArgumentException("math object not found");
        WriteJson(new { id = row[0], kind = row[1], canonical_text = row[2], data_json = row[3], provenance_json = row[4], lifecycle = row[5], formal_status = row[6], computational_status = row[7], empirical_status = row[8], literature_status = row[9], created_at = row[10], updated_at = row[11] });
        return 0;
    }

    private static int MathLink(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 3) throw new ArgumentException("usage: math link <src> <rel> <dst> [--status candidate] [--rationale TEXT]");
        RequireRoleActor(connection, options, "mathematician");
        var rel = args[1].ToLowerInvariant();
        if (rel is not ("uses" or "depends_on" or "qualifies" or "supports" or "refutes" or "equivalent_to" or "supersedes" or "measured_by"))
            throw new ArgumentException("unknown math relation");
        if (string.Equals(args[0], args[2], StringComparison.Ordinal)) throw new ArgumentException("math edge cannot be a self-edge");
        if (Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0])) == 0 ||
            Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[2])) == 0)
            throw new ArgumentException("source or target math object not found");
        var status = options.GetValueOrDefault("status") ?? "candidate";
        if (status is not ("candidate" or "accepted" or "rejected" or "superseded")) throw new ArgumentException("invalid math edge status");
        var rationale = options.GetValueOrDefault("rationale");
        var provenance = options.GetValueOrDefault("provenance") ?? "{}";
        try { using var provenanceDoc = JsonDocument.Parse(provenance); } catch (JsonException) { throw new ArgumentException("--provenance must be valid JSON"); }
        if (status == "accepted" && (string.IsNullOrWhiteSpace(rationale) || provenance is "{}" or "null")) 
            throw new ArgumentException("accepted math edge requires --rationale and non-empty --provenance");
        var id = "e-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO math_edge(id,src_id,dst_id,rel,status,provenance_json,rationale,created_at) VALUES(@id,@src,@dst,@rel,@status,@prov,@rationale,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@src", args[0]);
        cmd.Parameters.AddWithValue("@dst", args[2]);
        cmd.Parameters.AddWithValue("@rel", rel);
        cmd.Parameters.AddWithValue("@status", status);
        cmd.Parameters.AddWithValue("@prov", provenance);
        cmd.Parameters.AddWithValue("@rationale", (object?)rationale ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        try { cmd.ExecuteNonQuery(); }
        catch (SqliteException exception) when (exception.SqliteErrorCode == 19) { throw new InvalidOperationException("math edge already exists"); }
        LogEvent(connection, "math.linked", JsonSerializer.Serialize(new { id, src = args[0], rel, dst = args[2] }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, src_id = args[0], rel, dst_id = args[2], status });
        return 0;
    }

    private static int MathEdges(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT id,src_id,dst_id,rel,status,rationale,created_at FROM math_edge ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { id = r[0], src_id = r[1], dst_id = r[2], rel = r[3], status = r[4], rationale = r[5], created_at = r[6] }).ToList());
        return 0;
    }

    private static int MathImportKg(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: math import-kg <kg-dir> [--dry-run] [--limit N] [--batch NAME]");
        RequireExplicitActor(connection, options);
        if (!options.ContainsKey("db")) throw new ArgumentException("--db is required for import commands; the default main DB is protected from bulk imports");
        var targetDb = Path.GetFullPath(connection.DataSource ?? DefaultDbPath());
        if (!options.ContainsKey("dry-run") && string.Equals(targetDb, Path.GetFullPath(DefaultDbPath()), StringComparison.OrdinalIgnoreCase) && !options.ContainsKey("allow-main-db"))
            throw new InvalidOperationException("bulk import into the main Workbench DB is refused; use a temporary/separate DB (or explicit --allow-main-db only with owner approval)");
        var dir = Path.GetFullPath(args[0]);
        if (!Directory.Exists(dir)) throw new DirectoryNotFoundException("kg directory not found: " + dir);
        var dryRun = IsTruthyOption(options, "dry-run");
        var limit = int.TryParse(options.GetValueOrDefault("limit"), out var parsed) ? parsed : int.MaxValue;
        var batch = options.GetValueOrDefault("batch") ?? "kg-import-v0";
        var sourceCommit = options.GetValueOrDefault("commit") ?? "unpinned";
        var records = new List<(string File, int Line, JsonElement Root, string Kind)>();
        foreach (var fileName in new[] { "definitions.jsonl", "claims.jsonl" })
        {
            var path = Path.Combine(dir, fileName);
            if (!File.Exists(path)) continue;
            var lineNo = 0;
            foreach (var line in File.ReadLines(path))
            {
                lineNo++;
                if (string.IsNullOrWhiteSpace(line)) continue;
                if (records.Count >= limit) break;
                using var document = JsonDocument.Parse(line);
                var root = document.RootElement.Clone();
                var kind = fileName.StartsWith("definitions", StringComparison.OrdinalIgnoreCase) ? "definition" : "claim";
                records.Add((fileName, lineNo, root, kind));
            }
        }
        if (dryRun)
        {
            WriteJson(new { ok = true, dry_run = true, candidates = records.Count, source = dir });
            return 0;
        }
        var insertedNodes = 0;
        var skippedNodes = 0;
        var insertedEdges = 0;
        var relationCandidates = new List<(string SourceId, JsonElement Relation)>();
        using var transaction = BeginWrite(connection);
        foreach (var (file, lineNo, root, kind) in records)
        {
            var legacyId = root.TryGetProperty("id", out var idElement) ? idElement.GetString() : null;
            var text = root.TryGetProperty("text", out var textElement) ? textElement.GetString() : null;
            if (string.IsNullOrWhiteSpace(legacyId) || string.IsNullOrWhiteSpace(text)) { skippedNodes++; continue; }
            var nodeId = "kg-" + legacyId;
            if (Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", nodeId)) != 0) { skippedNodes++; continue; }
            var filePath = Path.Combine(dir, file);
            var fileSha = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(filePath))).ToLowerInvariant();
            var data = new Dictionary<string, object?>
            {
                ["legacy_id"] = legacyId,
                ["legacy_kind"] = root.TryGetProperty("kind", out var legacyKind) ? legacyKind.GetString() : kind,
                ["legacy_epistemic"] = root.TryGetProperty("epistemic", out var epistemic) ? epistemic.GetString() : null,
                ["legacy_provenance"] = root.TryGetProperty("provenance", out var provenance) ? provenance.GetString() : null,
                ["legacy_context"] = root.TryGetProperty("context", out var context) ? context : (object?)null,
                ["legacy_evidence"] = root.TryGetProperty("evidence", out var evidence) ? evidence : (object?)null,
                ["legacy_relations"] = root.TryGetProperty("relations", out var relations) ? relations : (object?)null,
                ["legacy_lines"] = root.TryGetProperty("lines", out var lines) ? lines : (object?)null
            };
            var provenanceObject = new
            {
                legacy_id = legacyId,
                source_file = file,
                source_line = lineNo,
                source_commit = sourceCommit,
                source_sha256 = fileSha,
                batch,
                extractor_version = "kg-jsonl-v0"
            };
            using var cmd = connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_node(id,kind,canonical_text,data_json,provenance_json,lifecycle,formal_status,computational_status,empirical_status,literature_status,created_at,updated_at) VALUES(@id,@kind,@text,@data,@prov,'imported_unverified','none','untested','none','unlinked',@now,@now)";
            cmd.Parameters.AddWithValue("@id", nodeId);
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@text", text);
            cmd.Parameters.AddWithValue("@data", JsonSerializer.Serialize(data, JsonOptions));
            cmd.Parameters.AddWithValue("@prov", JsonSerializer.Serialize(provenanceObject, JsonOptions));
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
            insertedNodes++;
            if (root.TryGetProperty("relations", out var rels) && rels.ValueKind == JsonValueKind.Array)
                foreach (var relation in rels.EnumerateArray()) relationCandidates.Add((nodeId, relation.Clone()));
        }
        foreach (var (sourceId, relation) in relationCandidates)
        {
            var legacyRel = relation.TryGetProperty("type", out var typeElement) ? typeElement.GetString() : null;
            var targetLegacy = relation.TryGetProperty("target", out var targetElement) ? targetElement.GetString() : null;
            if (string.IsNullOrWhiteSpace(legacyRel) || string.IsNullOrWhiteSpace(targetLegacy)) continue;
            var rel = legacyRel.ToLowerInvariant() switch
            {
                "extends" => "depends_on",
                "qualifies" => "qualifies",
                "contradicts" => "refutes",
                "equivalent_to" => "equivalent_to",
                "uses" => "uses",
                "depends_on" => "depends_on",
                "supports" => "supports",
                _ => null
            };
            if (rel is null) continue;
            var targetId = "kg-" + targetLegacy;
            if (Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE id=@id", cmd => { cmd.Transaction = transaction; cmd.Parameters.AddWithValue("@id", targetId); }) == 0) continue;
            var edgeId = "kg-e-" + Guid.NewGuid().ToString("N")[..8];
            using var cmd = connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT OR IGNORE INTO math_edge(id,src_id,dst_id,rel,status,provenance_json,rationale,created_at) VALUES(@id,@src,@dst,@rel,'candidate',@prov,@rationale,@now)";
            cmd.Parameters.AddWithValue("@id", edgeId);
            cmd.Parameters.AddWithValue("@src", sourceId);
            cmd.Parameters.AddWithValue("@dst", targetId);
            cmd.Parameters.AddWithValue("@rel", rel);
            cmd.Parameters.AddWithValue("@prov", JsonSerializer.Serialize(new { legacy_relation = legacyRel, batch, source_commit = sourceCommit }, JsonOptions));
            cmd.Parameters.AddWithValue("@rationale", "legacy relation mapped to candidate; requires review");
            cmd.Parameters.AddWithValue("@now", Now());
            if (cmd.ExecuteNonQuery() > 0) insertedEdges++;
        }
        LogEvent(connection, "math.kg_imported", JsonSerializer.Serialize(new { nodes = insertedNodes, edges = insertedEdges, skipped = skippedNodes, batch }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, dry_run = false, candidates = records.Count, inserted_nodes = insertedNodes, skipped_nodes = skippedNodes, inserted_edges = insertedEdges, batch });
        return 0;
    }

    private static int MathValidate(SqliteConnection connection)
    {
        var dangling = Scalar(connection, "SELECT COUNT(*) FROM math_edge e LEFT JOIN math_node a ON a.id=e.src_id LEFT JOIN math_node b ON b.id=e.dst_id WHERE a.id IS NULL OR b.id IS NULL");
        var nodes = Scalar(connection, "SELECT COUNT(*) FROM math_node");
        var edges = Scalar(connection, "SELECT COUNT(*) FROM math_edge");
        var importedWithFormal = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE lifecycle='imported_unverified' AND formal_status <> 'none'");
        var acceptedWithoutProvenance = Scalar(connection, "SELECT COUNT(*) FROM math_edge WHERE status='accepted' AND (rationale IS NULL OR trim(rationale)='' OR provenance_json IS NULL OR trim(provenance_json) IN ('','{}'))");
        var invalidRelations = Scalar(connection, "SELECT COUNT(*) FROM math_edge WHERE rel NOT IN ('uses','depends_on','qualifies','supports','refutes','equivalent_to','supersedes','measured_by')");
        var selfEdges = Scalar(connection, "SELECT COUNT(*) FROM math_edge WHERE src_id=dst_id");
        var invalidLifecycle = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE lifecycle NOT IN ('candidate','imported_unverified','active','quarantined','superseded','orphan')");
        var invalidKind = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE kind NOT IN ('definition','formula','claim','assumption','counterexample','proof','question')");
        var invalidFormal = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE formal_status NOT IN ('none','stated','lean_checked','lean_failed')");
        var invalidComputational = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE computational_status NOT IN ('untested','reproduced','failed','unknown')");
        var invalidEmpirical = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE empirical_status NOT IN ('none','supported','bounded','refuted')");
        var invalidLiterature = Scalar(connection, "SELECT COUNT(*) FROM math_node WHERE literature_status NOT IN ('unlinked','extracted','inspected')");
        var invalidEdgeStatus = Scalar(connection, "SELECT COUNT(*) FROM math_edge WHERE status NOT IN ('candidate','accepted','rejected','superseded')");
        var ok = dangling == 0 && importedWithFormal == 0 && acceptedWithoutProvenance == 0 && invalidRelations == 0 && selfEdges == 0 && invalidLifecycle == 0
            && invalidKind == 0 && invalidFormal == 0 && invalidComputational == 0 && invalidEmpirical == 0 && invalidLiterature == 0 && invalidEdgeStatus == 0;
        WriteJson(new { ok, nodes, edges, dangling_edges = dangling, imported_nodes_with_formal_status = importedWithFormal, accepted_edges_without_provenance = acceptedWithoutProvenance, invalid_relations = invalidRelations, self_edges = selfEdges, invalid_lifecycle = invalidLifecycle, invalid_kind = invalidKind, invalid_formal = invalidFormal, invalid_computational = invalidComputational, invalid_empirical = invalidEmpirical, invalid_literature = invalidLiterature, invalid_edge_status = invalidEdgeStatus });
        return ok ? 0 : 1;
    }

    private static int LiteratureCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("lit");
        if (args[0].Equals("validate", StringComparison.OrdinalIgnoreCase)) return LiteratureValidate(connection);
        if (args[0].Equals("work", StringComparison.OrdinalIgnoreCase))
        {
            if (args.Count >= 2 && args[1].Equals("list", StringComparison.OrdinalIgnoreCase))
            {
                var rows = QueryAll(connection, "SELECT work_id,title,type,year,canonical_locator,duplicate_of,legacy,created_at FROM publication_work ORDER BY created_at", null);
                WriteJson(rows.Select(r => new { work_id = r[0], title = r[1], type = r[2], year = r[3], canonical_locator = r[4], duplicate_of = r[5], legacy = r[6], created_at = r[7] }).ToList());
                return 0;
            }
            if (args.Count >= 2 && args[1].Equals("add", StringComparison.OrdinalIgnoreCase))
            {
                if (args.Count != 3) throw new ArgumentException("usage: lit work add <title> [--id ID] [--type article] [--year YEAR] [--doi DOI] [--locator LOCATOR]");
                RequireRoleActor(connection, options, "literature");
                RequireNonEmptyText(args[2], "title");
                var id = options.GetValueOrDefault("id") ?? "w-" + Guid.NewGuid().ToString("N")[..8];
                var now = Now();
                using var transaction = BeginWrite(connection);
                using var cmd = connection.CreateCommand();
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO publication_work(work_id,title,type,year,canonical_locator,duplicate_of,legacy,created_at) VALUES(@id,@title,@type,@year,@loc,@dup,@legacy,@now)";
                cmd.Parameters.AddWithValue("@id", id);
                cmd.Parameters.AddWithValue("@title", args[2]);
                cmd.Parameters.AddWithValue("@type", options.GetValueOrDefault("type") ?? "article");
                cmd.Parameters.AddWithValue("@year", int.TryParse(options.GetValueOrDefault("year"), out var year) ? year : (object)DBNull.Value);
                cmd.Parameters.AddWithValue("@loc", (object?)options.GetValueOrDefault("locator") ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@dup", (object?)options.GetValueOrDefault("duplicate-of") ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@legacy", (object?)options.GetValueOrDefault("legacy") ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@now", now);
                cmd.ExecuteNonQuery();
                if (options.TryGetValue("doi", out var doi) && !string.IsNullOrWhiteSpace(doi))
                {
                    using var vcmd = connection.CreateCommand();
                    vcmd.Transaction = transaction;
                    vcmd.CommandText = "INSERT INTO publication_work_version(version_id,work_id,doi,version,date) VALUES(@vid,@work,@doi,'1',@now)";
                    vcmd.Parameters.AddWithValue("@vid", id + "-v1");
                    vcmd.Parameters.AddWithValue("@work", id);
                    vcmd.Parameters.AddWithValue("@doi", doi);
                    vcmd.Parameters.AddWithValue("@now", now);
                    vcmd.ExecuteNonQuery();
                }
                LogEvent(connection, "lit.work.added", JsonSerializer.Serialize(new { id, title = args[2] }), transaction);
                transaction.Commit();
                WriteJson(new { ok = true, work_id = id, title = args[2], type = options.GetValueOrDefault("type") ?? "article" });
                return 0;
            }
            return Unknown("lit work");
        }
        if (args[0].Equals("stance", StringComparison.OrdinalIgnoreCase))
        {
            if (args.Count >= 2 && args[1].Equals("list", StringComparison.OrdinalIgnoreCase))
            {
                var rows = QueryAll(connection, "SELECT id,work_id,evidence_passage_id,target_kind,target_id,rel,decision_delta,status,created_at FROM stance_edge ORDER BY created_at", null);
                WriteJson(rows.Select(r => new { id = r[0], work_id = r[1], evidence_passage_id = r[2], target_kind = r[3], target_id = r[4], rel = r[5], decision_delta = r[6], status = r[7], created_at = r[8] }).ToList());
                return 0;
            }
            if (args.Count >= 2 && args[1].Equals("add", StringComparison.OrdinalIgnoreCase))
            {
                if (args.Count != 7) throw new ArgumentException("usage: lit stance add <work-id> <target-kind> <target-id> <rel> <decision-delta> --quote TEXT --locator TEXT");
                RequireRoleActor(connection, options, "literature");
                var work = args[2];
                if (Scalar(connection, "SELECT COUNT(*) FROM publication_work WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", work)) == 0) throw new ArgumentException("work not found");
                var rel = args[5].ToLowerInvariant();
                if (rel is not ("supports" or "refutes" or "uses" or "defines" or "mentions")) throw new ArgumentException("invalid stance relation");
                var quote = options.GetValueOrDefault("quote") ?? "";
                var locator = options.GetValueOrDefault("locator") ?? "";
                if (quote.Length == 0 || locator.Length == 0) throw new ArgumentException("--quote and --locator are required");
                var passageId = "ev-" + Guid.NewGuid().ToString("N")[..8];
                using var transaction = BeginWrite(connection);
                using (var pcmd = connection.CreateCommand())
                {
                    pcmd.Transaction = transaction;
                    pcmd.CommandText = "INSERT INTO evidence_passage(id,work_id,locator,quote,quote_sha256,access_level) VALUES(@id,@work,@loc,@quote,@sha,'excerpt')";
                    pcmd.Parameters.AddWithValue("@id", passageId);
                    pcmd.Parameters.AddWithValue("@work", work);
                    pcmd.Parameters.AddWithValue("@loc", locator);
                    pcmd.Parameters.AddWithValue("@quote", quote);
                    pcmd.Parameters.AddWithValue("@sha", Sha256(quote));
                    pcmd.ExecuteNonQuery();
                }
                var edgeId = "st-" + Guid.NewGuid().ToString("N")[..8];
                using var cmd = connection.CreateCommand();
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO stance_edge(id,work_id,evidence_passage_id,target_kind,target_id,rel,decision_delta,status,provenance_json,created_at) VALUES(@id,@work,@passage,@tk,@tid,@rel,@delta,@status,'{}',@now)";
                cmd.Parameters.AddWithValue("@id", edgeId);
                cmd.Parameters.AddWithValue("@work", work);
                cmd.Parameters.AddWithValue("@passage", passageId);
                cmd.Parameters.AddWithValue("@tk", args[3]);
                cmd.Parameters.AddWithValue("@tid", args[4]);
                cmd.Parameters.AddWithValue("@rel", rel);
                cmd.Parameters.AddWithValue("@delta", args[6]);
                cmd.Parameters.AddWithValue("@status", options.GetValueOrDefault("status") ?? "candidate");
                cmd.Parameters.AddWithValue("@now", Now());
                cmd.ExecuteNonQuery();
                LogEvent(connection, "lit.stance.added", JsonSerializer.Serialize(new { id = edgeId, work, rel }), transaction);
                transaction.Commit();
                WriteJson(new { ok = true, id = edgeId, work_id = work, evidence_passage_id = passageId, rel, status = options.GetValueOrDefault("status") ?? "candidate" });
                return 0;
            }
            return Unknown("lit stance");
        }
        return Unknown("lit " + args[0]);
    }

    private static int LiteratureValidate(SqliteConnection connection)
    {
        var danglingStance = Scalar(connection, "SELECT COUNT(*) FROM stance_edge s LEFT JOIN publication_work w ON w.work_id=s.work_id LEFT JOIN evidence_passage e ON e.id=s.evidence_passage_id WHERE w.work_id IS NULL OR (s.evidence_passage_id IS NOT NULL AND e.id IS NULL)");
        var badQuote = QueryAll(connection, "SELECT quote_sha256, quote FROM evidence_passage", null)
            .Count(r => !string.Equals((string)r[0]!, Sha256((string)r[1]!), StringComparison.OrdinalIgnoreCase));
        var acceptedWithoutEvidence = Scalar(connection, "SELECT COUNT(*) FROM stance_edge WHERE status='accepted' AND (evidence_passage_id IS NULL OR decision_delta IS NULL OR trim(decision_delta)='')");
        var invalidStatus = Scalar(connection, "SELECT COUNT(*) FROM stance_edge WHERE status NOT IN ('candidate','verified','rejected','accepted')");
        var ok = danglingStance == 0 && badQuote == 0 && acceptedWithoutEvidence == 0 && invalidStatus == 0;
        WriteJson(new { ok, dangling_stance = danglingStance, bad_quote_hash = badQuote, accepted_stance_without_evidence = acceptedWithoutEvidence, invalid_status = invalidStatus });
        return ok ? 0 : 1;
    }

    private static int ResourceCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var rows = QueryAll(connection, "SELECT id,kind,model,memory,availability,cost_rate,notes,created_at FROM resource_profile ORDER BY created_at", null);
            WriteJson(rows.Select(r => new { id = r[0], kind = r[1], model = r[2], memory = r[3], availability = r[4], cost_rate = r[5], notes = r[6], created_at = r[7] }).ToList());
            return 0;
        }
        if (!args[0].Equals("add", StringComparison.OrdinalIgnoreCase)) return Unknown("resource " + args[0]);
        if (args.Count != 2) throw new ArgumentException("usage: resource add <id> --kind cpu|gpu --model MODEL [--memory TEXT] [--availability available] [--cost-rate TEXT] [--notes TEXT]");
        RequireRoleActor(connection, options, "lab");
        var kind = (options.GetValueOrDefault("kind") ?? throw new ArgumentException("--kind is required")).ToLowerInvariant();
        if (kind is not ("cpu" or "gpu")) throw new ArgumentException("--kind must be cpu|gpu");
        var availability = (options.GetValueOrDefault("availability") ?? "available").ToLowerInvariant();
        if (availability is not ("available" or "unavailable")) throw new ArgumentException("--availability must be available|unavailable");
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO resource_profile(id,kind,model,memory,availability,cost_rate,notes,created_at) VALUES(@id,@kind,@model,@memory,@availability,@cost,@notes,@now)";
        cmd.Parameters.AddWithValue("@id", args[1]);
        cmd.Parameters.AddWithValue("@kind", kind);
        cmd.Parameters.AddWithValue("@model", RequireNonEmptyText(options.GetValueOrDefault("model"), "--model"));
        cmd.Parameters.AddWithValue("@memory", (object?)options.GetValueOrDefault("memory") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@availability", availability);
        cmd.Parameters.AddWithValue("@cost", (object?)options.GetValueOrDefault("cost-rate") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@notes", (object?)options.GetValueOrDefault("notes") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "resource.added", JsonSerializer.Serialize(new { id = args[1], kind }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id = args[1], kind, model = options.GetValueOrDefault("model"), availability = options.GetValueOrDefault("availability") ?? "available" });
        return 0;
    }

    private static int ExperimentCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("experiment");
        return args[0].ToLowerInvariant() switch
        {
            "add" => ExperimentAdd(connection, args.Skip(1).ToList(), options),
            "list" => ExperimentList(connection),
            "show" => ExperimentShow(connection, args.Skip(1).ToList()),
            "plan" => ExperimentPlan(connection, args.Skip(1).ToList(), options),
            "optimize" => ExperimentOptimize(connection, args.Skip(1).ToList(), options),
            "start" => ExperimentStart(connection, args.Skip(1).ToList(), options),
            "run" => ExperimentRun(connection, args.Skip(1).ToList(), options),
            "finish" => ExperimentFinish(connection, args.Skip(1).ToList(), options),
            "reconcile" => ExperimentReconcile(connection, args.Skip(1).ToList(), options),
            "plans" => ExperimentPlans(connection),
            "runs" => ExperimentRuns(connection),
            "validate" => ExperimentValidate(connection),
            _ => Unknown("experiment " + args[0])
        };
    }

    private static int ExperimentAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment add <title> --requester CABINET --size small|big [--id ID] [--protocol VERSION] [--workload TEXT] [--budget TEXT] [--expected-runtime TEXT] [--expected-cost TEXT] [--success-criteria TEXT]");
        RequireRoleActor(connection, options, "lab");
        RequireNonEmptyText(args[0], "title");
        var requester = RequireNonEmptyText(options.GetValueOrDefault("requester"), "--requester");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", requester)) == 0)
            throw new ArgumentException("requester cabinet not found: " + requester);
        var size = (options.GetValueOrDefault("size") ?? "small").ToLowerInvariant();
        if (size is not ("small" or "big")) throw new ArgumentException("--size must be small|big");
        var id = options.GetValueOrDefault("id") ?? "x-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO experiment_spec(id,title,requester,protocol_version,workload,size,budget,expected_runtime,expected_cost,success_criteria,created_at,updated_at) VALUES(@id,@title,@req,@proto,@workload,@size,@budget,@ert,@ec,@crit,@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@title", args[0]);
        cmd.Parameters.AddWithValue("@req", requester);
        cmd.Parameters.AddWithValue("@proto", options.GetValueOrDefault("protocol") ?? "v1");
        cmd.Parameters.AddWithValue("@workload", (object?)options.GetValueOrDefault("workload") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@size", size);
        cmd.Parameters.AddWithValue("@budget", (object?)options.GetValueOrDefault("budget") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ert", (object?)options.GetValueOrDefault("expected-runtime") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ec", (object?)options.GetValueOrDefault("expected-cost") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@crit", (object?)options.GetValueOrDefault("success-criteria") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "experiment.added", JsonSerializer.Serialize(new { id, size }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, title = args[0], size, requester });
        return 0;
    }

    private static int ExperimentList(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT id,title,requester,protocol_version,size,workload,budget,created_at FROM experiment_spec ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { id = r[0], title = r[1], requester = r[2], protocol_version = r[3], size = r[4], workload = r[5], budget = r[6], created_at = r[7] }).ToList());
        return 0;
    }

    private static int ExperimentShow(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment show <id>");
        var row = QuerySingle(connection, "SELECT id,title,requester,protocol_version,size,workload,budget,expected_runtime,expected_cost,success_criteria,created_at FROM experiment_spec WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        if (row is null) throw new ArgumentException("experiment not found");
        WriteJson(new { id = row[0], title = row[1], requester = row[2], protocol_version = row[3], size = row[4], workload = row[5], budget = row[6], expected_runtime = row[7], expected_cost = row[8], success_criteria = row[9], created_at = row[10] });
        return 0;
    }

    private static int ExperimentPlan(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment plan <experiment-id> --resource RESOURCE --engine ENGINE --rationale TEXT [--expected-runtime TEXT] [--expected-cost TEXT]");
        RequireRoleActor(connection, options, "lab");
        var exp = args[0];
        if (Scalar(connection, "SELECT COUNT(*) FROM experiment_spec WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", exp)) == 0) throw new ArgumentException("experiment not found");
        var engine = RequireNonEmptyText(options.GetValueOrDefault("engine"), "--engine");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var resource = options.GetValueOrDefault("resource") ?? throw new ArgumentException("--resource is required");
        var resRow = QuerySingle(connection, "SELECT kind,model,availability FROM resource_profile WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", resource));
        if (resRow is null) throw new ArgumentException("resource not found");
        if (string.Equals((string)resRow[2]!, "unavailable", StringComparison.OrdinalIgnoreCase)) throw new InvalidOperationException("resource is unavailable");
        var id = "p-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO experiment_plan(id,experiment_id,resource_id,engine,expected_runtime,expected_cost,rationale,status,created_at,updated_at) VALUES(@id,@exp,@res,@engine,@ert,@ec,@rat,'planned',@now,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@exp", exp);
        cmd.Parameters.AddWithValue("@res", resource);
        cmd.Parameters.AddWithValue("@engine", engine);
        cmd.Parameters.AddWithValue("@ert", (object?)options.GetValueOrDefault("expected-runtime") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ec", (object?)options.GetValueOrDefault("expected-cost") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@rat", rationale);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "experiment.planned", JsonSerializer.Serialize(new { id, exp, resource }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, experiment_id = exp, resource_id = resource, resource_kind = resRow[0], engine, status = "planned" });
        return 0;
    }

    private static int ExperimentOptimize(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment optimize <experiment-id> --kind KIND --description TEXT [--expected-saving TEXT] [--measured-saving TEXT] [--status attempted]");
        RequireRoleActor(connection, options, "lab");
        var exp = args[0];
        if (Scalar(connection, "SELECT COUNT(*) FROM experiment_spec WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", exp)) == 0) throw new ArgumentException("experiment not found");
        var kind = RequireNonEmptyText(options.GetValueOrDefault("kind"), "--kind").ToLowerInvariant();
        if (kind is not ("algorithm" or "parameters" or "batch" or "parallelism" or "resource" or "cache" or "other"))
            throw new ArgumentException("--kind must be algorithm|parameters|batch|parallelism|resource|cache|other");
        var description = RequireNonEmptyText(options.GetValueOrDefault("description"), "--description");
        var optimizationStatus = RequireNonEmptyText(options.GetValueOrDefault("status") ?? "attempted", "--status");
        var id = "o-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO optimization_attempt(id,experiment_id,kind,description,expected_saving,measured_saving,status,evidence_ref,created_at) VALUES(@id,@exp,@kind,@desc,@es,@ms,@status,@ev,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@exp", exp);
        cmd.Parameters.AddWithValue("@kind", kind);
        cmd.Parameters.AddWithValue("@desc", description);
        cmd.Parameters.AddWithValue("@es", (object?)options.GetValueOrDefault("expected-saving") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ms", (object?)options.GetValueOrDefault("measured-saving") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status", optimizationStatus);
        cmd.Parameters.AddWithValue("@ev", (object?)options.GetValueOrDefault("evidence-ref") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "experiment.optimized", JsonSerializer.Serialize(new { id, exp, kind = options.GetValueOrDefault("kind") }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, experiment_id = exp, kind, status = optimizationStatus });
        return 0;
    }

    private static int ExperimentStart(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment start <plan-id>");
        RequireRoleActor(connection, options, "lab");
        var planId = args[0];
        var plan = QuerySingle(connection, "SELECT p.experiment_id,p.resource_id,e.size,r.availability FROM experiment_plan p JOIN experiment_spec e ON e.id=p.experiment_id JOIN resource_profile r ON r.id=p.resource_id WHERE p.id=@id", cmd => cmd.Parameters.AddWithValue("@id", planId));
        if (plan is null) throw new ArgumentException("plan not found");
        var exp = (string)plan[0]!;
        var size = (string)plan[2]!;
        if (string.Equals(plan[3] as string, "unavailable", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("resource is unavailable");
        if (Scalar(connection, "SELECT COUNT(*) FROM run_manifest WHERE plan_id=@id", cmd => cmd.Parameters.AddWithValue("@id", planId)) != 0)
            throw new InvalidOperationException("plan already has a run; create a new plan or explicit rerun");
        if (size == "big" && Scalar(connection, "SELECT COUNT(*) FROM optimization_attempt WHERE experiment_id=@id", cmd => cmd.Parameters.AddWithValue("@id", exp)) == 0)
            throw new InvalidOperationException("big experiment requires at least one recorded optimization attempt before start");
        var id = "r-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO run_manifest(id,experiment_id,plan_id,resource_id,started_at,exit_status,created_at) VALUES(@id,@exp,@plan,@res,@now,'running',@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@exp", exp);
            cmd.Parameters.AddWithValue("@plan", planId);
            cmd.Parameters.AddWithValue("@res", plan[1]!);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE experiment_plan SET status='running', updated_at=@now WHERE id=@id";
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", planId);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "experiment.started", JsonSerializer.Serialize(new { run = id, plan = planId }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, run_id = id, experiment_id = exp, plan_id = planId, status = "running" });
        return 0;
    }

    private static int ExperimentFinish(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: experiment finish <run-id> --status success|failed [--actual-runtime TEXT] [--actual-cost TEXT] [--outputs JSON] [--limitations TEXT]");
        RequireRoleActor(connection, options, "lab");
        var run = args[0];
        var row = QuerySingle(connection, "SELECT plan_id,exit_status FROM run_manifest WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", run));
        if (row is null) throw new ArgumentException("run not found");
        var status = options.GetValueOrDefault("status") ?? "success";
        if (status is not ("success" or "failed" or "cancelled")) throw new ArgumentException("status must be success|failed|cancelled");
        if (!string.Equals(row[1] as string, "running", StringComparison.Ordinal)) throw new InvalidOperationException("run is already finished");
        var outputs = options.GetValueOrDefault("outputs");
        if (outputs is not null) EnsureJson(outputs, "--outputs");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE run_manifest SET finished_at=@now, actual_runtime=@rt, actual_cost=@cost, exit_status=@status, outputs_json=@out, limitations=@lim WHERE id=@id";
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@rt", (object?)options.GetValueOrDefault("actual-runtime") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@cost", (object?)options.GetValueOrDefault("actual-cost") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@status", status);
            cmd.Parameters.AddWithValue("@out", (object?)outputs ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@lim", (object?)options.GetValueOrDefault("limitations") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@id", run);
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE experiment_plan SET status=@s, updated_at=@now WHERE id=@id";
            cmd.Parameters.AddWithValue("@s", status);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@id", (string)row[0]!);
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "experiment.finished", JsonSerializer.Serialize(new { run, status }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, run_id = run, status });
        return 0;
    }

    private static int ExperimentPlans(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT id,experiment_id,resource_id,engine,expected_runtime,expected_cost,rationale,status,created_at FROM experiment_plan ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { id = r[0], experiment_id = r[1], resource_id = r[2], engine = r[3], expected_runtime = r[4], expected_cost = r[5], rationale = r[6], status = r[7], created_at = r[8] }).ToList());
        return 0;
    }

    private static int ExperimentRuns(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT id,experiment_id,plan_id,resource_id,started_at,finished_at,actual_runtime,actual_cost,exit_status,outputs_json,limitations,engine,tool_version,protocol FROM run_manifest ORDER BY started_at", null);
        WriteJson(rows.Select(r => new { id = r[0], experiment_id = r[1], plan_id = r[2], resource_id = r[3], started_at = r[4], finished_at = r[5], actual_runtime = r[6], actual_cost = r[7], exit_status = r[8], outputs_json = r[9], limitations = r[10], engine = r[11], tool_version = r[12], protocol = r[13] }).ToList());
        return 0;
    }

    private static int ImpactCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("list", StringComparison.OrdinalIgnoreCase))
        {
            var from = options.GetValueOrDefault("from");
            var target = options.GetValueOrDefault("target");
            var rows = QueryAll(connection,
                "SELECT id,from_cabinet,target,summary,evidence_ref,status,created_at FROM impact WHERE (@from IS NULL OR from_cabinet=@from) AND (@target IS NULL OR target=@target) ORDER BY created_at",
                cmd => { cmd.Parameters.AddWithValue("@from", (object?)from ?? DBNull.Value); cmd.Parameters.AddWithValue("@target", (object?)target ?? DBNull.Value); });
            WriteJson(rows.Select(r => new { id = r[0], from_cabinet = r[1], target = r[2], summary = r[3], evidence_ref = r[4], status = r[5], created_at = r[6] }).ToList());
            return 0;
        }
        if (!args[0].Equals("add", StringComparison.OrdinalIgnoreCase)) return Unknown("impact " + args[0]);
        var cab = options.GetValueOrDefault("from") ?? throw new ArgumentException("--from is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cab)) == 0) throw new ArgumentException("cabinet not found");
        var targetRole = (options.GetValueOrDefault("target") ?? throw new ArgumentException("--target is required")).ToLowerInvariant();
        if (targetRole is not ("math" or "lab" or "literature" or "main" or "queue")) throw new ArgumentException("--target must be math|lab|literature|main|queue");
        var summary = options.GetValueOrDefault("summary") ?? throw new ArgumentException("--summary is required");
        var id = "i-" + Guid.NewGuid().ToString("N")[..8];
        using var transaction = BeginWrite(connection);
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "INSERT INTO impact(id,from_cabinet,target,summary,evidence_ref,status,created_at) VALUES(@id,@from,@target,@summary,@ev,@status,@now)";
        cmd.Parameters.AddWithValue("@id", id);
        cmd.Parameters.AddWithValue("@from", cab);
        cmd.Parameters.AddWithValue("@target", targetRole);
        cmd.Parameters.AddWithValue("@summary", summary);
        cmd.Parameters.AddWithValue("@ev", (object?)options.GetValueOrDefault("evidence-ref") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status", options.GetValueOrDefault("status") ?? "proposed");
        cmd.Parameters.AddWithValue("@now", Now());
        cmd.ExecuteNonQuery();
        LogEvent(connection, "impact.added", JsonSerializer.Serialize(new { id, from = cab, target = targetRole }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, from_cabinet = cab, target = targetRole, summary, status = options.GetValueOrDefault("status") ?? "proposed" });
        return 0;
    }

    private static int ExperimentValidate(SqliteConnection connection)
    {
        var bigWithoutOptimization = Scalar(connection, "SELECT COUNT(*) FROM experiment_spec e WHERE e.size='big' AND EXISTS (SELECT 1 FROM experiment_plan p WHERE p.experiment_id=e.id) AND NOT EXISTS (SELECT 1 FROM optimization_attempt o WHERE o.experiment_id=e.id)");
        var runsWithoutPlan = Scalar(connection, "SELECT COUNT(*) FROM run_manifest r LEFT JOIN experiment_plan p ON p.id=r.plan_id LEFT JOIN resource_profile res ON res.id=r.resource_id WHERE p.id IS NULL OR res.id IS NULL");
        var unavailablePlans = Scalar(connection, "SELECT COUNT(*) FROM experiment_plan p JOIN resource_profile r ON r.id=p.resource_id WHERE r.availability='unavailable'");
        var invalidRunStatus = Scalar(connection, "SELECT COUNT(*) FROM run_manifest WHERE exit_status NOT IN ('running','success','failed','cancelled','interrupted')");
        var ok = bigWithoutOptimization == 0 && runsWithoutPlan == 0 && unavailablePlans == 0 && invalidRunStatus == 0;
        WriteJson(new { ok, big_plans_without_optimization = bigWithoutOptimization, runs_without_plan_or_resource = runsWithoutPlan, plans_on_unavailable_resource = unavailablePlans, invalid_run_status = invalidRunStatus });
        return ok ? 0 : 1;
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
            ?? @"C:\MarfagenezData";
        return Path.Combine(root, "workbench.db");
    }

    private static SqliteConnection Open(string dbPath)
    {
        EnsureLocalNtfs(dbPath);
        var builder = new SqliteConnectionStringBuilder { DataSource = dbPath, Mode = SqliteOpenMode.ReadWriteCreate, Cache = SqliteCacheMode.Private };
        var connection = new SqliteConnection(builder.ToString());
        connection.Open();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL; PRAGMA busy_timeout=10000; PRAGMA synchronous=FULL;";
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
            CREATE TABLE IF NOT EXISTS harness_profile(
                id TEXT PRIMARY KEY, name TEXT NOT NULL, transports_json TEXT NOT NULL,
                status TEXT NOT NULL, version TEXT, notes TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS math_node(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, canonical_text TEXT NOT NULL,
                data_json TEXT NOT NULL, provenance_json TEXT NOT NULL, lifecycle TEXT NOT NULL,
                formal_status TEXT NOT NULL, computational_status TEXT NOT NULL, empirical_status TEXT NOT NULL,
                literature_status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS math_edge(
                id TEXT PRIMARY KEY, src_id TEXT NOT NULL REFERENCES math_node(id), dst_id TEXT NOT NULL REFERENCES math_node(id),
                rel TEXT NOT NULL, status TEXT NOT NULL, provenance_json TEXT NOT NULL, rationale TEXT,
                created_at TEXT NOT NULL, UNIQUE(src_id,dst_id,rel));
            CREATE TABLE IF NOT EXISTS publication_work(
                work_id TEXT PRIMARY KEY, title TEXT NOT NULL, type TEXT NOT NULL, year INTEGER,
                canonical_locator TEXT, duplicate_of TEXT, legacy TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS publication_work_version(
                version_id TEXT PRIMARY KEY, work_id TEXT NOT NULL REFERENCES publication_work(work_id),
                doi TEXT, arxiv TEXT, pmid TEXT, pmcid TEXT, version TEXT, date TEXT, license TEXT, url TEXT);
            CREATE TABLE IF NOT EXISTS provider_snapshot(
                id TEXT PRIMARY KEY, provider TEXT NOT NULL, request TEXT, retrieved_at TEXT NOT NULL,
                raw_sha256 TEXT, artifact_ref TEXT, license TEXT, cost TEXT);
            CREATE TABLE IF NOT EXISTS evidence_passage(
                id TEXT PRIMARY KEY, work_id TEXT REFERENCES publication_work(work_id), version_id TEXT REFERENCES publication_work_version(version_id),
                locator TEXT NOT NULL, quote TEXT NOT NULL, quote_sha256 TEXT NOT NULL, access_level TEXT NOT NULL, snapshot_ref TEXT);
            CREATE TABLE IF NOT EXISTS stance_edge(
                id TEXT PRIMARY KEY, work_id TEXT REFERENCES publication_work(work_id), evidence_passage_id TEXT REFERENCES evidence_passage(id),
                target_kind TEXT NOT NULL, target_id TEXT NOT NULL, rel TEXT NOT NULL, decision_delta TEXT,
                status TEXT NOT NULL, provenance_json TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS resource_profile(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('cpu','gpu')), model TEXT NOT NULL,
                memory TEXT, availability TEXT NOT NULL, cost_rate TEXT, notes TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS experiment_spec(
                id TEXT PRIMARY KEY, title TEXT NOT NULL, requester TEXT NOT NULL, protocol_version TEXT NOT NULL,
                workload TEXT, size TEXT NOT NULL CHECK(size IN ('small','big')), budget TEXT, expected_runtime TEXT,
                expected_cost TEXT, success_criteria TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS experiment_plan(
                id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL REFERENCES experiment_spec(id), resource_id TEXT NOT NULL REFERENCES resource_profile(id),
                engine TEXT NOT NULL, expected_runtime TEXT, expected_cost TEXT, rationale TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS optimization_attempt(
                id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL REFERENCES experiment_spec(id), kind TEXT NOT NULL,
                description TEXT NOT NULL, expected_saving TEXT, measured_saving TEXT, status TEXT NOT NULL,
                evidence_ref TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS run_manifest(
                id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL REFERENCES experiment_spec(id), plan_id TEXT NOT NULL REFERENCES experiment_plan(id),
                resource_id TEXT NOT NULL REFERENCES resource_profile(id), started_at TEXT NOT NULL, finished_at TEXT,
                actual_runtime TEXT, actual_cost TEXT, exit_status TEXT NOT NULL, outputs_json TEXT, limitations TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS impact(
                id TEXT PRIMARY KEY, from_cabinet TEXT NOT NULL REFERENCES cabinet(id), target TEXT NOT NULL,
                summary TEXT NOT NULL, evidence_ref TEXT, status TEXT NOT NULL, created_at TEXT NOT NULL);
            """;
        cmd.ExecuteNonQuery();
        ApplySchemaMigrations(connection);
    }

    private const int CurrentSchemaVersion = 22;

    private static void ApplySchemaMigrations(SqliteConnection connection)
    {
        var version = Convert.ToInt32(Scalar(connection, "PRAGMA user_version"));
        if (version > CurrentSchemaVersion)
            throw new InvalidOperationException($"database schema v{version} is newer than supported v{CurrentSchemaVersion}; refusing to open with an older Workbench");
        if (version == CurrentSchemaVersion) return;
        var disableForeignKeysForMigration = version < CurrentSchemaVersion;
        if (disableForeignKeysForMigration)
        {
            using var fk = connection.CreateCommand();
            fk.CommandText = "PRAGMA foreign_keys=OFF";
            fk.ExecuteNonQuery();
        }
        try
        {
        using var transaction = BeginWrite(connection);
        if (version < 1) version = 1;
        if (version < 2)
        {
            AddColumnIfMissing(connection, transaction, "work_item", "acceptance_criteria", "TEXT");
            AddColumnIfMissing(connection, transaction, "work_item", "result_ref", "TEXT");
            AddColumnIfMissing(connection, transaction, "work_item", "accepted_at", "TEXT");
            version = 2;
        }
        if (version < 3)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "CREATE TABLE IF NOT EXISTS disposition_history(id INTEGER PRIMARY KEY AUTOINCREMENT, block_id TEXT NOT NULL REFERENCES audit_block(id), verdict TEXT NOT NULL, rationale TEXT NOT NULL, created_at TEXT NOT NULL);";
                cmd.ExecuteNonQuery();
            }
            version = 3;
        }
        if (version < 4)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS object_registry(
                        object_id TEXT PRIMARY KEY, kind TEXT NOT NULL, bounded_context TEXT NOT NULL,
                        source_id TEXT NOT NULL, current_revision_id TEXT, lifecycle TEXT NOT NULL,
                        created_at TEXT NOT NULL, UNIQUE(kind, source_id));
                    CREATE TABLE IF NOT EXISTS object_revision(
                        revision_id TEXT PRIMARY KEY, object_id TEXT NOT NULL REFERENCES object_registry(object_id),
                        revision_no INTEGER NOT NULL, content_sha256 TEXT NOT NULL, schema_version INTEGER NOT NULL,
                        created_event_id INTEGER, supersedes_revision_id TEXT, created_at TEXT NOT NULL,
                        UNIQUE(object_id, revision_no));
                    CREATE TABLE IF NOT EXISTS relation_registry(
                        rel TEXT PRIMARY KEY, src_kind TEXT NOT NULL, dst_kind TEXT NOT NULL,
                        inverse_rel TEXT, cycle_policy TEXT NOT NULL CHECK(cycle_policy IN ('allow','dag','forbid')),
                        requires_rationale INTEGER NOT NULL DEFAULT 1);
                    CREATE TABLE IF NOT EXISTS object_link(
                        id TEXT PRIMARY KEY,
                        src_object_id TEXT NOT NULL REFERENCES object_registry(object_id),
                        rel TEXT NOT NULL REFERENCES relation_registry(rel),
                        dst_object_id TEXT NOT NULL REFERENCES object_registry(object_id),
                        source_revision_id TEXT, provenance_event_id INTEGER,
                        status TEXT NOT NULL, rationale TEXT, created_at TEXT NOT NULL,
                        UNIQUE(src_object_id, rel, dst_object_id));
                    INSERT OR IGNORE INTO relation_registry(rel,src_kind,dst_kind,inverse_rel,cycle_policy,requires_rationale) VALUES
                        ('has_work','goal','work_item','tracks','allow',0),
                        ('tracks','work_item','goal','has_work','allow',0),
                        ('produces','work_item','artifact','produced_by','allow',0),
                        ('produced_by','artifact','work_item','produces','allow',0),
                        ('executes','run_manifest','experiment_spec','executed_by','allow',0),
                        ('executed_by','experiment_spec','run_manifest','executes','allow',0),
                        ('depends_on','goal','goal',NULL,'dag',0);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 4;
        }
        if (version < 5)
        {
            AddColumnIfMissing(connection, transaction, "event", "hash_version", "INTEGER NOT NULL DEFAULT 1");
            AddColumnIfMissing(connection, transaction, "event", "payload_sha256", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "actor_kind", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "actor_id", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "aggregate_kind", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "aggregate_id", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "aggregate_revision", "INTEGER");
            AddColumnIfMissing(connection, transaction, "event", "correlation_id", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "causation_id", "TEXT");
            AddColumnIfMissing(connection, transaction, "event", "idempotency_key", "TEXT");
            version = 5;
        }
        if (version < 6)
        {
            foreach (var column in new[] { "followup_kind", "followup_ref", "followup_owner", "revisit_condition" })
            {
                AddColumnIfMissing(connection, transaction, "disposition", column, "TEXT");
                AddColumnIfMissing(connection, transaction, "disposition_history", column, "TEXT");
            }
            version = 6;
        }
        if (version < 7)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS freshness_state(
                        subject_kind TEXT NOT NULL, subject_id TEXT NOT NULL, fingerprint TEXT,
                        state TEXT NOT NULL CHECK(state IN ('CURRENT','STALE','UNKNOWN')), reason TEXT,
                        event_seq INTEGER, checked_at TEXT NOT NULL, PRIMARY KEY(subject_kind, subject_id));
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 7;
        }
        if (version < 8)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS math_concept_v1(
                        concept_id TEXT PRIMARY KEY, label TEXT NOT NULL, summary TEXT,
                        lifecycle TEXT NOT NULL DEFAULT 'candidate', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS math_assertion_v1(
                        assertion_id TEXT PRIMARY KEY,
                        kind TEXT NOT NULL CHECK(kind IN ('definition','formula','theorem','lemma','proposition','corollary','conjecture','hypothesis','assumption','observation','bound','axiom','counterexample')),
                        statement TEXT NOT NULL, context_json TEXT NOT NULL DEFAULT '{}', lifecycle TEXT NOT NULL DEFAULT 'candidate',
                        current_revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS math_assertion_revision_v1(
                        revision_id TEXT PRIMARY KEY, assertion_id TEXT NOT NULL REFERENCES math_assertion_v1(assertion_id),
                        revision_no INTEGER NOT NULL, statement TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
                        UNIQUE(assertion_id, revision_no));
                    CREATE TABLE IF NOT EXISTS math_definition_v1(
                        assertion_id TEXT NOT NULL REFERENCES math_assertion_v1(assertion_id),
                        concept_id TEXT NOT NULL REFERENCES math_concept_v1(concept_id), PRIMARY KEY(assertion_id, concept_id));
                    CREATE TABLE IF NOT EXISTS math_proof_v1(
                        proof_id TEXT PRIMARY KEY, target_assertion_id TEXT NOT NULL REFERENCES math_assertion_v1(assertion_id),
                        proof_link TEXT NOT NULL CHECK(proof_link IN ('proves','proves_under_assumptions','formalizes','weaker_case','adjacent_model')),
                        evidence_kind TEXT NOT NULL CHECK(evidence_kind IN ('informal','lean','computational','literature','axiom')),
                        status TEXT NOT NULL CHECK(status IN ('checked','failed','incomplete','blocked','unknown')),
                        toolchain TEXT, source_sha256 TEXT, command TEXT, axioms_json TEXT NOT NULL DEFAULT '[]',
                        result_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS math_acceptance_v1(
                        acceptance_id TEXT PRIMARY KEY,
                        object_kind TEXT NOT NULL CHECK(object_kind IN ('concept','assertion','proof')),
                        object_id TEXT NOT NULL, actor TEXT NOT NULL, rationale TEXT NOT NULL,
                        evidence_refs_json TEXT NOT NULL DEFAULT '[]', scope_json TEXT NOT NULL DEFAULT '{}',
                        accepted_at TEXT NOT NULL, revoked_at TEXT);
                    CREATE TABLE IF NOT EXISTS sci_work_v1(
                        work_id TEXT PRIMARY KEY, title TEXT NOT NULL, type TEXT, year INTEGER,
                        canonical_locator TEXT, duplicate_of TEXT, lifecycle TEXT NOT NULL DEFAULT 'candidate',
                        payload_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS sci_work_version_v1(
                        version_id TEXT PRIMARY KEY, work_id TEXT NOT NULL REFERENCES sci_work_v1(work_id),
                        doi TEXT, arxiv TEXT, arxiv_version TEXT, pmid TEXT, pmcid TEXT, openalex_work_id TEXT,
                        date TEXT, version_label TEXT, license TEXT, url TEXT, content_sha256 TEXT,
                        payload_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS sci_provider_snapshot_v1(
                        snapshot_id TEXT PRIMARY KEY, provider TEXT NOT NULL, endpoint TEXT, query TEXT,
                        retrieved_at TEXT NOT NULL, http_status INTEGER, raw_sha256 TEXT, artifact_ref TEXT,
                        payload_json TEXT NOT NULL DEFAULT '{}');
                    CREATE TABLE IF NOT EXISTS sci_evidence_passage_v1(
                        passage_id TEXT PRIMARY KEY, work_id TEXT NOT NULL REFERENCES sci_work_v1(work_id),
                        work_version_id TEXT NOT NULL REFERENCES sci_work_version_v1(version_id), snapshot_id TEXT,
                        locator_json TEXT NOT NULL, quote_original TEXT, quote_norm TEXT, quote_sha256 TEXT, source_sha256 TEXT,
                        quote_kind TEXT NOT NULL CHECK(quote_kind IN ('verbatim','ocr','translation')),
                        access_level TEXT NOT NULL CHECK(access_level IN ('metadata_only','abstract_read','fragment_read','full_text_examined','secondary_only')),
                        review_status TEXT NOT NULL DEFAULT 'candidate', created_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS sci_stance_edge_v1(
                        stance_id TEXT PRIMARY KEY, passage_id TEXT NOT NULL REFERENCES sci_evidence_passage_v1(passage_id),
                        target_kind TEXT NOT NULL, target_id TEXT NOT NULL,
                        rel TEXT NOT NULL CHECK(rel IN ('supports','refutes','uses','defines','mentions')),
                        decision_delta_json TEXT,
                        status TEXT NOT NULL DEFAULT 'candidate' CHECK(status IN ('candidate','verified','rejected','stale','superseded')),
                        rationale TEXT, created_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS sci_citation_v1(
                        citation_id TEXT PRIMARY KEY,
                        src_work_id TEXT NOT NULL REFERENCES sci_work_v1(work_id),
                        dst_work_id TEXT NOT NULL REFERENCES sci_work_v1(work_id),
                        provider TEXT, snapshot_id TEXT, intent TEXT, created_at TEXT NOT NULL);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 8;
        }
        if (version < 9)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    INSERT OR IGNORE INTO relation_registry(rel,src_kind,dst_kind,inverse_rel,cycle_policy,requires_rationale) VALUES
                        ('has_proof','mg_assertion','mg_proof','proof_of','allow',0),
                        ('proof_of','mg_proof','mg_assertion','has_proof','allow',0),
                        ('tested_by','mg_assertion','experiment_spec','tests','allow',0),
                        ('tests','experiment_spec','mg_assertion','tested_by','allow',0),
                        ('evidenced_by','mg_assertion','sci_passage','evidence_for','allow',0),
                        ('evidence_for','sci_passage','mg_assertion','evidenced_by','allow',0);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 9;
        }
        if (version < 10)
        {
            foreach (var column in new[] { "mathlib_rev", "toolchain_manifest_sha256", "checker_kind", "checker_version", "axiom_waiver_json", "non_vacuity_json" })
                AddColumnIfMissing(connection, transaction, "math_proof_v1", column, "TEXT");
            version = 10;
        }
        if (version < 11)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    INSERT OR IGNORE INTO relation_registry(rel,src_kind,dst_kind,inverse_rel,cycle_policy,requires_rationale) VALUES
                        ('contradicts','mg_assertion','mg_assertion',NULL,'allow',1);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 11;
        }
        if (version < 12)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS backup_state(
                        singleton INTEGER PRIMARY KEY CHECK(singleton=1), backup_dir TEXT NOT NULL,
                        database_sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 12;
        }
        if (version < 13)
        {
            foreach (var column in new[] { "engine", "tool_version", "env_json", "seeds_json", "input_hashes_json", "protocol" })
                AddColumnIfMissing(connection, transaction, "run_manifest", column, "TEXT");
            version = 13;
        }
        if (version < 14)
        {
            AddColumnIfMissing(connection, transaction, "math_proof_v1", "target_revision_no", "INTEGER");
            AddColumnIfMissing(connection, transaction, "math_proof_v1", "target_content_sha256", "TEXT");
            AddColumnIfMissing(connection, transaction, "math_proof_v1", "core_only", "INTEGER NOT NULL DEFAULT 0");
            AddColumnIfMissing(connection, transaction, "math_acceptance_v1", "revision_no", "INTEGER");
            AddColumnIfMissing(connection, transaction, "math_acceptance_v1", "content_sha256", "TEXT");
            version = 14;
        }
        if (version < 15)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS math_verification_v1(
                        artifact_sha256 TEXT PRIMARY KEY,
                        proof_id TEXT NOT NULL REFERENCES math_proof_v1(proof_id),
                        target_assertion_id TEXT NOT NULL,
                        target_revision_no INTEGER,
                        target_content_sha256 TEXT,
                        module TEXT NOT NULL,
                        declaration TEXT NOT NULL,
                        source_sha256 TEXT NOT NULL,
                        manifest_sha256 TEXT NOT NULL,
                        toolchain TEXT NOT NULL,
                        mathlib_rev TEXT,
                        core_only INTEGER NOT NULL DEFAULT 0,
                        command TEXT NOT NULL,
                        exit_code INTEGER NOT NULL,
                        recheck_kind TEXT NOT NULL,
                        recheck_exit_code INTEGER NOT NULL,
                        axioms_json TEXT NOT NULL,
                        stdout_sha256 TEXT NOT NULL,
                        stderr_sha256 TEXT NOT NULL,
                        verified_at TEXT NOT NULL,
                        checker_kind TEXT NOT NULL);
                    """;
                cmd.ExecuteNonQuery();
            }
            AddColumnIfMissing(connection, transaction, "math_acceptance_v1", "verification_sha256", "TEXT");
            version = 15;
        }
        if (version < 16)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS math_formalization_v1(
                        formalization_id TEXT PRIMARY KEY,
                        assertion_id TEXT NOT NULL REFERENCES math_assertion_v1(assertion_id),
                        assertion_revision INTEGER NOT NULL,
                        assertion_content_sha256 TEXT NOT NULL,
                        formal_statement TEXT NOT NULL,
                        module TEXT NOT NULL,
                        declaration TEXT NOT NULL,
                        mapping_kind TEXT NOT NULL CHECK(mapping_kind IN ('proves','proves_under_assumptions','weaker_case','adjacent_model')),
                        assumptions_json TEXT NOT NULL,
                        review_status TEXT NOT NULL CHECK(review_status IN ('candidate','approved','rejected')),
                        reviewer_cabinet TEXT,
                        rationale TEXT,
                        created_at TEXT NOT NULL,
                        reviewed_at TEXT);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 16;
        }
        if (version < 17)
        {
            AddColumnIfMissing(connection, transaction, "math_proof_v1", "created_by", "TEXT");
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS math_waiver_v1(
                        waiver_id TEXT PRIMARY KEY,
                        proof_id TEXT NOT NULL REFERENCES math_proof_v1(proof_id),
                        requested_by TEXT,
                        approver TEXT NOT NULL,
                        axioms_json TEXT NOT NULL,
                        scope TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('approved','revoked')),
                        created_at TEXT NOT NULL,
                        expires_at TEXT);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 17;
        }
        if (version < 18)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS sci_rights_record_v1(
                        rights_id TEXT PRIMARY KEY,
                        source TEXT NOT NULL,
                        content_type TEXT NOT NULL CHECK(content_type IN ('metadata','abstract','excerpt','full_text','pdf')),
                        licence_uri TEXT,
                        permission_reference TEXT,
                        ownership_basis TEXT,
                        scope TEXT NOT NULL,
                        approved_by TEXT NOT NULL,
                        approved_at TEXT NOT NULL,
                        expires_at TEXT,
                        CHECK(licence_uri IS NOT NULL OR permission_reference IS NOT NULL OR ownership_basis IS NOT NULL));
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 18;
        }
        if (version < 19)
        {
            AddColumnIfMissing(connection, transaction, "math_formalization_v1", "created_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "math_formalization_v1", "reviewed_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "run_manifest", "runner_pid", "INTEGER");
            AddColumnIfMissing(connection, transaction, "run_manifest", "runner_process_start_utc", "TEXT");
            AddColumnIfMissing(connection, transaction, "run_manifest", "command_file", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_rights_record_v1", "work_version_id", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_rights_record_v1", "document_sha256", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_evidence_passage_v1", "reviewed_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_evidence_passage_v1", "reviewed_at", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_evidence_passage_v1", "review_rationale", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "reviewed_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "reviewed_at", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "review_rationale", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "passage_verification_id", "TEXT");
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS sci_passage_verification_v1(
                        verification_id TEXT PRIMARY KEY,
                        passage_id TEXT NOT NULL,
                        work_version_id TEXT NOT NULL,
                        quote_sha256 TEXT NOT NULL,
                        source_sha256 TEXT NOT NULL,
                        rights_id TEXT NOT NULL,
                        locator_json TEXT NOT NULL,
                        quote_match INTEGER NOT NULL,
                        locator_verified INTEGER NOT NULL,
                        verified_at TEXT NOT NULL,
                        verifier TEXT NOT NULL,
                        details_json TEXT NOT NULL);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 19;
        }
        if (version < 20)
        {
            AddColumnIfMissing(connection, transaction, "sci_evidence_passage_v1", "created_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "created_by", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "target_revision_no", "INTEGER");
            AddColumnIfMissing(connection, transaction, "sci_stance_edge_v1", "target_content_sha256", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_rights_record_v1", "revoked_at", "TEXT");
            AddColumnIfMissing(connection, transaction, "sci_rights_record_v1", "revoke_rationale", "TEXT");
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS math_edge_v1(
                        edge_id TEXT PRIMARY KEY,
                        src_kind TEXT NOT NULL CHECK(src_kind = 'assertion'),
                        src_id TEXT NOT NULL,
                        rel TEXT NOT NULL CHECK(rel IN ('defines','depends_on','qualifies','refutes','contradicts')),
                        dst_kind TEXT NOT NULL CHECK(dst_kind IN ('assertion','concept')),
                        dst_id TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'candidate' CHECK(status IN ('candidate','accepted','rejected','superseded')),
                        rationale TEXT NOT NULL,
                        provenance_json TEXT NOT NULL DEFAULT '{}',
                        created_by TEXT NOT NULL,
                        reviewed_by TEXT,
                        reviewed_at TEXT,
                        review_rationale TEXT,
                        created_at TEXT NOT NULL,
                        CHECK((rel = 'defines' AND dst_kind = 'concept') OR (rel <> 'defines' AND dst_kind = 'assertion'))
                    );
                    CREATE TABLE IF NOT EXISTS sci_work_update_v1(
                        notice_id TEXT PRIMARY KEY,
                        work_id TEXT NOT NULL REFERENCES sci_work_v1(work_id),
                        work_version_id TEXT REFERENCES sci_work_version_v1(version_id),
                        kind TEXT NOT NULL CHECK(kind IN ('retraction','erratum','correction','withdrawal')),
                        source_ref TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        recorded_by TEXT NOT NULL,
                        recorded_at TEXT NOT NULL);
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_math_acceptance_active
                        ON math_acceptance_v1(object_kind, object_id) WHERE revoked_at IS NULL;
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 20;
        }
        if (version < 21)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE math_assertion_v1_v21(
                        assertion_id TEXT PRIMARY KEY,
                        kind TEXT NOT NULL CHECK(kind IN ('definition','formula','theorem','lemma','proposition','corollary','conjecture','hypothesis','assumption','observation','bound','axiom','counterexample')),
                        statement TEXT NOT NULL, context_json TEXT NOT NULL DEFAULT '{}', lifecycle TEXT NOT NULL DEFAULT 'candidate',
                        current_revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                    INSERT INTO math_assertion_v1_v21(assertion_id,kind,statement,context_json,lifecycle,current_revision,created_at,updated_at)
                        SELECT assertion_id,kind,statement,context_json,lifecycle,current_revision,created_at,updated_at FROM math_assertion_v1;
                    DROP TABLE math_assertion_v1;
                    ALTER TABLE math_assertion_v1_v21 RENAME TO math_assertion_v1;
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 21;
        }
        if (version < 22)
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = """
                    CREATE TABLE IF NOT EXISTS knowledge_note_v1(
                        note_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        kind TEXT NOT NULL CHECK(kind IN ('finding','question','hypothesis','interpretation','summary','method','plan','observation')),
                        scope TEXT,
                        lifecycle TEXT NOT NULL DEFAULT 'active' CHECK(lifecycle IN ('active','dormant','superseded','archived')),
                        goal_level TEXT CHECK(goal_level IS NULL OR goal_level IN ('L1','L2','L3','L4')),
                        significance_score INTEGER NOT NULL DEFAULT 0,
                        significance_json TEXT NOT NULL DEFAULT '{}',
                        created_by TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS knowledge_note_revision_v1(
                        revision_id TEXT PRIMARY KEY,
                        note_id TEXT NOT NULL REFERENCES knowledge_note_v1(note_id),
                        revision_no INTEGER NOT NULL,
                        title TEXT NOT NULL,
                        body TEXT NOT NULL,
                        content_sha256 TEXT NOT NULL,
                        created_by TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        UNIQUE(note_id, revision_no));
                    CREATE TABLE IF NOT EXISTS knowledge_link_v1(
                        link_id TEXT PRIMARY KEY,
                        src_kind TEXT NOT NULL CHECK(src_kind IN ('note','math_assertion','math_concept','sci_work','sci_passage','sci_stance','experiment','run')),
                        src_id TEXT NOT NULL,
                        rel TEXT NOT NULL CHECK(rel IN ('derived_from','explains','raises_question','searches','supports','refutes','qualifies','contradicts','uses','defines','tests','tested_by','reports','feeds_back','related_to','refined_by','supersedes')),
                        dst_kind TEXT NOT NULL CHECK(dst_kind IN ('note','math_assertion','math_concept','sci_work','sci_passage','sci_stance','experiment','run')),
                        dst_id TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        created_by TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        UNIQUE(src_kind,src_id,rel,dst_kind,dst_id));
                    CREATE TABLE IF NOT EXISTS knowledge_task_v1(
                        task_id TEXT PRIMARY KEY,
                        note_id TEXT NOT NULL REFERENCES knowledge_note_v1(note_id),
                        task_kind TEXT NOT NULL CHECK(task_kind IN ('literature_search','math_feedback','lab_decision','note_followup')),
                        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','in_progress','done','blocked','cancelled')),
                        priority INTEGER NOT NULL DEFAULT 0,
                        rationale TEXT NOT NULL,
                        result_ref TEXT,
                        created_by TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL);
                    CREATE INDEX IF NOT EXISTS idx_knowledge_link_src ON knowledge_link_v1(src_kind,src_id);
                    CREATE INDEX IF NOT EXISTS idx_knowledge_link_dst ON knowledge_link_v1(dst_kind,dst_id);
                    CREATE INDEX IF NOT EXISTS idx_knowledge_task_note ON knowledge_task_v1(note_id,status);
                    """;
                cmd.ExecuteNonQuery();
            }
            version = 22;
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = $"PRAGMA user_version = {version}; INSERT INTO meta(key,value) VALUES('schema_version',@v) ON CONFLICT(key) DO UPDATE SET value=excluded.value";
            cmd.Parameters.AddWithValue("@v", version.ToString());
            cmd.ExecuteNonQuery();
        }
        transaction.Commit();
        }
        finally
        {
            if (disableForeignKeysForMigration)
            {
                using var fk = connection.CreateCommand();
                fk.CommandText = "PRAGMA foreign_keys=ON";
                fk.ExecuteNonQuery();
            }
        }
    }

    private static void AddColumnIfMissing(SqliteConnection connection, SqliteTransaction transaction, string table, string column, string type)
    {
        using (var info = connection.CreateCommand())
        {
            info.Transaction = transaction;
            info.CommandText = $"PRAGMA table_info({table})";
            using var reader = info.ExecuteReader();
            while (reader.Read())
                if (string.Equals(reader.GetString(1), column, StringComparison.OrdinalIgnoreCase)) return;
        }
        using var alter = connection.CreateCommand();
        alter.Transaction = transaction;
        alter.CommandText = $"ALTER TABLE {table} ADD COLUMN {column} {type}";
        alter.ExecuteNonQuery();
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
              mzf capabilities
              mzf backup <out-dir> [--db PATH] | mzf restore <backup-dir> --to <target-dir>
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
              mzf context-bundle --cabinet CABINET [--workspace PATH]
              mzf code <inventory|index|status|files|symbols|calls|references|coverage|mcp> ...
              mzf map-digest --workspace PATH [--max-items N]
              mzf mcp [--db PATH] [--cabinet CABINET]
              mzf cabinet create <name> [--role ROLE] [--workspace PATH] [--id ID] | mzf cabinet list
              mzf work add <title> --role ROLE [--goal GOAL] [--id ID] | mzf work list [--role ROLE] [--status STATUS]
              mzf work next [--role ROLE] | mzf work claim <id> --cabinet CABINET | mzf work heartbeat <id>
              mzf work claim <id> --cabinet CABINET [--lease-seconds N] | mzf work stale | mzf work requeue-stale
              mzf work release <id> --cabinet CABINET | mzf work handoff <id> --from CABINET --to CABINET
              mzf work done|submit <id> --result-ref REF | mzf work accept <id> [--rationale TEXT] | mzf work fail|cancel <id>
              mzf msg send <to> <body> --from CABINET [--type TYPE] [--thread THREAD] [--key KEY]
              mzf msg inbox <cabinet> [--all] | mzf msg ack <id> --cabinet CABINET
              mzf artifact put <path> [--kind TYPE] | mzf artifact list | mzf artifact get <sha> --out PATH | mzf artifact verify <sha>
              mzf checkpoint add --cabinet CABINET --summary TEXT [--work-item ID] [--cursor CURSOR] | mzf checkpoint list [--cabinet CABINET]
              mzf event list | mzf event verify | mzf event replay --check
              mzf adapter add <name> [--id ID] [--transports mcp,cli,acp,api] [--status candidate] [--version VERSION] | mzf adapter list|show
              mzf math add <kind> <canonical_text> [--id ID] [--lifecycle imported_unverified] | mzf math list|show|edges
              mzf math link <src> <rel> <dst> [--status candidate] [--rationale TEXT]
              mzf math import-kg <kg-dir> [--dry-run] [--limit N] [--batch NAME] | mzf math validate
              mzf lit work add <title> [--id ID] [--type article] [--year YEAR] [--doi DOI] | mzf lit work list
              mzf lit stance add <work-id> <target-kind> <target-id> <rel> <decision-delta> --quote TEXT --locator TEXT | mzf lit stance list
              mzf lit validate
              mzf resource add <id> --kind cpu|gpu --model MODEL [--memory TEXT] [--availability available] | mzf resource list
              mzf experiment add <title> --requester CAB --size small|big [--id ID] [--protocol VERSION] [--workload TEXT]
              mzf experiment plan <exp-id> --resource RES --engine ENGINE --rationale TEXT [--expected-runtime TEXT] [--expected-cost TEXT]
              mzf experiment optimize <exp-id> --kind KIND --description TEXT [--expected-saving TEXT] [--measured-saving TEXT]
              mzf experiment start <plan-id> | mzf experiment finish <run-id> --status success|failed [--actual-runtime TEXT] [--actual-cost TEXT]
              mzf experiment run <plan-id> --command FILE [--args-json JSON_ARRAY] [--timeout-seconds N] [--working-dir DIR]
              mzf experiment list|show|plans|runs|validate
              mzf impact add --from CABINET --target math|lab|literature|main|queue --summary TEXT [--evidence-ref REF] | mzf impact list [--from CABINET] [--target TARGET]
              mzf link add <object-id> <rel> <object-id> [--status candidate] [--rationale TEXT] | mzf link list | mzf link validate
              mzf system brief [--out FILE] | mzf health
              mzf freshness set <kind> <id> CURRENT|STALE|UNKNOWN [--fingerprint TEXT] | mzf freshness check <kind> <id> --fingerprint TEXT | mzf freshness list
            Data root: C:\MarfagenezData (override MARFAGENEZ_HOME/MZF_HOME or --db).
            """);
    }
}
