using System.Text;
using Marfagenez.Harness.Broker;
using Microsoft.Data.Sqlite;

internal static class Program
{
    private static int _assertions;
    private static readonly DateTimeOffset Now = new(2026, 12, 23, 3, 0, 0, TimeSpan.Zero);
    private const string Digest = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    private static readonly Guid DefaultOperationId = Guid.Parse("00000000-0000-0000-0000-000000000001");

    private static async Task<int> Main()
    {
        try
        {
            var binding = CreateBinding();
            var authority = CreateAuthority();
            Assert(Allowed(Request(), binding, authority), "An explicitly granted task-scoped operation is allowed.");
            Denied(Request(taskId: "other-task"), binding, authority, BrokerDenyReason.TaskMismatch);
            Denied(Request(runId: "other-run"), binding, authority, BrokerDenyReason.RunMismatch);
            Denied(Request(attempt: 2), binding, authority, BrokerDenyReason.AttemptMismatch);
            Denied(Request(bindingDigest: new string('b', 64)), binding, authority, BrokerDenyReason.BindingMismatch);
            Denied(Request(operation: "shell.exec"), binding, authority, BrokerDenyReason.UnknownOperation);
            Denied(Request(operation: BrokerOperations.ArtifactSeal), binding, authority, BrokerDenyReason.CapabilityNotGranted);
            Denied(Request(operation: BrokerOperations.EvidenceRead, sourceId: "source-B"),
                binding, authority, BrokerDenyReason.SourceNotAllowlisted);
            Denied(Request(operation: BrokerOperations.EvidenceRead),
                binding, authority, BrokerDenyReason.SourceNotAllowlisted);
            Denied(Request(declaredBytes: 513), binding, authority, BrokerDenyReason.ByteQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(requestsUsed: 20), BrokerDenyReason.RequestQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(requestsUsed: -1), BrokerDenyReason.RequestQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(bytesUsed: 4097), BrokerDenyReason.ByteQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(revoked: true), BrokerDenyReason.BindingRevoked);
            Denied(Request(), binding, CreateAuthority(status: BrokerRunStatus.Cancelled), BrokerDenyReason.RunNotActive);
            Denied(Request(), CreateBinding(expiresAt: Now), CreateAuthority(), BrokerDenyReason.BindingExpired);
            Denied(Request(), null, authority, BrokerDenyReason.BindingUnavailable);
            Denied(Request(), binding, CreateAuthority(digest: new string('c', 64)), BrokerDenyReason.BindingMismatch);
            Denied(Request(declaredBytes: -1), binding, authority, BrokerDenyReason.InvalidRequest);
            TestWireCodec();
            await TestIdempotencyLedger();

            Console.WriteLine($"PASS: {_assertions} broker authorization and ledger assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }

    private static async Task TestIdempotencyLedger()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezBrokerLedgerTests", Guid.NewGuid().ToString("N"));
        var databasePath = Path.Combine(root, "broker.db");
        Directory.CreateDirectory(root);
        try
        {
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var operationId = Guid.Parse("10000000-0000-0000-0000-000000000001");
            var request = new BrokerLedgerRequest(
                "run-ledger-1", operationId, Digest, BrokerOperations.ProgressAppend);
            var executions = 0;

            var first = await ledger.ExecuteAsync(request, async (connection, transaction, cancellationToken) =>
            {
                Interlocked.Increment(ref executions);
                await using var command = connection.CreateCommand();
                command.Transaction = transaction;
                command.CommandText = """
                    CREATE TABLE IF NOT EXISTS broker_test_effects (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
                    INSERT INTO broker_test_effects(value) VALUES ('one');
                    """;
                await command.ExecuteNonQueryAsync(cancellationToken);
                return "{\"ok\":true,\"eventSequence\":1}";
            });
            Assert(first.Disposition == BrokerLedgerDisposition.Executed && first.ResponseJson == "{\"ok\":true,\"eventSequence\":1}",
                "The first operation executes and returns its committed response.");

            var replay = await ledger.ExecuteAsync(request, (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{\"wrong\":true}");
            });
            Assert(replay.Disposition == BrokerLedgerDisposition.Replayed &&
                   replay.ResponseJson == first.ResponseJson && executions == 1,
                "A duplicate key and digest replays the original response without executing again.");

            var conflict = await ledger.ExecuteAsync(request with { RequestDigest = new string('b', 64) }, (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{\"wrong\":true}");
            });
            Assert(conflict.Disposition == BrokerLedgerDisposition.Conflict &&
                   conflict.ResponseJson is null && executions == 1,
                "Reusing an operation key with a different digest is a conflict, never a second execution.");

            var recoveredLedger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var recovered = await recoveredLedger.GetAsync(request.RunId, request.OperationId);
            Assert(recovered is not null && recovered.ResponseJson == first.ResponseJson &&
                   recovered.RequestDigest == request.RequestDigest,
                "A committed result survives closing and reopening the broker ledger.");

            var audit = await recoveredLedger.ReadAuditAsync(request.RunId);
            Assert(audit.Count == 3 &&
                   audit.Select(item => item.Outcome).SequenceEqual(
                       ["COMPLETED", "REPLAYED", "IDEMPOTENCY_CONFLICT"]),
                "Completion, replay and digest conflict are durably audited in order.");
            Assert(await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "The per-run audit hash chain verifies after committed operations.");

            var concurrentRequest = request with
            {
                OperationId = Guid.Parse("10000000-0000-0000-0000-000000000002"),
                RequestDigest = new string('c', 64)
            };
            var concurrentExecutions = 0;
            var concurrentResults = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
                recoveredLedger.ExecuteAsync(concurrentRequest, async (_, _, cancellationToken) =>
                {
                    Interlocked.Increment(ref concurrentExecutions);
                    await Task.Delay(25, cancellationToken);
                    return "{\"ok\":true}";
                })));
            Assert(concurrentExecutions == 1 &&
                   concurrentResults.Count(item => item.Disposition == BrokerLedgerDisposition.Executed) == 1 &&
                   concurrentResults.Count(item => item.Disposition == BrokerLedgerDisposition.Replayed) == 7,
                "Concurrent duplicate requests serialize to exactly one execution and seven replays.");

            var retryRequest = request with
            {
                OperationId = Guid.Parse("10000000-0000-0000-0000-000000000003"),
                RequestDigest = new string('d', 64)
            };
            var rolledBack = false;
            try
            {
                await recoveredLedger.ExecuteAsync(retryRequest, async (connection, transaction, cancellationToken) =>
                {
                    await using var command = connection.CreateCommand();
                    command.Transaction = transaction;
                    command.CommandText = """
                        CREATE TABLE IF NOT EXISTS broker_rollback_probe (id INTEGER PRIMARY KEY);
                        INSERT INTO broker_rollback_probe DEFAULT VALUES;
                        """;
                    await command.ExecuteNonQueryAsync(cancellationToken);
                    throw new InvalidOperationException("Simulated crash before commit.");
                });
            }
            catch (InvalidOperationException exception) when (exception.Message == "Simulated crash before commit.")
            {
                rolledBack = true;
            }
            Assert(rolledBack && await recoveredLedger.GetAsync(retryRequest.RunId, retryRequest.OperationId) is null,
                "A handler failure rolls back the idempotency record and transactional side effects.");

            var retried = await recoveredLedger.ExecuteAsync(retryRequest, (_, _, _) =>
                Task.FromResult("{\"recovered\":true}"));
            Assert(retried.Disposition == BrokerLedgerDisposition.Executed,
                "A request whose transaction rolled back can safely retry with the same idempotency key.");

            var completeAudit = await recoveredLedger.ReadAuditAsync(request.RunId);
            Assert(completeAudit.Any(item => item.Outcome == "ABORTED"),
                "A rolled-back operation attempt is recorded as aborted without consuming its idempotency key.");
            Assert(await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "The audit chain remains valid after concurrent replays and a retried transaction.");

            await using (var tamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await tamperConnection.OpenAsync();
                await using var tamper = tamperConnection.CreateCommand();
                tamper.CommandText = """
                    UPDATE broker_audit SET outcome = 'REPLAYED'
                    WHERE sequence = (SELECT MIN(sequence) FROM broker_audit WHERE run_id = 'run-ledger-1');
                    """;
                await tamper.ExecuteNonQueryAsync();
            }
            Assert(!await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "Audit verification detects mutation of a previously committed event.");

            await ExpectThrowsAsync<ArgumentException>(
                () => BrokerIdempotencyLedger.OpenAsync(@"\\server\share\broker.db"),
                "UNC database paths are rejected; the ledger must live on a local kernel-owned volume.");
            await ExpectThrowsAsync<ArgumentException>(
                () => BrokerIdempotencyLedger.OpenAsync(databasePath + ":untrusted-stream"),
                "Alternate data stream paths are rejected for the broker ledger.");
            await ExpectThrowsAsync<ArgumentException>(
                () => recoveredLedger.ExecuteAsync(request with { RequestDigest = "not-a-digest" },
                    (_, _, _) => Task.FromResult("{}")),
                "Malformed request digests are rejected before opening a write transaction.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static async Task ExpectThrowsAsync<TException>(Func<Task> action, string message)
        where TException : Exception
    {
        try
        {
            await action();
        }
        catch (TException)
        {
            Assert(true, message);
            return;
        }
        throw new InvalidOperationException(message);
    }

    private static void TestWireCodec()
    {
        const string valid = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000001",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"task.describe","arguments":{}}
            """;
        var parsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid));
        Assert(parsed.IsValid && parsed.Request?.Operation == BrokerOperations.TaskDescribe,
            "A valid v1 task.describe envelope is decoded.");

        const string reordered = """
            {"arguments":{},"operation":"task.describe","bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operationId":"00000000-0000-0000-0000-000000000001","attempt":1,"runId":"run-1","taskId":"task-1","schemaVersion":1}
            """;
        var reorderedParsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(reordered));
        Assert(parsed.Request is not null && reorderedParsed.Request is not null &&
               parsed.Request.ComputeCanonicalDigest() == reorderedParsed.Request.ComputeCanonicalDigest(),
            "Canonical request digests are independent of JSON property order and whitespace.");
        Assert(parsed.Request is not null &&
               parsed.Request.ToLedgerRequest().RequestDigest == parsed.Request.ComputeCanonicalDigest(),
            "The trusted broker derives the idempotency digest from the validated wire request.");

        const string evidence = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000002",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"evidence.read",
             "arguments":{"sourceId":"source-A","startLine":2,"endLine":8,"maxBytes":128}}
            """;
        var evidenceParsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(evidence));
        Assert(evidenceParsed.IsValid,
            "Evidence reads require a bounded opaque source locator and valid line/byte ranges.");
        Assert(evidenceParsed.Request is not null &&
               BrokerAuthorization.Evaluate(evidenceParsed.Request.ToAuthorizationRequest(),
                   CreateBinding(), CreateAuthority(), Now).IsAllowed,
            "A structurally valid evidence request is passed into the same task-scoped authorization policy.");

        const string artifactStage = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000003",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"artifact.stage",
             "arguments":{"artifactClass":"report.json","mediaType":"application/json","contentLength":12}}
            """;
        Assert(BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(artifactStage)).IsValid,
            "Artifact staging accepts a bounded content declaration with a syntactically valid media type.");
        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(artifactStage.Replace(
            "application/json", "application/json/extra", StringComparison.Ordinal))).IsValid,
            "Artifact media types reject additional path separators.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{},\"extra\":true", StringComparison.Ordinal))).IsValid,
            "Unknown top-level properties are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{},\"arguments\":{}", StringComparison.Ordinal))).IsValid,
            "Duplicate JSON properties are rejected rather than relying on last-value-wins parsing.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"operation\":\"task.describe\"", "\"operation\":\"shell.exec\"", StringComparison.Ordinal))).IsValid,
            "Unknown operation names are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{\"unexpected\":1}", StringComparison.Ordinal))).IsValid,
            "Operation-specific unknown arguments are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"operationId\":\"00000000-0000-0000-0000-000000000001\"",
            "\"operationId\":\"not-a-uuid\"", StringComparison.Ordinal))).IsValid,
            "Non-UUID operation identifiers are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"schemaVersion\":1", "\"schemaVersion\":2", StringComparison.Ordinal))).IsValid,
            "Unknown schema versions are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "00000000-0000-0000-0000-000000000001",
            "00000000-0000-0000-0000-000000000000", StringComparison.Ordinal))).IsValid,
            "The nil UUID cannot be used as an idempotency key.");

        Denied(Request(operationId: Guid.Empty), CreateBinding(), CreateAuthority(),
            BrokerDenyReason.InvalidRequest);

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{\"maxBytes\":0}", StringComparison.Ordinal))).IsValid,
            "Arguments are validated against the selected operation, not just the envelope.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes("{")).IsValid,
            "Malformed JSON is rejected without escaping the parser boundary.");

        Assert(!BrokerWireCodec.Parse(new byte[BrokerWireCodec.MaximumRequestBytes + 1]).IsValid,
            "Oversized wire requests are rejected before JSON parsing.");
    }

    private static BrokerRunBinding CreateBinding(DateTimeOffset? expiresAt = null)
    {
        var grants = new Dictionary<string, BrokerCapabilityGrant>(StringComparer.Ordinal)
        {
            [BrokerOperations.TaskDescribe] = new(20, 512, 4096),
            [BrokerOperations.EvidenceRead] = new(20, 512, 4096)
        };
        return new BrokerRunBinding(
            "task-1", "run-1", 1, Digest, expiresAt ?? Now.AddHours(1),
            grants.Keys, grants, ["source-A"]);
    }

    private static BrokerRunAuthority CreateAuthority(
        string? digest = null,
        BrokerRunStatus status = BrokerRunStatus.Active,
        bool revoked = false,
        long requestsUsed = 0,
        long bytesUsed = 0) =>
        new("task-1", "run-1", 1, digest ?? Digest, status, revoked, requestsUsed, bytesUsed);

    private static BrokerAuthorizationRequest Request(
        string operation = BrokerOperations.TaskDescribe,
        string taskId = "task-1",
        string runId = "run-1",
        int attempt = 1,
        string bindingDigest = Digest,
        string? sourceId = null,
        long declaredBytes = 0,
        Guid? operationId = null) =>
        new(operation, operationId ?? DefaultOperationId, taskId, runId, attempt,
            bindingDigest, sourceId, declaredBytes);

    private static bool Allowed(
        BrokerAuthorizationRequest request,
        BrokerRunBinding binding,
        BrokerRunAuthority authority)
    {
        var result = BrokerAuthorization.Evaluate(request, binding, authority, Now);
        Assert(result.Decision == BrokerDecision.Allowed && result.Reason == BrokerDenyReason.None,
            "Expected request to be allowed.");
        return result.IsAllowed;
    }

    private static void Denied(
        BrokerAuthorizationRequest request,
        BrokerRunBinding? binding,
        BrokerRunAuthority? authority,
        BrokerDenyReason expected)
    {
        var result = BrokerAuthorization.Evaluate(request, binding, authority, Now);
        var expectedDecision = expected switch
        {
            BrokerDenyReason.UnknownOperation => BrokerDecision.Unknown,
            BrokerDenyReason.BindingUnavailable => BrokerDecision.Unavailable,
            BrokerDenyReason.InvalidRequest => BrokerDecision.Invalid,
            _ => BrokerDecision.Denied
        };
        Assert(result.Decision == expectedDecision && result.Reason == expected,
            $"Expected {expectedDecision}/{expected}, received {result.Decision}/{result.Reason}.");
    }

    private static void Assert(bool condition, string message)
    {
        _assertions++;
        if (!condition)
            throw new InvalidOperationException(message);
    }
}
