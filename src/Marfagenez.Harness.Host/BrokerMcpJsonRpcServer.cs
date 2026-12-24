using System.Text;
using System.Text.Json;

namespace Marfagenez.Harness.Host;

/// <summary>
/// Closed MCP JSON-RPC surface for the per-agent Broker gateway. Transport-agnostic:
/// callers must place it behind the authenticated per-agent named-pipe bridge.
/// This class does not authenticate peers or grant broker authority.
/// </summary>
public sealed class BrokerMcpJsonRpcServer
{
    public const int MaximumMessageBytes = 1_048_576;
    private const string DefaultProtocolVersion = "2025-11-25";
    private const string ServerVersion = "0.1.0";

    private static readonly HashSet<string> AllowedMethods = new(StringComparer.Ordinal)
    {
        "initialize", "ping", "tools/list", "tools/call"
    };
    private static readonly HashSet<string> AllowedTools = new(StringComparer.Ordinal)
    {
        "task.describe", "evidence.read", "task.checkpoint.append"
    };
    private static readonly JsonDocumentOptions ParseOptions = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        MaxDepth = 16
    };

    private readonly Func<string, JsonElement, CancellationToken, Task<JsonElement>> _dispatch;
    private bool _initializeSeen;
    private bool _initializedNotificationSeen;
    private bool _toolsListSeen;

    public bool IsReady => _initializeSeen && _initializedNotificationSeen && _toolsListSeen;

    public BrokerMcpJsonRpcServer(
        Func<string, JsonElement, CancellationToken, Task<JsonElement>> dispatch)
    {
        _dispatch = dispatch ?? throw new ArgumentNullException(nameof(dispatch));
    }

    /// <summary>
    /// Handles one newline-delimited JSON-RPC message. Notifications return null.
    /// The caller owns framing, peer authentication, activation and cancellation.
    /// </summary>
    public async Task<string?> HandleMessageAsync(
        string message, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(message) || Encoding.UTF8.GetByteCount(message) > MaximumMessageBytes)
            return WriteError(null, -32600, "Invalid request size.");

        JsonElement id = default;
        var hasId = false;
        try
        {
            using var document = JsonDocument.Parse(message, ParseOptions);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object || !HasUniqueProperties(root) ||
                !HasOnlyProperties(root, "jsonrpc", "id", "method", "params") ||
                !root.TryGetProperty("jsonrpc", out var version) ||
                version.ValueKind != JsonValueKind.String || version.GetString() != "2.0" ||
                !root.TryGetProperty("method", out var methodElement) ||
                methodElement.ValueKind != JsonValueKind.String)
                return WriteError(null, -32600, "Invalid JSON-RPC request.");

            if (root.TryGetProperty("id", out var idElement))
            {
                if (idElement.ValueKind is not (JsonValueKind.String or JsonValueKind.Number or JsonValueKind.Null))
                    return WriteError(null, -32600, "Invalid JSON-RPC id.");
                id = idElement.Clone();
                hasId = true;
            }

            var method = methodElement.GetString()!;
            if (method == "notifications/initialized" && !hasId)
            {
                if (_initializeSeen)
                    _initializedNotificationSeen = true;
                return null;
            }
            if (!AllowedMethods.Contains(method))
                return hasId ? WriteError(id, -32601, "Method not found.") : null;
            if (!hasId)
                return null;

            var parameters = root.TryGetProperty("params", out var suppliedParameters)
                ? suppliedParameters
                : EmptyObject();
            if (parameters.ValueKind != JsonValueKind.Object || !HasUniqueProperties(parameters))
                return WriteError(id, -32602, "Invalid method parameters.");

            object result = method switch
            {
                "initialize" => HandleInitialize(parameters),
                "ping" => new Dictionary<string, object?>(),
                "tools/list" => new { tools = GetTools() },
                "tools/call" => await HandleToolCallAsync(parameters, cancellationToken).ConfigureAwait(false),
                _ => throw new InvalidOperationException("Closed MCP method dispatch invariant failed.")
            };
            if (method == "initialize")
                _initializeSeen = true;
            else if (method == "tools/list")
                _toolsListSeen = true;
            return WriteResult(id, result);
        }
        catch (JsonException)
        {
            return WriteError(hasId ? id : null, -32700, "Parse error or invalid parameters.");
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception)
        {
            return WriteError(hasId ? id : null, -32603, "Internal error.");
        }
    }

    private static object HandleInitialize(JsonElement parameters)
    {
        if (!HasOnlyProperties(parameters, "protocolVersion", "capabilities", "clientInfo"))
            throw new JsonException("Initialize parameters contain unknown fields.");
        var protocolVersion = DefaultProtocolVersion;
        if (parameters.TryGetProperty("protocolVersion", out var requested))
        {
            if (requested.ValueKind != JsonValueKind.String)
                throw new JsonException("Protocol version must be a string.");
            var value = requested.GetString();
            if (value is "2025-11-25" or "2024-11-05")
                protocolVersion = value;
            else
                throw new JsonException("Unsupported MCP protocol version.");
        }
        return new
        {
            protocolVersion,
            capabilities = new { tools = new { listChanged = false } },
            serverInfo = new { name = "marfagenez-broker-gateway", version = ServerVersion },
            instructions = "Task-scoped broker tools only. Requests are authorized by the trusted host; caller-supplied identity is never authority."
        };
    }

    private async Task<object> HandleToolCallAsync(JsonElement parameters, CancellationToken cancellationToken)
    {
        if (!HasOnlyProperties(parameters, "name", "arguments") ||
            !parameters.TryGetProperty("name", out var nameElement) ||
            nameElement.ValueKind != JsonValueKind.String ||
            !parameters.TryGetProperty("arguments", out var arguments) ||
            arguments.ValueKind != JsonValueKind.Object ||
            !HasUniqueProperties(arguments))
            throw new JsonException("tools/call parameters are invalid.");

        var name = nameElement.GetString()!;
        if (!AllowedTools.Contains(name))
            return ToolError("Unknown or unavailable tool.");
        if (!ValidateToolArguments(name, arguments))
            return ToolError("Tool arguments are invalid.");

        try
        {
            var result = await _dispatch(name, arguments.Clone(), cancellationToken).ConfigureAwait(false);
            return new
            {
                content = new[] { new { type = "text", text = result.GetRawText() } },
                isError = false
            };
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception)
        {
            return ToolError("Tool request denied or unavailable.");
        }
    }

    private static object[] GetTools() =>
    [
        new
        {
            name = "task.describe",
            description = "Read the authoritative description and acceptance criteria for the current broker task.",
            inputSchema = ObjectSchema([])
        },
        new
        {
            name = "evidence.read",
            description = "Read a bounded slice from an immutable, allowlisted evidence snapshot.",
            inputSchema = ObjectSchema(
                [("sourceId", StringSchema(128)), ("offset", IntegerSchema(0L, long.MaxValue)),
                 ("maxBytes", IntegerSchema(1L, 1_048_576L))],
                ["sourceId", "offset", "maxBytes"])
        },
        new
        {
            name = "task.checkpoint.append",
            description = "Append a validated, idempotent checkpoint to the current task journal.",
            inputSchema = ObjectSchema(
                [("checkpoint", new { type = "object" })],
                ["checkpoint"])
        }
    ];

    private static bool ValidateToolArguments(string name, JsonElement arguments)
    {
        switch (name)
        {
            case "task.describe":
                return !arguments.EnumerateObject().Any();

            case "evidence.read":
                return HasOnlyProperties(arguments, "sourceId", "offset", "maxBytes") &&
                       arguments.TryGetProperty("sourceId", out var sourceId) &&
                       sourceId.ValueKind == JsonValueKind.String &&
                       sourceId.GetString() is { Length: > 0 and <= 128 } &&
                       arguments.TryGetProperty("offset", out var offset) &&
                       offset.TryGetInt64(out var offsetValue) && offsetValue >= 0 &&
                       arguments.TryGetProperty("maxBytes", out var maxBytes) &&
                       maxBytes.TryGetInt32(out var maximum) && maximum is >= 1 and <= 1_048_576;

            case "task.checkpoint.append":
                return HasOnlyProperties(arguments, "checkpoint") &&
                       arguments.TryGetProperty("checkpoint", out var checkpoint) &&
                       checkpoint.ValueKind == JsonValueKind.Object &&
                       HasUniqueProperties(checkpoint);

            default:
                return false;
        }
    }

    private static object ToolError(string message) => new
    {
        content = new[] { new { type = "text", text = message } },
        isError = true
    };

    private static object ObjectSchema(
        (string Name, object Schema)[] properties, string[]? required = null) =>
        new
        {
            type = "object",
            properties = properties.ToDictionary(item => item.Name, item => item.Schema),
            required = required ?? Array.Empty<string>(),
            additionalProperties = false
        };

    private static object StringSchema(int maximumLength) =>
        new { type = "string", minLength = 1, maxLength = maximumLength };

    private static object IntegerSchema(long minimum, long maximum) =>
        new { type = "integer", minimum, maximum };

    private static string WriteResult(JsonElement id, object result) =>
        JsonSerializer.Serialize(new { jsonrpc = "2.0", id, result });

    private static string WriteError(JsonElement? id, int code, string message) =>
        JsonSerializer.Serialize(new { jsonrpc = "2.0", id, error = new { code, message } });

    private static JsonElement EmptyObject()
    {
        using var document = JsonDocument.Parse("{}");
        return document.RootElement.Clone();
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
