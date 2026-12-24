using System.Text.Json;

namespace Marfagenez.Harness.Host;

public sealed record BrokerGatewayPipeRequest(
    int SchemaVersion,
    Guid RequestId,
    string Tool,
    JsonElement Arguments);

public sealed record BrokerGatewayPipeResponse(
    int SchemaVersion,
    Guid RequestId,
    string Status,
    JsonElement Result,
    string ErrorCode);

/// <summary>
/// Closed gateway-to-host RPC envelope. It intentionally carries no task, run,
/// agent, capability, lease or binding identity; those are resolved by the host
/// from the authenticated pipe connection and current broker state.
/// </summary>
public static class BrokerGatewayPipeProtocol
{
    public const int MaximumMessageBytes = 1_048_576;
    private static readonly HashSet<string> AllowedTools = new(StringComparer.Ordinal)
    {
        "task.describe", "evidence.read", "task.checkpoint.append"
    };
    private static readonly JsonDocumentOptions Options = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        MaxDepth = 16
    };

    public static byte[] SerializeRequest(Guid requestId, string tool, JsonElement arguments)
    {
        if (requestId == Guid.Empty || !AllowedTools.Contains(tool) ||
            arguments.ValueKind != JsonValueKind.Object || !HasUniqueProperties(arguments))
            throw new ArgumentException("Broker gateway request identity, tool or arguments are invalid.");
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new
        {
            schemaVersion = 1,
            requestId = requestId.ToString("D"),
            tool,
            arguments
        });
        if (bytes.Length > MaximumMessageBytes)
            throw new InvalidDataException("Broker gateway request exceeds the message limit.");
        return bytes;
    }

    public static BrokerGatewayPipeRequest ParseRequest(ReadOnlyMemory<byte> utf8Json)
    {
        if (utf8Json.Length is 0 or > MaximumMessageBytes)
            throw new InvalidDataException("Broker gateway request size is invalid.");
        using var document = JsonDocument.Parse(utf8Json, Options);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object || !HasUniqueProperties(root) ||
            !HasOnlyProperties(root, "schemaVersion", "requestId", "tool", "arguments") ||
            !root.TryGetProperty("schemaVersion", out var version) ||
            !version.TryGetInt32(out var schemaVersion) || schemaVersion != 1 ||
            !root.TryGetProperty("requestId", out var requestIdElement) ||
            requestIdElement.ValueKind != JsonValueKind.String ||
            !Guid.TryParseExact(requestIdElement.GetString(), "D", out var requestId) || requestId == Guid.Empty ||
            !root.TryGetProperty("tool", out var toolElement) ||
            toolElement.ValueKind != JsonValueKind.String ||
            !AllowedTools.Contains(toolElement.GetString()!) ||
            !root.TryGetProperty("arguments", out var arguments) ||
            arguments.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("Broker gateway request envelope is invalid.");

        return new BrokerGatewayPipeRequest(schemaVersion, requestId, toolElement.GetString()!, arguments.Clone());
    }

    public static byte[] SerializeSuccess(Guid requestId, JsonElement result)
    {
        if (requestId == Guid.Empty || result.ValueKind != JsonValueKind.Object ||
            !HasUniqueProperties(result))
            throw new ArgumentException("Broker gateway success response is invalid.");
        return SerializeResponse(requestId, "ok", result, string.Empty);
    }

    public static byte[] SerializeFailure(Guid requestId, string status, string errorCode)
    {
        if (requestId == Guid.Empty || status is not ("denied" or "unavailable") ||
            string.IsNullOrWhiteSpace(errorCode) || errorCode.Length > 64 ||
            errorCode.Any(character => !(char.IsAsciiLetterOrDigit(character) || character == '_')))
            throw new ArgumentException("Broker gateway failure response is invalid.");
        using var empty = JsonDocument.Parse("{}");
        return SerializeResponse(requestId, status, empty.RootElement, errorCode);
    }

    public static BrokerGatewayPipeResponse ParseResponse(
        ReadOnlyMemory<byte> utf8Json, Guid expectedRequestId)
    {
        if (expectedRequestId == Guid.Empty || utf8Json.Length is 0 or > MaximumMessageBytes)
            throw new InvalidDataException("Broker gateway response size or request binding is invalid.");
        using var document = JsonDocument.Parse(utf8Json, Options);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object || !HasUniqueProperties(root) ||
            !HasOnlyProperties(root, "schemaVersion", "requestId", "status", "result", "errorCode") ||
            !root.TryGetProperty("schemaVersion", out var version) ||
            !version.TryGetInt32(out var schemaVersion) || schemaVersion != 1 ||
            !root.TryGetProperty("requestId", out var requestIdElement) ||
            requestIdElement.ValueKind != JsonValueKind.String ||
            !Guid.TryParseExact(requestIdElement.GetString(), "D", out var requestId) ||
            requestId != expectedRequestId ||
            !root.TryGetProperty("status", out var statusElement) ||
            statusElement.ValueKind != JsonValueKind.String ||
            statusElement.GetString() is not ("ok" or "denied" or "unavailable") ||
            !root.TryGetProperty("result", out var result) ||
            result.ValueKind != JsonValueKind.Object ||
            !root.TryGetProperty("errorCode", out var errorElement) ||
            errorElement.ValueKind != JsonValueKind.String)
            throw new InvalidDataException("Broker gateway response envelope or request binding is invalid.");

        var status = statusElement.GetString()!;
        var errorCode = errorElement.GetString()!;
        if ((status == "ok" && errorCode.Length != 0) ||
            (status != "ok" && (errorCode.Length is < 1 or > 64 ||
             errorCode.Any(character => !(char.IsAsciiLetterOrDigit(character) || character == '_')))))
            throw new InvalidDataException("Broker gateway response status and error code disagree.");

        return new BrokerGatewayPipeResponse(schemaVersion, requestId, status, result.Clone(), errorCode);
    }

    private static byte[] SerializeResponse(Guid requestId, string status, JsonElement result, string errorCode)
    {
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new
        {
            schemaVersion = 1,
            requestId = requestId.ToString("D"),
            status,
            result,
            errorCode
        });
        if (bytes.Length > MaximumMessageBytes)
            throw new InvalidDataException("Broker gateway response exceeds the message limit.");
        return bytes;
    }

    private static bool HasOnlyProperties(JsonElement element, params string[] allowed)
    {
        var set = new HashSet<string>(allowed, StringComparer.Ordinal);
        return element.EnumerateObject().All(property => set.Contains(property.Name));
    }

    private static bool HasUniqueProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
                if (!names.Add(property.Name) || !HasUniqueProperties(property.Value))
                    return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                if (!HasUniqueProperties(item))
                    return false;
        }
        return true;
    }
}
