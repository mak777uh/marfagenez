using System.Buffers.Binary;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed partial class BrokerIdempotencyLedger
{
    private sealed record LegacyJournalRow(
        byte RecordClass,
        string StableIdentity,
        long LegacySequence,
        byte[] CanonicalBytes);

    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private static readonly byte[] LegacyBaselineDomain =
        StrictUtf8.GetBytes("marfagenez.task-journal.legacy-baseline.v1\0");

    private static async Task MigrateTaskJournalV1ToV2Async(
        SqliteConnection connection,
        SqliteTransaction transaction,
        CancellationToken cancellationToken)
    {
        await ExecuteTaskJournalMigrationSqlAsync(connection, transaction, """
            CREATE TABLE broker_task_journal_heads (
                task_run_id TEXT PRIMARY KEY,
                next_sequence INTEGER NOT NULL CHECK(next_sequence >= 1),
                head_hash TEXT NOT NULL CHECK(length(head_hash) = 64),
                legacy_baseline_hash TEXT NOT NULL CHECK(length(legacy_baseline_hash) = 64),
                legacy_event_count INTEGER NOT NULL CHECK(legacy_event_count >= 0),
                legacy_checkpoint_count INTEGER NOT NULL CHECK(legacy_checkpoint_count >= 0),
                migration_version INTEGER NOT NULL CHECK(migration_version = 2),
                FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT
            ) WITHOUT ROWID;

            CREATE TABLE broker_task_journal_entries (
                task_run_id TEXT NOT NULL,
                sequence INTEGER NOT NULL CHECK(sequence >= 1),
                record_type TEXT NOT NULL CHECK(record_type IN ('TASK_EVENT', 'CHECKPOINT')),
                actor_agent_id TEXT NULL,
                lease_epoch INTEGER NULL CHECK(lease_epoch IS NULL OR lease_epoch >= 1),
                checkpoint_sequence INTEGER NULL CHECK(checkpoint_sequence IS NULL OR checkpoint_sequence >= 1),
                canonical_payload BLOB NOT NULL CHECK(length(canonical_payload) <= 65536),
                payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                event_hash TEXT NOT NULL CHECK(length(event_hash) = 64),
                occurred_at_utc TEXT NOT NULL,
                CHECK(
                    (record_type = 'CHECKPOINT' AND actor_agent_id IS NOT NULL AND
                     lease_epoch IS NOT NULL AND checkpoint_sequence IS NOT NULL) OR
                    (record_type = 'TASK_EVENT' AND checkpoint_sequence IS NULL)
                ),
                PRIMARY KEY(task_run_id, sequence),
                FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT,
                FOREIGN KEY (task_run_id, actor_agent_id) REFERENCES broker_task_agents(task_run_id, agent_id) ON DELETE RESTRICT
            ) WITHOUT ROWID;

            CREATE UNIQUE INDEX broker_task_journal_entries_checkpoint_sequence
                ON broker_task_journal_entries(task_run_id, actor_agent_id, checkpoint_sequence)
                WHERE record_type = 'CHECKPOINT';

            CREATE TRIGGER broker_task_journal_heads_advance_guard
            BEFORE UPDATE ON broker_task_journal_heads
            WHEN NEW.task_run_id <> OLD.task_run_id OR
                 NEW.next_sequence <> OLD.next_sequence + 1 OR
                 NEW.legacy_baseline_hash <> OLD.legacy_baseline_hash OR
                 NEW.legacy_event_count <> OLD.legacy_event_count OR
                 NEW.legacy_checkpoint_count <> OLD.legacy_checkpoint_count OR
                 NEW.migration_version <> OLD.migration_version
            BEGIN
                SELECT RAISE(ABORT, 'Task journal head may advance exactly one sequence without rewriting its legacy baseline.');
            END;

            CREATE TRIGGER broker_task_journal_heads_no_delete
            BEFORE DELETE ON broker_task_journal_heads
            BEGIN
                SELECT RAISE(ABORT, 'Task journal heads are immutable and cannot be deleted.');
            END;

            CREATE TRIGGER broker_task_journal_entries_no_update
            BEFORE UPDATE ON broker_task_journal_entries
            BEGIN
                SELECT RAISE(ABORT, 'Task journal v2 entries are append-only.');
            END;

            CREATE TRIGGER broker_task_journal_entries_no_delete
            BEFORE DELETE ON broker_task_journal_entries
            BEGIN
                SELECT RAISE(ABORT, 'Task journal v2 entries are append-only.');
            END;
            """, cancellationToken);

        var taskRunIds = new List<string>();
        await using (var command = connection.CreateCommand())
        {
            command.Transaction = transaction;
            command.CommandText = "SELECT CAST(task_run_id AS BLOB) FROM broker_task_runs ORDER BY task_run_id COLLATE BINARY;";
            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
                taskRunIds.Add(ReadStrictText(reader, 0));
        }

        foreach (var taskRunId in taskRunIds)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var rows = new List<LegacyJournalRow>();
            var eventCount = await ReadLegacyEventsAsync(
                connection, transaction, taskRunId, rows, cancellationToken);
            var checkpointCount = await ReadLegacyCheckpointsAsync(
                connection, transaction, taskRunId, rows, cancellationToken);

            rows.Sort(static (left, right) =>
            {
                var byClass = left.RecordClass.CompareTo(right.RecordClass);
                if (byClass != 0) return byClass;
                var byIdentity = StringComparer.Ordinal.Compare(left.StableIdentity, right.StableIdentity);
                return byIdentity != 0 ? byIdentity : left.LegacySequence.CompareTo(right.LegacySequence);
            });

            var baselineHash = ComputeLegacyBaselineHash(taskRunId, rows);
            await using var insert = connection.CreateCommand();
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_task_journal_heads
                    (task_run_id, next_sequence, head_hash, legacy_baseline_hash,
                     legacy_event_count, legacy_checkpoint_count, migration_version)
                VALUES ($task_run_id, 1, $baseline, $baseline, $events, $checkpoints, 2);
                """;
            insert.Parameters.AddWithValue("$task_run_id", taskRunId);
            insert.Parameters.AddWithValue("$baseline", baselineHash);
            insert.Parameters.AddWithValue("$events", eventCount);
            insert.Parameters.AddWithValue("$checkpoints", checkpointCount);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        await ExecuteTaskJournalMigrationSqlAsync(connection, transaction, """
            CREATE TRIGGER broker_task_events_v1_frozen_insert
            BEFORE INSERT ON broker_task_events
            BEGIN
                SELECT RAISE(ABORT, 'Schema-v1 task events are frozen after shared-order migration.');
            END;

            CREATE TRIGGER broker_task_checkpoints_v1_frozen_insert
            BEFORE INSERT ON broker_task_checkpoints
            BEGIN
                SELECT RAISE(ABORT, 'Schema-v1 checkpoints are frozen after shared-order migration.');
            END;

            UPDATE broker_task_journal_meta
            SET schema_version = 2
            WHERE singleton = 1 AND schema_version = 1;
            """, cancellationToken);

        await using var verify = connection.CreateCommand();
        verify.Transaction = transaction;
        verify.CommandText = """
            SELECT COUNT(*) FROM broker_task_journal_meta
            WHERE singleton = 1 AND schema_version = 2;
            """;
        var migrated = Convert.ToInt64(
            await verify.ExecuteScalarAsync(cancellationToken), CultureInfo.InvariantCulture);
        if (migrated != 1)
            throw new InvalidOperationException("Task-journal schema version did not advance atomically to v2.");
    }

    internal async Task<bool> VerifyTaskJournalLegacyBaselineAsync(
        string taskRunId,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(taskRunId);
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: true);

        string storedHash;
        long storedEvents;
        long storedCheckpoints;
        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = """
                SELECT legacy_baseline_hash, legacy_event_count, legacy_checkpoint_count
                FROM broker_task_journal_heads
                WHERE task_run_id = $task_run_id AND migration_version = 2;
                """;
            head.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await head.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return false;
            storedHash = reader.GetString(0);
            storedEvents = reader.GetInt64(1);
            storedCheckpoints = reader.GetInt64(2);
        }

        var rows = new List<LegacyJournalRow>();
        var eventCount = await ReadLegacyEventsAsync(
            connection, transaction, taskRunId, rows, cancellationToken);
        var checkpointCount = await ReadLegacyCheckpointsAsync(
            connection, transaction, taskRunId, rows, cancellationToken);
        if (eventCount != storedEvents || checkpointCount != storedCheckpoints)
            return false;

        rows.Sort(static (left, right) =>
        {
            var byClass = left.RecordClass.CompareTo(right.RecordClass);
            if (byClass != 0) return byClass;
            var byIdentity = StringComparer.Ordinal.Compare(left.StableIdentity, right.StableIdentity);
            return byIdentity != 0 ? byIdentity : left.LegacySequence.CompareTo(right.LegacySequence);
        });
        var computed = ComputeLegacyBaselineHash(taskRunId, rows);
        return string.Equals(computed, storedHash, StringComparison.Ordinal);
    }

    internal static string ComputeEmptyLegacyBaselineHash(string taskRunId) =>
        ComputeLegacyBaselineHash(taskRunId, Array.Empty<LegacyJournalRow>());

    private static string ComputeLegacyBaselineHash(
        string taskRunId,
        IReadOnlyList<LegacyJournalRow> rows)
    {
        using var baselineInput = new MemoryStream();
        baselineInput.Write(LegacyBaselineDomain);
        WriteLengthPrefixed(baselineInput, StrictUtf8.GetBytes(taskRunId));
        WriteUInt32(baselineInput, checked((uint)rows.Count));
        foreach (var row in rows)
            WriteLengthPrefixed(baselineInput, row.CanonicalBytes);
        return Convert.ToHexStringLower(SHA256.HashData(baselineInput.ToArray()));
    }

    private static async Task<long> ReadLegacyEventsAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string taskRunId,
        List<LegacyJournalRow> rows,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT sequence, CAST(task_run_id AS BLOB), revision, CAST(event_type AS BLOB),
                   CAST(actor_agent_id AS BLOB), CAST(prior_state AS BLOB), CAST(next_state AS BLOB),
                   CAST(payload_digest AS BLOB), CAST(occurred_at_utc AS BLOB),
                   CAST(previous_hash AS BLOB), CAST(event_hash AS BLOB)
            FROM broker_task_events
            WHERE task_run_id = $task_run_id
            ORDER BY sequence;
            """;
        command.Parameters.AddWithValue("$task_run_id", taskRunId);
        long count = 0;
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            var sequence = reader.GetInt64(0);
            using var row = new MemoryStream();
            row.WriteByte(1);
            WriteInt64Field(row, 1, sequence);
            WriteStringField(row, 2, ReadStrictText(reader, 1));
            WriteInt64Field(row, 3, reader.GetInt64(2));
            WriteStringField(row, 4, ReadStrictText(reader, 3));
            WriteNullableStringField(row, 5, ReadStrictNullableText(reader, 4));
            WriteNullableStringField(row, 6, ReadStrictNullableText(reader, 5));
            WriteNullableStringField(row, 7, ReadStrictNullableText(reader, 6));
            WriteStringField(row, 8, ReadStrictText(reader, 7));
            WriteStringField(row, 9, NormalizeLegacyTimestamp(ReadStrictText(reader, 8)));
            WriteStringField(row, 10, ReadStrictText(reader, 9));
            WriteStringField(row, 11, ReadStrictText(reader, 10));
            rows.Add(new LegacyJournalRow(1,
                ReadStrictNullableText(reader, 4) ?? string.Empty,
                sequence, row.ToArray()));
            count++;
        }
        return count;
    }

    private static async Task<long> ReadLegacyCheckpointsAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string taskRunId,
        List<LegacyJournalRow> rows,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT CAST(task_run_id AS BLOB), CAST(agent_id AS BLOB), checkpoint_sequence,
                   lease_epoch, CAST(phase AS BLOB), CAST(payload_json AS BLOB),
                   CAST(payload_digest AS BLOB), CAST(canonical_sha256 AS BLOB),
                   CAST(created_at_utc AS BLOB), CAST(previous_hash AS BLOB), CAST(event_hash AS BLOB)
            FROM broker_task_checkpoints
            WHERE task_run_id = $task_run_id
            ORDER BY agent_id COLLATE BINARY, checkpoint_sequence;
            """;
        command.Parameters.AddWithValue("$task_run_id", taskRunId);
        long count = 0;
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            var agentId = ReadStrictText(reader, 1);
            var sequence = reader.GetInt64(2);
            using var row = new MemoryStream();
            row.WriteByte(2);
            WriteStringField(row, 1, ReadStrictText(reader, 0));
            WriteStringField(row, 2, agentId);
            WriteInt64Field(row, 3, sequence);
            WriteInt64Field(row, 4, reader.GetInt64(3));
            WriteStringField(row, 5, ReadStrictText(reader, 4));
            WriteStringField(row, 6, ReadStrictText(reader, 5));
            WriteStringField(row, 7, ReadStrictText(reader, 6));
            WriteStringField(row, 8, ReadStrictText(reader, 7));
            WriteStringField(row, 9, NormalizeLegacyTimestamp(ReadStrictText(reader, 8)));
            WriteStringField(row, 10, ReadStrictText(reader, 9));
            WriteStringField(row, 11, ReadStrictText(reader, 10));
            rows.Add(new LegacyJournalRow(2, agentId, sequence, row.ToArray()));
            count++;
        }
        return count;
    }

    private static string ReadStrictText(SqliteDataReader reader, int ordinal)
    {
        var bytes = (byte[])reader.GetValue(ordinal);
        return StrictUtf8.GetString(bytes);
    }

    private static string? ReadStrictNullableText(SqliteDataReader reader, int ordinal) =>
        reader.IsDBNull(ordinal) ? null : ReadStrictText(reader, ordinal);

    private static string NormalizeLegacyTimestamp(string value)
    {
        var parsed = DateTimeOffset.Parse(
            value, CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);
        return parsed.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture);
    }

    private static void WriteStringField(Stream stream, ushort tag, string value) =>
        WriteField(stream, tag, StrictUtf8.GetBytes(value));

    private static void WriteNullableStringField(Stream stream, ushort tag, string? value) =>
        WriteField(stream, tag, value is null ? null : StrictUtf8.GetBytes(value));

    private static void WriteInt64Field(Stream stream, ushort tag, long value)
    {
        Span<byte> bytes = stackalloc byte[8];
        BinaryPrimitives.WriteInt64BigEndian(bytes, value);
        WriteField(stream, tag, bytes.ToArray());
    }

    private static void WriteField(Stream stream, ushort tag, byte[]? value)
    {
        Span<byte> tagBytes = stackalloc byte[2];
        BinaryPrimitives.WriteUInt16BigEndian(tagBytes, tag);
        stream.Write(tagBytes);
        Span<byte> lengthBytes = stackalloc byte[4];
        if (value is null)
        {
            BinaryPrimitives.WriteUInt32BigEndian(lengthBytes, uint.MaxValue);
            stream.Write(lengthBytes);
            return;
        }
        BinaryPrimitives.WriteUInt32BigEndian(lengthBytes, checked((uint)value.Length));
        stream.Write(lengthBytes);
        stream.Write(value);
    }

    private static void WriteLengthPrefixed(Stream stream, ReadOnlySpan<byte> bytes)
    {
        WriteUInt32(stream, checked((uint)bytes.Length));
        stream.Write(bytes);
    }

    private static void WriteUInt32(Stream stream, uint value)
    {
        Span<byte> bytes = stackalloc byte[4];
        BinaryPrimitives.WriteUInt32BigEndian(bytes, value);
        stream.Write(bytes);
    }

    private static async Task ExecuteTaskJournalMigrationSqlAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string sql,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static async Task MigrateTaskJournalV2ToV3Async(
        SqliteConnection connection,
        SqliteTransaction transaction,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            CREATE TABLE broker_task_descriptions (
                run_id TEXT PRIMARY KEY,
                description_json TEXT NOT NULL CHECK(length(description_json) BETWEEN 1 AND 32768),
                description_digest TEXT NOT NULL CHECK(length(description_digest) = 64),
                created_at_utc TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE RESTRICT
            ) WITHOUT ROWID;

            CREATE TRIGGER broker_task_descriptions_no_update
            BEFORE UPDATE ON broker_task_descriptions
            BEGIN
                SELECT RAISE(ABORT, 'Task descriptions are immutable.');
            END;

            CREATE TRIGGER broker_task_descriptions_no_delete
            BEFORE DELETE ON broker_task_descriptions
            BEGIN
                SELECT RAISE(ABORT, 'Task descriptions are immutable.');
            END;

            UPDATE broker_task_journal_meta
            SET schema_version = 3
            WHERE singleton = 1 AND schema_version = 2;
            """;
        await command.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
    }
}
