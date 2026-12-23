using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerEvidenceSourceDescriptor(
    string SourceId,
    string ContentDigest,
    long ByteLength,
    string MediaType,
    string SnapshotVersion,
    string Provenance,
    DateTimeOffset CapturedAtUtc,
    string ValidationStatus);

public sealed record BrokerEvidenceReadRequest(
    string TaskId,
    string RunId,
    int Attempt,
    string BindingDigest,
    Guid OperationId,
    string SourceId,
    long Offset,
    int MaximumBytes);

public enum BrokerEvidenceReadDisposition
{
    Read,
    Denied,
    Unknown,
    Invalid,
    Unavailable,
    Replayed,
    Conflict
}

public sealed record BrokerEvidenceReadResult(
    BrokerEvidenceReadDisposition Disposition,
    BrokerDenyReason DenyReason,
    BrokerEvidenceSourceDescriptor? Source,
    long Offset,
    byte[] Content,
    bool IsComplete,
    long TotalLength,
    bool IsReplay = false)
{
    public static BrokerEvidenceReadResult Failure(BrokerEvidenceReadDisposition disposition,
        BrokerDenyReason reason) =>
        new(disposition, reason, null, 0, Array.Empty<byte>(), false, 0);
}

/// <summary>
/// First-stage, in-memory immutable evidence snapshot catalog. It deliberately has
/// no path, URL, database, or provider interface. Registration is a trusted intake
/// operation; harness-facing callers receive only bounded byte slices and metadata.
/// Persistent catalog storage and Windows handle-relative storage are separate gates.
/// </summary>
public sealed class BrokerEvidenceSnapshotCatalog
{
    public const int MaximumSnapshotBytes = 16 * 1024 * 1024;
    public const int MaximumReadBytes = 1024 * 1024;
    private static readonly Regex OpaqueIdPattern = new("^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    internal static readonly HashSet<string> AllowedMediaTypesForLedger = new(StringComparer.Ordinal)
    {
        "text/plain", "text/markdown", "application/json", "application/pdf",
        "text/csv", "application/xml"
    };

    private sealed record StoredSnapshot(BrokerEvidenceSourceDescriptor Descriptor, byte[] Bytes);
    private readonly Dictionary<string, StoredSnapshot> _snapshots = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    /// <summary>
    /// Trusted intake only. The catalog copies input bytes and never rebinds an ID.
    /// The caller must validate provenance and content before registration.
    /// </summary>
    public BrokerEvidenceSourceDescriptor RegisterSnapshot(
        string sourceId,
        ReadOnlySpan<byte> content,
        string mediaType,
        string snapshotVersion,
        string provenance,
        DateTimeOffset capturedAtUtc,
        string validationStatus = "Validated")
    {
        if (string.IsNullOrWhiteSpace(sourceId) || !OpaqueIdPattern.IsMatch(sourceId) ||
            content.Length is < 1 or > MaximumSnapshotBytes ||
            !AllowedMediaTypesForLedger.Contains(mediaType) ||
            string.IsNullOrWhiteSpace(snapshotVersion) || snapshotVersion.Length > 128 || snapshotVersion.Any(char.IsControl) ||
            string.IsNullOrWhiteSpace(provenance) || provenance.Length > 2048 || provenance.Any(char.IsControl) ||
            provenance.Contains('\\') || Path.IsPathRooted(provenance) ||
            Regex.IsMatch(provenance, "^[A-Za-z]:", RegexOptions.CultureInvariant) ||
            capturedAtUtc.Offset != TimeSpan.Zero ||
            !string.Equals(validationStatus, "Validated", StringComparison.Ordinal))
            throw new ArgumentException("Evidence snapshot metadata or content bounds are invalid.");

        var bytes = content.ToArray();
        var digest = Convert.ToHexStringLower(SHA256.HashData(bytes));
        var descriptor = new BrokerEvidenceSourceDescriptor(sourceId, digest, bytes.LongLength,
            mediaType, snapshotVersion, provenance, capturedAtUtc, validationStatus);

        lock (_gate)
        {
            if (_snapshots.TryGetValue(sourceId, out var existing))
            {
                if (existing.Descriptor == descriptor && existing.Bytes.AsSpan().SequenceEqual(bytes))
                    return existing.Descriptor;
                throw new InvalidOperationException("An evidence source ID cannot be rebound to different metadata or bytes.");
            }
            _snapshots.Add(sourceId, new StoredSnapshot(descriptor, bytes));
        }
        return descriptor;
    }

    public BrokerEvidenceReadResult Resolve(
        BrokerEvidenceReadRequest request,
        BrokerRunBinding? binding,
        BrokerRunAuthority? authority,
        DateTimeOffset nowUtc)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (request.OperationId == Guid.Empty || request.Offset < 0 ||
            request.MaximumBytes is < 1 or > MaximumReadBytes ||
            string.IsNullOrWhiteSpace(request.SourceId) ||
            request.Offset > long.MaxValue - request.MaximumBytes)
            return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Invalid,
                BrokerDenyReason.InvalidRequest);

        var authorizationRequest = new BrokerAuthorizationRequest(
            BrokerOperations.EvidenceRead, request.OperationId, request.TaskId, request.RunId,
            request.Attempt, request.BindingDigest, request.SourceId, request.MaximumBytes);
        var authorization = BrokerAuthorization.Evaluate(authorizationRequest, binding, authority, nowUtc);
        if (!authorization.IsAllowed)
        {
            var disposition = authorization.Decision switch
            {
                BrokerDecision.Unknown => BrokerEvidenceReadDisposition.Unknown,
                BrokerDecision.Invalid => BrokerEvidenceReadDisposition.Invalid,
                BrokerDecision.Unavailable => BrokerEvidenceReadDisposition.Unavailable,
                _ => BrokerEvidenceReadDisposition.Denied
            };
            return BrokerEvidenceReadResult.Failure(disposition, authorization.Reason);
        }

        StoredSnapshot? snapshot;
        lock (_gate)
        {
            if (!_snapshots.TryGetValue(request.SourceId, out snapshot))
                return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Unknown,
                    BrokerDenyReason.SourceNotFound);
        }

        var bytes = snapshot.Bytes;
        var descriptor = snapshot.Descriptor;
        var actualDigest = Convert.ToHexStringLower(SHA256.HashData(bytes));
        if (bytes.LongLength != descriptor.ByteLength ||
            !string.Equals(actualDigest, descriptor.ContentDigest, StringComparison.Ordinal))
            return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Unavailable,
                BrokerDenyReason.BindingUnavailable);

        if (!string.Equals(descriptor.ValidationStatus, "Validated", StringComparison.Ordinal))
            return BrokerEvidenceReadResult.Failure(BrokerEvidenceReadDisposition.Denied,
                BrokerDenyReason.InvalidRequest);

        if (request.Offset >= bytes.LongLength)
            return new BrokerEvidenceReadResult(BrokerEvidenceReadDisposition.Read, BrokerDenyReason.None,
                descriptor, request.Offset, Array.Empty<byte>(), false,
                bytes.LongLength);

        var count = (int)Math.Min(request.MaximumBytes, bytes.LongLength - request.Offset);
        var content = bytes.AsSpan(checked((int)request.Offset), count).ToArray();
        var complete = request.Offset == 0 && count == bytes.Length;
        return new BrokerEvidenceReadResult(BrokerEvidenceReadDisposition.Read, BrokerDenyReason.None,
            descriptor, request.Offset, content, complete, bytes.LongLength);
    }

    public int Count
    {
        get { lock (_gate) return _snapshots.Count; }
    }
}
