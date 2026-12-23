using System.Buffers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerWireRequest(
    int SchemaVersion,
    string TaskId,
    string RunId,
    int Attempt,
    Guid OperationId,
    string BindingDigest,
    string Operation,
    JsonElement Arguments)
{
    public BrokerAuthorizationRequest ToAuthorizationRequest()
    {
        string? sourceId = Arguments.TryGetProperty("sourceId", out var source)
            ? source.GetString()
            : null;
        long declaredBytes = Arguments.TryGetProperty("contentLength", out var contentLength)
            ? contentLength.GetInt64()
            : Arguments.TryGetProperty("maxBytes", out var maxBytes)
                ? maxBytes.GetInt64()
                : Encoding.UTF8.GetByteCount(Arguments.GetRawText());

        return new BrokerAuthorizationRequest(
            Operation, OperationId, TaskId, RunId, Attempt, BindingDigest, sourceId, declaredBytes);
    }

    /// <summary>
    /// Computes the request digest in the trusted broker from validated fields.
    /// Object keys are sorted recursively; array order and exact string values are preserved.
    /// The harness must never supply this digest as an authoritative value.
    /// </summary>
    public string ComputeCanonicalDigest()
    {
        var buffer = new ArrayBufferWriter<byte>();
        using (var writer = new Utf8JsonWriter(buffer))
        {
            writer.WriteStartObject();
            writer.WriteNumber("schemaVersion", SchemaVersion);
            writer.WriteString("taskId", TaskId);
            writer.WriteString("runId", RunId);
            writer.WriteNumber("attempt", Attempt);
            writer.WriteString("operationId", OperationId.ToString("D"));
            writer.WriteString("bindingDigest", BindingDigest);
            writer.WriteString("operation", Operation);
            writer.WritePropertyName("arguments");
            WriteCanonicalElement(writer, Arguments);
            writer.WriteEndObject();
            writer.Flush();
        }
        return Convert.ToHexStringLower(SHA256.HashData(buffer.WrittenSpan));
    }

    public BrokerLedgerRequest ToLedgerRequest() =>
        new(RunId, OperationId, ComputeCanonicalDigest(), Operation);

    private static void WriteCanonicalElement(Utf8JsonWriter writer, JsonElement element)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                writer.WriteStartObject();
                foreach (var property in element.EnumerateObject().OrderBy(item => item.Name, StringComparer.Ordinal))
                {
                    writer.WritePropertyName(property.Name);
                    WriteCanonicalElement(writer, property.Value);
                }
                writer.WriteEndObject();
                break;
            case JsonValueKind.Array:
                writer.WriteStartArray();
                foreach (var item in element.EnumerateArray())
                    WriteCanonicalElement(writer, item);
                writer.WriteEndArray();
                break;
            case JsonValueKind.String:
                writer.WriteStringValue(element.GetString());
                break;
            case JsonValueKind.Number:
                if (element.TryGetInt64(out var integer))
                    writer.WriteNumberValue(integer);
                else if (element.TryGetDecimal(out var decimalValue))
                    writer.WriteNumberValue(decimalValue);
                else
                    writer.WriteNumberValue(element.GetDouble());
                break;
            case JsonValueKind.True:
                writer.WriteBooleanValue(true);
                break;
            case JsonValueKind.False:
                writer.WriteBooleanValue(false);
                break;
            case JsonValueKind.Null:
                writer.WriteNullValue();
                break;
            default:
                throw new InvalidOperationException("Unsupported JSON token in canonical broker request.");
        }
    }
}

public sealed record BrokerWireParseResult(BrokerWireRequest? Request, string? ErrorCode)
{
    public bool IsValid => Request is not null && ErrorCode is null;
}

/// <summary>
/// Strict, dependency-free v1 wire decoder. It enforces the repository's closed
/// envelope and operation-specific argument shapes before policy evaluation.
/// </summary>
public static class BrokerWireCodec
{
    public const int MaximumRequestBytes = 1_048_576;
    private static readonly JsonDocumentOptions DocumentOptions = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        MaxDepth = 16
    };

    public static BrokerWireParseResult Parse(ReadOnlyMemory<byte> utf8Json)
    {
        if (utf8Json.Length is 0 or > MaximumRequestBytes)
            return Invalid("REQUEST_SIZE_INVALID");

        try
        {
            using var document = JsonDocument.Parse(utf8Json, DocumentOptions);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object || !HasUniquePropertiesRecursively(root))
                return Invalid("JSON_OBJECT_OR_DUPLICATE_PROPERTY_INVALID");

            if (!HasOnlyProperties(root, "schemaVersion", "taskId", "runId", "attempt",
                    "operationId", "bindingDigest", "operation", "arguments") ||
                !HasRequiredProperties(root, "schemaVersion", "taskId", "runId", "attempt",
                    "operationId", "bindingDigest", "operation", "arguments"))
                return Invalid("ENVELOPE_SHAPE_INVALID");

            if (!TryInt32(root, "schemaVersion", out var schemaVersion) || schemaVersion != 1 ||
                !TryString(root, "taskId", 1, 128, out var taskId) || !IsOpaqueId(taskId) ||
                !TryString(root, "runId", 1, 128, out var runId) || !IsOpaqueId(runId) ||
                !TryInt32(root, "attempt", out var attempt) || attempt < 1 ||
                !TryString(root, "operationId", 36, 36, out var operationIdText) ||
                !Guid.TryParseExact(operationIdText, "D", out var operationId) || operationId == Guid.Empty ||
                !TryString(root, "bindingDigest", 64, 64, out var bindingDigest) || !IsSha256(bindingDigest) ||
                !TryString(root, "operation", 1, 64, out var operation) ||
                !BrokerOperations.All.Contains(operation))
                return Invalid("ENVELOPE_VALUE_INVALID");

            if (!root.TryGetProperty("arguments", out var arguments) ||
                arguments.ValueKind != JsonValueKind.Object ||
                !ValidateArguments(operation, arguments))
                return Invalid("OPERATION_ARGUMENTS_INVALID");

            return new BrokerWireParseResult(
                new BrokerWireRequest(schemaVersion, taskId, runId, attempt,
                    operationId, bindingDigest, operation, arguments.Clone()),
                null);
        }
        catch (JsonException)
        {
            return Invalid("JSON_INVALID");
        }
        catch (FormatException)
        {
            return Invalid("JSON_VALUE_INVALID");
        }
    }

    private static bool ValidateArguments(string operation, JsonElement arguments)
    {
        switch (operation)
        {
            case BrokerOperations.TaskDescribe:
                return HasOnlyProperties(arguments) && !arguments.EnumerateObject().Any();

            case BrokerOperations.EvidenceRead:
                return HasOnlyProperties(arguments, "sourceId", "startLine", "endLine", "maxBytes") &&
                       HasRequiredProperties(arguments, "sourceId", "startLine", "endLine", "maxBytes") &&
                       TryString(arguments, "sourceId", 1, 128, out var sourceId) && IsOpaqueId(sourceId) &&
                       TryInt32(arguments, "startLine", out var startLine) && startLine >= 1 &&
                       TryInt32(arguments, "endLine", out var endLine) && endLine >= startLine &&
                       TryInt32(arguments, "maxBytes", out var evidenceMaxBytes) &&
                       evidenceMaxBytes is >= 1 and <= 1_048_576;

            case BrokerOperations.ArtifactStage:
                return HasOnlyProperties(arguments, "artifactClass", "mediaType", "contentLength", "displayName") &&
                       HasRequiredProperties(arguments, "artifactClass", "mediaType", "contentLength") &&
                       TryString(arguments, "artifactClass", 1, 64, out var artifactClass) &&
                       IsLowerToken(artifactClass) &&
                       TryString(arguments, "mediaType", 3, 127, out var mediaType) &&
                       IsMediaType(mediaType) &&
                       TryInt64(arguments, "contentLength", out var contentLength) &&
                       contentLength is >= 0 and <= 104_857_600 &&
                       (!arguments.TryGetProperty("displayName", out var displayName) ||
                        IsStringWithin(displayName, 0, 160));

            case BrokerOperations.ArtifactSeal:
                return HasOnlyProperties(arguments, "stagingId") &&
                       HasRequiredProperties(arguments, "stagingId") &&
                       TryString(arguments, "stagingId", 1, 128, out var stagingId) &&
                       IsOpaqueId(stagingId);

            case BrokerOperations.TaskCheckpointAppend:
                return HasOnlyProperties(arguments, "checkpoint") &&
                       HasRequiredProperties(arguments, "checkpoint") &&
                       arguments.TryGetProperty("checkpoint", out var checkpoint) &&
                       checkpoint.ValueKind == JsonValueKind.Object &&
                       BrokerTaskJournalRules.ValidateCheckpoint(
                           Encoding.UTF8.GetBytes(checkpoint.GetRawText())).IsValid;

            case BrokerOperations.ProgressAppend:
                return HasOnlyProperties(arguments, "eventType", "summary", "references") &&
                       HasRequiredProperties(arguments, "eventType", "summary") &&
                       TryString(arguments, "eventType", 1, 48, out var eventType) &&
                       IsLowerToken(eventType) &&
                       TryString(arguments, "summary", 1, 2000, out _) &&
                       (!arguments.TryGetProperty("references", out var references) ||
                        IsOpaqueIdArray(references, 32));

            case BrokerOperations.ClaimPropose:
                return HasOnlyProperties(arguments, "claimText", "evidenceLocators", "uncertainty") &&
                       HasRequiredProperties(arguments, "claimText", "evidenceLocators", "uncertainty") &&
                       TryString(arguments, "claimText", 1, 4000, out _) &&
                       TryString(arguments, "uncertainty", 1, 2000, out _) &&
                       arguments.TryGetProperty("evidenceLocators", out var evidenceLocators) &&
                       IsOpaqueIdArray(evidenceLocators, 64);

            case BrokerOperations.RunCancel:
                return HasOnlyProperties(arguments, "reason") &&
                       (!arguments.TryGetProperty("reason", out var reason) ||
                        IsStringWithin(reason, 0, 512));

            case BrokerOperations.WorkspaceDiff:
                return HasOnlyProperties(arguments, "maxBytes") &&
                       (!arguments.TryGetProperty("maxBytes", out var diffMaxBytes) ||
                        (diffMaxBytes.ValueKind == JsonValueKind.Number &&
                         diffMaxBytes.TryGetInt32(out var maxBytes) &&
                         maxBytes is >= 1 and <= 1_048_576));

            default:
                return false;
        }
    }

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

    private static bool IsStringWithin(JsonElement element, int min, int max)
    {
        if (element.ValueKind != JsonValueKind.String)
            return false;
        var length = element.GetString()?.Length ?? -1;
        return length >= min && length <= max;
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

    private static bool IsLowerToken(string value) =>
        value.Length > 0 &&
        value[0] is >= 'a' and <= 'z' &&
        value.All(character => character is >= 'a' and <= 'z' or >= '0' and <= '9' or '.' or '_' or '-');

    private static bool IsMediaType(string value)
    {
        var slash = value.IndexOf('/');
        return slash > 0 && slash == value.LastIndexOf('/') && slash < value.Length - 1 &&
               value.All(character => character is >= 'a' and <= 'z' or >= '0' and <= '9' or '.' or '+' or '-' or '/');
    }

    private static bool IsOpaqueIdArray(JsonElement element, int maximumItems)
    {
        if (element.ValueKind != JsonValueKind.Array || element.GetArrayLength() > maximumItems)
            return false;
        return element.EnumerateArray().All(item =>
            item.ValueKind == JsonValueKind.String && IsOpaqueId(item.GetString() ?? string.Empty));
    }

    private static bool IsAsciiAlphaNumeric(char value) =>
        value is >= 'A' and <= 'Z' or >= 'a' and <= 'z' or >= '0' and <= '9';

    private static BrokerWireParseResult Invalid(string code) => new(null, code);
}
