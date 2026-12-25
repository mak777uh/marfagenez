using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int GraphCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("graph");
        return args[0].ToLowerInvariant() switch
        {
            "lineage" => GraphLineage(connection, args.Skip(1).ToList()),
            "impact" => GraphImpact(connection, args.Skip(1).ToList()),
            "conflicts" => GraphConflicts(connection, options),
            "digest" => GraphDigest(connection),
            _ => Unknown("graph " + args[0])
        };
    }

    private static int GraphDigest(SqliteConnection connection)
    {
        var tables = new[]
        {
            "math_concept_v1", "math_assertion_v1", "math_assertion_revision_v1", "math_definition_v1",
            "math_proof_v1", "math_acceptance_v1", "math_verification_v1", "math_formalization_v1", "math_waiver_v1", "sci_work_v1", "sci_work_version_v1",
            "sci_provider_snapshot_v1", "sci_evidence_passage_v1", "sci_stance_edge_v1", "sci_citation_v1", "sci_rights_record_v1",
            "object_registry", "object_link"
        };
        var builder = new System.Text.StringBuilder();
        var counts = new Dictionary<string, long>();
        foreach (var table in tables)
        {
            var rows = QueryAll(connection, $"SELECT * FROM {table} ORDER BY 1,2", null);
            counts[table] = rows.Count;
            builder.Append(table).Append('\n');
            builder.Append(JsonSerializer.Serialize(rows.Select(r => r.Select(v => v is DBNull ? null : v).ToArray()))).Append('\n');
        }
        var digest = Sha256(builder.ToString());
        WriteJson(new { ok = true, digest, counts });
        return 0;
    }

    private static int GraphLineage(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: graph lineage <object-id>");
        var id = args[0];
        var outbound = QueryAll(connection, "SELECT id,rel,dst_object_id,status,rationale,created_at FROM object_link WHERE src_object_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        var inbound = QueryAll(connection, "SELECT id,src_object_id,rel,status,rationale,created_at FROM object_link WHERE dst_object_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        WriteJson(new
        {
            object_id = id,
            outgoing = outbound.Select(r => new { id = r[0], rel = r[1], dst = r[2], status = r[3], rationale = r[4], created_at = r[5] }).ToList(),
            incoming = inbound.Select(r => new { id = r[0], src = r[1], rel = r[2], status = r[3], rationale = r[4], created_at = r[5] }).ToList()
        });
        return 0;
    }

    private static int GraphImpact(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: graph impact <object-id>");
        var start = args[0];
        var edges = QueryAll(connection, "SELECT src_object_id,rel,dst_object_id FROM object_link ORDER BY created_at", null);
        var graph = new Dictionary<string, List<(string Rel, string Dst)>>(StringComparer.Ordinal);
        foreach (var row in edges)
        {
            var src = Convert.ToString(row[0])!;
            if (!graph.TryGetValue(src, out var list)) graph[src] = list = new List<(string, string)>();
            list.Add((Convert.ToString(row[1])!, Convert.ToString(row[2])!));
        }
        var seen = new HashSet<string>(StringComparer.Ordinal) { start };
        var queue = new Queue<(string Id, int Depth)>();
        queue.Enqueue((start, 0));
        var affected = new List<object>();
        while (queue.Count > 0)
        {
            var (current, depth) = queue.Dequeue();
            if (!graph.TryGetValue(current, out var next)) continue;
            foreach (var edge in next)
            {
                if (!seen.Add(edge.Dst)) continue;
                affected.Add(new { id = edge.Dst, via_rel = edge.Rel, from = current, depth = depth + 1 });
                queue.Enqueue((edge.Dst, depth + 1));
            }
        }
        WriteJson(new { object_id = start, affected, count = affected.Count });
        return 0;
    }

    private static int GraphConflicts(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT l.id,l.src_object_id,l.dst_object_id,l.status,l.rationale,l.created_at,s.kind,d.kind FROM object_link l JOIN object_registry s ON s.object_id=l.src_object_id JOIN object_registry d ON d.object_id=l.dst_object_id WHERE l.rel='contradicts' ORDER BY l.created_at", null);
        WriteJson(new { conflicts = rows.Select(r => new { link_id = r[0], src = r[1], dst = r[2], status = r[3], rationale = r[4], created_at = r[5], src_kind = r[6], dst_kind = r[7] }).ToList() });
        return 0;
    }
}
