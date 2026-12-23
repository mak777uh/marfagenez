using Marfagenez.Harness.Broker;

internal static class Program
{
    private static int _assertions;
    private static readonly DateTimeOffset Now = new(2026, 12, 23, 3, 0, 0, TimeSpan.Zero);
    private const string Digest = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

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
            Denied(Request(), binding, CreateAuthority(bytesUsed: 4097), BrokerDenyReason.ByteQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(revoked: true), BrokerDenyReason.BindingRevoked);
            Denied(Request(), binding, CreateAuthority(status: BrokerRunStatus.Cancelled), BrokerDenyReason.RunNotActive);
            Denied(Request(), CreateBinding(expiresAt: Now), CreateAuthority(), BrokerDenyReason.BindingExpired);
            Denied(Request(), null, authority, BrokerDenyReason.BindingUnavailable);
            Denied(Request(), binding, CreateAuthority(digest: new string('c', 64)), BrokerDenyReason.BindingMismatch);
            Denied(Request(declaredBytes: -1), binding, authority, BrokerDenyReason.InvalidRequest);

            Console.WriteLine($"PASS: {_assertions} broker authorization assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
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
        long declaredBytes = 0) =>
        new(operation, taskId, runId, attempt, bindingDigest, sourceId, declaredBytes);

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
