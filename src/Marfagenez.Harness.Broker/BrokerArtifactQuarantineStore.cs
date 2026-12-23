using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerArtifactAuditEvent(
    long Sequence, string RunId, string ArtifactId, string EventType,
    string ContentDigest, DateTimeOffset OccurredAtUtc, string PreviousHash, string EventHash);

/// <summary>
/// Durable SQLite quarantine. Trusted-kernel API only: validation outcomes are
/// supplied by the kernel after validation elsewhere; this class does not sandbox
/// parsers, acquire files, establish ACLs, or expose an upload endpoint.
/// </summary>
public sealed partial class BrokerIdempotencyLedger
{
    private const long MaximumArtifactRunBytes = 64L * 1024 * 1024;
    private static readonly Regex ArtifactClassPattern = new("^[a-z][a-z0-9.-]{1,63}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly HashSet<string> ArtifactMediaTypes = new(StringComparer.Ordinal)
    {
        "application/json", "text/plain", "text/markdown", "text/csv", "application/pdf"
    };

    private static async Task InitializeArtifactQuarantineSchemaAsync(
        SqliteConnection connection, CancellationToken cancellationToken)
    {
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            CREATE TABLE IF NOT EXISTS broker_artifacts (
                artifact_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                artifact_class TEXT NOT NULL,
                media_type TEXT NOT NULL,
                content_digest TEXT NOT NULL CHECK(length(content_digest) = 64),
                byte_length INTEGER NOT NULL CHECK(byte_length > 0 AND byte_length <= 16777216),
                state TEXT NOT NULL CHECK(state IN ('Staged','Validated','Sealed','Rejected')),
                validator_version TEXT NULL,
                created_at_utc TEXT NOT NULL,
                content BLOB NOT NULL,
                FOREIGN KEY(run_id) REFERENCES broker_runs(run_id)
            ) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS broker_artifacts_run
                ON broker_artifacts(run_id, created_at_utc);

            CREATE TABLE IF NOT EXISTS broker_artifact_audit (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                artifact_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN ('STAGED','VALIDATED','REJECTED','SEALED','READ')),
                content_digest TEXT NOT NULL CHECK(length(content_digest) = 64),
                occurred_at_utc TEXT NOT NULL,
                previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
            );
            CREATE INDEX IF NOT EXISTS broker_artifact_audit_run_sequence
                ON broker_artifact_audit(run_id, sequence);
            PRAGMA user_version = 7;
            """;
        await command.ExecuteNonQueryAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
    }

    /// <summary>
    /// Trusted-kernel intake. The stable artifact ID is the idempotency key.
    /// Stage, run quota reservation and audit append commit atomically.
    /// </summary>
    public async Task<BrokerArtifactDescriptor> StageArtifactAsync(
        string runId, string artifactId, string artifactClass, string mediaType,
        ReadOnlyMemory<byte> content, DateTimeOffset createdAtUtc,
        CancellationToken cancellationToken = default)
    {
        var safeArtifactClass = artifactClass ?? string.Empty;
        var safeMediaType = mediaType ?? string.Empty;
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            !ArtifactClassPattern.IsMatch(safeArtifactClass) ||
            !ArtifactMediaTypes.Contains(safeMediaType) ||
            content.Length is < 1 or > BrokerArtifactQuarantine.MaximumArtifactBytes ||
            createdAtUtc.Offset != TimeSpan.Zero)
            throw new ArgumentException("Artifact staging metadata or content bounds are invalid.");

        var bytes = content.ToArray();
        var digest = Convert.ToHexStringLower(SHA256.HashData(bytes));
        var captured = createdAtUtc.ToString("O", CultureInfo.InvariantCulture);
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await EnsureActiveArtifactRunAsync(connection, transaction, runId, BrokerOperations.ArtifactStage,
            bytes.LongLength, cancellationToken, reserveQuota: false);

        await using (var existing = connection.CreateCommand())
        {
            existing.Transaction = transaction;
            existing.CommandText = """
                SELECT run_id, artifact_class, media_type, content_digest, byte_length,
                       state, validator_version, created_at_utc, content
                FROM broker_artifacts WHERE artifact_id = $id;
                """;
            existing.Parameters.AddWithValue("$id", artifactId);
            await using var reader = await existing.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                var same = reader.GetString(0) == runId && reader.GetString(1) == safeArtifactClass &&
                    reader.GetString(2) == safeMediaType && reader.GetString(3) == digest &&
                    reader.GetInt64(4) == bytes.LongLength && reader.GetString(7) == captured &&
                    reader.GetFieldValue<byte[]>(8).AsSpan().SequenceEqual(bytes);
                var descriptor = ReadArtifactDescriptor(artifactId, reader);
                await reader.DisposeAsync();
                if (!same)
                    throw new InvalidOperationException("An artifact ID cannot be rebound to different bytes or metadata.");
                await transaction.CommitAsync(cancellationToken);
                return descriptor;
            }
        }

        await EnsureActiveArtifactRunAsync(connection, transaction, runId, BrokerOperations.ArtifactStage,
            bytes.LongLength, cancellationToken, reserveQuota: true);
        await using (var quota = connection.CreateCommand())
        {
            quota.Transaction = transaction;
            quota.CommandText = """
                SELECT COALESCE(SUM(byte_length), 0)
                FROM broker_artifacts WHERE run_id = $run;
                """;
            quota.Parameters.AddWithValue("$run", runId);
            var used = (long)(await quota.ExecuteScalarAsync(cancellationToken) ?? 0L);
            if (used > MaximumArtifactRunBytes - bytes.LongLength)
                throw new InvalidOperationException("Run artifact quarantine byte quota is exhausted.");
        }

        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_artifacts
                    (artifact_id, run_id, artifact_class, media_type, content_digest,
                     byte_length, state, validator_version, created_at_utc, content)
                VALUES ($id, $run, $class, $media, $digest, $length, 'Staged', NULL, $created, $content);
                """;
            insert.Parameters.AddWithValue("$id", artifactId);
            insert.Parameters.AddWithValue("$run", runId);
            insert.Parameters.AddWithValue("$class", safeArtifactClass);
            insert.Parameters.AddWithValue("$media", safeMediaType);
            insert.Parameters.AddWithValue("$digest", digest);
            insert.Parameters.AddWithValue("$length", bytes.LongLength);
            insert.Parameters.AddWithValue("$created", captured);
            insert.Parameters.AddWithValue("$content", bytes);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }
        await AppendArtifactAuditAsync(connection, transaction, runId, artifactId, "STAGED", digest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return new BrokerArtifactDescriptor(artifactId, runId, safeArtifactClass, safeMediaType, digest,
            bytes.LongLength, BrokerArtifactState.Staged, null, createdAtUtc);
    }

    /// <summary>
    /// Records a trusted validator result. The validator must run outside this
    /// process in a separately constrained worker before this method is called.
    /// </summary>
    public async Task<BrokerArtifactDescriptor> CompleteArtifactValidationAsync(
        string runId, string artifactId, string validatorVersion, bool isValid,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            string.IsNullOrWhiteSpace(validatorVersion) || validatorVersion.Length > 128 ||
            validatorVersion.Any(char.IsControl))
            throw new ArgumentException("Artifact validation identity is invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await EnsureActiveArtifactRunAsync(connection, transaction, runId, null, 0, cancellationToken);
        var descriptor = await ReadArtifactDescriptorAsync(connection, transaction, runId, artifactId, cancellationToken)
            ?? throw new KeyNotFoundException("Artifact is unknown to this run.");
        if (descriptor.State == BrokerArtifactState.Validated && isValid &&
            descriptor.ValidatorVersion == validatorVersion)
        {
            await transaction.CommitAsync(cancellationToken);
            return descriptor;
        }
        if (descriptor.State != BrokerArtifactState.Staged)
            throw new InvalidOperationException("Only staged artifacts can receive a validation result.");

        var next = isValid ? BrokerArtifactState.Validated : BrokerArtifactState.Rejected;
        await using (var update = connection.CreateCommand())
        {
            update.Transaction = transaction;
            update.CommandText = """
                UPDATE broker_artifacts SET state = $state, validator_version = $version
                WHERE artifact_id = $id AND run_id = $run AND state = 'Staged';
                """;
            update.Parameters.AddWithValue("$state", next.ToString());
            update.Parameters.AddWithValue("$version", validatorVersion);
            update.Parameters.AddWithValue("$id", artifactId);
            update.Parameters.AddWithValue("$run", runId);
            if (await update.ExecuteNonQueryAsync(cancellationToken) != 1)
                throw new InvalidOperationException("Artifact validation compare-and-swap failed.");
        }
        await AppendArtifactAuditAsync(connection, transaction, runId, artifactId,
            isValid ? "VALIDATED" : "REJECTED", descriptor.ContentDigest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return descriptor with { State = next, ValidatorVersion = validatorVersion };
    }

    public async Task<BrokerArtifactDescriptor> SealArtifactAsync(
        string runId, string artifactId, string expectedDigest,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            !Regex.IsMatch(expectedDigest ?? string.Empty, "^[a-f0-9]{64}$", RegexOptions.CultureInvariant))
            throw new ArgumentException("Artifact seal identity or digest is invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await EnsureActiveArtifactRunAsync(connection, transaction, runId, BrokerOperations.ArtifactSeal, 0, cancellationToken, reserveQuota: false);
        var descriptor = await ReadArtifactDescriptorAsync(connection, transaction, runId, artifactId, cancellationToken)
            ?? throw new KeyNotFoundException("Artifact is unknown to this run.");
        if (!string.Equals(descriptor.ContentDigest, expectedDigest, StringComparison.Ordinal))
            throw new InvalidOperationException("Artifact seal digest does not match.");
        if (descriptor.State == BrokerArtifactState.Sealed)
        {
            await transaction.CommitAsync(cancellationToken);
            return descriptor;
        }
        if (descriptor.State != BrokerArtifactState.Validated)
            throw new InvalidOperationException("Only validated artifacts can be sealed.");
        await EnsureActiveArtifactRunAsync(connection, transaction, runId,
            BrokerOperations.ArtifactSeal, 0, cancellationToken, reserveQuota: true);

        await using (var verify = connection.CreateCommand())
        {
            verify.Transaction = transaction;
            verify.CommandText = "SELECT content FROM broker_artifacts WHERE artifact_id = $id AND run_id = $run;";
            verify.Parameters.AddWithValue("$id", artifactId);
            verify.Parameters.AddWithValue("$run", runId);
            var stored = (byte[]?)await verify.ExecuteScalarAsync(cancellationToken)
                ?? throw new InvalidDataException("Artifact content is missing.");
            if (stored.LongLength != descriptor.ByteLength ||
                !string.Equals(Convert.ToHexStringLower(SHA256.HashData(stored)), descriptor.ContentDigest, StringComparison.Ordinal))
                throw new InvalidDataException("Artifact content integrity verification failed.");
        }

        await using (var update = connection.CreateCommand())
        {
            update.Transaction = transaction;
            update.CommandText = """
                UPDATE broker_artifacts SET state = 'Sealed'
                WHERE artifact_id = $id AND run_id = $run AND state = 'Validated'
                  AND content_digest = $digest;
                """;
            update.Parameters.AddWithValue("$id", artifactId);
            update.Parameters.AddWithValue("$run", runId);
            update.Parameters.AddWithValue("$digest", expectedDigest);
            if (await update.ExecuteNonQueryAsync(cancellationToken) != 1)
                throw new InvalidOperationException("Artifact seal compare-and-swap failed.");
        }
        await AppendArtifactAuditAsync(connection, transaction, runId, artifactId, "SEALED",
            descriptor.ContentDigest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return descriptor with { State = BrokerArtifactState.Sealed };
    }

    /// <summary>Kernel-only read. Only sealed bytes are returned, after digest verification.</summary>
    public async Task<byte[]> ReadSealedArtifactAsync(
        string runId, string artifactId, CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId))
            throw new ArgumentException("Artifact read identity is invalid.");
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await EnsureActiveArtifactRunAsync(connection, transaction, runId, null, 0, cancellationToken);
        byte[] bytes;
        string digest;
        await using (var read = connection.CreateCommand())
        {
            read.Transaction = transaction;
            read.CommandText = """
                SELECT content_digest, byte_length, state, content
                FROM broker_artifacts WHERE artifact_id = $id AND run_id = $run;
                """;
            read.Parameters.AddWithValue("$id", artifactId);
            read.Parameters.AddWithValue("$run", runId);
            await using var reader = await read.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                throw new KeyNotFoundException("Artifact is unknown to this run.");
            digest = reader.GetString(0);
            var length = reader.GetInt64(1);
            if (reader.GetString(2) != "Sealed")
                throw new UnauthorizedAccessException("Only sealed artifacts can be read.");
            bytes = reader.GetFieldValue<byte[]>(3);
            if (bytes.LongLength != length ||
                !string.Equals(Convert.ToHexStringLower(SHA256.HashData(bytes)), digest, StringComparison.Ordinal))
                throw new InvalidDataException("Sealed artifact integrity verification failed.");
        }
        await AppendArtifactAuditAsync(connection, transaction, runId, artifactId, "READ", digest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return bytes.ToArray();
    }

    public async Task<IReadOnlyList<BrokerArtifactAuditEvent>> ReadArtifactAuditAsync(
        string runId, string artifactId, CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId))
            throw new ArgumentException("Artifact audit identity is invalid.");
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, run_id, artifact_id, event_type, content_digest,
                   occurred_at_utc, previous_hash, event_hash
            FROM broker_artifact_audit
            WHERE run_id = $run AND artifact_id = $id ORDER BY sequence;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$id", artifactId);
        var events = new List<BrokerArtifactAuditEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
            events.Add(new BrokerArtifactAuditEvent(reader.GetInt64(0), reader.GetString(1),
                reader.GetString(2), reader.GetString(3), reader.GetString(4),
                DateTimeOffset.Parse(reader.GetString(5), CultureInfo.InvariantCulture),
                reader.GetString(6), reader.GetString(7)));
        return events;
    }

    public async Task<bool> VerifyArtifactAuditChainAsync(
        string runId, string artifactId, CancellationToken cancellationToken = default)
    {
        var events = await ReadArtifactAuditAsync(runId, artifactId, cancellationToken);
        var previous = new string('0', 64);
        foreach (var item in events)
        {
            if (item.PreviousHash != previous)
                return false;
            var expected = HashArtifactAudit(item.RunId, item.ArtifactId, item.EventType,
                item.ContentDigest, item.OccurredAtUtc, item.PreviousHash);
            if (!string.Equals(expected, item.EventHash, StringComparison.Ordinal))
                return false;
            previous = item.EventHash;
        }
        return events.Count > 0;
    }

    private static async Task EnsureActiveArtifactRunAsync(
        SqliteConnection connection, SqliteTransaction transaction, string runId,
        string? operation, long declaredBytes, CancellationToken cancellationToken, bool reserveQuota = true)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT r.status, r.revoked, r.expires_at_utc,
                   c.maximum_requests, c.maximum_bytes_per_request, c.maximum_total_bytes,
                   c.requests_used, c.bytes_used
            FROM broker_runs r
            LEFT JOIN broker_run_capabilities c ON c.run_id = r.run_id AND c.operation = $operation
            WHERE r.run_id = $run;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$operation", operation ?? string.Empty);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            throw new UnauthorizedAccessException("Artifact operation requires a registered run.");
        if (reader.GetString(0) != "Active" || reader.GetInt32(1) != 0 ||
            DateTimeOffset.Parse(reader.GetString(2), CultureInfo.InvariantCulture) <= DateTimeOffset.UtcNow)
            throw new UnauthorizedAccessException("Artifact operation requires an active, unrevoked, unexpired run.");
        if (operation is null)
            return;
        if (reader.IsDBNull(3))
            throw new UnauthorizedAccessException("Artifact capability is not granted.");
        var maxRequests = reader.GetInt64(3);
        var maxPerRequest = reader.GetInt64(4);
        var maxTotal = reader.GetInt64(5);
        var requestsUsed = reader.GetInt64(6);
        var bytesUsed = reader.GetInt64(7);
        await reader.DisposeAsync();
        if (!reserveQuota)
            return;
        if (maxRequests < 1 || requestsUsed >= maxRequests ||
            declaredBytes > maxPerRequest || declaredBytes > maxTotal ||
            bytesUsed > maxTotal - declaredBytes)
            throw new InvalidOperationException("Artifact capability quota is exhausted.");
        await using var reserve = connection.CreateCommand();
        reserve.Transaction = transaction;
        reserve.CommandText = """
            UPDATE broker_run_capabilities
            SET requests_used = requests_used + 1, bytes_used = bytes_used + $bytes
            WHERE run_id = $run AND operation = $operation
              AND requests_used < maximum_requests
              AND $bytes <= maximum_bytes_per_request
              AND bytes_used <= maximum_total_bytes - $bytes;
            """;
        reserve.Parameters.AddWithValue("$run", runId);
        reserve.Parameters.AddWithValue("$operation", operation);
        reserve.Parameters.AddWithValue("$bytes", declaredBytes);
        if (await reserve.ExecuteNonQueryAsync(cancellationToken) != 1)
            throw new InvalidOperationException("Artifact capability quota reservation failed.");
    }

    private static async Task<BrokerArtifactDescriptor?> ReadArtifactDescriptorAsync(
        SqliteConnection connection, SqliteTransaction transaction, string runId,
        string artifactId, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT artifact_id, run_id, artifact_class, media_type, content_digest,
                   byte_length, state, validator_version, created_at_utc
            FROM broker_artifacts WHERE run_id = $run AND artifact_id = $id;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$id", artifactId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        return await reader.ReadAsync(cancellationToken) ? ReadArtifactDescriptor(reader) : null;
    }

    private static BrokerArtifactDescriptor ReadArtifactDescriptor(SqliteDataReader reader) =>
        new(reader.GetString(0), reader.GetString(1), reader.GetString(2), reader.GetString(3),
            reader.GetString(4), reader.GetInt64(5), Enum.Parse<BrokerArtifactState>(reader.GetString(6)),
            reader.IsDBNull(7) ? null : reader.GetString(7),
            DateTimeOffset.Parse(reader.GetString(8), CultureInfo.InvariantCulture));

    private static BrokerArtifactDescriptor ReadArtifactDescriptor(string artifactId, SqliteDataReader reader) =>
        new(artifactId, reader.GetString(0), reader.GetString(1), reader.GetString(2),
            reader.GetString(3), reader.GetInt64(4), Enum.Parse<BrokerArtifactState>(reader.GetString(5)),
            reader.IsDBNull(6) ? null : reader.GetString(6),
            DateTimeOffset.Parse(reader.GetString(7), CultureInfo.InvariantCulture));

    private static async Task AppendArtifactAuditAsync(
        SqliteConnection connection, SqliteTransaction transaction, string runId,
        string artifactId, string eventType, string digest, CancellationToken cancellationToken)
    {
        var previous = new string('0', 64);
        await using (var last = connection.CreateCommand())
        {
            last.Transaction = transaction;
            last.CommandText = """
                SELECT event_hash FROM broker_artifact_audit
                WHERE run_id = $run AND artifact_id = $id ORDER BY sequence DESC LIMIT 1;
                """;
            last.Parameters.AddWithValue("$run", runId);
            last.Parameters.AddWithValue("$id", artifactId);
            previous = (string?)await last.ExecuteScalarAsync(cancellationToken) ?? previous;
        }
        var occurred = DateTimeOffset.UtcNow;
        var hash = HashArtifactAudit(runId, artifactId, eventType, digest, occurred, previous);
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_artifact_audit
                (run_id, artifact_id, event_type, content_digest, occurred_at_utc, previous_hash, event_hash)
            VALUES ($run, $id, $type, $digest, $occurred, $previous, $hash);
            """;
        insert.Parameters.AddWithValue("$run", runId);
        insert.Parameters.AddWithValue("$id", artifactId);
        insert.Parameters.AddWithValue("$type", eventType);
        insert.Parameters.AddWithValue("$digest", digest);
        insert.Parameters.AddWithValue("$occurred", occurred.ToString("O", CultureInfo.InvariantCulture));
        insert.Parameters.AddWithValue("$previous", previous);
        insert.Parameters.AddWithValue("$hash", hash);
        await insert.ExecuteNonQueryAsync(cancellationToken);
    }

    private static string HashArtifactAudit(string runId, string artifactId, string eventType,
        string digest, DateTimeOffset occurred, string previousHash)
    {
        var payload = string.Join("\n", runId, artifactId, eventType, digest,
            occurred.ToString("O", CultureInfo.InvariantCulture), previousHash);
        return Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
    }
}
