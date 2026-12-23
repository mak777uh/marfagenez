using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Marfagenez.Harness.Broker;

public enum BrokerTaskRunState
{
    Created,
    Planned,
    Active,
    Paused,
    Verifying,
    Completed,
    Failed,
    Cancelled,
    RecoveryRequired
}

public enum BrokerTaskAgentState
{
    Registered,
    Ready,
    Active,
    Waiting,
    Completed,
    Failed,
    Cancelled,
    LeaseExpired
}

public sealed record BrokerTaskTestResult(
    string Name,
    string Outcome,
    string? EvidenceSnapshotId = null);

public sealed record BrokerTaskResourceUse(
    long InputTokens,
    long OutputTokens,
    long WallTimeMilliseconds,
    long PeakWorkingSetBytes);

public sealed record BrokerTaskCheckpoint(
    int SchemaVersion,
    string TaskRunId,
    string TaskId,
    string RunId,
    int Attempt,
    string AgentId,
    string Role,
    long AgentLeaseEpoch,
    long CheckpointSequence,
    string Phase,
    string Objective,
    IReadOnlyList<string> CompletedItems,
    IReadOnlyList<string> NextActions,
    IReadOnlyList<string> OpenQuestions,
    IReadOnlyList<string> Decisions,
    IReadOnlyList<string> FileClaims,
    IReadOnlyList<string> AcceptanceCriteria,
    IReadOnlyList<BrokerTaskTestResult> TestResults,
    IReadOnlyList<string> EvidenceSnapshotIds,
    string? RepositoryCommit,
    string? WorktreePatchDigest,
    BrokerTaskResourceUse ResourceUse,
    DateTimeOffset CreatedAtUtc);

public sealed record BrokerTaskCheckpointValidation(
    bool IsValid,
    string? ErrorCode,
    BrokerTaskCheckpoint? Checkpoint,
    string? CanonicalSha256)
{
    public static BrokerTaskCheckpointValidation Invalid(string code) =>
        new(false, code, null, null);
}

/// <summary>
/// Pure v1 task-journal contract rules. This class validates data only; it does not
/// persist checkpoints, authorize agents, or claim that a process is still alive.
/// </summary>
public static class BrokerTaskJournalRules
{
    public const int CurrentSchemaVersion = 1;
    public const int MaximumCheckpointBytes = 64 * 1024;
    public const int MaximumItemsPerList = 256;
    public const int MaximumTextLength = 4096;
    public const int MaximumTestResults = 128;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 16,
        WriteIndented = false
    };

    public static BrokerTaskCheckpointValidation ValidateCheckpoint(ReadOnlySpan<byte> utf8Json)
    {
        if (utf8Json.IsEmpty || utf8Json.Length > MaximumCheckpointBytes)
            return BrokerTaskCheckpointValidation.Invalid("CHECKPOINT_SIZE");

        try
        {
            using var document = JsonDocument.Parse(utf8Json.ToArray(), new JsonDocumentOptions { MaxDepth = 16 });
            if (document.RootElement.ValueKind != JsonValueKind.Object ||
                HasDuplicateProperties(document.RootElement))
                return BrokerTaskCheckpointValidation.Invalid("CHECKPOINT_JSON_SHAPE");

            var checkpoint = JsonSerializer.Deserialize<BrokerTaskCheckpoint>(utf8Json, JsonOptions);
            if (checkpoint is null)
                return BrokerTaskCheckpointValidation.Invalid("CHECKPOINT_JSON_SHAPE");

            var error = Validate(checkpoint);
            if (error is not null)
                return BrokerTaskCheckpointValidation.Invalid(error);

            var canonical = JsonSerializer.SerializeToUtf8Bytes(checkpoint, JsonOptions);
            var digest = Convert.ToHexStringLower(SHA256.HashData(canonical));
            return new(true, null, checkpoint, digest);
        }
        catch (JsonException)
        {
            return BrokerTaskCheckpointValidation.Invalid("CHECKPOINT_JSON_INVALID");
        }
        catch (NotSupportedException)
        {
            return BrokerTaskCheckpointValidation.Invalid("CHECKPOINT_JSON_INVALID");
        }
    }

    public static byte[] SerializeCanonicalCheckpoint(BrokerTaskCheckpoint checkpoint)
    {
        ArgumentNullException.ThrowIfNull(checkpoint);
        var error = Validate(checkpoint);
        if (error is not null)
            throw new InvalidDataException($"Checkpoint is invalid: {error}");
        return JsonSerializer.SerializeToUtf8Bytes(checkpoint, JsonOptions);
    }

    public static bool CanTransition(BrokerTaskRunState from, BrokerTaskRunState to) =>
        (from, to) switch
        {
            (BrokerTaskRunState.Created, BrokerTaskRunState.Planned or BrokerTaskRunState.Cancelled or BrokerTaskRunState.Failed) => true,
            (BrokerTaskRunState.Planned, BrokerTaskRunState.Active or BrokerTaskRunState.Cancelled or BrokerTaskRunState.Failed) => true,
            (BrokerTaskRunState.Active, BrokerTaskRunState.Paused or BrokerTaskRunState.Verifying or BrokerTaskRunState.Failed or BrokerTaskRunState.Cancelled or BrokerTaskRunState.RecoveryRequired) => true,
            (BrokerTaskRunState.Paused, BrokerTaskRunState.Active or BrokerTaskRunState.Cancelled or BrokerTaskRunState.Failed or BrokerTaskRunState.RecoveryRequired) => true,
            (BrokerTaskRunState.Verifying, BrokerTaskRunState.Active or BrokerTaskRunState.Completed or BrokerTaskRunState.Failed or BrokerTaskRunState.Cancelled or BrokerTaskRunState.RecoveryRequired) => true,
            (BrokerTaskRunState.RecoveryRequired, BrokerTaskRunState.Paused or BrokerTaskRunState.Failed or BrokerTaskRunState.Cancelled) => true,
            _ => false
        };

    public static bool CanTransition(BrokerTaskAgentState from, BrokerTaskAgentState to) =>
        (from, to) switch
        {
            (BrokerTaskAgentState.Registered, BrokerTaskAgentState.Ready or BrokerTaskAgentState.Cancelled) => true,
            (BrokerTaskAgentState.Ready, BrokerTaskAgentState.Active or BrokerTaskAgentState.Cancelled) => true,
            (BrokerTaskAgentState.Active, BrokerTaskAgentState.Waiting or BrokerTaskAgentState.Completed or BrokerTaskAgentState.Failed or BrokerTaskAgentState.Cancelled or BrokerTaskAgentState.LeaseExpired) => true,
            (BrokerTaskAgentState.Waiting, BrokerTaskAgentState.Active or BrokerTaskAgentState.Completed or BrokerTaskAgentState.Failed or BrokerTaskAgentState.Cancelled or BrokerTaskAgentState.LeaseExpired) => true,
            (BrokerTaskAgentState.LeaseExpired, BrokerTaskAgentState.Ready) => true,
            _ => false
        };

    public static bool IsValidFileClaim(string value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > 512 ||
            value.StartsWith('/') || value.Contains('\\') || value.Contains(':') ||
            value.Contains('\0') || value.Any(character => char.IsControl(character) || !char.IsAscii(character)))
            return false;

        var segments = value.Split('/');
        if (segments.Any(segment =>
                segment.Length == 0 || segment is "." or ".." ||
                segment.EndsWith('.') || segment.EndsWith(' ') ||
                segment.Any(character => character is '<' or '>' or '"' or '|' or '?' or '*')))
            return false;

        return segments.All(segment =>
        {
            var stem = segment.Split('.')[0];
            return !stem.Equals("CON", StringComparison.OrdinalIgnoreCase) &&
                   !stem.Equals("PRN", StringComparison.OrdinalIgnoreCase) &&
                   !stem.Equals("AUX", StringComparison.OrdinalIgnoreCase) &&
                   !stem.Equals("NUL", StringComparison.OrdinalIgnoreCase) &&
                   !(stem.Length == 4 &&
                     (stem.StartsWith("COM", StringComparison.OrdinalIgnoreCase) ||
                      stem.StartsWith("LPT", StringComparison.OrdinalIgnoreCase)) &&
                     stem[3] is >= '1' and <= '9');
        });
    }

    private static string? Validate(BrokerTaskCheckpoint checkpoint)
    {
        if (checkpoint.SchemaVersion != CurrentSchemaVersion ||
            !IsOpaqueId(checkpoint.TaskRunId) || !IsOpaqueId(checkpoint.TaskId) ||
            !IsOpaqueId(checkpoint.RunId) || !IsOpaqueId(checkpoint.AgentId) ||
            checkpoint.Attempt < 1 || checkpoint.AgentLeaseEpoch < 1 ||
            checkpoint.CheckpointSequence < 1)
            return "CHECKPOINT_IDENTITY";

        if (!IsText(checkpoint.Role, 64) || !IsText(checkpoint.Phase, 128) ||
            !IsText(checkpoint.Objective, MaximumTextLength) ||
            checkpoint.CreatedAtUtc.Offset != TimeSpan.Zero)
            return "CHECKPOINT_METADATA";

        if (!ValidList(checkpoint.CompletedItems) ||
            !ValidList(checkpoint.NextActions) ||
            !ValidList(checkpoint.OpenQuestions) ||
            !ValidList(checkpoint.Decisions) ||
            !ValidList(checkpoint.AcceptanceCriteria) ||
            checkpoint.FileClaims is null || checkpoint.FileClaims.Count > MaximumItemsPerList ||
            checkpoint.FileClaims.Any(path => !IsValidFileClaim(path)) ||
            checkpoint.TestResults is null || checkpoint.TestResults.Count > MaximumTestResults ||
            checkpoint.EvidenceSnapshotIds is null || checkpoint.EvidenceSnapshotIds.Count > MaximumItemsPerList ||
            checkpoint.EvidenceSnapshotIds.Any(id => !IsOpaqueId(id)))
            return "CHECKPOINT_COLLECTION";

        if (checkpoint.TestResults.Any(result =>
                result is null || !IsText(result.Name, 256) ||
                !IsText(result.Outcome, 64) ||
                (result.EvidenceSnapshotId is not null && !IsOpaqueId(result.EvidenceSnapshotId))))
            return "CHECKPOINT_TEST_RESULT";

        if (checkpoint.RepositoryCommit is not null && !IsCommit(checkpoint.RepositoryCommit) ||
            checkpoint.WorktreePatchDigest is not null && !IsSha256(checkpoint.WorktreePatchDigest))
            return "CHECKPOINT_REPOSITORY_DIGEST";

        if (checkpoint.ResourceUse is null ||
            checkpoint.ResourceUse.InputTokens < 0 ||
            checkpoint.ResourceUse.OutputTokens < 0 ||
            checkpoint.ResourceUse.WallTimeMilliseconds < 0 ||
            checkpoint.ResourceUse.PeakWorkingSetBytes < 0)
            return "CHECKPOINT_RESOURCE_USE";

        var normalizedClaims = checkpoint.FileClaims
            .Select(path => path.ToUpperInvariant())
            .Distinct(StringComparer.Ordinal)
            .Count();
        if (normalizedClaims != checkpoint.FileClaims.Count)
            return "CHECKPOINT_FILE_CLAIM_COLLISION";

        return null;
    }

    private static bool ValidList(IReadOnlyList<string> values) =>
        values is not null && values.Count <= MaximumItemsPerList &&
        values.All(value => IsText(value, MaximumTextLength));

    private static bool IsText(string value, int maximumLength) =>
        !string.IsNullOrWhiteSpace(value) && value.Length <= maximumLength &&
        !value.Any(char.IsControl);

    private static bool IsOpaqueId(string value) =>
        !string.IsNullOrEmpty(value) && value.Length <= 128 &&
        char.IsAsciiLetterOrDigit(value[0]) &&
        value.All(character => char.IsAsciiLetterOrDigit(character) ||
                               character is '.' or '_' or ':' or '-');

    private static bool IsCommit(string value) =>
        value.Length is 40 or 64 &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static bool IsSha256(string value) =>
        value.Length == 64 &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static bool HasDuplicateProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
            {
                if (!names.Add(property.Name) || HasDuplicateProperties(property.Value))
                    return true;
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                if (HasDuplicateProperties(item))
                    return true;
        }

        return false;
    }
}
