using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public enum BrokerLedgerDisposition
{
    Executed,
    Replayed,
    Conflict,
    Denied
}

public sealed record BrokerLedgerRequest(
    string RunId,
    Guid OperationId,
    string RequestDigest,
    string Operation);

public sealed record BrokerLedgerResult(
    BrokerLedgerDisposition Disposition,
    string? ResponseJson,
    long AuditSequence,
    BrokerAuthorizationResult? Authorization = null);

public sealed record BrokerLedgerEntry(
    string RunId,
    Guid OperationId,
    string RequestDigest,
    string Operation,
    string ResponseJson,
    string ResponseDigest,
    DateTimeOffset CompletedAtUtc,
    long AuditSequence);

public sealed record BrokerAuditEvent(
    long Sequence,
    string RunId,
    Guid OperationId,
    string RequestDigest,
    string Operation,
    string Outcome,
    string? ResponseDigest,
    DateTimeOffset OccurredAtUtc,
    string PreviousHash,
    string EventHash);

/// <summary>
/// Durable idempotency and audit ledger. The caller-owned handler runs inside the
/// same SQLite write transaction and may only perform effects in this database.
/// External effects must be represented by an outbox record committed here and
/// delivered by a separately idempotent worker.
/// </summary>
public sealed partial class BrokerIdempotencyLedger
{
    private const int SchemaVersion = 7;
    private const int MaximumResponseBytes = 1_048_576;
    private readonly string _connectionString;
    private static readonly Lazy<bool> SqliteProvider = new(() =>
    {
        SQLitePCL.Batteries_V2.Init();
        return true;
    });

    private BrokerIdempotencyLedger(string connectionString) =>
        _connectionString = connectionString;

    public static async Task<BrokerIdempotencyLedger> OpenAsync(
        string databasePath,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(databasePath);
        if (!Path.IsPathFullyQualified(databasePath) ||
            databasePath.StartsWith(@"\\", StringComparison.Ordinal) ||
            databasePath.StartsWith(@"\??\", StringComparison.Ordinal) ||
            databasePath.StartsWith(@"\Device\", StringComparison.Ordinal))
            throw new ArgumentException("The broker ledger must use an absolute local filesystem path.", nameof(databasePath));
        var fullPath = Path.GetFullPath(databasePath);
        var pathRoot = Path.GetPathRoot(fullPath)
            ?? throw new ArgumentException("The broker ledger path has no volume root.", nameof(databasePath));
        if (fullPath.StartsWith(@"\\", StringComparison.Ordinal) ||
            fullPath[pathRoot.Length..].Contains(':'))
            throw new ArgumentException("UNC, device and alternate-data-stream paths are not permitted for the broker ledger.", nameof(databasePath));

        var directory = Path.GetDirectoryName(fullPath)
            ?? throw new ArgumentException("The broker ledger path has no parent directory.", nameof(databasePath));
        Directory.CreateDirectory(directory);

        _ = SqliteProvider.Value;
        var builder = new SqliteConnectionStringBuilder
        {
            DataSource = fullPath,
            Mode = SqliteOpenMode.ReadWriteCreate,
            Cache = SqliteCacheMode.Private,
            Pooling = false,
            DefaultTimeout = 30
        };
        var ledger = new BrokerIdempotencyLedger(builder.ToString());
        await using var connection = await ledger.OpenConnectionAsync(cancellationToken);
        await ledger.InitializeSchemaAsync(connection, cancellationToken);
        await InitializeOutboxAuditSchemaAsync(connection, cancellationToken);
        await InitializeOutboxDispatchSchemaAsync(connection, cancellationToken);
        await InitializeEvidenceSnapshotSchemaAsync(connection, cancellationToken);
        await InitializeArtifactQuarantineSchemaAsync(connection, cancellationToken);
        await ledger.InitializeTaskJournalSchemaAsync(connection, cancellationToken);
        return ledger;
    }

    /// <summary>
    /// The caller must evaluate current task/run authorization before every call,
    /// including retries; this ledger is not an authorization bypass or authority store.
    /// Serializes writers with BEGIN IMMEDIATE. The operation callback, response,
    /// idempotency row and audit row commit atomically. A callback exception rolls
    /// back every database mutation and leaves the key retryable.
    /// </summary>
    internal async Task<BrokerLedgerResult> ExecuteAsync(
        BrokerLedgerRequest request,
        Func<SqliteConnection, SqliteTransaction, CancellationToken, Task<string>> operation,
        CancellationToken cancellationToken = default)
    {
        ValidateRequest(request);
        ArgumentNullException.ThrowIfNull(operation);

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);

        var existing = await ReadEntryAsync(connection, transaction, request.RunId, request.OperationId, cancellationToken);
        if (existing is not null)
        {
            if (!string.Equals(existing.RequestDigest, request.RequestDigest, StringComparison.Ordinal) ||
                !string.Equals(existing.Operation, request.Operation, StringComparison.Ordinal))
            {
                var conflictSequence = await AppendAuditAsync(
                    connection, transaction, request, "IDEMPOTENCY_CONFLICT", null, cancellationToken);
                await transaction.CommitAsync(cancellationToken);
                return new BrokerLedgerResult(BrokerLedgerDisposition.Conflict, null, conflictSequence);
            }

            var replaySequence = await AppendAuditAsync(
                connection, transaction, request, "REPLAYED", existing.ResponseDigest, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return new BrokerLedgerResult(BrokerLedgerDisposition.Replayed, existing.ResponseJson, replaySequence);
        }

        // The delegate must not perform network, filesystem, process, CAS or other
        // non-transactional effects. Persist an outbox item instead.
        string responseJson;
        try
        {
            responseJson = await operation(connection, transaction, cancellationToken);
            ValidateResponse(responseJson);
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

        var responseDigest = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(responseJson)));
        var completedAt = DateTimeOffset.UtcNow;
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
            insert.Parameters.AddWithValue("$completed_at", completedAt.ToString("O", CultureInfo.InvariantCulture));
            insert.Parameters.AddWithValue("$audit_sequence", auditSequence);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        await transaction.CommitAsync(cancellationToken);
        return new BrokerLedgerResult(BrokerLedgerDisposition.Executed, responseJson, auditSequence);
    }

    public async Task<BrokerLedgerEntry?> GetAsync(
        string runId,
        Guid operationId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || operationId == Guid.Empty)
            throw new ArgumentException("A valid run ID and non-empty operation ID are required.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT run_id, operation_id, request_digest, operation, response_json,
                   response_digest, completed_at_utc, audit_sequence
            FROM broker_idempotency
            WHERE run_id = $run AND operation_id = $operation_id;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$operation_id", operationId.ToString("D"));
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            return null;
        return ReadEntry(reader);
    }

    public async Task<IReadOnlyList<BrokerAuditEvent>> ReadAuditAsync(
        string runId,
        long afterSequence = 0,
        int maximumItems = 256,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || afterSequence < 0 || maximumItems is < 1 or > 4096)
            throw new ArgumentException("Audit query bounds are invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, run_id, operation_id, request_digest, operation,
                   outcome, response_digest, occurred_at_utc, previous_hash, event_hash
            FROM broker_audit
            WHERE run_id = $run AND sequence > $after
            ORDER BY sequence
            LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$after", afterSequence);
        command.Parameters.AddWithValue("$limit", maximumItems);
        var events = new List<BrokerAuditEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            events.Add(new BrokerAuditEvent(
                reader.GetInt64(0),
                reader.GetString(1),
                Guid.ParseExact(reader.GetString(2), "D"),
                reader.GetString(3),
                reader.GetString(4),
                reader.GetString(5),
                reader.IsDBNull(6) ? null : reader.GetString(6),
                DateTimeOffset.Parse(reader.GetString(7), CultureInfo.InvariantCulture, DateTimeStyles.None),
                reader.GetString(8),
                reader.GetString(9)));
        }
        return events;
    }

    public async Task<bool> VerifyAuditChainAsync(
        string runId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId))
            throw new ArgumentException("A valid run ID is required.", nameof(runId));

        var previousHash = new string('0', 64);
        long afterSequence = 0;
        while (true)
        {
            var events = await ReadAuditAsync(runId, afterSequence, 4096, cancellationToken);
            foreach (var item in events)
            {
                if (!string.Equals(item.PreviousHash, previousHash, StringComparison.Ordinal))
                    return false;
                var expected = ComputeAuditHash(
                    item.RunId, item.OperationId, item.RequestDigest, item.Operation,
                    item.Outcome, item.ResponseDigest, item.OccurredAtUtc.ToString("O", CultureInfo.InvariantCulture),
                    previousHash);
                if (!string.Equals(item.EventHash, expected, StringComparison.Ordinal))
                    return false;
                previousHash = item.EventHash;
            }

            if (events.Count == 0 || events.Count < 4096)
                return true;
            afterSequence = events[events.Count - 1].Sequence;
        }
    }

    private async Task<SqliteConnection> OpenConnectionAsync(CancellationToken cancellationToken)
    {
        var connection = new SqliteConnection(_connectionString);
        try
        {
            await connection.OpenAsync(cancellationToken);
            await using var command = connection.CreateCommand();
            command.CommandText = """
                PRAGMA foreign_keys = ON;
                PRAGMA synchronous = FULL;
                PRAGMA trusted_schema = OFF;
                PRAGMA busy_timeout = 30000;
                """;
            await command.ExecuteNonQueryAsync(cancellationToken);
            return connection;
        }
        catch
        {
            await connection.DisposeAsync();
            throw;
        }
    }

    private async Task InitializeSchemaAsync(SqliteConnection connection, CancellationToken cancellationToken)
    {
        await using (var journal = connection.CreateCommand())
        {
            journal.CommandText = "PRAGMA journal_mode = WAL;";
            await journal.ExecuteNonQueryAsync(cancellationToken);
        }

        await using var transaction = connection.BeginTransaction(deferred: false);
        var version = 0L;
        await using (var versionCommand = connection.CreateCommand())
        {
            versionCommand.Transaction = transaction;
            versionCommand.CommandText = "PRAGMA user_version;";
            version = (long)(await versionCommand.ExecuteScalarAsync(cancellationToken) ?? 0L);
        }

        if (version > SchemaVersion)
            throw new InvalidOperationException($"Broker ledger schema {version} is newer than supported schema {SchemaVersion}.");

        if (version == 0)
        {
            await using var schema = connection.CreateCommand();
            schema.Transaction = transaction;
            schema.CommandText = """
                CREATE TABLE broker_idempotency (
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    request_digest TEXT NOT NULL CHECK(length(request_digest) = 64),
                    operation TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    response_digest TEXT NOT NULL CHECK(length(response_digest) = 64),
                    completed_at_utc TEXT NOT NULL,
                    audit_sequence INTEGER NOT NULL,
                    PRIMARY KEY (run_id, operation_id)
                ) WITHOUT ROWID;

                CREATE TABLE broker_audit (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    request_digest TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    outcome TEXT NOT NULL CHECK(outcome IN
                        ('COMPLETED', 'REPLAYED', 'IDEMPOTENCY_CONFLICT', 'ABORTED', 'DENIED')),
                    response_digest TEXT NULL,
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                );

                CREATE INDEX broker_audit_run_sequence
                    ON broker_audit(run_id, sequence);

                CREATE TABLE broker_runs (
                    run_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    attempt INTEGER NOT NULL CHECK(attempt >= 1),
                    binding_digest TEXT NOT NULL CHECK(length(binding_digest) = 64),
                    expires_at_utc TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('Active', 'Cancelling', 'Cancelled', 'Sealed', 'Completed', 'Failed')),
                    revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0, 1)),
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE broker_run_capabilities (
                    run_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    maximum_requests INTEGER NOT NULL CHECK(maximum_requests > 0),
                    maximum_bytes_per_request INTEGER NOT NULL CHECK(maximum_bytes_per_request >= 0),
                    maximum_total_bytes INTEGER NOT NULL CHECK(maximum_total_bytes >= 0),
                    requests_used INTEGER NOT NULL DEFAULT 0 CHECK(requests_used >= 0),
                    bytes_used INTEGER NOT NULL DEFAULT 0 CHECK(bytes_used >= 0),
                    PRIMARY KEY (run_id, operation),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE CASCADE
                ) WITHOUT ROWID;

                CREATE TABLE broker_run_sources (
                    run_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    PRIMARY KEY (run_id, source_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE CASCADE
                ) WITHOUT ROWID;


                CREATE TABLE broker_run_lifecycle_audit (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_type TEXT NOT NULL CHECK(event_type IN ('REGISTERED', 'REVOKED', 'STATE_TRANSITION')),
                    prior_status TEXT NULL,
                    next_status TEXT NULL,
                    revoked INTEGER NOT NULL CHECK(revoked IN (0, 1)),
                    binding_digest TEXT NOT NULL CHECK(length(binding_digest) = 64),
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                );
                CREATE INDEX broker_run_lifecycle_audit_run_sequence
                    ON broker_run_lifecycle_audit(run_id, sequence);

                CREATE TABLE broker_outbox (
                    effect_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    effect_type TEXT NOT NULL CHECK(effect_type IN ('artifact.publish')),
                    payload_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    state TEXT NOT NULL CHECK(state IN ('Pending', 'Leased', 'Delivered', 'DeadLetter', 'Cancelled')),
                    attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
                    lease_token TEXT NULL,
                    lease_expires_at_utc TEXT NULL,
                    adapter_receipt TEXT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    UNIQUE(run_id, operation_id, effect_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id)
                );
                CREATE INDEX broker_outbox_dispatch
                    ON broker_outbox(state, lease_expires_at_utc, created_at_utc);
                CREATE INDEX broker_outbox_run
                    ON broker_outbox(run_id, created_at_utc);
                PRAGMA user_version = 4;
                """;
            await schema.ExecuteNonQueryAsync(cancellationToken);
        }
        else if (version == 1)
        {
            await using var migration = connection.CreateCommand();
            migration.Transaction = transaction;
            migration.CommandText = """
                ALTER TABLE broker_audit RENAME TO broker_audit_v1;

                CREATE TABLE broker_audit (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    request_digest TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    outcome TEXT NOT NULL CHECK(outcome IN
                        ('COMPLETED', 'REPLAYED', 'IDEMPOTENCY_CONFLICT', 'ABORTED', 'DENIED')),
                    response_digest TEXT NULL,
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                );

                INSERT INTO broker_audit
                    (sequence, run_id, operation_id, request_digest, operation, outcome,
                     response_digest, occurred_at_utc, previous_hash, event_hash)
                SELECT sequence, run_id, operation_id, request_digest, operation, outcome,
                       response_digest, occurred_at_utc, previous_hash, event_hash
                FROM broker_audit_v1;

                DROP TABLE broker_audit_v1;
                CREATE INDEX broker_audit_run_sequence ON broker_audit(run_id, sequence);

                CREATE TABLE broker_runs (
                    run_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    attempt INTEGER NOT NULL CHECK(attempt >= 1),
                    binding_digest TEXT NOT NULL CHECK(length(binding_digest) = 64),
                    expires_at_utc TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('Active', 'Cancelling', 'Cancelled', 'Sealed', 'Completed', 'Failed')),
                    revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0, 1)),
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE broker_run_capabilities (
                    run_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    maximum_requests INTEGER NOT NULL CHECK(maximum_requests > 0),
                    maximum_bytes_per_request INTEGER NOT NULL CHECK(maximum_bytes_per_request >= 0),
                    maximum_total_bytes INTEGER NOT NULL CHECK(maximum_total_bytes >= 0),
                    requests_used INTEGER NOT NULL DEFAULT 0 CHECK(requests_used >= 0),
                    bytes_used INTEGER NOT NULL DEFAULT 0 CHECK(bytes_used >= 0),
                    PRIMARY KEY (run_id, operation),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE CASCADE
                ) WITHOUT ROWID;

                CREATE TABLE broker_run_sources (
                    run_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    PRIMARY KEY (run_id, source_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE CASCADE
                ) WITHOUT ROWID;

                CREATE TABLE broker_run_lifecycle_audit (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_type TEXT NOT NULL CHECK(event_type IN ('REGISTERED', 'REVOKED', 'STATE_TRANSITION')),
                    prior_status TEXT NULL,
                    next_status TEXT NULL,
                    revoked INTEGER NOT NULL CHECK(revoked IN (0, 1)),
                    binding_digest TEXT NOT NULL CHECK(length(binding_digest) = 64),
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                );
                CREATE INDEX broker_run_lifecycle_audit_run_sequence
                    ON broker_run_lifecycle_audit(run_id, sequence);
                CREATE TABLE broker_outbox (
                    effect_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    effect_type TEXT NOT NULL CHECK(effect_type IN ('artifact.publish')),
                    payload_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    state TEXT NOT NULL CHECK(state IN ('Pending', 'Leased', 'Delivered', 'DeadLetter', 'Cancelled')),
                    attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
                    lease_token TEXT NULL,
                    lease_expires_at_utc TEXT NULL,
                    adapter_receipt TEXT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    UNIQUE(run_id, operation_id, effect_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id)
                );
                CREATE INDEX broker_outbox_dispatch
                    ON broker_outbox(state, lease_expires_at_utc, created_at_utc);
                CREATE INDEX broker_outbox_run
                    ON broker_outbox(run_id, created_at_utc);
                                PRAGMA user_version = 4;
                """;
            await migration.ExecuteNonQueryAsync(cancellationToken);
        }

        else if (version == 2)
        {
            await using var migration = connection.CreateCommand();
            migration.Transaction = transaction;
            migration.CommandText = """
                CREATE TABLE broker_run_lifecycle_audit (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_type TEXT NOT NULL CHECK(event_type IN ('REGISTERED', 'REVOKED', 'STATE_TRANSITION')),
                    prior_status TEXT NULL,
                    next_status TEXT NULL,
                    revoked INTEGER NOT NULL CHECK(revoked IN (0, 1)),
                    binding_digest TEXT NOT NULL CHECK(length(binding_digest) = 64),
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                );
                CREATE INDEX broker_run_lifecycle_audit_run_sequence
                    ON broker_run_lifecycle_audit(run_id, sequence);
                CREATE TABLE broker_outbox (
                    effect_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    effect_type TEXT NOT NULL CHECK(effect_type IN ('artifact.publish')),
                    payload_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    state TEXT NOT NULL CHECK(state IN ('Pending', 'Leased', 'Delivered', 'DeadLetter', 'Cancelled')),
                    attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
                    lease_token TEXT NULL,
                    lease_expires_at_utc TEXT NULL,
                    adapter_receipt TEXT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    UNIQUE(run_id, operation_id, effect_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id)
                );
                CREATE INDEX broker_outbox_dispatch
                    ON broker_outbox(state, lease_expires_at_utc, created_at_utc);
                CREATE INDEX broker_outbox_run
                    ON broker_outbox(run_id, created_at_utc);
                                PRAGMA user_version = 4;
                """;
            await migration.ExecuteNonQueryAsync(cancellationToken);
        }

        else if (version == 3)
        {
            await using var migration = connection.CreateCommand();
            migration.Transaction = transaction;
            migration.CommandText = """
                CREATE TABLE broker_outbox (
                    effect_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    effect_type TEXT NOT NULL CHECK(effect_type IN ('artifact.publish')),
                    payload_json TEXT NOT NULL,
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    state TEXT NOT NULL CHECK(state IN ('Pending', 'Leased', 'Delivered', 'DeadLetter', 'Cancelled')),
                    attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
                    lease_token TEXT NULL,
                    lease_expires_at_utc TEXT NULL,
                    adapter_receipt TEXT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    UNIQUE(run_id, operation_id, effect_id),
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id)
                );
                CREATE INDEX broker_outbox_dispatch
                    ON broker_outbox(state, lease_expires_at_utc, created_at_utc);
                CREATE INDEX broker_outbox_run
                    ON broker_outbox(run_id, created_at_utc);
                PRAGMA user_version = 4;
                """;
            await migration.ExecuteNonQueryAsync(cancellationToken);
        }

        await transaction.CommitAsync(cancellationToken);
    }

    private static async Task<BrokerLedgerEntry?> ReadEntryAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string runId,
        Guid operationId,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT run_id, operation_id, request_digest, operation, response_json,
                   response_digest, completed_at_utc, audit_sequence
            FROM broker_idempotency
            WHERE run_id = $run AND operation_id = $operation_id;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$operation_id", operationId.ToString("D"));
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        return await reader.ReadAsync(cancellationToken) ? ReadEntry(reader) : null;
    }

    private static BrokerLedgerEntry ReadEntry(SqliteDataReader reader)
    {
        var entry = new BrokerLedgerEntry(
            reader.GetString(0),
            Guid.ParseExact(reader.GetString(1), "D"),
            reader.GetString(2),
            reader.GetString(3),
            reader.GetString(4),
            reader.GetString(5),
            DateTimeOffset.Parse(reader.GetString(6), CultureInfo.InvariantCulture, DateTimeStyles.None),
            reader.GetInt64(7));
        ValidateResponse(entry.ResponseJson);
        var actualDigest = Convert.ToHexStringLower(
            SHA256.HashData(Encoding.UTF8.GetBytes(entry.ResponseJson)));
        if (!string.Equals(actualDigest, entry.ResponseDigest, StringComparison.Ordinal))
            throw new InvalidDataException("Stored broker response digest does not match its persisted response.");
        return entry;
    }

    private static async Task<long> AppendAuditAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        BrokerLedgerRequest request,
        string outcome,
        string? responseDigest,
        CancellationToken cancellationToken)
    {
        var previousHash = new string('0', 64);
        await using (var previous = connection.CreateCommand())
        {
            previous.Transaction = transaction;
            previous.CommandText = """
                SELECT event_hash FROM broker_audit
                WHERE run_id = $run ORDER BY sequence DESC LIMIT 1;
                """;
            previous.Parameters.AddWithValue("$run", request.RunId);
            var prior = await previous.ExecuteScalarAsync(cancellationToken);
            if (prior is string hash)
                previousHash = hash;
        }

        var occurredAt = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        var eventHash = ComputeAuditHash(request.RunId, request.OperationId,
            request.RequestDigest, request.Operation, outcome, responseDigest, occurredAt, previousHash);
        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_audit
                    (run_id, operation_id, request_digest, operation, outcome,
                     response_digest, occurred_at_utc, previous_hash, event_hash)
                VALUES ($run, $operation_id, $request_digest, $operation, $outcome,
                        $response_digest, $occurred_at, $previous_hash, $event_hash);
                """;
            insert.Parameters.AddWithValue("$run", request.RunId);
            insert.Parameters.AddWithValue("$operation_id", request.OperationId.ToString("D"));
            insert.Parameters.AddWithValue("$request_digest", request.RequestDigest);
            insert.Parameters.AddWithValue("$operation", request.Operation);
            insert.Parameters.AddWithValue("$outcome", outcome);
            insert.Parameters.AddWithValue("$response_digest", (object?)responseDigest ?? DBNull.Value);
            insert.Parameters.AddWithValue("$occurred_at", occurredAt);
            insert.Parameters.AddWithValue("$previous_hash", previousHash);
            insert.Parameters.AddWithValue("$event_hash", eventHash);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }

        await using var sequence = connection.CreateCommand();
        sequence.Transaction = transaction;
        sequence.CommandText = "SELECT last_insert_rowid();";
        return Convert.ToInt64(await sequence.ExecuteScalarAsync(cancellationToken), CultureInfo.InvariantCulture);
    }

    private static string ComputeAuditHash(
        string runId,
        Guid operationId,
        string requestDigest,
        string operation,
        string outcome,
        string? responseDigest,
        string occurredAt,
        string previousHash)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new[]
        {
            runId, operationId.ToString("D"), requestDigest, operation, outcome,
            responseDigest ?? string.Empty, occurredAt, previousHash
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }

    private static void ValidateRequest(BrokerLedgerRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (!IsOpaqueId(request.RunId) ||
            request.OperationId == Guid.Empty ||
            !IsSha256(request.RequestDigest) ||
            string.IsNullOrEmpty(request.Operation) ||
            !BrokerOperations.All.Contains(request.Operation))
            throw new ArgumentException("Broker ledger request identity, digest or operation is invalid.", nameof(request));
    }

    private static void ValidateResponse(string responseJson)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(responseJson);
        if (Encoding.UTF8.GetByteCount(responseJson) > MaximumResponseBytes)
            throw new InvalidOperationException("Broker ledger response exceeds the 1 MiB limit.");
        using var document = JsonDocument.Parse(responseJson, new JsonDocumentOptions { MaxDepth = 32 });
        if (document.RootElement.ValueKind != JsonValueKind.Object)
            throw new InvalidOperationException("Broker ledger responses must be JSON objects.");
    }

    private static bool IsOpaqueId(string value) =>
        !string.IsNullOrEmpty(value) &&
        value.Length <= 128 &&
        char.IsAsciiLetterOrDigit(value[0]) &&
        value.All(character => char.IsAsciiLetterOrDigit(character) ||
                               character is '.' or '_' or ':' or '-');

    private static bool IsSha256(string value) =>
        !string.IsNullOrEmpty(value) &&
        value.Length == 64 &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');
}
