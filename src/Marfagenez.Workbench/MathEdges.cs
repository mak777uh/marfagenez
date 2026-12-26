using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] MinimalMathEdgeRels = { "depends_on", "qualifies", "refutes", "contradicts" };

    private static int MathEdgeCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 2 && args[0] == "add") return MathEdgeAdd(connection, args[1], options);
        if (args.Count == 2 && args[0] == "accept") return MathEdgeAccept(connection, args[1], options);
        if (args.Count == 1 && args[0] == "list") return MathEdgeList(connection, options);
        throw new ArgumentException("usage: math edge add <edge-id> --src ASSERTION --rel depends_on|qualifies|refutes|contradicts --dst ASSERTION --rationale TEXT [--provenance JSON] | math edge accept <edge-id> --rationale TEXT | math edge list [--rel REL] [--status STATUS]");
    }

    private static int MathEdgeAdd(SqliteConnection connection, string edgeId, Dictionary<string, string> options)
    {
        RequireV1Actor(connection, options, "mathematician");
        var src = RequireNonEmptyText(options.GetValueOrDefault("src"), "--src");
        var rel = options.GetValueOrDefault("rel") ?? throw new ArgumentException("--rel is required");
        if (rel == "defines") throw new ArgumentException("defines is canonical in math_definition_v1; use 'math definition add <definition-assertion> <concept>' so the binding cannot diverge");
        if (!MinimalMathEdgeRels.Contains(rel)) throw new ArgumentException("minimal V1 math edge rel must be depends_on|qualifies|refutes|contradicts; defines is canonical in math_definition_v1");
        var dst = RequireNonEmptyText(options.GetValueOrDefault("dst"), "--dst");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        if (string.Equals(src, dst, StringComparison.Ordinal)) throw new ArgumentException("math edge cannot be a self-edge");
        var srcRow = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", src))
            ?? throw new ArgumentException("edge source assertion not found: " + src);
        var srcKind = Convert.ToString(srcRow[0]);
        var dstRow = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", dst))
            ?? throw new ArgumentException("edge destination assertion not found: " + dst);
        if (rel == "qualifies" && srcKind is not ("assumption" or "hypothesis"))
            throw new ArgumentException("qualifies edge requires source assertion kind=assumption or hypothesis");
        if (rel == "refutes" && srcKind != "counterexample")
            throw new ArgumentException("refutes edge requires source assertion kind=counterexample");
        if (rel == "counterexample" && dstRow is null) throw new InvalidOperationException("unreachable");
        var srcSnapshot = MathAssertionSnapshot(connection, src);
        var dstSnapshot = MathAssertionSnapshot(connection, dst);
        var provenance = BuildEdgeProvenance(connection, rel, srcSnapshot, dstSnapshot, options.GetValueOrDefault("provenance"));
        if (rel == "depends_on" && MathEdgeReaches(connection, dst, src, "depends_on", new[] { "candidate", "accepted" }))
            throw new ArgumentException("depends_on edge would create a cycle");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_edge_v1(edge_id,src_kind,src_id,rel,dst_kind,dst_id,status,rationale,provenance_json,created_by,created_at) VALUES(@id,'assertion',@src,@rel,'assertion',@dst,'candidate',@rationale,@prov,@by,@now)";
            cmd.Parameters.AddWithValue("@id", edgeId);
            cmd.Parameters.AddWithValue("@src", src);
            cmd.Parameters.AddWithValue("@rel", rel);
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
        WriteJson(new { ok = true, edge_id = edgeId, src_id = src, rel, dst_id = dst, status = "candidate", provenance_complete = provenance != "{}" });
        return 0;
    }

    private static int MathEdgeAccept(SqliteConnection connection, string edgeId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var row = QuerySingle(connection, "SELECT src_id,rel,dst_id,status,created_by,provenance_json FROM math_edge_v1 WHERE edge_id=@id", cmd => cmd.Parameters.AddWithValue("@id", edgeId))
            ?? throw new ArgumentException("math edge not found: " + edgeId);
        var status = Convert.ToString(row[3]) ?? "candidate";
        if (status != "candidate") throw new InvalidOperationException("only a candidate math edge can be accepted; current status: " + status);
        var reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown";
        var creator = row[4] is DBNull ? null : Convert.ToString(row[4]);
        if (string.IsNullOrWhiteSpace(creator)) throw new InvalidOperationException("edge creator provenance is missing");
        if (string.Equals(creator, reviewer, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("edge reviewer must differ from its creator (reviewer != created_by)");
        var src = Convert.ToString(row[0])!;
        var rel = Convert.ToString(row[1])!;
        var dst = Convert.ToString(row[2])!;
        var provenance = Convert.ToString(row[5]) ?? "{}";
        var staleReasons = ValidateEdgeProvenance(connection, provenance, rel, src, dst);
        if (staleReasons.Count > 0)
            throw new InvalidOperationException("edge cannot be accepted: provenance is incomplete, malformed, or endpoint revisions changed: " + string.Join(",", staleReasons));
        using var transaction = BeginWrite(connection);
        if (rel == "depends_on" && MathEdgeReaches(connection, dst, src, "depends_on", new[] { "accepted" }))
            throw new InvalidOperationException("accepted depends_on edge would create a cycle");
        V1Exec(connection, transaction, "UPDATE math_edge_v1 SET status='accepted', reviewed_by=@by, reviewed_at=@now, review_rationale=@rationale WHERE edge_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@by", reviewer); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@id", edgeId); });
        LogV1Row(connection, transaction, "math_edge_v1", "edge_id", edgeId);
        LogEvent(connection, "math.v1.edge.accepted", JsonSerializer.Serialize(new { edge_id = edgeId, reviewer }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, edge_id = edgeId, status = "accepted", reviewed_by = reviewer, endpoints_current = true });
        return 0;
    }

    private static int MathEdgeList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rel = options.GetValueOrDefault("rel");
        var status = options.GetValueOrDefault("status");
        var rows = QueryAll(connection, "SELECT edge_id,src_kind,src_id,rel,dst_kind,dst_id,status,rationale,provenance_json,created_by,reviewed_by,reviewed_at,review_rationale,created_at FROM math_edge_v1 WHERE (@rel IS NULL OR rel=@rel) AND (@status IS NULL OR status=@status) ORDER BY created_at",
            cmd => { cmd.Parameters.AddWithValue("@rel", (object?)rel ?? DBNull.Value); cmd.Parameters.AddWithValue("@status", (object?)status ?? DBNull.Value); });
        WriteJson(rows.Select(r =>
        {
            var edgeStatus = Convert.ToString(r[6]) ?? "candidate";
            var staleReasons = ValidateEdgeProvenance(connection, Convert.ToString(r[8]) ?? "{}", Convert.ToString(r[3])!, Convert.ToString(r[2])!, Convert.ToString(r[5])!);
            var current = staleReasons.Count == 0;
            return new
            {
                edge_id = r[0], src_kind = r[1], src_id = r[2], rel = r[3], dst_kind = r[4], dst_id = r[5], status = edgeStatus,
                effective_status = edgeStatus == "accepted" && !current ? "stale" : edgeStatus,
                endpoints_current = current, stale_flags = staleReasons,
                rationale = r[7], provenance_json = r[8], created_by = r[9], reviewed_by = r[10], reviewed_at = r[11], review_rationale = r[12], created_at = r[13]
            };
        }).ToList());
        return 0;
    }

    private static string MathAssertionSnapshot(SqliteConnection connection, string assertionId)
    {
        var row = QuerySingle(connection, "SELECT a.kind,a.current_revision,r.content_sha256 FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id",
            cmd => cmd.Parameters.AddWithValue("@id", assertionId)) ?? throw new ArgumentException("assertion snapshot not found: " + assertionId);
        return CanonicalJsonV1(JsonSerializer.Serialize(new { id = assertionId, kind = Convert.ToString(row[0]), revision_no = Convert.ToInt32(row[1]), content_sha256 = Convert.ToString(row[2]) }));
    }

    private static string BuildEdgeProvenance(SqliteConnection connection, string rel, string srcSnapshot, string dstSnapshot, string? rawProvenance)
    {
        if (string.IsNullOrWhiteSpace(rawProvenance)) return "{}";
        JsonDocument document;
        try { document = JsonDocument.Parse(rawProvenance); }
        catch (JsonException) { throw new ArgumentException("--provenance must be valid JSON"); }
        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) throw new ArgumentException("--provenance must be a JSON object");
            foreach (var property in root.EnumerateObject())
                if (property.Name is not ("schema" or "evidence_ref" or "notes"))
                    throw new ArgumentException("--provenance has unknown field: " + property.Name);
            if (root.TryGetProperty("schema", out var schema) && (schema.ValueKind != JsonValueKind.String || schema.GetString() != "math-edge-provenance-v1"))
                throw new ArgumentException("--provenance schema must be math-edge-provenance-v1");
            if (!root.TryGetProperty("evidence_ref", out var evidence) || evidence.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(evidence.GetString()))
                throw new ArgumentException("--provenance requires non-empty evidence_ref");
            string? notes = null;
            if (root.TryGetProperty("notes", out var noteElement))
            {
                if (noteElement.ValueKind != JsonValueKind.String) throw new ArgumentException("--provenance notes must be a string");
                notes = noteElement.GetString();
            }
            var src = JsonDocument.Parse(srcSnapshot).RootElement.Clone();
            var dst = JsonDocument.Parse(dstSnapshot).RootElement.Clone();
            var payload = JsonSerializer.Serialize(new
            {
                schema = "math-edge-provenance-v1",
                rel,
                src,
                dst,
                evidence_ref = evidence.GetString(),
                notes
            });
            return CanonicalJsonV1(payload);
        }
    }

    private static List<string> ValidateEdgeProvenance(SqliteConnection connection, string provenance, string rel, string src, string dst)
    {
        var reasons = new List<string>();
        if (string.IsNullOrWhiteSpace(provenance) || provenance == "{}") { reasons.Add("provenance_missing"); return reasons; }
        try
        {
            using var document = JsonDocument.Parse(provenance);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) { reasons.Add("provenance_malformed"); return reasons; }
            if (!root.TryGetProperty("schema", out var schema) || schema.ValueKind != JsonValueKind.String || schema.GetString() != "math-edge-provenance-v1")
                reasons.Add("schema_invalid");
            if (!root.TryGetProperty("rel", out var relElement) || relElement.ValueKind != JsonValueKind.String || relElement.GetString() != rel)
                reasons.Add("relation_mismatch");
            if (!root.TryGetProperty("evidence_ref", out var evidence) || evidence.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(evidence.GetString()))
                reasons.Add("evidence_ref_missing");
            if (!root.TryGetProperty("src", out var srcSnap) || srcSnap.ValueKind != JsonValueKind.Object) reasons.Add("src_snapshot_missing");
            else if (!string.Equals(CanonicalJsonV1(srcSnap.GetRawText()), MathAssertionSnapshot(connection, src), StringComparison.Ordinal))
                reasons.Add("src_revision_changed");
            if (!root.TryGetProperty("dst", out var dstSnap) || dstSnap.ValueKind != JsonValueKind.Object) reasons.Add("dst_snapshot_missing");
            else if (!string.Equals(CanonicalJsonV1(dstSnap.GetRawText()), MathAssertionSnapshot(connection, dst), StringComparison.Ordinal))
                reasons.Add("dst_revision_changed");
        }
        catch (JsonException) { reasons.Add("provenance_malformed"); }
        catch (ArgumentException) { reasons.Add("endpoint_missing"); }
        return reasons;
    }

    private static bool MathEdgeReaches(SqliteConnection connection, string from, string target, string rel, string[] allowedStatuses)
    {
        var edges = QueryAll(connection, "SELECT edge_id,src_id,dst_id,status,provenance_json FROM math_edge_v1 WHERE rel=@rel", cmd => cmd.Parameters.AddWithValue("@rel", rel));
        var graph = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var row in edges)
        {
            if (!allowedStatuses.Contains(Convert.ToString(row[3]) ?? "candidate", StringComparer.Ordinal)) continue;
            if (allowedStatuses.Contains("accepted", StringComparer.Ordinal) && Convert.ToString(row[3]) == "accepted" &&
                ValidateEdgeProvenance(connection, Convert.ToString(row[4]) ?? "{}", rel, Convert.ToString(row[1])!, Convert.ToString(row[2])!).Count > 0)
                continue;
            var src = Convert.ToString(row[1])!;
            if (!graph.TryGetValue(src, out var list)) graph[src] = list = new List<string>();
            list.Add(Convert.ToString(row[2])!);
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
