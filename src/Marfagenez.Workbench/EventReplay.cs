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
        var matches = string.Equals(currentJson, replayedJson, StringComparison.Ordinal);
        WriteJson(new { ok = matches, projection = "object_link", current_links = current.Count, replayed_links = replayed.Count, replay_limited_to = "object.link.added; full Graph V1 projections are added in P2" });
        return matches ? 0 : 1;
    }
}
