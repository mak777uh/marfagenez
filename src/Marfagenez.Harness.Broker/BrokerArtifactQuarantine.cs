using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace Marfagenez.Harness.Broker;

public enum BrokerArtifactState
{
    Staged,
    Validated,
    Sealed,
    Rejected
}

public sealed record BrokerArtifactDescriptor(
    string ArtifactId,
    string RunId,
    string ArtifactClass,
    string MediaType,
    string ContentDigest,
    long ByteLength,
    BrokerArtifactState State,
    string? ValidatorVersion,
    DateTimeOffset CreatedAtUtc);

/// <summary>
/// First-stage kernel-owned quarantine state machine. Bytes remain private until
/// sealing; this implementation is deliberately in-memory and is not a filesystem
/// sandbox, durable store, or harness-facing upload endpoint.
/// </summary>
public sealed class BrokerArtifactQuarantine
{
    public const int MaximumArtifactBytes = 16 * 1024 * 1024;
    private static readonly Regex OpaqueId = new("^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly Regex ArtifactClassPattern = new("^[a-z][a-z0-9.-]{1,63}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly HashSet<string> AllowedMediaTypes = new(StringComparer.Ordinal)
    {
        "application/json", "text/plain", "text/markdown", "text/csv", "application/pdf"
    };

    private sealed class Entry
    {
        public required BrokerArtifactDescriptor Descriptor { get; set; }
        public required byte[] Bytes { get; init; }
    }

    private readonly object _gate = new();
    private readonly Dictionary<string, Entry> _entries = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _runBytes = new(StringComparer.Ordinal);
    private readonly long _maximumRunBytes;

    public BrokerArtifactQuarantine(long maximumRunBytes = 64L * 1024 * 1024)
    {
        if (maximumRunBytes is < 1 or > 1024L * 1024 * 1024)
            throw new ArgumentOutOfRangeException(nameof(maximumRunBytes));
        _maximumRunBytes = maximumRunBytes;
    }

    public BrokerArtifactDescriptor Stage(
        string runId, string artifactId, string artifactClass, string mediaType,
        ReadOnlySpan<byte> content, DateTimeOffset createdAtUtc)
    {
        var safeArtifactClass = artifactClass ?? string.Empty;
        var safeMediaType = mediaType ?? string.Empty;
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            !ArtifactClassPattern.IsMatch(safeArtifactClass) ||
            !AllowedMediaTypes.Contains(safeMediaType) ||
            content.Length is < 1 or > MaximumArtifactBytes ||
            createdAtUtc.Offset != TimeSpan.Zero)
            throw new ArgumentException("Artifact staging metadata or content bounds are invalid.");

        var bytes = content.ToArray();
        var digest = Convert.ToHexStringLower(SHA256.HashData(bytes));
        lock (_gate)
        {
            if (_entries.TryGetValue(artifactId, out var existing))
            {
                var old = existing.Descriptor;
                if (old.RunId == runId && old.ArtifactClass == safeArtifactClass &&
                    old.MediaType == safeMediaType && old.CreatedAtUtc == createdAtUtc && old.ContentDigest == digest &&
                    old.ByteLength == bytes.LongLength && existing.Bytes.AsSpan().SequenceEqual(bytes))
                    return old;
                throw new InvalidOperationException("An artifact ID cannot be rebound to another run, payload, or metadata.");
            }

            var used = _runBytes.GetValueOrDefault(runId);
            if (used > _maximumRunBytes - bytes.LongLength)
                throw new InvalidOperationException("The run-scoped quarantine byte quota is exhausted.");

            var descriptor = new BrokerArtifactDescriptor(artifactId, runId, safeArtifactClass,
                safeMediaType, digest, bytes.LongLength, BrokerArtifactState.Staged, null, createdAtUtc);
            _entries.Add(artifactId, new Entry { Descriptor = descriptor, Bytes = bytes });
            _runBytes[runId] = used + bytes.LongLength;
            return descriptor;
        }
    }

    /// <summary>
    /// Runs a trusted, kernel-selected validator over a private copy. The callback
    /// must not perform external side effects. False is a terminal rejection.
    /// </summary>
    public BrokerArtifactDescriptor Validate(
        string runId, string artifactId, string validatorVersion,
        Func<ReadOnlyMemory<byte>, bool> validator)
    {
        ArgumentNullException.ThrowIfNull(validator);
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            string.IsNullOrWhiteSpace(validatorVersion) || validatorVersion.Length > 128 ||
            validatorVersion.Any(char.IsControl))
            throw new ArgumentException("Artifact validation identity is invalid.");

        byte[] snapshot;
        string digest;
        lock (_gate)
        {
            var entry = GetOwnedEntry(runId, artifactId);
            if (entry.Descriptor.State == BrokerArtifactState.Validated ||
                entry.Descriptor.State == BrokerArtifactState.Sealed)
                return entry.Descriptor;
            if (entry.Descriptor.State != BrokerArtifactState.Staged)
                throw new InvalidOperationException("Only staged artifacts can be validated.");
            snapshot = entry.Bytes.ToArray();
            digest = entry.Descriptor.ContentDigest;
        }

        var valid = validator(snapshot);
        var actualDigest = Convert.ToHexStringLower(SHA256.HashData(snapshot));
        if (!string.Equals(actualDigest, digest, StringComparison.Ordinal))
            throw new InvalidOperationException("Quarantined bytes changed during validation.");

        lock (_gate)
        {
            var entry = GetOwnedEntry(runId, artifactId);
            if (entry.Descriptor.State != BrokerArtifactState.Staged ||
                !string.Equals(entry.Descriptor.ContentDigest, digest, StringComparison.Ordinal))
                throw new InvalidOperationException("Artifact state changed while validation was running.");
            entry.Descriptor = entry.Descriptor with
            {
                State = valid ? BrokerArtifactState.Validated : BrokerArtifactState.Rejected,
                ValidatorVersion = validatorVersion
            };
            return entry.Descriptor;
        }
    }

    /// <summary>CAS-style seal: the caller must present the expected broker digest.</summary>
    public BrokerArtifactDescriptor Seal(string runId, string artifactId, string expectedDigest)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(artifactId) ||
            !Regex.IsMatch(expectedDigest ?? string.Empty, "^[a-f0-9]{64}$", RegexOptions.CultureInvariant))
            throw new ArgumentException("Artifact seal identity or digest is invalid.");

        lock (_gate)
        {
            var entry = GetOwnedEntry(runId, artifactId);
            var current = entry.Descriptor;
            if (!string.Equals(current.ContentDigest, expectedDigest, StringComparison.Ordinal))
                throw new InvalidOperationException("Artifact seal digest does not match the staged bytes.");
            if (current.State == BrokerArtifactState.Sealed)
                return current;
            if (current.State != BrokerArtifactState.Validated)
                throw new InvalidOperationException("Only validated artifacts can be sealed.");

            var actual = Convert.ToHexStringLower(SHA256.HashData(entry.Bytes));
            if (!string.Equals(actual, current.ContentDigest, StringComparison.Ordinal))
                throw new InvalidOperationException("Artifact integrity verification failed at seal.");
            entry.Descriptor = current with { State = BrokerArtifactState.Sealed };
            return entry.Descriptor;
        }
    }

    /// <summary>Kernel-only retrieval primitive; staged and rejected bytes are never returned.</summary>
    public byte[] ReadSealed(string runId, string artifactId)
    {
        lock (_gate)
        {
            var entry = GetOwnedEntry(runId, artifactId);
            if (entry.Descriptor.State != BrokerArtifactState.Sealed)
                throw new UnauthorizedAccessException("Only sealed artifacts can be read.");
            if (!string.Equals(Convert.ToHexStringLower(SHA256.HashData(entry.Bytes)),
                entry.Descriptor.ContentDigest, StringComparison.Ordinal))
                throw new InvalidOperationException("Sealed artifact integrity verification failed.");
            return entry.Bytes.ToArray();
        }
    }

    public BrokerArtifactDescriptor? Describe(string runId, string artifactId)
    {
        lock (_gate)
        {
            if (!_entries.TryGetValue(artifactId, out var entry) ||
                !string.Equals(entry.Descriptor.RunId, runId, StringComparison.Ordinal))
                return null;
            return entry.Descriptor;
        }
    }

    private Entry GetOwnedEntry(string runId, string artifactId)
    {
        if (!_entries.TryGetValue(artifactId, out var entry) ||
            !string.Equals(entry.Descriptor.RunId, runId, StringComparison.Ordinal))
            throw new KeyNotFoundException("Artifact is unknown to this run.");
        return entry;
    }

    private static bool IsOpaqueId(string value) =>
        !string.IsNullOrWhiteSpace(value) && OpaqueId.IsMatch(value);
}
