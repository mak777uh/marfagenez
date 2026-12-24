using System.IO.Pipes;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Marfagenez.Harness.Host;

namespace Marfagenez.Harness.McpGateway;

/// <summary>
/// Local-only MCP gateway client. The OS-authenticated named-pipe server owns
/// agent/run identity; this process sends only a tool name, arguments and a
/// per-call request ID. No broker lease or binding digest is exposed here.
/// </summary>
public sealed class BrokerGatewayPipeClient : IAsyncDisposable
{
    private const int MaximumHandshakeBytes = 4096;
    public const int DefaultConnectTimeoutMilliseconds = 20_000;
    public static readonly TimeSpan DefaultRequestTimeout = TimeSpan.FromSeconds(30);
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    private NamedPipeClientStream? _stream;
    private readonly SemaphoreSlim _gate = new(1, 1);

    private BrokerGatewayPipeClient(NamedPipeClientStream stream) => _stream = stream;

    public static async Task<BrokerGatewayPipeClient> ConnectAsync(
        string pipeName,
        string nonce,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(pipeName) || pipeName.Length != 48 ||
            !pipeName.StartsWith(@"LOCAL\MfzBroker_", StringComparison.Ordinal) ||
            !pipeName.AsSpan(16).ToString().All(Uri.IsHexDigit) ||
            string.IsNullOrWhiteSpace(nonce) || nonce.Length != 64 ||
            !nonce.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f'))
            throw new ArgumentException("Broker pipe bootstrap environment is invalid.");

        var deadline = DateTime.UtcNow.AddMilliseconds(DefaultConnectTimeoutMilliseconds);
        Exception? lastFailure = null;
        while (DateTime.UtcNow < deadline)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var stream = new NamedPipeClientStream(".", pipeName, PipeDirection.InOut,
                PipeOptions.Asynchronous);
            try
            {
                await stream.ConnectAsync(500, cancellationToken).ConfigureAwait(false);
                var hello = JsonSerializer.SerializeToUtf8Bytes(new { version = 1, nonce });
                await WriteFrameAsync(stream, hello, cancellationToken).ConfigureAwait(false);
                var acknowledgement = await ReadFrameAsync(stream, MaximumHandshakeBytes, cancellationToken)
                    .ConfigureAwait(false);
                ValidateAcknowledgement(acknowledgement);
                return new BrokerGatewayPipeClient(stream);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                await stream.DisposeAsync().ConfigureAwait(false);
                throw;
            }
            catch (Exception exception) when (
                exception is IOException or TimeoutException or UnauthorizedAccessException or
                    System.ComponentModel.Win32Exception or InvalidDataException or JsonException)
            {
                lastFailure = exception;
                await stream.DisposeAsync().ConfigureAwait(false);
                await Task.Delay(100, cancellationToken).ConfigureAwait(false);
            }
        }

        throw new TimeoutException("Authenticated Broker gateway pipe was not available before the connection deadline.",
            lastFailure);
    }

    public async Task<JsonElement> CallAsync(
        string tool,
        JsonElement arguments,
        CancellationToken cancellationToken = default)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            var stream = _stream ?? throw new ObjectDisposedException(nameof(BrokerGatewayPipeClient));
            var requestId = Guid.NewGuid();
            var request = BrokerGatewayPipeProtocol.SerializeRequest(requestId, tool, arguments);
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(DefaultRequestTimeout);
            try
            {
                await WriteFrameAsync(stream, request, timeout.Token).ConfigureAwait(false);
                var responseBytes = await ReadFrameAsync(stream,
                    BrokerGatewayPipeProtocol.MaximumMessageBytes, timeout.Token).ConfigureAwait(false);
                var response = BrokerGatewayPipeProtocol.ParseResponse(responseBytes, requestId);
                if (response.Status != "ok")
                    throw new BrokerGatewayToolException(response.ErrorCode);
                return response.Result;
            }
            catch (BrokerGatewayToolException)
            {
                throw;
            }
            catch
            {
                await CloseStreamAsync().ConfigureAwait(false);
                throw;
            }
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task MarkReadyAsync(CancellationToken cancellationToken = default)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            var stream = _stream ?? throw new ObjectDisposedException(nameof(BrokerGatewayPipeClient));
            var ready = Encoding.UTF8.GetBytes("{\"version\":1,\"ready\":true}");
            await WriteFrameAsync(stream, ready, cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    public async ValueTask DisposeAsync()
    {
        await _gate.WaitAsync().ConfigureAwait(false);
        try
        {
            await CloseStreamAsync().ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    private async ValueTask CloseStreamAsync()
    {
        var stream = Interlocked.Exchange(ref _stream, null);
        if (stream is not null)
            await stream.DisposeAsync().ConfigureAwait(false);
    }

    private static void ValidateAcknowledgement(ReadOnlyMemory<byte> bytes)
    {
        using var document = JsonDocument.Parse(bytes, new JsonDocumentOptions
        {
            AllowTrailingCommas = false,
            CommentHandling = JsonCommentHandling.Disallow,
            MaxDepth = 4
        });
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object ||
            root.EnumerateObject().Count() != 2 ||
            !root.TryGetProperty("version", out var version) ||
            !version.TryGetInt32(out var versionNumber) || versionNumber != 1 ||
            !root.TryGetProperty("accepted", out var accepted) ||
            accepted.ValueKind != JsonValueKind.True)
            throw new InvalidDataException("Broker pipe handshake acknowledgement is invalid.");
    }

    private static async Task WriteFrameAsync(
        Stream stream, ReadOnlyMemory<byte> payload, CancellationToken cancellationToken)
    {
        if (payload.Length is 0 or > BrokerGatewayPipeProtocol.MaximumMessageBytes ||
            payload.Span.IndexOf((byte)'\n') >= 0 ||
            payload.Span.IndexOf((byte)'\r') >= 0)
            throw new InvalidDataException("Broker gateway frame is invalid or oversized.");
        await stream.WriteAsync(payload, cancellationToken).ConfigureAwait(false);
        await stream.WriteAsync(new byte[] { (byte)'\n' }, cancellationToken).ConfigureAwait(false);
        await stream.FlushAsync(cancellationToken).ConfigureAwait(false);
    }

    private static async Task<byte[]> ReadFrameAsync(
        Stream stream, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (true)
        {
            var read = await stream.ReadAsync(one.AsMemory(0, 1), cancellationToken).ConfigureAwait(false);
            if (read == 0)
                throw new EndOfStreamException("Broker gateway pipe closed inside a frame.");
            if (one[0] == (byte)'\n')
            {
                var bytes = buffer.ToArray();
                if (bytes.Length > 0 && bytes[^1] == (byte)'\r')
                    Array.Resize(ref bytes, bytes.Length - 1);
                if (bytes.Length == 0)
                    throw new InvalidDataException("Empty Broker gateway frames are not permitted.");
                _ = StrictUtf8.GetString(bytes);
                return bytes;
            }
            if (buffer.Length >= maximumBytes)
                throw new InvalidDataException("Broker gateway frame exceeds the byte limit.");
            buffer.WriteByte(one[0]);
        }
    }
}

public sealed class BrokerGatewayToolException(string errorCode)
    : InvalidOperationException("Broker gateway tool request failed: " + errorCode)
{
}
