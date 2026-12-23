using System.Text;
using Marfagenez.Harness.Broker;

internal static class Program
{
    private static int _assertions;
    private static readonly DateTimeOffset Now = new(2026, 12, 23, 3, 0, 0, TimeSpan.Zero);
    private const string Digest = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    private static readonly Guid DefaultOperationId = Guid.Parse("00000000-0000-0000-0000-000000000001");

    private static int Main()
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

            Console.WriteLine($"PASS: {_assertions} broker authorization assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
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
