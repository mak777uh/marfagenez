using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] RebuildGraphV1Tables =
    {
        "math_concept_v1", "math_assertion_v1", "math_assertion_revision_v1", "math_definition_v1",
        "math_proof_v1", "math_acceptance_v1", "math_verification_v1", "math_formalization_v1", "math_waiver_v1",
        "sci_work_v1", "sci_work_version_v1", "sci_provider_snapshot_v1",
        "sci_evidence_passage_v1", "sci_stance_edge_v1", "sci_citation_v1", "sci_rights_record_v1"
    };

    private static int EventRebuild(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 0) throw new ArgumentException("usage: event rebuild --to TARGET_DB");
        RequireExplicitActor(connection, options);
        var targetPath = Path.GetFullPath(options.GetValueOrDefault("to") ?? throw new ArgumentException("--to is required"));
        var sourcePath = Path.GetFullPath(connection.DataSource ?? throw new InvalidOperationException("source database missing"));
        if (string.Equals(sourcePath, targetPath, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("rebuild target must be a different database");
        if (File.Exists(targetPath) && new FileInfo(targetPath).Length != 0)
            throw new InvalidOperationException("rebuild target must be absent or an empty file: " + targetPath);
        var parent = Path.GetDirectoryName(targetPath);
        if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
        var sourceChainProblem = VerifyEventChain(connection);
        if (sourceChainProblem is not null)
            throw new InvalidOperationException("source event chain is invalid before rebuild: " + sourceChainProblem);

        var events = QueryAll(connection,
            "SELECT seq,type,payload,prev_hash,hash,created_at,hash_version,payload_sha256,actor_kind,actor_id,aggregate_kind,aggregate_id,aggregate_revision,correlation_id,causation_id,idempotency_key FROM event ORDER BY seq", null);
        using var target = Open(targetPath);
        EnsureSchema(target);
        using (var fkOff = target.CreateCommand())
        {
            fkOff.CommandText = "PRAGMA foreign_keys=OFF";
            fkOff.ExecuteNonQuery();
        }
        var rebuiltRows = 0;
        using (var tx = BeginWrite(target))
        {
            foreach (var eventRow in events)
            {
                using var insertEvent = target.CreateCommand();
                insertEvent.Transaction = tx;
                insertEvent.CommandText = "INSERT INTO event(seq,type,payload,prev_hash,hash,created_at,hash_version,payload_sha256,actor_kind,actor_id,aggregate_kind,aggregate_id,aggregate_revision,correlation_id,causation_id,idempotency_key) VALUES(@seq,@type,@payload,@prev,@hash,@created,@hv,@psha,@ak,@ai,@agk,@agi,@agr,@corr,@caus,@idem)";
                insertEvent.Parameters.AddWithValue("@seq", eventRow[0] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@type", eventRow[1] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@payload", eventRow[2] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@prev", eventRow[3] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@hash", eventRow[4] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@created", eventRow[5] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@hv", eventRow[6] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@psha", eventRow[7] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@ak", eventRow[8] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@ai", eventRow[9] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@agk", eventRow[10] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@agi", eventRow[11] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@agr", eventRow[12] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@corr", eventRow[13] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@caus", eventRow[14] ?? DBNull.Value);
                insertEvent.Parameters.AddWithValue("@idem", eventRow[15] ?? DBNull.Value);
                insertEvent.ExecuteNonQuery();
            }

            foreach (var eventRow in events)
            {
                if (!string.Equals(Convert.ToString(eventRow[1]), "graph.v1.row", StringComparison.Ordinal)) continue;
                using var document = JsonDocument.Parse(Convert.ToString(eventRow[2])!);
                var root = document.RootElement;
                var table = root.GetProperty("table").GetString()!;
                if (!RebuildGraphV1Tables.Contains(table, StringComparer.Ordinal)) continue;
                if (!root.TryGetProperty("columns", out var columnsElement) || columnsElement.ValueKind != JsonValueKind.Array)
                    throw new InvalidDataException($"UNRECOVERABLE: legacy graph.v1.row without columns for {table} at seq {eventRow[0]}");
                var columns = columnsElement.EnumerateArray().Select(c => c.GetString() ?? throw new InvalidDataException("empty column name in graph.v1.row")).ToArray();
                if (!root.TryGetProperty("row", out var rowElement) || rowElement.ValueKind != JsonValueKind.Array)
                    throw new InvalidDataException("graph.v1.row has no row array");
                var values = rowElement.EnumerateArray().Select(JsonElementToValue).ToArray();
                if (columns.Length != values.Length)
                    throw new InvalidDataException($"graph.v1.row column/value arity mismatch for {table} at seq {eventRow[0]}");
                UpsertRebuiltRow(target, tx, table, columns, values);
                rebuiltRows++;
            }
            tx.Commit();
        }
        using (var fkOn = target.CreateCommand())
        {
            fkOn.CommandText = "PRAGMA foreign_keys=ON";
            fkOn.ExecuteNonQuery();
        }

        var chainProblem = VerifyEventChain(target);
        var integrity = QuerySingle(target, "PRAGMA integrity_check", null);
        var fkProblems = QueryAll(target, "PRAGMA foreign_key_check", null);
        var sourceSnapshots = RebuildGraphV1Tables.ToDictionary(t => t, t => TableSnapshot(connection, t), StringComparer.Ordinal);
        var targetSnapshots = RebuildGraphV1Tables.ToDictionary(t => t, t => TableSnapshot(target, t), StringComparer.Ordinal);
        var mismatches = RebuildGraphV1Tables.Where(t => !string.Equals(sourceSnapshots[t], targetSnapshots[t], StringComparison.Ordinal)).ToList();
        var sourceDigest = Sha256(string.Join("\n", RebuildGraphV1Tables.Select(t => t + ":" + sourceSnapshots[t])));
        var targetDigest = Sha256(string.Join("\n", RebuildGraphV1Tables.Select(t => t + ":" + targetSnapshots[t])));
        var ok = chainProblem is null && integrity is not null && string.Equals(Convert.ToString(integrity[0]), "ok", StringComparison.OrdinalIgnoreCase) &&
            fkProblems.Count == 0 && mismatches.Count == 0 && string.Equals(sourceDigest, targetDigest, StringComparison.Ordinal);
        WriteJson(new
        {
            ok,
            target_db = targetPath,
            events = events.Count,
            graph_v1_rows = rebuiltRows,
            tables = RebuildGraphV1Tables.Length,
            source_digest = sourceDigest,
            target_digest = targetDigest,
            mismatches,
            event_chain_ok = chainProblem is null,
            integrity_ok = integrity is not null && string.Equals(Convert.ToString(integrity[0]), "ok", StringComparison.OrdinalIgnoreCase),
            foreign_key_problems = fkProblems.Count,
            rebuild_scope = "Graph V1 tables from graph.v1.row events only; object_registry/object_link/legacy V0/Markdown projections are excluded"
        });
        return ok ? 0 : 1;
    }

    private static string TableSnapshot(SqliteConnection connection, string table)
    {
        var rows = QueryAll(connection, $"SELECT * FROM {table}", null)
            .Select(row => JsonSerializer.Serialize(row.Select(v => v is DBNull ? null : v).ToArray()))
            .OrderBy(text => text, StringComparer.Ordinal).ToList();
        return JsonSerializer.Serialize(rows);
    }

    private static void UpsertRebuiltRow(SqliteConnection target, SqliteTransaction tx, string table, string[] columns, object?[] values)
    {
        var pkColumns = new List<string>();
        using (var pk = target.CreateCommand())
        {
            pk.Transaction = tx;
            pk.CommandText = "SELECT name FROM pragma_table_info(@table) WHERE pk > 0 ORDER BY pk";
            pk.Parameters.AddWithValue("@table", table);
            using var reader = pk.ExecuteReader();
            while (reader.Read()) pkColumns.Add(reader.GetString(0));
        }
        var columnList = string.Join(",", columns.Select(c => "\"" + c.Replace("\"", "\"\"") + "\""));
        var paramList = string.Join(",", columns.Select((_, index) => "@p" + index));
        var sql = new StringBuilder($"INSERT INTO \"{table}\" ({columnList}) VALUES ({paramList})");
        if (pkColumns.Count > 0 && pkColumns.All(pk => columns.Contains(pk, StringComparer.Ordinal)))
        {
            var updates = columns.Where(c => !pkColumns.Contains(c, StringComparer.Ordinal))
                .Select(c => $"\"{c.Replace("\"", "\"\"")}\"=excluded.\"{c.Replace("\"", "\"\"")}\"").ToList();
            sql.Append(" ON CONFLICT(").Append(string.Join(",", pkColumns.Select(c => "\"" + c.Replace("\"", "\"\"") + "\""))).Append(")");
            if (updates.Count > 0) sql.Append(" DO UPDATE SET ").Append(string.Join(",", updates));
            else sql.Append(" DO NOTHING");
        }
        else
        {
            sql = new StringBuilder($"INSERT OR REPLACE INTO \"{table}\" ({columnList}) VALUES ({paramList})");
        }
        using var cmd = target.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = sql.ToString();
        for (var i = 0; i < columns.Length; i++) cmd.Parameters.AddWithValue("@p" + i, values[i] ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }
}
