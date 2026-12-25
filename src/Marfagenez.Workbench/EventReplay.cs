using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static string? CurrentActorKind;
    private static string? CurrentActorId;

    private static string EventHashV2(string prevHash, string type, string payload, string createdAt, string? actorKind, string? actorId,
        string? aggregateKind, string? aggregateId, int? aggregateRevision, string? correlationId, string? causationId, string? idempotencyKey)
    {
        var builder = new StringBuilder();
        void Add(string? value)
        {
            if (value is null) { builder.Append("-1:"); return; }
            builder.Append(Encoding.UTF8.GetByteCount(value)).Append(':').Append(value);
        }
        Add("2");
        Add(prevHash);
        Add(type);
        Add(payload);
        Add(createdAt);
        Add(actorKind);
        Add(actorId);
        Add(aggregateKind);
        Add(aggregateId);
        Add(aggregateRevision?.ToString());
        Add(correlationId);
        Add(causationId);
        Add(idempotencyKey);
        return Sha256(builder.ToString());
    }

    private static (string? Kind, string? Id, int? Revision) EventAggregate(SqliteConnection connection, SqliteTransaction transaction, string type, string payload)
    {
        var kind = type.Contains('.') ? type[..type.IndexOf('.')] : type;
        string? id = null;
        try
        {
            using var document = JsonDocument.Parse(payload);
            if (document.RootElement.ValueKind == JsonValueKind.Object &&
                document.RootElement.TryGetProperty("id", out var idElement) && idElement.ValueKind == JsonValueKind.String)
                id = idElement.GetString();
        }
        catch (JsonException) { }
        if (string.IsNullOrWhiteSpace(id)) return (kind, null, null);
        var count = Scalar(connection, "SELECT COUNT(*) FROM event WHERE aggregate_kind=@kind AND aggregate_id=@id", cmd =>
        {
            cmd.Transaction = transaction;
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@id", id);
        });
        return (kind, id, checked((int)count + 1));
    }

    private static string? DbString(object? value) => value is null or DBNull ? null : Convert.ToString(value);

    private static object? VerifyEventChain(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT seq,type,payload,prev_hash,hash,created_at,hash_version,payload_sha256,actor_kind,actor_id,aggregate_kind,aggregate_id,aggregate_revision,correlation_id,causation_id,idempotency_key FROM event ORDER BY seq", null);
        var previous = "";
        foreach (var row in rows)
        {
            var seq = Convert.ToInt64(row[0]);
            var type = (string)row[1]!;
            var payload = (string)row[2]!;
            var storedPrev = (string)row[3]!;
            var storedHash = (string)row[4]!;
            var createdAt = (string)row[5]!;
            var hashVersion = row[6] is DBNull ? 1 : Convert.ToInt32(row[6]);
            var expected = hashVersion == 1
                ? Sha256(storedPrev + "|" + type + "|" + payload + "|" + createdAt)
                : EventHashV2(storedPrev, type, payload, createdAt, DbString(row[8]), DbString(row[9]), DbString(row[10]), DbString(row[11]),
                    row[12] is DBNull ? null : Convert.ToInt32(row[12]), DbString(row[13]), DbString(row[14]), DbString(row[15]));
            if (!string.Equals(storedPrev, previous, StringComparison.Ordinal))
                return new { seq, reason = "prev_hash mismatch" };
            if (!string.Equals(storedHash, expected, StringComparison.Ordinal))
                return new { seq, reason = "hash mismatch" };
            if (row[7] is not DBNull && !string.Equals(DbString(row[7]), Sha256(payload), StringComparison.Ordinal))
                return new { seq, reason = "payload hash mismatch" };
            previous = storedHash;
        }
        return null;
    }

    private static int EventReplay(SqliteConnection connection)
    {
        var current = QueryAll(connection, "SELECT id,src_object_id,rel,dst_object_id,status,rationale FROM object_link ORDER BY id", null)
            .Select(row => new { id = DbString(row[0]), src = DbString(row[1]), rel = DbString(row[2]), dst = DbString(row[3]), status = DbString(row[4]), rationale = DbString(row[5]) })
            .ToList();
        var replayed = new List<object>();
        foreach (var row in QueryAll(connection, "SELECT payload FROM event WHERE type='object.link.added' ORDER BY json_extract(payload,'$.id')", null))
        {
            using var document = JsonDocument.Parse(Convert.ToString(row[0])!);
            var root = document.RootElement;
            replayed.Add(new
            {
                id = root.TryGetProperty("id", out var id) ? id.GetString() : null,
                src = root.TryGetProperty("src", out var src) ? src.GetString() : null,
                rel = root.TryGetProperty("rel", out var rel) ? rel.GetString() : null,
                dst = root.TryGetProperty("dst", out var dst) ? dst.GetString() : null,
                status = root.TryGetProperty("status", out var status) ? status.GetString() : null,
                rationale = root.TryGetProperty("rationale", out var rationale) && rationale.ValueKind == JsonValueKind.String ? rationale.GetString() : null
            });
        }
        var currentJson = JsonSerializer.Serialize(current);
        var replayedJson = JsonSerializer.Serialize(replayed);
        var linkMatches = string.Equals(currentJson, replayedJson, StringComparison.Ordinal);
        var graphTables = new[]
        {
            "math_concept_v1", "math_assertion_v1", "math_assertion_revision_v1", "math_definition_v1",
            "math_proof_v1", "math_acceptance_v1", "sci_work_v1", "sci_work_version_v1",
            "sci_provider_snapshot_v1", "sci_evidence_passage_v1", "sci_stance_edge_v1", "sci_citation_v1"
        };
        var replayedRows = graphTables.ToDictionary(table => table, _ => new Dictionary<string, string>(StringComparer.Ordinal));
        foreach (var row in QueryAll(connection, "SELECT payload FROM event WHERE type='graph.v1.row' ORDER BY seq", null))
        {
            using var document = JsonDocument.Parse(Convert.ToString(row[0])!);
            var root = document.RootElement;
            var table = root.GetProperty("table").GetString()!;
            var key = root.GetProperty("key").GetString()!;
            if (replayedRows.ContainsKey(table)) replayedRows[table][key] = root.GetProperty("row").GetRawText();
        }
        var mismatches = new List<object>();
        foreach (var table in graphTables)
        {
            var currentRows = QueryAll(connection, $"SELECT * FROM {table}", null)
                .Select(row => JsonSerializer.Serialize(row.Select(value => value is DBNull ? null : value).ToArray()))
                .OrderBy(text => text, StringComparer.Ordinal).ToList();
            var eventsRows = replayedRows[table].Values.OrderBy(text => text, StringComparer.Ordinal).ToList();
            if (!currentRows.SequenceEqual(eventsRows, StringComparer.Ordinal))
                mismatches.Add(new { table, current_rows = currentRows.Count, replayed_rows = eventsRows.Count });
        }
        var matches = linkMatches && mismatches.Count == 0;
        WriteJson(new
        {
            ok = matches,
            projection = "object_link + graph_v1",
            current_links = current.Count,
            replayed_links = replayed.Count,
            graph_v1_tables = graphTables.Length,
            mismatches,
            replay_limited_to = "object.link.added and graph.v1.row events; legacy v0 tables and projections without row events are not reconstructed"
        });
        return matches ? 0 : 1;
    }

    private static void LogV1Row(SqliteConnection connection, SqliteTransaction transaction, string table, string keyColumn, string keyValue)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = $"SELECT * FROM {table} WHERE {keyColumn}=@key ORDER BY rowid LIMIT 1";
        command.Parameters.AddWithValue("@key", keyValue);
        using var reader = command.ExecuteReader();
        if (!reader.Read()) return;
        var values = new object?[reader.FieldCount];
        for (var index = 0; index < reader.FieldCount; index++)
            values[index] = reader.IsDBNull(index) ? null : reader.GetValue(index);
        LogEvent(connection, "graph.v1.row", JsonSerializer.Serialize(new { table, key = keyValue, row = values }), transaction);
    }
}
