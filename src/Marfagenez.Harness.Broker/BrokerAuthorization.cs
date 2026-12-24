using System.Collections.Immutable;

namespace Marfagenez.Harness.Broker;

public static class BrokerOperations
{
    public const string TaskDescribe = "task.describe";
    public const string TaskCheckpointAppend = "task.checkpoint.append";
    public const string EvidenceRead = "evidence.read";
    public const string ArtifactStage = "artifact.stage";
    public const string ArtifactSeal = "artifact.seal";
    public const string ProgressAppend = "progress.append";
    public const string ClaimPropose = "claim.propose";
    public const string RunCancel = "run.cancel";
    public const string WorkspaceDiff = "workspace.diff";

    public static ImmutableHashSet<string> All { get; } =
        ImmutableHashSet.Create(StringComparer.Ordinal,
            TaskDescribe, TaskCheckpointAppend, EvidenceRead, ArtifactStage, ArtifactSeal,
            ProgressAppend, ClaimPropose, RunCancel, WorkspaceDiff);
}

public enum BrokerRunStatus
{
    Active,
    Cancelling,
    Cancelled,
    Sealed,
    Completed,
    Failed
}

public enum BrokerDecision
{
    Allowed,
    Denied,
    Invalid,
    Unknown,
    Unavailable
}

public enum BrokerDenyReason
{
    None,
    UnknownOperation,
    BindingUnavailable,
    BindingMismatch,
    TaskMismatch,
    RunMismatch,
    AttemptMismatch,
    RunNotActive,
    BindingRevoked,
    BindingExpired,
    CapabilityNotGranted,
    RequestQuotaExceeded,
    ByteQuotaExceeded,
    SourceNotAllowlisted,
    SourceNotFound,
    IdempotencyConflict,
    InvalidRequest,
    AgentSessionMismatch
}

public sealed record BrokerCapabilityGrant(long MaximumRequests, long MaximumBytesPerRequest, long MaximumTotalBytes);

public sealed class BrokerRunBinding
{
    public BrokerRunBinding(
        string taskId,
        string runId,
        int attempt,
        string digest,
        DateTimeOffset expiresAtUtc,
        IEnumerable<string> capabilities,
        IReadOnlyDictionary<string, BrokerCapabilityGrant> grants,
        IEnumerable<string>? allowedSourceIds = null,
        BrokerTaskDescription? taskDescription = null)
    {
        TaskId = taskId;
        RunId = runId;
        Attempt = attempt;
        Digest = digest;
        ExpiresAtUtc = expiresAtUtc;
        Capabilities = (capabilities ?? throw new ArgumentNullException(nameof(capabilities)))
            .ToImmutableHashSet(StringComparer.Ordinal);
        Grants = (grants ?? throw new ArgumentNullException(nameof(grants)))
            .ToImmutableDictionary(StringComparer.Ordinal);
        AllowedSourceIds = (allowedSourceIds ?? Array.Empty<string>())
            .ToImmutableHashSet(StringComparer.Ordinal);
        TaskDescription = taskDescription;
    }

    public string TaskId { get; }
    public string RunId { get; }
    public int Attempt { get; }
    public string Digest { get; }
    public DateTimeOffset ExpiresAtUtc { get; }
    public ImmutableHashSet<string> Capabilities { get; }
    public ImmutableDictionary<string, BrokerCapabilityGrant> Grants { get; }
    public ImmutableHashSet<string> AllowedSourceIds { get; }
    public BrokerTaskDescription? TaskDescription { get; }
}

public sealed record BrokerAuthorizationRequest(
    string Operation,
    Guid OperationId,
    string TaskId,
    string RunId,
    int Attempt,
    string BindingDigest,
    string? SourceId = null,
    long DeclaredBytes = 0);

public sealed record BrokerRunAuthority(
    string TaskId,
    string RunId,
    int Attempt,
    string AuthoritativeBindingDigest,
    BrokerRunStatus Status,
    bool Revoked,
    long RequestsUsed,
    long BytesUsed);

public sealed record BrokerAuthorizationResult(
    BrokerDecision Decision,
    BrokerDenyReason Reason,
    string Operation)
{
    public bool IsAllowed => Decision == BrokerDecision.Allowed;

    public static BrokerAuthorizationResult Allow(string operation) =>
        new(BrokerDecision.Allowed, BrokerDenyReason.None, operation);

    public static BrokerAuthorizationResult Deny(string operation, BrokerDenyReason reason)
    {
        var decision = reason switch
        {
            BrokerDenyReason.UnknownOperation => BrokerDecision.Unknown,
            BrokerDenyReason.BindingUnavailable => BrokerDecision.Unavailable,
            BrokerDenyReason.InvalidRequest => BrokerDecision.Invalid,
            _ => BrokerDecision.Denied
        };
        return new BrokerAuthorizationResult(decision, reason, operation);
    }
}

/// <summary>
/// Pure, fail-closed authorization evaluation. The caller must load the binding and
/// run authority from trusted kernel state; values supplied by the harness are never
/// authoritative inputs to this evaluator.
/// </summary>
public static class BrokerAuthorization
{
    public static BrokerAuthorizationResult Evaluate(
        BrokerAuthorizationRequest request,
        BrokerRunBinding? binding,
        BrokerRunAuthority? authority,
        DateTimeOffset nowUtc,
        bool isReplay = false)
    {
        ArgumentNullException.ThrowIfNull(request);

        if (string.IsNullOrWhiteSpace(request.Operation) ||
            string.IsNullOrWhiteSpace(request.TaskId) ||
            string.IsNullOrWhiteSpace(request.RunId) ||
            string.IsNullOrWhiteSpace(request.BindingDigest) ||
            request.OperationId == Guid.Empty ||
            request.Attempt < 1 ||
            request.DeclaredBytes < 0)
            return BrokerAuthorizationResult.Deny(request.Operation ?? string.Empty, BrokerDenyReason.InvalidRequest);

        if (!BrokerOperations.All.Contains(request.Operation))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.UnknownOperation);

        if (binding is null || authority is null)
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.BindingUnavailable);

        if (!string.Equals(binding.Digest, authority.AuthoritativeBindingDigest, StringComparison.Ordinal) ||
            !string.Equals(request.BindingDigest, binding.Digest, StringComparison.Ordinal))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.BindingMismatch);

        if (!string.Equals(request.TaskId, binding.TaskId, StringComparison.Ordinal) ||
            !string.Equals(request.TaskId, authority.TaskId, StringComparison.Ordinal))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.TaskMismatch);

        if (!string.Equals(request.RunId, binding.RunId, StringComparison.Ordinal) ||
            !string.Equals(request.RunId, authority.RunId, StringComparison.Ordinal))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.RunMismatch);

        if (request.Attempt != binding.Attempt || request.Attempt != authority.Attempt)
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.AttemptMismatch);

        if (authority.Status != BrokerRunStatus.Active)
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.RunNotActive);

        if (authority.Revoked)
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.BindingRevoked);

        if (binding.ExpiresAtUtc <= nowUtc)
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.BindingExpired);

        if (!binding.Capabilities.Contains(request.Operation) ||
            !binding.Grants.TryGetValue(request.Operation, out var grant))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.CapabilityNotGranted);

        if (!isReplay)
        {
            if (grant.MaximumRequests < 1 || authority.RequestsUsed < 0 ||
                authority.RequestsUsed >= grant.MaximumRequests)
                return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.RequestQuotaExceeded);

            if (grant.MaximumBytesPerRequest < 0 ||
                grant.MaximumTotalBytes < 0 ||
                authority.BytesUsed < 0 ||
                request.DeclaredBytes > grant.MaximumBytesPerRequest ||
                request.DeclaredBytes > grant.MaximumTotalBytes ||
                authority.BytesUsed > grant.MaximumTotalBytes - request.DeclaredBytes)
                return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.ByteQuotaExceeded);
        }

        if (request.Operation == BrokerOperations.EvidenceRead &&
            (string.IsNullOrWhiteSpace(request.SourceId) ||
             !binding.AllowedSourceIds.Contains(request.SourceId)))
            return BrokerAuthorizationResult.Deny(request.Operation, BrokerDenyReason.SourceNotAllowlisted);

        return BrokerAuthorizationResult.Allow(request.Operation);
    }
}
