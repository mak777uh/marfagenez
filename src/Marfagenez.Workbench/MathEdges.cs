using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] MinimalMathEdgeRels = { "defines", "depends_on", "qualifies", "refutes", "contradicts" };

    private static int MathEdgeCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 2 && args[0] == "add") return MathEdgeAdd(connection, args[1], options);
        if (args.Count == 2 && args[0] == "accept") return MathEdgeAccept(connection, args[1], options);
        if (args.Count == 1 && args[0] == "list") return MathEdgeList(connection, options);
        throw new ArgumentException("usage: math edge add <edge-id> --src ASSERTION --rel defines|depends_on|qualifies|refutes|contradicts --dst ID --rationale TEXT [--provenance JSON] | math edge accept <edge-id> --rationale TEXT | math edge list [--rel REL] [--status STATUS]");
    }

    private static int MathEdgeAdd(SqliteConnection connection, string edgeId, Dictionary<string, string> options)
    {
        RequireRoleActor(connection, options, "mathematician");
        var src = RequireNonEmptyText(options.GetValueOrDefault("src"), "--src");
        var rel = options.GetValueOrDefault("rel") ?? throw new ArgumentException("--rel is required");
        if (!MinimalMathEdgeRels.Contains(rel)) throw new ArgumentException("minimal V1 math edge rel must be defines|depends_on|qualifies|refutes|contradicts");
        var dst = RequireNonEmptyText(options.GetValueOrDefault("dst"), "--dst");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var provenance = options.GetValueOrDefault("provenance") ?? "{}";
        EnsureJson(provenance, "--provenance");
        if (string.Equals(src, dst, StringComparison.Ordinal)) throw new ArgumentException("math edge cannot be a self-edge");
        var srcRow = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", src))
            ?? throw new ArgumentException("edge source assertion not found: " + src);
        var srcKind = Convert.ToString(srcRow[0]);
        if (rel == "defines")
        {
            if (srcKind != "definition") throw new ArgumentException("defines edge requires source assertion kind=definition");
            if (Scalar(connection, "SELECT COUNT(*) FROM math_concept_v1 WHERE concept_id=@id", cmd => cmd.Parameters.AddWithValue("@id", dst)) == 0)
                throw new ArgumentException("defines edge destination concept not found: " + dst);
        }
        else
        {
            if (Scalar(connection, "SELECT COUNT(*) FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", dst)) == 0)
                throw new ArgumentException("edge destination assertion not found: " + dst);
            if (rel == "qualifies" && srcKind is not ("assumption" or "hypothesis"))
                throw new ArgumentException("qualifies edge requires source assertion kind=assumption or hypothesis");
            if (rel == "refutes" && srcKind != "counterexample")
                throw new ArgumentException("refutes edge requires source assertion kind=counterexample");
            if (rel is "depends_on" or "contradicts" or "qualifies" or "refutes")
            {
                if (rel == "depends_on" && MathEdgeReaches(connection, dst, src, "depends_on", new[] { "candidate", "accepted" }))
                    throw new ArgumentException("depends_on edge would create a cycle");
            }
        }
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_edge_v1(edge_id,src_kind,src_id,rel,dst_kind,dst_id,status,rationale,provenance_json,created_by,created_at) VALUES(@id,'assertion',@src,@rel,@dstkind,@dst,'candidate',@rationale,@prov,@by,@now)";
            cmd.Parameters.AddWithValue("@id", edgeId);
            cmd.Parameters.AddWithValue("@src", src);
            cmd.Parameters.AddWithValue("@rel", rel);
            cmd.Parameters.AddWithValue("@dstkind", rel == "defines" ? "concept" : "assertion");
            cmd.Parameters.AddWithValue("@dst", dst);
            cmd.Parameters.AddWithValue("@rationale", rationale);
            cmd.Parameters.AddWithValue("@prov", provenance);
            cmd.Parameters.AddWithValue("@by", CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_edge_v1", "edge_id", edgeId);
        LogEvent(connection, "math.v1.edge.added", JsonSerializer.Serialize(new { id = edgeId, src, rel, dst }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, edge_id = edgeId, src_id = src, rel, dst_id = dst, status = "candidate" });
        return 0;
    }

    private static int MathEdgeAccept(SqliteConnection connection, string edgeId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var row = QuerySingle(connection, "SELECT src_id,rel,dst_id,status,created_by FROM math_edge_v1 WHERE edge_id=@id", cmd => cmd.Parameters.AddWithValue("@id", edgeId))
            ?? throw new ArgumentException("math edge not found: " + edgeId);
        var status = Convert.ToString(row[3]) ?? "candidate";
        if (status != "candidate") throw new InvalidOperationException("only a candidate math edge can be accepted; current status: " + status);
        var reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown";
        var creator = row[4] is DBNull ? null : Convert.ToString(row[4]);
        if (!string.IsNullOrWhiteSpace(creator) && string.Equals(creator, reviewer, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("edge reviewer must differ from its creator (reviewer != created_by)");
        if (Convert.ToString(row[1]) == "depends_on" && MathEdgeReaches(connection, Convert.ToString(row[2])!, Convert.ToString(row[0])!, "depends_on", new[] { "accepted" }))
            throw new InvalidOperationException("accepted depends_on edge would create a cycle");
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE math_edge_v1 SET status='accepted', reviewed_by=@by, reviewed_at=@now, review_rationale=@rationale WHERE edge_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@by", reviewer); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@id", edgeId); });
        LogV1Row(connection, transaction, "math_edge_v1", "edge_id", edgeId);
        LogEvent(connection, "math.v1.edge.accepted", JsonSerializer.Serialize(new { edge_id = edgeId, reviewer }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, edge_id = edgeId, status = "accepted", reviewed_by = reviewer });
        return 0;
    }

    private static int MathEdgeList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rel = options.GetValueOrDefault("rel");
        var status = options.GetValueOrDefault("status");
        var rows = QueryAll(connection, "SELECT edge_id,src_kind,src_id,rel,dst_kind,dst_id,status,rationale,provenance_json,created_by,reviewed_by,reviewed_at,review_rationale,created_at FROM math_edge_v1 WHERE (@rel IS NULL OR rel=@rel) AND (@status IS NULL OR status=@status) ORDER BY created_at",
            cmd => { cmd.Parameters.AddWithValue("@rel", (object?)rel ?? DBNull.Value); cmd.Parameters.AddWithValue("@status", (object?)status ?? DBNull.Value); });
        WriteJson(rows.Select(r => new
        {
            edge_id = r[0], src_kind = r[1], src_id = r[2], rel = r[3], dst_kind = r[4], dst_id = r[5], status = r[6],
            rationale = r[7], provenance_json = r[8], created_by = r[9], reviewed_by = r[10], reviewed_at = r[11], review_rationale = r[12], created_at = r[13]
        }).ToList());
        return 0;
    }

    private static bool MathEdgeReaches(SqliteConnection connection, string from, string target, string rel, string[] allowedStatuses)
    {
        var edges = QueryAll(connection, "SELECT src_id,dst_id,status FROM math_edge_v1 WHERE rel=@rel", cmd => cmd.Parameters.AddWithValue("@rel", rel));
        var graph = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var row in edges)
        {
            if (!allowedStatuses.Contains(Convert.ToString(row[2]) ?? "candidate", StringComparer.Ordinal)) continue;
            var src = Convert.ToString(row[0])!;
            if (!graph.TryGetValue(src, out var list)) graph[src] = list = new List<string>();
            list.Add(Convert.ToString(row[1])!);
        }
        var visited = new HashSet<string>(StringComparer.Ordinal);
        var queue = new Queue<string>();
        queue.Enqueue(from);
        while (queue.Count > 0)
        {
            var current = queue.Dequeue();
            if (!visited.Add(current)) continue;
            if (string.Equals(current, target, StringComparison.Ordinal)) return true;
            if (!graph.TryGetValue(current, out var next)) continue;
            foreach (var id in next) if (!visited.Contains(id)) queue.Enqueue(id);
        }
        return false;
    }
}
