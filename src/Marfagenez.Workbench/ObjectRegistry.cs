using Microsoft.Data.Sqlite;
using System.Text.Json;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly Dictionary<string, (string Table, string Column)> ObjectSources = new(StringComparer.OrdinalIgnoreCase)
    {
        ["goal"] = ("goal", "id"),
        ["work_item"] = ("work_item", "id"),
        ["attempt"] = ("attempt", "id"),
        ["cabinet"] = ("cabinet", "id"),
        ["audit_block"] = ("audit_block", "id"),
        ["artifact"] = ("artifact", "sha256"),
        ["event"] = ("event", "seq"),
        ["decision"] = ("decision", "id"),
        ["math_node"] = ("math_node", "id"),
        ["publication_work"] = ("publication_work", "work_id"),
        ["publication_work_version"] = ("publication_work_version", "version_id"),
        ["provider_snapshot"] = ("provider_snapshot", "id"),
        ["evidence_passage"] = ("evidence_passage", "id"),
        ["stance_edge"] = ("stance_edge", "id"),
        ["run_manifest"] = ("run_manifest", "id"),
        ["experiment_spec"] = ("experiment_spec", "id"),
        ["experiment_plan"] = ("experiment_plan", "id"),
        ["resource_profile"] = ("resource_profile", "id"),
        ["mg_concept"] = ("math_concept_v1", "concept_id"),
        ["mg_assertion"] = ("math_assertion_v1", "assertion_id"),
        ["mg_proof"] = ("math_proof_v1", "proof_id"),
        ["sci_work"] = ("sci_work_v1", "work_id"),
        ["sci_version"] = ("sci_work_version_v1", "version_id"),
        ["sci_snapshot"] = ("sci_provider_snapshot_v1", "snapshot_id"),
        ["sci_passage"] = ("sci_evidence_passage_v1", "passage_id"),
        ["sci_stance"] = ("sci_stance_edge_v1", "stance_id")
    };

    private static string ObjectId(string kind, string sourceId) => kind + ":" + sourceId;

    private static string ObjectContext(string kind) => kind switch
    {
        "math_node" => "math",
        "mg_concept" or "mg_assertion" or "mg_proof" => "math",
        "sci_work" or "sci_version" or "sci_snapshot" or "sci_passage" or "sci_stance" => "publication",
        "publication_work" or "publication_work_version" or "provider_snapshot" or "evidence_passage" or "stance_edge" => "publication",
        "run_manifest" or "experiment_spec" or "experiment_plan" or "resource_profile" => "experiment",
        "audit_block" => "audit",
        "artifact" => "artifact",
        "event" => "event",
        "decision" => "decision",
        _ => "work"
    };

    private static int LinkCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("link");
        return args[0].ToLowerInvariant() switch
        {
            "add" => LinkAdd(connection, args.Skip(1).ToList(), options),
            "list" => LinkList(connection, options),
            "validate" => LinkValidate(connection),
            _ => Unknown("link " + args[0])
        };
    }

    private static int LinkAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 3) throw new ArgumentException("usage: link add <object-id> <rel> <object-id> [--status candidate] [--rationale TEXT]");
        RequireExplicitActor(options);
        if (options.TryGetValue("cabinet", out var actorCabinet) && !string.IsNullOrWhiteSpace(actorCabinet) &&
            Scalar(connection, "SELECT COUNT(*) FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", actorCabinet)) == 0)
            throw new ArgumentException("actor cabinet not found: " + actorCabinet);
        var relation = QuerySingle(connection, "SELECT src_kind,dst_kind,cycle_policy,requires_rationale FROM relation_registry WHERE rel=@rel", cmd => cmd.Parameters.AddWithValue("@rel", args[1]));
        if (relation is null) throw new ArgumentException("unknown link relation: " + args[1]);
        var status = options.GetValueOrDefault("status") ?? "candidate";
        if (status is not ("candidate" or "accepted" or "rejected" or "superseded")) throw new ArgumentException("link status must be candidate|accepted|rejected|superseded");
        var rationale = options.GetValueOrDefault("rationale");
        if (status == "accepted" && Convert.ToInt32(relation[3]) != 0 && string.IsNullOrWhiteSpace(rationale))
            throw new ArgumentException("accepted link requires --rationale");
        var src = EnsureObjectById(connection, null, args[0]);
        var dst = EnsureObjectById(connection, null, args[2]);
        var srcKind = args[0].Split(':', 2)[0];
        var dstKind = args[2].Split(':', 2)[0];
        if (!string.Equals(srcKind, Convert.ToString(relation[0]), StringComparison.OrdinalIgnoreCase) || !string.Equals(dstKind, Convert.ToString(relation[1]), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("link endpoints do not match relation kind pair");
        var cyclePolicy = Convert.ToString(relation[2]) ?? "allow";
        if (cyclePolicy != "allow" && (src == dst || ObjectLinkReachable(connection, dst, src)))
            throw new InvalidOperationException("link would create a forbidden cycle");
        var existing = QuerySingle(connection, "SELECT id FROM object_link WHERE src_object_id=@src AND rel=@rel AND dst_object_id=@dst", cmd =>
        {
            cmd.Parameters.AddWithValue("@src", src);
            cmd.Parameters.AddWithValue("@rel", args[1]);
            cmd.Parameters.AddWithValue("@dst", dst);
        });
        if (existing is not null) { WriteJson(new { ok = true, id = existing[0], existing = true }); return 0; }
        var id = "lnk-" + Guid.NewGuid().ToString("N")[..12];
        using var transaction = BeginWrite(connection);
        using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = "INSERT INTO object_link(id,src_object_id,rel,dst_object_id,status,rationale,created_at) VALUES(@id,@src,@rel,@dst,@status,@rationale,@now)";
        insert.Parameters.AddWithValue("@id", id);
        insert.Parameters.AddWithValue("@src", src);
        insert.Parameters.AddWithValue("@rel", args[1]);
        insert.Parameters.AddWithValue("@dst", dst);
        insert.Parameters.AddWithValue("@status", status);
        insert.Parameters.AddWithValue("@rationale", (object?)rationale ?? DBNull.Value);
        insert.Parameters.AddWithValue("@now", Now());
        insert.ExecuteNonQuery();
        LogEvent(connection, "object.link.added", JsonSerializer.Serialize(new { id, src, rel = args[1], dst, status, rationale }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, id, src = args[0], rel = args[1], dst = args[2], status });
        return 0;
    }

    private static int LinkList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT id,src_object_id,rel,dst_object_id,status,rationale,created_at FROM object_link ORDER BY created_at", null);
        WriteJson(rows.Select(row => new { id = row[0], src = row[1], rel = row[2], dst = row[3], status = row[4], rationale = row[5], created_at = row[6] }).ToList());
        return 0;
    }

    private static int LinkValidate(SqliteConnection connection)
    {
        var issues = new List<object>();
        var dangling = Scalar(connection, "SELECT COUNT(*) FROM object_link l LEFT JOIN object_registry s ON s.object_id=l.src_object_id LEFT JOIN object_registry d ON d.object_id=l.dst_object_id WHERE s.object_id IS NULL OR d.object_id IS NULL");
        if (dangling != 0) issues.Add(new { kind = "dangling_registry_ref", count = dangling });
        var unknown = QueryAll(connection, "SELECT l.id,l.rel FROM object_link l LEFT JOIN relation_registry r ON r.rel=l.rel WHERE r.rel IS NULL", null);
        foreach (var row in unknown) issues.Add(new { kind = "unknown_relation", id = row[0], rel = row[1] });
        var badPairs = QueryAll(connection, "SELECT l.id,l.src_object_id,l.rel,l.dst_object_id FROM object_link l JOIN relation_registry r ON r.rel=l.rel JOIN object_registry s ON s.object_id=l.src_object_id JOIN object_registry d ON d.object_id=l.dst_object_id WHERE s.kind<>r.src_kind OR d.kind<>r.dst_kind", null);
        foreach (var row in badPairs) issues.Add(new { kind = "illegal_kind_pair", id = row[0], src = row[1], rel = row[2], dst = row[3] });
        var missingRationale = Scalar(connection, "SELECT COUNT(*) FROM object_link l JOIN relation_registry r ON r.rel=l.rel WHERE l.status='accepted' AND r.requires_rationale<>0 AND (l.rationale IS NULL OR trim(l.rationale)='')");
        if (missingRationale != 0) issues.Add(new { kind = "accepted_without_rationale", count = missingRationale });
        var cycles = ObjectLinkCycles(connection);
        foreach (var cycle in cycles) issues.Add(new { kind = "forbidden_cycle", path = cycle });
        var total = Scalar(connection, "SELECT COUNT(*) FROM object_link");
        WriteJson(new { ok = issues.Count == 0, links = total, issues });
        return issues.Count == 0 ? 0 : 1;
    }

    private static string EnsureObjectById(SqliteConnection connection, SqliteTransaction? transaction, string objectId)
    {
        var parts = objectId.Split(':', 2);
        if (parts.Length != 2 || string.IsNullOrWhiteSpace(parts[0]) || string.IsNullOrWhiteSpace(parts[1])) throw new ArgumentException("object id must be kind:sourceId");
        return EnsureObject(connection, transaction, parts[0], parts[1]);
    }

    private static string EnsureObject(SqliteConnection connection, SqliteTransaction? transaction, string kind, string sourceId, string? lifecycle = null)
    {
        var id = ObjectId(kind, sourceId);
        using (var exists = connection.CreateCommand())
        {
            exists.Transaction = transaction;
            exists.CommandText = "SELECT COUNT(*) FROM object_registry WHERE object_id=@id";
            exists.Parameters.AddWithValue("@id", id);
            if (Convert.ToInt64(exists.ExecuteScalar()) != 0) return id;
        }
        if (!ObjectSources.TryGetValue(kind, out var source)) throw new ArgumentException("unknown object kind: " + kind);
        using (var sourceCheck = connection.CreateCommand())
        {
            sourceCheck.Transaction = transaction;
            sourceCheck.CommandText = $"SELECT COUNT(*) FROM {source.Table} WHERE {source.Column}=@id";
            sourceCheck.Parameters.AddWithValue("@id", sourceId);
            if (Convert.ToInt64(sourceCheck.ExecuteScalar()) == 0) throw new ArgumentException("object not found: " + id);
        }
        var now = Now();
        using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = "INSERT INTO object_registry(object_id,kind,bounded_context,source_id,lifecycle,created_at) VALUES(@id,@kind,@ctx,@source,@life,@now)";
        insert.Parameters.AddWithValue("@id", id);
        insert.Parameters.AddWithValue("@kind", kind);
        insert.Parameters.AddWithValue("@ctx", ObjectContext(kind));
        insert.Parameters.AddWithValue("@source", sourceId);
        insert.Parameters.AddWithValue("@life", lifecycle ?? "active");
        insert.Parameters.AddWithValue("@now", now);
        insert.ExecuteNonQuery();
        return id;
    }

    private static bool ObjectLinkReachable(SqliteConnection connection, string start, string target)
    {
        var edges = QueryAll(connection, "SELECT l.src_object_id,l.dst_object_id FROM object_link l JOIN relation_registry r ON r.rel=l.rel WHERE r.cycle_policy IN ('dag','forbid')", null);
        var graph = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var row in edges)
        {
            var from = Convert.ToString(row[0])!;
            var to = Convert.ToString(row[1])!;
            if (!graph.TryGetValue(from, out var list)) graph[from] = list = new List<string>();
            list.Add(to);
        }
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var stack = new Stack<string>();
        stack.Push(start);
        while (stack.Count > 0)
        {
            var current = stack.Pop();
            if (current == target) return true;
            if (!seen.Add(current) || !graph.TryGetValue(current, out var next)) continue;
            foreach (var item in next) stack.Push(item);
        }
        return false;
    }

    private static List<string> ObjectLinkCycles(SqliteConnection connection)
    {
        var edges = QueryAll(connection, "SELECT l.src_object_id,l.dst_object_id FROM object_link l JOIN relation_registry r ON r.rel=l.rel WHERE r.cycle_policy IN ('dag','forbid')", null);
        var graph = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var row in edges)
        {
            var from = Convert.ToString(row[0])!;
            var to = Convert.ToString(row[1])!;
            if (!graph.TryGetValue(from, out var list)) graph[from] = list = new List<string>();
            list.Add(to);
        }
        var state = new Dictionary<string, int>(StringComparer.Ordinal);
        var cycles = new List<string>();
        var path = new List<string>();
        void Visit(string node)
        {
            state[node] = 1;
            path.Add(node);
            if (graph.TryGetValue(node, out var next))
                foreach (var child in next)
                {
                    if (!state.TryGetValue(child, out var st)) st = 0;
                    if (st == 0) Visit(child);
                    else if (st == 1) cycles.Add(string.Join(" -> ", path.SkipWhile(item => item != child).Append(child)));
                }
            path.RemoveAt(path.Count - 1);
            state[node] = 2;
        }
        foreach (var node in graph.Keys) if (!state.ContainsKey(node)) Visit(node);
        return cycles;
    }
}
