using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerEvidenceReadAuditEvent(
    long Sequence, string RunId, Guid OperationId, string SourceId,
    long RequestedOffset, int RequestedMaximumBytes, string Outcome,
    long BytesReturned, string? ContentDigest, DateTimeOffset OccurredAtUtc,
    string PreviousHash, string EventHash);

public sealed partial class BrokerIdempotencyLedger
{
    private static async Task InitializeEvidenceSnapshotSchemaAsync(
        SqliteConnection connection, CancellationToken cancellationToken)
    {
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            CREATE TABLE IF NOT EXISTS broker_evidence_snapshots (
                source_id TEXT PRIMARY KEY,
                content_digest TEXT NOT NULL CHECK(length(content_digest) = 64),
                byte_length INTEGER NOT NULL CHECK(byte_length > 0 AND byte_length <= 16777216),
                media_type TEXT NOT NULL,
                snapshot_version TEXT NOT NULL,
                provenance TEXT NOT NULL,
                captured_at_utc TEXT NOT NULL,
                validation_status TEXT NOT NULL CHECK(validation_status = 'Validated'),
                content BLOB NOT NULL,
                created_at_utc TEXT NOT NULL
            ) WITHOUT ROWID;

            CREATE TABLE IF NOT EXISTS broker_evidence_read_audit (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                operation_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                requested_offset INTEGER NOT NULL CHECK(requested_offset >= 0),
                requested_maximum_bytes INTEGER NOT NULL CHECK(requested_maximum_bytes > 0),
                outcome TEXT NOT NULL CHECK(outcome IN ('READ', 'UNKNOWN_SOURCE', 'CONTENT_INVALID', 'DENIED', 'REPLAYED', 'IDEMPOTENCY_CONFLICT')),
                bytes_returned INTEGER NOT NULL CHECK(bytes_returned >= 0),
                content_digest TEXT NULL,
                occurred_at_utc TEXT NOT NULL,
                previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
            );
            CREATE INDEX IF NOT EXISTS broker_evidence_read_audit_run_sequence
                ON broker_evidence_read_audit(run_id, sequence);

            CREATE TABLE IF NOT EXISTS broker_evidence_read_operations (
                run_id TEXT NOT NULL,
                operation_id TEXT NOT NULL,
                request_digest TEXT NOT NULL CHECK(length(request_digest) = 64),
                disposition TEXT NOT NULL,
                deny_reason TEXT NOT NULL,
                descriptor_json TEXT NULL,
                response_content BLOB NOT NULL,
                requested_offset INTEGER NOT NULL CHECK(requested_offset >= 0),
                is_complete INTEGER NOT NULL CHECK(is_complete IN (0, 1)),
                total_length INTEGER NOT NULL CHECK(total_length >= 0),
                response_digest TEXT NOT NULL CHECK(length(response_digest) = 64),
                created_at_utc TEXT NOT NULL,
                PRIMARY KEY (run_id, operation_id)
            ) WITHOUT ROWID;
            """;
        await command.ExecuteNonQueryAsync(cancellationToken);
        await using (var versionCommand = connection.CreateCommand())
        {
            versionCommand.Transaction = transaction;
            versionCommand.CommandText = "PRAGMA user_version;";
            var currentVersion = (long)(await versionCommand.ExecuteScalarAsync(cancellationToken) ?? 0L);
            if (currentVersion < 6)
            {
                versionCommand.CommandText = "PRAGMA user_version = 6;";
                await versionCommand.ExecuteNonQueryAsync(cancellationToken);
            }
        }
        await transaction.CommitAsync(cancellationToken);
    }

    /// <summary>
    /// Trusted-kernel intake only. The source must already be allowlisted for an
    /// active run. Bytes and metadata are committed together; IDs are immutable.
    /// No filesystem path or URL is accepted as a storage locator.
    /// </summary>
    public async Task<BrokerEvidenceSourceDescriptor> RegisterEvidenceSnapshotAsync(
        string runId, string sourceId, ReadOnlyMemory<byte> content, string mediaType,
        string snapshotVersion, string provenance, DateTimeOffset capturedAtUtc,
        CancellationToken cancellationToken = default)
    {
        ValidateEvidenceMetadata(sourceId, content.Length, mediaType, snapshotVersion, provenance, capturedAtUtc);
        if (!IsOpaqueId(runId))
            throw new ArgumentException("A valid run ID is required.", nameof(runId));

        var bytes = content.ToArray();
        var digest = Convert.ToHexStringLower(SHA256.HashData(bytes));
        var descriptor = new BrokerEvidenceSourceDescriptor(sourceId, digest, bytes.LongLength,
            mediaType, snapshotVersion, provenance, capturedAtUtc, "Validated");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        await using (var authority = connection.CreateCommand())
        {
            authority.Transaction = transaction;
            authority.CommandText = """
                SELECT 1 FROM broker_runs r
                JOIN broker_run_sources s ON s.run_id = r.run_id
                WHERE r.run_id = $run AND s.source_id = $source
                  AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now;
                """;
            authority.Parameters.AddWithValue("$run", runId);
            authority.Parameters.AddWithValue("$source", sourceId);
            authority.Parameters.AddWithValue("$now", now);
            if (await authority.ExecuteScalarAsync(cancellationToken) is null)
                throw new UnauthorizedAccessException("Evidence intake requires an active run and an existing source allowlist entry.");
        }

        await using (var existing = connection.CreateCommand())
        {
            existing.Transaction = transaction;
            existing.CommandText = """
                SELECT content_digest, byte_length, media_type, snapshot_version,
                       provenance, captured_at_utc, validation_status, content
                FROM broker_evidence_snapshots WHERE source_id = $source;
                """;
            existing.Parameters.AddWithValue("$source", sourceId);
            await using var reader = await existing.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                var same = string.Equals(reader.GetString(0), digest, StringComparison.Ordinal) &&
                    reader.GetInt64(1) == bytes.LongLength &&
                    string.Equals(reader.GetString(2), mediaType, StringComparison.Ordinal) &&
                    string.Equals(reader.GetString(3), snapshotVersion, StringComparison.Ordinal) &&
                    string.Equals(reader.GetString(4), provenance, StringComparison.Ordinal) &&
                    string.Equals(reader.GetString(5), capturedAtUtc.ToString("O", CultureInfo.InvariantCulture), StringComparison.Ordinal) &&
                    string.Equals(reader.GetString(6), "Validated", StringComparison.Ordinal) &&
                    reader.GetFieldValue<byte[]>(7).AsSpan().SequenceEqual(bytes);
                await reader.DisposeAsync();
                if (!same)
                    throw new InvalidOperationException("An evidence source ID cannot be rebound to different bytes or metadata.");
                await transaction.CommitAsync(cancellationToken);
                return descriptor;
            }
        }

        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_evidence_snapshots
                    (source_id, content_digest, byte_length, media_type, snapshot_version,
                     provenance, captured_at_utc, validation_status, content, created_at_utc)
                VALUES ($source, $digest, $length, $media, $version, $provenance,
                        $captured, 'Validated', $content, $created);
                """;
            insert.Parameters.AddWithValue("$source", sourceId);
            insert.Parameters.AddWithValue("$digest", digest);
            insert.Parameters.AddWithValue("$length", bytes.LongLength);
            insert.Parameters.AddWithValue("$media", mediaType);
            insert.Parameters.AddWithValue("$version", snapshotVersion);
            insert.Parameters.AddWithValue("$provenance", provenance);
            insert.Parameters.AddWithValue("$captured", capturedAtUtc.ToString("O", CultureInfo.InvariantCulture));
            insert.Parameters.AddWithValue("$content", bytes);
            insert.Parameters.AddWithValue("$created", now);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }
        await transaction.CommitAsync(cancellationToken);
        return descriptor;
    }

    /// <summary>
    /// Kernel-side bounded read. It re-loads authority and reserves quota in the
    /// same SQLite transaction as the append-only read audit event.
    /// </summary>
    public Task<BrokerEvidenceReadResult> ResolveEvidenceSnapshotAsync(
        BrokerEvidenceReadRequest request, CancellationToken cancellationToken = default) =>
        ResolveEvidenceSnapshotCoreAsync(request, null, null, cancellationToken);

    internal Task<BrokerEvidenceReadResult> ResolveEvidenceSnapshotAsync(
        BrokerEvidenceReadRequest request, string taskRunId, BrokerTaskActorSession actorSession,
        CancellationToken cancellationToken = default) =>
        ResolveEvidenceSnapshotCoreAsync(request, taskRunId, actorSession, cancellationToken);

    private async Task<BrokerEvidenceReadResult> ResolveEvidenceSnapshotCoreAsync(
        BrokerEvidenceReadRequest request, string? taskRunId, BrokerTaskActorSession? actorSession,
        CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (request.OperationId == Guid.Empty || request.Offset < 0 ||
            request.MaximumBytes is < 1 or > BrokerEvidenceSnapshotCatalog.MaximumReadBytes ||
            string.IsNullOrWhiteSpace(request.SourceId) ||
            request.Offset > long.MaxValue - request.MaximumBytes ||
            request.Offset > BrokerEvidenceSnapshotCatalog.MaximumSnapshotBytes)
            return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Invalid, BrokerDenyReason.InvalidRequest);

        var synthetic = JsonSerializer.SerializeToUtf8Bytes(new
        {
            schemaVersion = 1, taskId = request.TaskId, runId = request.RunId, attempt = request.Attempt,
            operationId = request.OperationId.ToString("D"), bindingDigest = request.BindingDigest,
            operation = BrokerOperations.EvidenceRead,
            arguments = new { sourceId = request.SourceId, startLine = 1, endLine = 1, maxBytes = request.MaximumBytes }
        });
        var parsed = BrokerWireCodec.Parse(synthetic);
        if (!parsed.IsValid || parsed.Request is null)
            return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Invalid, BrokerDenyReason.InvalidRequest);

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var wire = parsed.Request;
        if (actorSession is not null &&
            (taskRunId is null || !await IsTaskActorSessionActiveAsync(
                connection, transaction, taskRunId, request.RunId, request.TaskId,
                request.Attempt, actorSession, cancellationToken).ConfigureAwait(false)))
        {
            await AppendEvidenceReadAuditAsync(connection, transaction, request,
                "DENIED", 0, null, cancellationToken);
            await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
            return BrokerEvidenceReadResult.Failure(
                BrokerEvidenceReadDisposition.Denied, BrokerDenyReason.AgentSessionMismatch);
        }
        var (binding, authority) = await LoadRunContextAsync(connection, transaction, wire, cancellationToken);
        var authorization = BrokerAuthorization.Evaluate(wire.ToAuthorizationRequest(), binding, authority,
            DateTimeOffset.UtcNow);
        if (!authorization.IsAllowed)
        {
            await AppendEvidenceReadAuditAsync(connection, transaction, request,
                "DENIED", 0, null, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            var disposition = authorization.Decision switch
            {
                BrokerDecision.Unknown => BrokerEvidenceReadDisposition.Unknown,
                BrokerDecision.Invalid => BrokerEvidenceReadDisposition.Invalid,
                BrokerDecision.Unavailable => BrokerEvidenceReadDisposition.Unavailable,
                _ => BrokerEvidenceReadDisposition.Denied
            };
            return BrokerEvidenceReadResult.Failure(disposition, authorization.Reason);
        }

        var requestDigest = ComputeEvidenceRequestDigest(wire, request.Offset, request.MaximumBytes);
        var existing = await ReadEvidenceOperationAsync(connection, transaction,
            request.RunId, request.OperationId, cancellationToken);
        if (existing is not null)
        {
            if (!string.Equals(existing.RequestDigest, requestDigest, StringComparison.Ordinal))
            {
                await AppendEvidenceReadAuditAsync(connection, transaction, request,
                    "IDEMPOTENCY_CONFLICT", 0, null, cancellationToken);
                await transaction.CommitAsync(cancellationToken);
                return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Conflict,
                    BrokerDenyReason.IdempotencyConflict);
            }
            if (!string.Equals(existing.ResponseDigest, ComputeEvidenceResponseDigest(
                    existing.Disposition, existing.DenyReason, existing.DescriptorJson,
                    existing.Content, existing.Offset, existing.IsComplete, existing.TotalLength),
                    StringComparison.Ordinal))
                throw new InvalidDataException("Persisted evidence read response digest is invalid.");

            await AppendEvidenceReadAuditAsync(connection, transaction, request,
                "REPLAYED", existing.Content.LongLength,
                existing.Content.Length == 0 ? null : Convert.ToHexStringLower(SHA256.HashData(existing.Content)),
                cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return new BrokerEvidenceReadResult(existing.Disposition, existing.DenyReason,
                existing.DescriptorJson is null ? null :
                    JsonSerializer.Deserialize<BrokerEvidenceSourceDescriptor>(existing.DescriptorJson),
                existing.Offset, existing.Content, existing.IsComplete, existing.TotalLength, true);
        }

        await ReserveQuotaAsync(connection, transaction,
            new BrokerLedgerRequest(request.RunId, request.OperationId, requestDigest, BrokerOperations.EvidenceRead),
            request.MaximumBytes, cancellationToken);

        byte[] resultBytes = Array.Empty<byte>();
        BrokerEvidenceSourceDescriptor? resultDescriptor = null;
        BrokerEvidenceReadDisposition resultDisposition;
        BrokerDenyReason resultReason;
        bool complete = false;
        long total = 0;
        string auditOutcome;
        await using (var read = connection.CreateCommand())
        {
            read.Transaction = transaction;
            read.CommandText = """
                SELECT content_digest, byte_length, media_type, snapshot_version,
                       provenance, captured_at_utc, validation_status, content
                FROM broker_evidence_snapshots WHERE source_id = $source;
                """;
            read.Parameters.AddWithValue("$source", request.SourceId);
            await using var reader = await read.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
            {
                resultDisposition = BrokerEvidenceReadDisposition.Unknown;
                resultReason = BrokerDenyReason.SourceNotFound;
                auditOutcome = "UNKNOWN_SOURCE";
            }
            else
            {
                var stored = reader.GetFieldValue<byte[]>(7);
                resultDescriptor = new BrokerEvidenceSourceDescriptor(request.SourceId, reader.GetString(0),
                    reader.GetInt64(1), reader.GetString(2), reader.GetString(3), reader.GetString(4),
                    DateTimeOffset.Parse(reader.GetString(5), CultureInfo.InvariantCulture), reader.GetString(6));
                if (stored.LongLength != resultDescriptor.ByteLength ||
                    !string.Equals(Convert.ToHexStringLower(SHA256.HashData(stored)),
                        resultDescriptor.ContentDigest, StringComparison.Ordinal) ||
                    resultDescriptor.ValidationStatus != "Validated")
                {
                    resultDescriptor = null;
                    resultDisposition = BrokerEvidenceReadDisposition.Unavailable;
                    resultReason = BrokerDenyReason.BindingUnavailable;
                    auditOutcome = "CONTENT_INVALID";
                }
                else
                {
                    total = stored.LongLength;
                    var count = request.Offset >= stored.LongLength ? 0 :
                        (int)Math.Min(request.MaximumBytes, stored.LongLength - request.Offset);
                    resultBytes = count == 0 ? Array.Empty<byte>() :
                        stored.AsSpan(checked((int)request.Offset), count).ToArray();
                    complete = request.Offset == 0 && resultBytes.LongLength == total;
                    resultDisposition = BrokerEvidenceReadDisposition.Read;
                    resultReason = BrokerDenyReason.None;
                    auditOutcome = "READ";
                }
            }
        }

        var descriptorJson = resultDescriptor is null ? null : JsonSerializer.Serialize(resultDescriptor);
        var responseDigest = ComputeEvidenceResponseDigest(resultDisposition, resultReason,
            descriptorJson, resultBytes, request.Offset, complete, total);
        await using (var save = connection.CreateCommand())
        {
            save.Transaction = transaction;
            save.CommandText = """
                INSERT INTO broker_evidence_read_operations
                    (run_id, operation_id, request_digest, disposition, deny_reason,
                     descriptor_json, response_content, requested_offset, is_complete,
                     total_length, response_digest, created_at_utc)
                VALUES ($run, $operation, $request_digest, $disposition, $reason,
                        $descriptor, $content, $offset, $complete, $total, $response_digest, $created);
                """;
            save.Parameters.AddWithValue("$run", request.RunId);
            save.Parameters.AddWithValue("$operation", request.OperationId.ToString("D"));
            save.Parameters.AddWithValue("$request_digest", requestDigest);
            save.Parameters.AddWithValue("$disposition", resultDisposition.ToString());
            save.Parameters.AddWithValue("$reason", resultReason.ToString());
            save.Parameters.AddWithValue("$descriptor", (object?)descriptorJson ?? DBNull.Value);
            save.Parameters.AddWithValue("$content", resultBytes);
            save.Parameters.AddWithValue("$offset", request.Offset);
            save.Parameters.AddWithValue("$complete", complete ? 1 : 0);
            save.Parameters.AddWithValue("$total", total);
            save.Parameters.AddWithValue("$response_digest", responseDigest);
            save.Parameters.AddWithValue("$created", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
            await save.ExecuteNonQueryAsync(cancellationToken);
        }

        var fragmentDigest = resultBytes.Length == 0 ? null :
            Convert.ToHexStringLower(SHA256.HashData(resultBytes));
        await AppendEvidenceReadAuditAsync(connection, transaction, request,
            auditOutcome, resultBytes.LongLength, fragmentDigest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return new BrokerEvidenceReadResult(resultDisposition, resultReason, resultDescriptor,
            request.Offset, resultBytes, complete, total);
    }

    private sealed record StoredEvidenceOperation(
        string RequestDigest, BrokerEvidenceReadDisposition Disposition,
        BrokerDenyReason DenyReason, string? DescriptorJson, byte[] Content,
        long Offset, bool IsComplete, long TotalLength, string ResponseDigest);

    private static async Task<StoredEvidenceOperation?> ReadEvidenceOperationAsync(
        SqliteConnection connection, SqliteTransaction transaction, string runId,
        Guid operationId, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT request_digest, disposition, deny_reason, descriptor_json,
                   response_content, requested_offset, is_complete, total_length, response_digest
            FROM broker_evidence_read_operations
            WHERE run_id = $run AND operation_id = $operation;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$operation", operationId.ToString("D"));
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken)) return null;
        if (!Enum.TryParse<BrokerEvidenceReadDisposition>(reader.GetString(1), out var disposition) ||
            !Enum.IsDefined(disposition) ||
            !Enum.TryParse<BrokerDenyReason>(reader.GetString(2), out var reason) ||
            !Enum.IsDefined(reason))
            throw new InvalidDataException("Persisted evidence operation state is invalid.");
        return new StoredEvidenceOperation(reader.GetString(0), disposition, reason,
            reader.IsDBNull(3) ? null : reader.GetString(3), reader.GetFieldValue<byte[]>(4),
            reader.GetInt64(5), reader.GetInt32(6) != 0, reader.GetInt64(7), reader.GetString(8));
    }

    private static string ComputeEvidenceRequestDigest(BrokerWireRequest wire, long offset, int maximumBytes)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new object?[]
        {
            wire.ComputeCanonicalDigest(), offset, maximumBytes
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }

    private static string ComputeEvidenceResponseDigest(BrokerEvidenceReadDisposition disposition,
        BrokerDenyReason reason, string? descriptorJson, byte[] content, long offset,
        bool complete, long totalLength)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new object?[]
        {
            disposition.ToString(), reason.ToString(), descriptorJson ?? string.Empty,
            Convert.ToBase64String(content), offset, complete, totalLength
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }

    internal static async Task<bool> IsTaskActorSessionActiveAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string taskRunId,
        string runId,
        string taskId,
        int attempt,
        BrokerTaskActorSession actorSession,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(taskRunId) ||
            string.IsNullOrWhiteSpace(actorSession.AgentId) ||
            actorSession.LeaseEpoch <= 0 ||
            actorSession.SessionBindingDigest.Length != 64 ||
            !actorSession.SessionBindingDigest.All(Uri.IsHexDigit))
            return false;

        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT task.state, agent.state, lease.expires_at_utc
            FROM broker_task_runs AS task
            JOIN broker_task_agents AS agent
              ON agent.task_run_id = task.task_run_id
            JOIN broker_task_agent_leases AS lease
              ON lease.agent_id = agent.agent_id
             AND lease.lease_epoch = agent.lease_epoch
            WHERE task.task_run_id = $task_run
              AND task.run_id = $run_id
              AND task.task_id = $task_id
              AND task.attempt = $attempt
              AND agent.agent_id = $agent_id
              AND agent.lease_epoch = $lease_epoch
              AND lease.lease_epoch = $lease_epoch
              AND lease.session_binding_digest = $session_digest
              AND lease.state = 'Active';
            """;
        command.Parameters.AddWithValue("$task_run", taskRunId);
        command.Parameters.AddWithValue("$run_id", runId);
        command.Parameters.AddWithValue("$task_id", taskId);
        command.Parameters.AddWithValue("$attempt", attempt);
        command.Parameters.AddWithValue("$agent_id", actorSession.AgentId);
        command.Parameters.AddWithValue("$lease_epoch", actorSession.LeaseEpoch);
        command.Parameters.AddWithValue("$session_digest", actorSession.SessionBindingDigest);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
        if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
            return false;

        var taskState = reader.GetString(0);
        var agentState = reader.GetString(1);
        var expiry = DateTimeOffset.Parse(reader.GetString(2), CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);
        return (taskState is "Active" or "Paused" or "Verifying" or "RecoveryRequired") &&
               (agentState is "Active" or "Waiting") &&
               expiry > DateTimeOffset.UtcNow;
    }

    public async Task<IReadOnlyList<BrokerEvidenceReadAuditEvent>> ReadEvidenceAuditAsync(
        string runId, int maximumItems = 1024, CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || maximumItems is < 1 or > 4096)
            throw new ArgumentException("Evidence audit query bounds are invalid.");
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, run_id, operation_id, source_id, requested_offset,
                   requested_maximum_bytes, outcome, bytes_returned, content_digest,
                   occurred_at_utc, previous_hash, event_hash
            FROM broker_evidence_read_audit WHERE run_id = $run
            ORDER BY sequence DESC LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$limit", maximumItems);
        var events = new List<BrokerEvidenceReadAuditEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
            events.Add(new BrokerEvidenceReadAuditEvent(reader.GetInt64(0), reader.GetString(1),
                Guid.ParseExact(reader.GetString(2), "D"), reader.GetString(3), reader.GetInt64(4),
                reader.GetInt32(5), reader.GetString(6), reader.GetInt64(7),
                reader.IsDBNull(8) ? null : reader.GetString(8),
                DateTimeOffset.Parse(reader.GetString(9), CultureInfo.InvariantCulture),
                reader.GetString(10), reader.GetString(11)));
        events.Reverse();
        return events;
    }

    public async Task<bool> VerifyEvidenceAuditChainAsync(
        string runId, CancellationToken cancellationToken = default)
    {
        var events = await ReadEvidenceAuditAsync(runId, 4096, cancellationToken);
        var previous = new string('0', 64);
        foreach (var item in events)
        {
            if (item.PreviousHash != previous || item.EventHash != ComputeEvidenceAuditHash(item))
                return false;
            previous = item.EventHash;
        }
        return true;
    }

    private static async Task AppendEvidenceReadAuditAsync(
        SqliteConnection connection, SqliteTransaction transaction,
        BrokerEvidenceReadRequest request, string outcome, long bytesReturned,
        string? contentDigest, CancellationToken cancellationToken)
    {
        var previous = new string('0', 64);
        await using (var prior = connection.CreateCommand())
        {
            prior.Transaction = transaction;
            prior.CommandText = "SELECT event_hash FROM broker_evidence_read_audit WHERE run_id = $run ORDER BY sequence DESC LIMIT 1;";
            prior.Parameters.AddWithValue("$run", request.RunId);
            if (await prior.ExecuteScalarAsync(cancellationToken) is string hash) previous = hash;
        }
        var occurred = DateTimeOffset.UtcNow;
        var item = new BrokerEvidenceReadAuditEvent(0, request.RunId, request.OperationId,
            request.SourceId, request.Offset, request.MaximumBytes, outcome, bytesReturned,
            contentDigest, occurred, previous, string.Empty);
        var eventHash = ComputeEvidenceAuditHash(item);
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_evidence_read_audit
                (run_id, operation_id, source_id, requested_offset, requested_maximum_bytes,
                 outcome, bytes_returned, content_digest, occurred_at_utc, previous_hash, event_hash)
            VALUES ($run, $operation, $source, $offset, $maximum, $outcome, $returned,
                    $digest, $occurred, $previous, $hash);
            """;
        insert.Parameters.AddWithValue("$run", request.RunId);
        insert.Parameters.AddWithValue("$operation", request.OperationId.ToString("D"));
        insert.Parameters.AddWithValue("$source", request.SourceId);
        insert.Parameters.AddWithValue("$offset", request.Offset);
        insert.Parameters.AddWithValue("$maximum", request.MaximumBytes);
        insert.Parameters.AddWithValue("$outcome", outcome);
        insert.Parameters.AddWithValue("$returned", bytesReturned);
        insert.Parameters.AddWithValue("$digest", (object?)contentDigest ?? DBNull.Value);
        insert.Parameters.AddWithValue("$occurred", occurred.ToString("O", CultureInfo.InvariantCulture));
        insert.Parameters.AddWithValue("$previous", previous);
        insert.Parameters.AddWithValue("$hash", eventHash);
        await insert.ExecuteNonQueryAsync(cancellationToken);
    }

    private static string ComputeEvidenceAuditHash(BrokerEvidenceReadAuditEvent item)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new object?[]
        {
            item.RunId, item.OperationId.ToString("D"), item.SourceId, item.RequestedOffset,
            item.RequestedMaximumBytes, item.Outcome, item.BytesReturned,
            item.ContentDigest ?? string.Empty, item.OccurredAtUtc.ToString("O", CultureInfo.InvariantCulture),
            item.PreviousHash
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }

    private static void ValidateEvidenceMetadata(string sourceId, int length, string mediaType,
        string snapshotVersion, string provenance, DateTimeOffset capturedAtUtc)
    {
        if (string.IsNullOrWhiteSpace(sourceId) ||
            !Regex.IsMatch(sourceId, "^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$", RegexOptions.CultureInvariant) ||
            length is < 1 or > BrokerEvidenceSnapshotCatalog.MaximumSnapshotBytes ||
            !BrokerEvidenceSnapshotCatalog.AllowedMediaTypesForLedger.Contains(mediaType) ||
            string.IsNullOrWhiteSpace(snapshotVersion) || snapshotVersion.Length > 128 || snapshotVersion.Any(char.IsControl) ||
            string.IsNullOrWhiteSpace(provenance) || provenance.Length > 2048 || provenance.Any(char.IsControl) ||
            provenance.Contains('\\') || Path.IsPathRooted(provenance) ||
            Regex.IsMatch(provenance, "^[A-Za-z]:", RegexOptions.CultureInvariant) ||
            capturedAtUtc.Offset != TimeSpan.Zero)
            throw new ArgumentException("Evidence snapshot metadata or content bounds are invalid.");
    }
}
