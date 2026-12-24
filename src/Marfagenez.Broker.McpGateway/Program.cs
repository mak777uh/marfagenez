using System.IO.Pipes;
using System.Text;
using System.Text.Json;

internal static class Program
{
    private const int MaximumStdioFrameBytes = 1_048_576;
    private const int MaximumPipeFrameBytes = 1_048_576;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = false,
        MaxDepth = 32
    };

    private static async Task<int> Main(string[] args)
    {
        if (!OperatingSystem.IsWindows())
            return 2;
        if (!TryReadArguments(args, out var pipeName, out var nonce))
            return 64;

        await using var gateway = new GatewayClient(pipeName, nonce);
        using var input = Console.OpenStandardInput();
        using var output = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false, true))
        {
            AutoFlush = true,
            NewLine = "\n"
        };

        while (true)
        {
            string? line;
            try
            {
                var bytes = await ReadBoundedLineAsync(input, MaximumStdioFrameBytes, CancellationToken.None)
                    .ConfigureAwait(false);
                if (bytes is null)
                    return 0;
                line = new UTF8Encoding(false, true).GetString(bytes);
            }
            catch (Exception exception) when (exception is IOException or InvalidDataException or DecoderFallbackException)
            {
                Console.Error.WriteLine("MCP gateway input rejected: " + exception.Message);
                return 65;
            }

            var response = await HandleMessageAsync(line, gateway).ConfigureAwait(false);
            if (response is not null)
                await output.WriteLineAsync(response).ConfigureAwait(false);
        }
    }

    private static async Task<string?> HandleMessageAsync(string message, GatewayClient gateway)
    {
        JsonElement id = default;
        var hasId = false;
        try
        {
            using var document = JsonDocument.Parse(message, new JsonDocumentOptions { MaxDepth = 32 });
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("method", out var methodElement) ||
                methodElement.ValueKind != JsonValueKind.String)
                return WriteError(false, id, -32600, "Invalid JSON-RPC request.");

            if (root.TryGetProperty("id", out var idElement))
            {
                hasId = true;
                id = idElement.Clone();
            }

            var method = methodElement.GetString()!;
            if (method.StartsWith("notifications/", StringComparison.Ordinal))
                return null;
            if (!hasId)
                return null;

            object result = method switch
            {
                "initialize" => HandleInitialize(root),
                "ping" => new Dictionary<string, object?>(),
                "tools/list" => new { tools = GetTools() },
                "tools/call" => await HandleToolCallAsync(root, gateway).ConfigureAwait(false),
                _ => throw new UnknownMethodException(method)
            };
            return WriteResult(id, result);
        }
        catch (UnknownMethodException exception)
        {
            return WriteError(hasId, id, -32601, exception.Message);
        }
        catch (JsonException)
        {
            return WriteError(hasId, id, -32700, "Invalid JSON-RPC message.");
        }
        catch (Exception exception)
        {
            return WriteResult(id, ToolError(exception.Message));
        }
    }

    private static object HandleInitialize(JsonElement root)
    {
        var protocolVersion = "2025-11-25";
        if (root.TryGetProperty("params", out var parameters) &&
            parameters.ValueKind == JsonValueKind.Object &&
            parameters.TryGetProperty("protocolVersion", out var requested) &&
            requested.ValueKind == JsonValueKind.String &&
            requested.GetString() is "2025-11-25" or "2024-11-05")
            protocolVersion = requested.GetString()!;

        return new
        {
            protocolVersion,
            capabilities = new { tools = new { listChanged = false } },
            serverInfo = new { name = "marfagenez-broker-gateway", version = "0.1.0" },
            instructions = "Broker-scoped task tools for this ACP agent only. Authority is bound by the trusted Windows host and is never supplied by MCP arguments."
        };
    }

    private static object[] GetTools() =>
    [
        new
        {
            name = "task.describe",
            description = "Read the current task, agent roles and journal state authorized for this agent.",
            inputSchema = new { type = "object", properties = new { }, additionalProperties = false }
        },
        new
        {
            name = "task.checkpoint.append",
            description = "Append an idempotent, broker-validated task checkpoint for this agent.",
            inputSchema = new
            {
                type = "object",
                properties = new
                {
                    operationId = new { type = "string", format = "uuid" },
                    checkpoint = new { type = "object" }
                },
                required = new[] { "operationId", "checkpoint" },
                additionalProperties = false
            }
        }
    ];

    private static async Task<object> HandleToolCallAsync(JsonElement root, GatewayClient gateway)
    {
        if (!root.TryGetProperty("params", out var parameters) ||
            parameters.ValueKind != JsonValueKind.Object ||
            !parameters.TryGetProperty("name", out var nameElement) ||
            nameElement.ValueKind != JsonValueKind.String)
            return ToolError("tools/call requires params.name.");

        var name = nameElement.GetString()!;
        var arguments = parameters.TryGetProperty("arguments", out var value) &&
                        value.ValueKind == JsonValueKind.Object
            ? value
            : EmptyObject();
        try
        {
            var result = await gateway.CallAsync(name, arguments).ConfigureAwait(false);
            return new
            {
                content = new[] { new { type = "text", text = JsonSerializer.Serialize(result, JsonOptions) } },
                isError = false,
                structuredContent = result
            };
        }
        catch (Exception exception)
        {
            return ToolError(exception.Message);
        }
    }

    private static object ToolError(string message) => new
    {
        content = new[] { new { type = "text", text = message } },
        isError = true
    };

    private static JsonElement EmptyObject()
    {
        using var document = JsonDocument.Parse("{}");
        return document.RootElement.Clone();
    }

    private static string WriteResult(JsonElement id, object result) =>
        JsonSerializer.Serialize(new { jsonrpc = "2.0", id, result }, JsonOptions);

    private static string WriteError(bool hasId, JsonElement id, int code, string message) =>
        JsonSerializer.Serialize(new
        {
            jsonrpc = "2.0",
            id = hasId ? id : (JsonElement?)null,
            error = new { code, message }
        }, JsonOptions);

    private static bool TryReadArguments(string[] args, out string pipeName, out string nonce)
    {
        pipeName = string.Empty;
        nonce = string.Empty;
        if (args.Length != 4 || args[0] != "--pipe-name" || args[2] != "--nonce")
            return false;
        pipeName = args[1];
        nonce = args[3];
        return pipeName.StartsWith("MfzBroker_", StringComparison.Ordinal) &&
            pipeName.Length == "MfzBroker_".Length + 32 &&
            pipeName.Skip("MfzBroker_".Length).All(Uri.IsHexDigit) &&
            nonce.Length == 64 && nonce.All(Uri.IsHexDigit);
    }

    private static async Task<byte[]?> ReadBoundedLineAsync(Stream stream, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (buffer.Length <= maximumBytes)
        {
            var read = await stream.ReadAsync(one.AsMemory(), cancellationToken).ConfigureAwait(false);
            if (read == 0)
                return buffer.Length == 0 ? null : throw new EndOfStreamException("Truncated MCP frame.");
            if (one[0] == (byte)'\n')
                return buffer.ToArray();
            if (one[0] != (byte)'\r')
                buffer.WriteByte(one[0]);
        }
        throw new InvalidDataException("MCP frame exceeds its byte limit.");
    }

    private sealed class GatewayClient : IAsyncDisposable
    {
        private readonly string _pipeName;
        private readonly string _nonce;
        private NamedPipeClientStream? _pipe;
        private StreamReader? _reader;
        private StreamWriter? _writer;
        private readonly SemaphoreSlim _gate = new(1, 1);

        internal GatewayClient(string pipeName, string nonce)
        {
            _pipeName = pipeName;
            _nonce = nonce;
        }

        internal async Task<JsonElement> CallAsync(string name, JsonElement arguments)
        {
            if (name is not ("task.describe" or "task.checkpoint.append"))
                throw new InvalidOperationException("Unknown or unavailable broker tool.");
            await _gate.WaitAsync().ConfigureAwait(false);
            try
            {
                await EnsureConnectedAsync().ConfigureAwait(false);
                var requestId = Guid.NewGuid().ToString("D");
                var request = JsonSerializer.SerializeToUtf8Bytes(new
                {
                    version = 1,
                    requestId,
                    tool = name,
                    arguments
                }, JsonOptions);
                if (request.Length > MaximumPipeFrameBytes)
                    throw new InvalidDataException("Broker tool request exceeds its byte limit.");
                await _writer!.WriteLineAsync(Encoding.UTF8.GetString(request)).ConfigureAwait(false);
                var line = await _reader!.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(30)).ConfigureAwait(false)
                    ?? throw new EndOfStreamException("Broker host closed the pipe before a response.");
                if (Encoding.UTF8.GetByteCount(line) > MaximumPipeFrameBytes)
                    throw new InvalidDataException("Broker tool response exceeds its byte limit.");
                using var document = JsonDocument.Parse(line, new JsonDocumentOptions { MaxDepth = 32 });
                var root = document.RootElement;
                if (root.ValueKind != JsonValueKind.Object ||
                    !root.TryGetProperty("version", out var version) || version.GetInt32() != 1 ||
                    !root.TryGetProperty("requestId", out var responseId) ||
                    responseId.GetString() != requestId ||
                    !root.TryGetProperty("ok", out var ok) || ok.ValueKind != JsonValueKind.True)
                {
                    var error = root.TryGetProperty("error", out var errorElement) ? errorElement.ToString() : "Invalid broker response.";
                    throw new InvalidOperationException(error);
                }
                return root.TryGetProperty("result", out var result)
                    ? result.Clone()
                    : throw new InvalidDataException("Broker response has no result.");
            }
            finally
            {
                _gate.Release();
            }
        }

        private async Task EnsureConnectedAsync()
        {
            if (_pipe is { IsConnected: true })
                return;
            await DisposePipeAsync().ConfigureAwait(false);
            var pipe = new NamedPipeClientStream(".", _pipeName, PipeDirection.InOut, PipeOptions.Asynchronous);
            try
            {
                await pipe.ConnectAsync(5000).ConfigureAwait(false);
                var reader = new StreamReader(pipe, new UTF8Encoding(false, true), false, 4096, leaveOpen: true);
                var writer = new StreamWriter(pipe, new UTF8Encoding(false, true), 4096, leaveOpen: true)
                {
                    AutoFlush = true,
                    NewLine = "\n"
                };
                await writer.WriteLineAsync(JsonSerializer.Serialize(new { version = 1, nonce = _nonce }, JsonOptions))
                    .ConfigureAwait(false);
                var acknowledgement = await reader.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                if (acknowledgement is null)
                    throw new EndOfStreamException("Broker pipe handshake was rejected.");
                using var document = JsonDocument.Parse(acknowledgement);
                var root = document.RootElement;
                if (!root.TryGetProperty("accepted", out var accepted) || accepted.ValueKind != JsonValueKind.True ||
                    !root.TryGetProperty("version", out var version) || version.GetInt32() != 1)
                    throw new InvalidDataException("Broker pipe handshake acknowledgement is invalid.");
                _pipe = pipe;
                _reader = reader;
                _writer = writer;
            }
            catch
            {
                pipe.Dispose();
                throw;
            }
        }

        private async ValueTask DisposePipeAsync()
        {
            _reader?.Dispose();
            _writer?.Dispose();
            _reader = null;
            _writer = null;
            if (_pipe is not null)
            {
                await _pipe.DisposeAsync().ConfigureAwait(false);
                _pipe = null;
            }
        }

        public async ValueTask DisposeAsync()
        {
            await _gate.WaitAsync().ConfigureAwait(false);
            try { await DisposePipeAsync().ConfigureAwait(false); }
            finally
            {
                _gate.Release();
                _gate.Dispose();
            }
        }
    }

    private sealed class UnknownMethodException(string method) : Exception("Unknown method: " + method);
}
