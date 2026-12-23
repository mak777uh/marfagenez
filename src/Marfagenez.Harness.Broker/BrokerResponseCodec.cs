using System.Text.Json;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerQuotaSnapshot(
    long RequestsRemaining,
    long BytesReadRemaining,
    long ArtifactBytesRemaining,
    long ArtifactsRemaining);

public sealed record BrokerWireResponse(
    int SchemaVersion,
    Guid OperationId,
    string BindingDigest,
    string Decision,
    string Operation,
    string ReasonCode,
    JsonElement Result,
    BrokerQuotaSnapshot Quota);

public sealed record BrokerResponseParseResult(BrokerWireResponse? Response, string? ErrorCode)
{
    public bool IsValid => Response is not null && ErrorCode is null;
}

/// <summary>
/// Strict response decoder for the broker v1 response schema. A response is untrusted
/// until its envelope, operation-specific result and request binding have been checked.
/// </summary>
public static class BrokerResponseCodec
{
    public const int MaximumResponseBytes = 1_048_576;
    private static readonly HashSet<string> Decisions = new(StringComparer.Ordinal)
    {
        "allowed", "denied", "invalid", "unknown", "unavailable",
        "staged", "sealed", "cancelled", "failed"
    };
    private static readonly HashSet<string> EmptyResultDecisions = new(StringComparer.Ordinal)
    {
        "denied", "invalid", "unknown", "unavailable", "cancelled", "failed"
    };

    public static BrokerResponseParseResult Parse(ReadOnlyMemory<byte> utf8Json)
    {
        if (utf8Json.Length is 0 or > MaximumResponseBytes)
            return Invalid("RESPONSE_SIZE_INVALID");

        try
        {
            using var document = JsonDocument.Parse(utf8Json, new JsonDocumentOptions
            {
                AllowTrailingCommas = false,
                CommentHandling = JsonCommentHandling.Disallow,
                MaxDepth = 32
            });
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object || !HasUniquePropertiesRecursively(root))
                return Invalid("RESPONSE_OBJECT_OR_DUPLICATE_PROPERTY_INVALID");

            if (!HasOnlyProperties(root, "schemaVersion", "operationId", "bindingDigest",
                    "decision", "operation", "reasonCode", "result", "quota") ||
                !HasRequiredProperties(root, "schemaVersion", "operationId", "bindingDigest",
                    "decision", "operation", "reasonCode", "result", "quota"))
                return Invalid("RESPONSE_ENVELOPE_SHAPE_INVALID");

            if (!TryInt32(root, "schemaVersion", out var schemaVersion) || schemaVersion != 1 ||
                !TryString(root, "operationId", 36, 36, out var operationIdText) ||
                !Guid.TryParseExact(operationIdText, "D", out var operationId) || operationId == Guid.Empty ||
                !TryString(root, "bindingDigest", 64, 64, out var bindingDigest) || !IsSha256(bindingDigest) ||
                !TryString(root, "decision", 1, 32, out var decision) || !Decisions.Contains(decision) ||
                !TryString(root, "operation", 1, 64, out var operation) || !BrokerOperations.All.Contains(operation) ||
                !TryString(root, "reasonCode", 1, 64, out var reasonCode) || !IsReasonCode(reasonCode))
                return Invalid("RESPONSE_ENVELOPE_VALUE_INVALID");

            if (!root.TryGetProperty("result", out var result) ||
                result.ValueKind != JsonValueKind.Object ||
                !ValidateResult(decision, operation, result))
                return Invalid("RESPONSE_RESULT_INVALID");

            if (!root.TryGetProperty("quota", out var quota) || !ValidateQuota(quota, out var quotaSnapshot))
                return Invalid("RESPONSE_QUOTA_INVALID");

            return new BrokerResponseParseResult(
                new BrokerWireResponse(schemaVersion, operationId, bindingDigest,
                    decision, operation, reasonCode, result.Clone(), quotaSnapshot),
                null);
        }
        catch (JsonException)
        {
            return Invalid("RESPONSE_JSON_INVALID");
        }
    }

    public static BrokerResponseParseResult ValidateForRequest(
        ReadOnlyMemory<byte> utf8Json,
        BrokerWireRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        var parsed = Parse(utf8Json);
        if (!parsed.IsValid || parsed.Response is null)
            return parsed;

        if (parsed.Response.OperationId != request.OperationId ||
            !string.Equals(parsed.Response.BindingDigest, request.BindingDigest, StringComparison.Ordinal) ||
            !string.Equals(parsed.Response.Operation, request.Operation, StringComparison.Ordinal))
            return Invalid("RESPONSE_REQUEST_BINDING_MISMATCH");

        return parsed;
    }

    private static bool ValidateResult(string decision, string operation, JsonElement result)
    {
        if (EmptyResultDecisions.Contains(decision))
            return !result.EnumerateObject().Any();

        switch (operation)
        {
            case BrokerOperations.TaskDescribe:
                return HasOnlyProperties(result, "objective", "scope", "acceptance", "nonGoals") &&
                       HasRequiredProperties(result, "objective", "scope", "acceptance", "nonGoals") &&
                       TryString(result, "objective", 0, 4000, out _) &&
                       IsStringArray(result, "scope", 64, 512) &&
                       IsStringArray(result, "acceptance", 64, 512) &&
                       IsStringArray(result, "nonGoals", 64, 512);

            case BrokerOperations.EvidenceRead:
                return HasOnlyProperties(result, "sourceId", "content", "sourceDigest", "locators") &&
                       HasRequiredProperties(result, "sourceId", "content", "sourceDigest") &&
                       TryString(result, "sourceId", 1, 128, out var sourceId) && IsOpaqueId(sourceId) &&
                       TryString(result, "content", 0, MaximumResponseBytes, out _) &&
                       TryString(result, "sourceDigest", 64, 64, out var sourceDigest) && IsSha256(sourceDigest) &&
                       (!result.TryGetProperty("locators", out var locators) ||
                        IsStringArrayElement(locators, 128, 512));

            case BrokerOperations.ArtifactStage:
                return HasOnlyProperties(result, "stagingId", "receivedBytes") &&
                       HasRequiredProperties(result, "stagingId", "receivedBytes") &&
                       TryString(result, "stagingId", 1, 128, out var stagingId) && IsOpaqueId(stagingId) &&
                       TryInt64(result, "receivedBytes", out var receivedBytes) && receivedBytes >= 0;

            case BrokerOperations.ArtifactSeal:
                return HasOnlyProperties(result, "artifactId", "sha256", "size", "validationState") &&
                       HasRequiredProperties(result, "artifactId", "sha256", "size", "validationState") &&
                       TryString(result, "artifactId", 1, 128, out var artifactId) && IsOpaqueId(artifactId) &&
                       TryString(result, "sha256", 64, 64, out var artifactDigest) && IsSha256(artifactDigest) &&
                       TryInt64(result, "size", out var size) && size >= 0 &&
                       TryString(result, "validationState", 9, 9, out var validationState) &&
                       validationState == "validated";

            case BrokerOperations.TaskCheckpointAppend:
                return HasOnlyProperties(result, "accepted", "journalSequence", "checkpointSequence", "eventHash") &&
                       HasRequiredProperties(result, "accepted", "journalSequence", "checkpointSequence", "eventHash") &&
                       result.GetProperty("accepted").ValueKind == JsonValueKind.True &&
                       TryInt64(result, "journalSequence", out var journalSequence) && journalSequence >= 1 &&
                       TryInt64(result, "checkpointSequence", out var checkpointSequence) && checkpointSequence >= 1 &&
                       TryString(result, "eventHash", 64, 64, out var eventHash) && IsSha256(eventHash);

            case BrokerOperations.ProgressAppend:
                return HasOnlyProperties(result, "eventSequence") &&
                       HasRequiredProperties(result, "eventSequence") &&
                       TryInt64(result, "eventSequence", out var eventSequence) && eventSequence >= 1;

            case BrokerOperations.ClaimPropose:
                return HasOnlyProperties(result, "proposalId", "status") &&
                       HasRequiredProperties(result, "proposalId", "status") &&
                       TryString(result, "proposalId", 1, 128, out var proposalId) && IsOpaqueId(proposalId) &&
                       TryString(result, "status", 18, 18, out var proposalStatus) &&
                       proposalStatus == "untrusted_proposal";

            case BrokerOperations.RunCancel:
                return HasOnlyProperties(result, "accepted") &&
                       HasRequiredProperties(result, "accepted") &&
                       result.TryGetProperty("accepted", out var accepted) &&
                       accepted.ValueKind is JsonValueKind.True or JsonValueKind.False;

            case BrokerOperations.WorkspaceDiff:
                return HasOnlyProperties(result, "diffText", "truncated") &&
                       HasRequiredProperties(result, "diffText", "truncated") &&
                       TryString(result, "diffText", 0, MaximumResponseBytes, out _) &&
                       result.TryGetProperty("truncated", out var truncated) &&
                       truncated.ValueKind is JsonValueKind.True or JsonValueKind.False;

            default:
                return false;
        }
    }

    private static bool ValidateQuota(JsonElement quota, out BrokerQuotaSnapshot snapshot)
    {
        snapshot = new BrokerQuotaSnapshot(0, 0, 0, 0);
        if (quota.ValueKind != JsonValueKind.Object ||
            !HasOnlyProperties(quota, "requestsRemaining", "bytesReadRemaining",
                "artifactBytesRemaining", "artifactsRemaining") ||
            !HasRequiredProperties(quota, "requestsRemaining", "bytesReadRemaining",
                "artifactBytesRemaining", "artifactsRemaining") ||
            !TryInt64(quota, "requestsRemaining", out var requests) || requests < 0 ||
            !TryInt64(quota, "bytesReadRemaining", out var bytes) || bytes < 0 ||
            !TryInt64(quota, "artifactBytesRemaining", out var artifactBytes) || artifactBytes < 0 ||
            !TryInt64(quota, "artifactsRemaining", out var artifacts) || artifacts < 0)
            return false;

        snapshot = new BrokerQuotaSnapshot(requests, bytes, artifactBytes, artifacts);
        return true;
    }

    private static bool IsStringArray(JsonElement parent, string name, int maximumItems, int maximumLength) =>
        parent.TryGetProperty(name, out var value) && IsStringArrayElement(value, maximumItems, maximumLength);

    private static bool IsStringArrayElement(JsonElement value, int maximumItems, int maximumLength) =>
        value.ValueKind == JsonValueKind.Array &&
        value.GetArrayLength() <= maximumItems &&
        value.EnumerateArray().All(item =>
            item.ValueKind == JsonValueKind.String &&
            (item.GetString()?.Length ?? -1) <= maximumLength);

    private static bool HasUniquePropertiesRecursively(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
            {
                if (!names.Add(property.Name) || !HasUniquePropertiesRecursively(property.Value))
                    return false;
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
            {
                if (!HasUniquePropertiesRecursively(item))
                    return false;
            }
        }
        return true;
    }

    private static bool HasOnlyProperties(JsonElement element, params string[] allowed)
    {
        var set = allowed.ToHashSet(StringComparer.Ordinal);
        return element.EnumerateObject().All(property => set.Contains(property.Name));
    }

    private static bool HasRequiredProperties(JsonElement element, params string[] required) =>
        required.All(name => element.TryGetProperty(name, out _));

    private static bool TryString(JsonElement element, string name, int min, int max, out string value)
    {
        value = string.Empty;
        if (!element.TryGetProperty(name, out var property) ||
            property.ValueKind != JsonValueKind.String)
            return false;
        value = property.GetString() ?? string.Empty;
        return value.Length >= min && value.Length <= max;
    }

    private static bool TryInt32(JsonElement element, string name, out int value)
    {
        value = 0;
        return element.TryGetProperty(name, out var property) &&
               property.ValueKind == JsonValueKind.Number &&
               property.TryGetInt32(out value);
    }

    private static bool TryInt64(JsonElement element, string name, out long value)
    {
        value = 0;
        return element.TryGetProperty(name, out var property) &&
               property.ValueKind == JsonValueKind.Number &&
               property.TryGetInt64(out value);
    }

    private static bool IsOpaqueId(string value) =>
        value.Length is >= 1 and <= 128 &&
        IsAsciiAlphaNumeric(value[0]) &&
        value.All(character => IsAsciiAlphaNumeric(character) ||
                               character is '.' or '_' or ':' or '-');

    private static bool IsSha256(string value) =>
        value.Length == 64 &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static bool IsReasonCode(string value) =>
        value[0] is >= 'A' and <= 'Z' &&
        value.All(character => character is >= 'A' and <= 'Z' or >= '0' and <= '9' or '_');

    private static bool IsAsciiAlphaNumeric(char value) =>
        value is >= 'A' and <= 'Z' or >= 'a' and <= 'z' or >= '0' and <= '9';

    private static BrokerResponseParseResult Invalid(string code) => new(null, code);
}
