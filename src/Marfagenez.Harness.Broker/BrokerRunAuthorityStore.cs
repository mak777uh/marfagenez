using System.Globalization;
using System.Text;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed partial class BrokerIdempotencyLedger
{
    /// <summary>
    /// Persists an immutable run binding in the kernel-owned authority store.
    /// The caller must be the trusted scheduler/kernel, never a harness process.
    /// </summary>
    public async Task RegisterRunAsync(
        BrokerRunBinding binding,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(binding);
        if (!IsOpaqueId(binding.TaskId) || !IsOpaqueId(binding.RunId) ||
            binding.Attempt < 1 || !IsSha256(binding.Digest) ||
            binding.ExpiresAtUtc <= DateTimeOffset.UtcNow ||
            binding.Capabilities.Count > BrokerOperations.All.Count ||
            binding.AllowedSourceIds.Count > 10_000 ||
            !binding.Capabilities.SetEquals(binding.Grants.Keys))
            throw new ArgumentException("Run binding identity, expiry, digest or grant set is invalid.", nameof(binding));

        foreach (var capability in binding.Capabilities)
        {
            if (!BrokerOperations.All.Contains(capability) ||
                !binding.Grants.TryGetValue(capability, out var grant) ||
                grant.MaximumRequests < 1 ||
                grant.MaximumBytesPerRequest < 0 ||
                grant.MaximumTotalBytes < 0)
                throw new ArgumentException("Run binding contains an invalid capability grant.", nameof(binding));
        }

        if (binding.AllowedSourceIds.Any(sourceId => !IsOpaqueId(sourceId)))
            throw new ArgumentException("Run binding contains an invalid source identifier.", nameof(binding));

        var taskDescription = binding.TaskDescription is null
            ? ((string Json, string Digest)?)null
            : BrokerTaskDescriptionCodec.Serialize(binding.TaskDescription);

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);

        await using (var run = connection.CreateCommand())
        {
            run.Transaction = transaction;
            run.CommandText = """
                INSERT INTO broker_runs
                    (run_id, task_id, attempt, binding_digest, expires_at_utc,
                     status, revoked, created_at_utc)
                VALUES ($run_id, $task_id, $attempt, $digest, $expires_at,
                        'Active', 0, $created_at);
                """;
            run.Parameters.AddWithValue("$run_id", binding.RunId);
            run.Parameters.AddWithValue("$task_id", binding.TaskId);
            run.Parameters.AddWithValue("$attempt", binding.Attempt);
            run.Parameters.AddWithValue("$digest", binding.Digest);
            run.Parameters.AddWithValue("$expires_at", binding.ExpiresAtUtc.ToString("O", CultureInfo.InvariantCulture));
            run.Parameters.AddWithValue("$created_at", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
            await run.ExecuteNonQueryAsync(cancellationToken);
        }

        if (taskDescription is { } description)
        {
            await using var insertDescription = connection.CreateCommand();
            insertDescription.Transaction = transaction;
            insertDescription.CommandText = """
                INSERT INTO broker_task_descriptions
                    (run_id, description_json, description_digest, created_at_utc)
                VALUES ($run_id, $description_json, $description_digest, $created_at);
                """;
            insertDescription.Parameters.AddWithValue("$run_id", binding.RunId);
            insertDescription.Parameters.AddWithValue("$description_json", description.Json);
            insertDescription.Parameters.AddWithValue("$description_digest", description.Digest);
            insertDescription.Parameters.AddWithValue("$created_at", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
            await insertDescription.ExecuteNonQueryAsync(cancellationToken);
        }

        foreach (var capability in binding.Capabilities.OrderBy(value => value, StringComparer.Ordinal))
        {
            var grant = binding.Grants[capability];
            await using var insert = connection.CreateCommand();
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_run_capabilities
                    (run_id, operation, maximum_requests, maximum_bytes_per_request, maximum_total_bytes)
                VALUES ($run_id, $operation, $maximum_requests, $maximum_bytes, $maximum_total);
                """;
            insert.Parameters.AddWithValue("$run_id", binding.RunId);
            insert.Parameters.AddWithValue("$operation", capability);
            insert.Parameters.AddWithValue("$maximum_requests", grant.MaximumRequests);
            insert.Parameters.AddWithValue("$maximum_bytes", grant.MaximumBytesPerRequest);
            insert.Parameters.AddWithValue("$maximum_total", grant.MaximumTotalBytes);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        foreach (var sourceId in binding.AllowedSourceIds.OrderBy(value => value, StringComparer.Ordinal))
        {
            await using var insert = connection.CreateCommand();
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_run_sources (run_id, source_id)
                VALUES ($run_id, $source_id);
                """;
            insert.Parameters.AddWithValue("$run_id", binding.RunId);
            insert.Parameters.AddWithValue("$source_id", sourceId);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        await AppendRunLifecycleAuditAsync(connection, transaction, binding.RunId,
            "REGISTERED", null, BrokerRunStatus.Active.ToString(), false, binding.Digest, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
    }

    public async Task<bool> RevokeRunAsync(
        string runId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId))
            throw new ArgumentException("A valid run ID is required.", nameof(runId));

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            UPDATE broker_runs SET revoked = 1
            WHERE run_id = $run_id AND revoked = 0;
            """;
        command.Parameters.AddWithValue("$run_id", runId);
        var changed = await command.ExecuteNonQueryAsync(cancellationToken);
        if (changed == 1)
        {
            var cancelledEffects = new List<string>();
            await using (var selectCancelled = connection.CreateCommand())
            {
                selectCancelled.Transaction = transaction;
                selectCancelled.CommandText = "SELECT effect_id FROM broker_outbox WHERE run_id = $run AND state = 'Pending';";
                selectCancelled.Parameters.AddWithValue("$run", runId);
                await using var cancelledReader = await selectCancelled.ExecuteReaderAsync(cancellationToken);
                while (await cancelledReader.ReadAsync(cancellationToken))
                    cancelledEffects.Add(cancelledReader.GetString(0));
            }
            await using (var cancelPending = connection.CreateCommand())
            {
                cancelPending.Transaction = transaction;
                cancelPending.CommandText = """
                    UPDATE broker_outbox
                    SET state = 'Cancelled', updated_at_utc = $now
                    WHERE run_id = $run AND state = 'Pending';
                    """;
                cancelPending.Parameters.AddWithValue("$now", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
                cancelPending.Parameters.AddWithValue("$run", runId);
                await cancelPending.ExecuteNonQueryAsync(cancellationToken);
            }
            foreach (var effectId in cancelledEffects)
                await AppendCurrentOutboxAuditAsync(connection, transaction, effectId,
                    "CANCELLED", "Pending", cancellationToken);
            await using var context = connection.CreateCommand();
            context.Transaction = transaction;
            context.CommandText = "SELECT status, binding_digest FROM broker_runs WHERE run_id = $run_id;";
            context.Parameters.AddWithValue("$run_id", runId);
            await using var reader = await context.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                throw new InvalidDataException("Revoked run disappeared inside its write transaction.");
            var status = reader.GetString(0);
            var digest = reader.GetString(1);
            await reader.DisposeAsync();
            await AppendRunLifecycleAuditAsync(connection, transaction, runId,
                "REVOKED", status, status, true, digest, cancellationToken);
        }
        await transaction.CommitAsync(cancellationToken);
        return changed == 1;
    }

    public async Task<bool> TransitionRunAsync(
        string runId,
        BrokerRunStatus expectedStatus,
        BrokerRunStatus nextStatus,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsAllowedTransition(expectedStatus, nextStatus))
            throw new ArgumentException("Run identity or state transition is invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            UPDATE broker_runs SET status = $next_status
            WHERE run_id = $run_id AND status = $expected_status;
            """;
        command.Parameters.AddWithValue("$run_id", runId);
        command.Parameters.AddWithValue("$expected_status", expectedStatus.ToString());
        command.Parameters.AddWithValue("$next_status", nextStatus.ToString());
        var changed = await command.ExecuteNonQueryAsync(cancellationToken);
        if (changed == 1)
        {
            await using (var cancelPending = connection.CreateCommand())
            {
                cancelPending.Transaction = transaction;
                cancelPending.CommandText = """
                    UPDATE broker_outbox
                    SET state = 'Cancelled', updated_at_utc = $now
                    WHERE run_id = $run AND state = 'Pending';
                    """;
                cancelPending.Parameters.AddWithValue("$now", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
                cancelPending.Parameters.AddWithValue("$run", runId);
                await cancelPending.ExecuteNonQueryAsync(cancellationToken);
            }
            await using var context = connection.CreateCommand();
            context.Transaction = transaction;
            context.CommandText = "SELECT binding_digest, revoked FROM broker_runs WHERE run_id = $run_id;";
            context.Parameters.AddWithValue("$run_id", runId);
            await using var reader = await context.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                throw new InvalidDataException("Transitioned run disappeared inside its write transaction.");
            var digest = reader.GetString(0);
            var revoked = reader.GetInt32(1) != 0;
            await reader.DisposeAsync();
            await AppendRunLifecycleAuditAsync(connection, transaction, runId,
                "STATE_TRANSITION", expectedStatus.ToString(), nextStatus.ToString(), revoked, digest, cancellationToken);
        }
        await transaction.CommitAsync(cancellationToken);
        return changed == 1;
    }

    /// <summary>
    /// Parses untrusted harness bytes before entering the authorized broker execution path.
    /// </summary>
    public async Task<BrokerLedgerResult> ExecuteAuthorizedAsync(
        ReadOnlyMemory<byte> utf8Request,
        Func<SqliteConnection, SqliteTransaction, CancellationToken, Task<string>> operation,
        CancellationToken cancellationToken = default)
    {
        var parsed = BrokerWireCodec.Parse(utf8Request);
        if (!parsed.IsValid || parsed.Request is null)
            throw new InvalidDataException($"Broker request is invalid: {parsed.ErrorCode ?? "UNKNOWN"}");
        return await ExecuteAuthorizedAsync(parsed.Request, operation, cancellationToken);
    }

    /// <summary>
    /// Performs current authorization, quota reservation, handler effects, response,
    /// idempotency and audit in one SQLite write transaction. Replays are reauthorized
    /// but do not consume execution quotas or repeat the handler.
    /// </summary>
    internal async Task<BrokerLedgerResult> ExecuteAuthorizedAsync(
        BrokerWireRequest wireRequest,
        Func<SqliteConnection, SqliteTransaction, CancellationToken, Task<string>> operation,
        CancellationToken cancellationToken = default,
        Func<SqliteConnection, SqliteTransaction, bool, CancellationToken, Task<bool>>? authorizeContext = null)
    {
        ArgumentNullException.ThrowIfNull(wireRequest);
        ArgumentNullException.ThrowIfNull(operation);
        var request = wireRequest.ToLedgerRequest();
        ValidateRequest(request);

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);

        var existing = await ReadEntryAsync(
            connection, transaction, request.RunId, request.OperationId, cancellationToken);
        var (binding, authority) = await LoadRunContextAsync(
            connection, transaction, wireRequest, cancellationToken);
        var authorization = BrokerAuthorization.Evaluate(
            wireRequest.ToAuthorizationRequest(), binding, authority,
            DateTimeOffset.UtcNow, isReplay: existing is not null);

        if (!authorization.IsAllowed)
        {
            var deniedSequence = await AppendAuditAsync(
                connection, transaction, request, "DENIED", null, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return new BrokerLedgerResult(
                BrokerLedgerDisposition.Denied, null, deniedSequence, authorization);
        }

        // Context authorization runs inside the same write transaction and before
        // both new execution and idempotent replay. This prevents a stale/revoked
        // agent session from replaying a previously accepted task mutation.
        if (authorizeContext is not null &&
            !await authorizeContext(connection, transaction, existing is not null, cancellationToken))
        {
            var contextDenied = BrokerAuthorizationResult.Deny(
                request.Operation, BrokerDenyReason.AgentSessionMismatch);
            var contextDeniedSequence = await AppendAuditAsync(
                connection, transaction, request, "DENIED", null, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return new BrokerLedgerResult(
                BrokerLedgerDisposition.Denied, null, contextDeniedSequence, contextDenied);
        }

        if (existing is not null)
        {
            if (!string.Equals(existing.RequestDigest, request.RequestDigest, StringComparison.Ordinal) ||
                !string.Equals(existing.Operation, request.Operation, StringComparison.Ordinal))
            {
                var conflictSequence = await AppendAuditAsync(
                    connection, transaction, request, "IDEMPOTENCY_CONFLICT", null, cancellationToken);
                await transaction.CommitAsync(cancellationToken);
                return new BrokerLedgerResult(
                    BrokerLedgerDisposition.Conflict, null, conflictSequence, authorization);
            }

            var replayValidation = BrokerResponseCodec.ValidateForRequest(
                Encoding.UTF8.GetBytes(existing.ResponseJson), wireRequest);
            if (!replayValidation.IsValid)
                throw new InvalidDataException($"Stored broker response is invalid for replay: {replayValidation.ErrorCode}");

            var replaySequence = await AppendAuditAsync(
                connection, transaction, request, "REPLAYED", existing.ResponseDigest, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return new BrokerLedgerResult(
                BrokerLedgerDisposition.Replayed, existing.ResponseJson, replaySequence, authorization);
        }

        await ReserveQuotaAsync(
            connection, transaction, request, wireRequest.ToAuthorizationRequest().DeclaredBytes,
            cancellationToken);

        // Only database effects in this transaction are permitted. External work
        // must be queued transactionally and delivered by a separately idempotent worker.
        string responseJson;
        try
        {
            responseJson = await operation(connection, transaction, cancellationToken);
            ValidateResponse(responseJson);
            var responseValidation = BrokerResponseCodec.ValidateForRequest(
                Encoding.UTF8.GetBytes(responseJson), wireRequest);
            if (!responseValidation.IsValid)
                throw new InvalidOperationException($"Broker handler returned an invalid response: {responseValidation.ErrorCode}");
        }
        catch (Exception operationException)
        {
            await transaction.RollbackAsync(CancellationToken.None);
            try
            {
                await using var auditConnection = await OpenConnectionAsync(CancellationToken.None);
                await using var auditTransaction = auditConnection.BeginTransaction(deferred: false);
                await AppendAuditAsync(auditConnection, auditTransaction, request,
                    "ABORTED", null, CancellationToken.None);
                await auditTransaction.CommitAsync(CancellationToken.None);
            }
            catch (Exception auditException)
            {
                throw new AggregateException(
                    "Broker operation failed and its abort audit event could not be committed.",
                    operationException, auditException);
            }
            throw;
        }

        var responseDigest = Convert.ToHexStringLower(
            System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(responseJson)));
        var auditSequence = await AppendAuditAsync(
            connection, transaction, request, "COMPLETED", responseDigest, cancellationToken);
        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_idempotency
                    (run_id, operation_id, request_digest, operation, response_json,
                     response_digest, completed_at_utc, audit_sequence)
                VALUES ($run, $operation_id, $request_digest, $operation, $response_json,
                        $response_digest, $completed_at, $audit_sequence);
                """;
            insert.Parameters.AddWithValue("$run", request.RunId);
            insert.Parameters.AddWithValue("$operation_id", request.OperationId.ToString("D"));
            insert.Parameters.AddWithValue("$request_digest", request.RequestDigest);
            insert.Parameters.AddWithValue("$operation", request.Operation);
            insert.Parameters.AddWithValue("$response_json", responseJson);
            insert.Parameters.AddWithValue("$response_digest", responseDigest);
            insert.Parameters.AddWithValue("$completed_at", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
            insert.Parameters.AddWithValue("$audit_sequence", auditSequence);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        await transaction.CommitAsync(cancellationToken);
        return new BrokerLedgerResult(
            BrokerLedgerDisposition.Executed, responseJson, auditSequence, authorization);
    }

    private static async Task<(BrokerRunBinding? Binding, BrokerRunAuthority? Authority)> LoadRunContextAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        BrokerWireRequest request,
        CancellationToken cancellationToken)
    {
        string taskId;
        int attempt;
        string digest;
        DateTimeOffset expiresAt;
        BrokerRunStatus status;
        bool revoked;
        BrokerCapabilityGrant? grant = null;
        long requestsUsed = 0;
        long bytesUsed = 0;

        await using (var command = connection.CreateCommand())
        {
            command.Transaction = transaction;
            command.CommandText = """
                SELECT r.task_id, r.attempt, r.binding_digest, r.expires_at_utc,
                       r.status, r.revoked, c.maximum_requests, c.maximum_bytes_per_request,
                       c.maximum_total_bytes, c.requests_used, c.bytes_used
                FROM broker_runs r
                LEFT JOIN broker_run_capabilities c
                  ON c.run_id = r.run_id AND c.operation = $operation
                WHERE r.run_id = $run_id;
                """;
            command.Parameters.AddWithValue("$run_id", request.RunId);
            command.Parameters.AddWithValue("$operation", request.Operation);
            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return (null, null);

            taskId = reader.GetString(0);
            attempt = reader.GetInt32(1);
            digest = reader.GetString(2);
            expiresAt = DateTimeOffset.Parse(reader.GetString(3), CultureInfo.InvariantCulture, DateTimeStyles.None);
            if (!Enum.TryParse(reader.GetString(4), ignoreCase: false, out status) ||
                !Enum.IsDefined(typeof(BrokerRunStatus), status))
                throw new InvalidDataException("Broker run status in the authority store is invalid.");
            revoked = reader.GetInt32(5) != 0;
            if (!reader.IsDBNull(6))
            {
                grant = new BrokerCapabilityGrant(reader.GetInt64(6), reader.GetInt64(7), reader.GetInt64(8));
                requestsUsed = reader.GetInt64(9);
                bytesUsed = reader.GetInt64(10);
            }
        }

        var capabilities = grant is null
            ? Array.Empty<string>()
            : new[] { request.Operation };
        var grants = grant is null
            ? new Dictionary<string, BrokerCapabilityGrant>(StringComparer.Ordinal)
            : new Dictionary<string, BrokerCapabilityGrant>(StringComparer.Ordinal)
                { [request.Operation] = grant };
        var allowedSources = new List<string>();
        if (request.Operation == BrokerOperations.EvidenceRead &&
            request.Arguments.TryGetProperty("sourceId", out var sourceProperty))
        {
            var sourceId = sourceProperty.GetString();
            if (!string.IsNullOrEmpty(sourceId))
            {
                await using var source = connection.CreateCommand();
                source.Transaction = transaction;
                source.CommandText = """
                    SELECT 1 FROM broker_run_sources
                    WHERE run_id = $run_id AND source_id = $source_id;
                    """;
                source.Parameters.AddWithValue("$run_id", request.RunId);
                source.Parameters.AddWithValue("$source_id", sourceId);
                if (await source.ExecuteScalarAsync(cancellationToken) is not null)
                    allowedSources.Add(sourceId);
            }
        }

        var binding = new BrokerRunBinding(
            taskId, request.RunId, attempt, digest, expiresAt,
            capabilities, grants, allowedSources);
        var authority = new BrokerRunAuthority(
            taskId, request.RunId, attempt, digest, status, revoked, requestsUsed, bytesUsed);
        return (binding, authority);
    }

    private static async Task ReserveQuotaAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        BrokerLedgerRequest request,
        long declaredBytes,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            UPDATE broker_run_capabilities
            SET requests_used = requests_used + 1,
                bytes_used = bytes_used + $declared_bytes
            WHERE run_id = $run_id
              AND operation = $operation
              AND requests_used < maximum_requests
              AND $declared_bytes <= maximum_bytes_per_request
              AND $declared_bytes <= maximum_total_bytes
              AND bytes_used <= maximum_total_bytes - $declared_bytes;
            """;
        command.Parameters.AddWithValue("$run_id", request.RunId);
        command.Parameters.AddWithValue("$operation", request.Operation);
        command.Parameters.AddWithValue("$declared_bytes", declaredBytes);
        var changed = await command.ExecuteNonQueryAsync(cancellationToken);
        if (changed != 1)
            throw new InvalidOperationException("Atomic broker quota reservation failed after authorization.");
    }

    private static bool IsAllowedTransition(BrokerRunStatus current, BrokerRunStatus next) =>
        (current, next) switch
        {
            (BrokerRunStatus.Active, BrokerRunStatus.Cancelling or BrokerRunStatus.Cancelled or
                BrokerRunStatus.Sealed or BrokerRunStatus.Completed or BrokerRunStatus.Failed) => true,
            (BrokerRunStatus.Cancelling, BrokerRunStatus.Cancelled or BrokerRunStatus.Failed) => true,
            (BrokerRunStatus.Completed, BrokerRunStatus.Sealed) => true,
            _ => false
        };
}
