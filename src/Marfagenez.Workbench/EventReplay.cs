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
            "math_proof_v1", "math_acceptance_v1", "math_verification_v1", "math_formalization_v1", "math_waiver_v1", "math_edge_v1",
            "sci_work_v1", "sci_work_version_v1", "sci_provider_snapshot_v1", "sci_evidence_passage_v1", "sci_stance_edge_v1",
            "sci_citation_v1", "sci_rights_record_v1", "sci_passage_verification_v1", "sci_work_update_v1",
            "knowledge_note_v1", "knowledge_note_revision_v1", "knowledge_link_v1", "knowledge_task_v1"
        };
        var replayedRows = graphTables.ToDictionary(table => table, _ => new Dictionary<string, Dictionary<string, object?>>(StringComparer.Ordinal));
        foreach (var row in QueryAll(connection, "SELECT payload FROM event WHERE type='graph.v1.row' ORDER BY seq", null))
        {
            using var document = JsonDocument.Parse(Convert.ToString(row[0])!);
            var root = document.RootElement;
            var table = root.GetProperty("table").GetString()!;
            var key = root.GetProperty("key").GetString()!;
            if (!replayedRows.ContainsKey(table)) continue;
            var values = root.GetProperty("row").EnumerateArray().Select(JsonElementToValue).ToList();
            var mapped = new Dictionary<string, object?>(StringComparer.Ordinal);
            if (root.TryGetProperty("columns", out var columnsElement) && columnsElement.ValueKind == JsonValueKind.Array)
            {
                var index = 0;
                foreach (var column in columnsElement.EnumerateArray())
                {
                    mapped[column.GetString()!] = index < values.Count ? values[index] : null;
                    index++;
                }
            }
            else
            {
                mapped["__legacy_row"] = JsonSerializer.Serialize(values);
            }
            replayedRows[table][key] = mapped;
        }
        var mismatches = new List<object>();
        foreach (var table in graphTables)
        {
            var columns = ReadTableColumns(connection, table);
            var currentRows = QueryAll(connection, $"SELECT * FROM {table}", null).Select(row =>
            {
                var mapped = new Dictionary<string, object?>(StringComparer.Ordinal);
                for (var index = 0; index < columns.Count; index++)
                    mapped[columns[index].Name] = row[index] is DBNull ? null : row[index];
                return CanonicalReplayRow(mapped, columns);
            }).OrderBy(text => text, StringComparer.Ordinal).ToList();
            var eventsRows = replayedRows[table].Values.Select(mapped =>
            {
                if (mapped.TryGetValue("__legacy_row", out var legacy) && legacy is string legacyJson)
                {
                    mapped = new Dictionary<string, object?>(StringComparer.Ordinal);
                    var values = JsonSerializer.Deserialize<object?[]>(legacyJson) ?? Array.Empty<object?>();
                    for (var index = 0; index < columns.Count && index < values.Length; index++) mapped[columns[index].Name] = values[index];
                }
                return CanonicalReplayRow(mapped, columns);
            }).OrderBy(text => text, StringComparer.Ordinal).ToList();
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
            replay_limited_to = "object.link.added and graph.v1.row events; legacy v0 tables and projections without row events are not reconstructed; row comparison maps columns and ignores columns absent from older row events"
        });
        return matches ? 0 : 1;
    }

    private static void LogV1Row(SqliteConnection connection, SqliteTransaction transaction, string table, string keyColumn, string keyValue,
        string? secondKeyColumn = null, string? secondKeyValue = null)
    {
        var keyText = secondKeyColumn is null ? keyValue : Uri.EscapeDataString(keyValue) + "|" + Uri.EscapeDataString(secondKeyValue ?? "");
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = $"SELECT * FROM {table} WHERE {keyColumn}=@key" +
            (secondKeyColumn is null ? "" : $" AND {secondKeyColumn}=@key2") + " ORDER BY rowid LIMIT 1";
        command.Parameters.AddWithValue("@key", keyValue);
        if (secondKeyColumn is not null) command.Parameters.AddWithValue("@key2", secondKeyValue);
        using var reader = command.ExecuteReader();
        if (!reader.Read()) return;
        var columns = new string[reader.FieldCount];
        var values = new object?[reader.FieldCount];
        for (var index = 0; index < reader.FieldCount; index++)
        {
            columns[index] = reader.GetName(index);
            values[index] = reader.IsDBNull(index) ? null : reader.GetValue(index);
        }
        LogEvent(connection, "graph.v1.row", JsonSerializer.Serialize(new { table, key = keyText, columns, row = values, schema_version = CurrentSchemaVersion }), transaction);
    }

    private static object? JsonElementToValue(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Null or JsonValueKind.Undefined => null,
        JsonValueKind.String => element.GetString(),
        JsonValueKind.Number => element.TryGetInt64(out var integer) ? integer : element.GetDouble(),
        JsonValueKind.True => true,
        JsonValueKind.False => false,
        _ => element.GetRawText()
    };

    private static List<(string Name, object? DefaultValue)> ReadTableColumns(SqliteConnection connection, string table)
    {
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT name,dflt_value FROM pragma_table_info(@table) ORDER BY cid";
        command.Parameters.AddWithValue("@table", table);
        using var reader = command.ExecuteReader();
        var columns = new List<(string Name, object? DefaultValue)>();
        while (reader.Read())
            columns.Add((reader.GetString(0), ParseDefault(reader.IsDBNull(1) ? null : Convert.ToString(reader.GetValue(1)))));
        return columns;
    }

    private static object? ParseDefault(string? raw)
    {
        if (raw is null || raw.Equals("NULL", StringComparison.OrdinalIgnoreCase)) return null;
        if (raw.Length >= 2 && raw[0] == '\'' && raw[^1] == '\'') return raw[1..^1].Replace("''", "'", StringComparison.Ordinal);
        if (long.TryParse(raw, System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out var integer)) return integer;
        if (double.TryParse(raw, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var number)) return number;
        return raw;
    }

    private static string CanonicalReplayRow(Dictionary<string, object?> row, List<(string Name, object? DefaultValue)> columns)
    {
        var sorted = new SortedDictionary<string, object?>(StringComparer.Ordinal);
        foreach (var column in columns)
            sorted[column.Name] = row.TryGetValue(column.Name, out var value) ? value : column.DefaultValue;
        return JsonSerializer.Serialize(sorted);
    }
}
