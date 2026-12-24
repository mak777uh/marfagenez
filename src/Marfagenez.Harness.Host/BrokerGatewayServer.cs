using System.Text;
using System.Text.Json;
using Marfagenez.Harness.Broker;

namespace Marfagenez.Harness.Host;

internal static class BrokerGatewayServer
{
    private const int MaximumFrameBytes = 1_048_576;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = false,
        MaxDepth = 32
    };

    internal static async Task RunAsync(
        BrokerBackedHarnessGroup group,
        string agentId,
        BrokerNamedPipeEndpoint endpoint,
        CancellationToken cancellationToken)
    {
        await using var connection = await endpoint.AcceptAuthenticatedClientAsync(cancellationToken)
            .ConfigureAwait(false);
        while (!cancellationToken.IsCancellationRequested)
        {
            var line = await ReadBoundedLineAsync(connection.Stream, MaximumFrameBytes, cancellationToken)
                .ConfigureAwait(false);
            if (line is null)
                return;

            var response = await HandleRequestAsync(group, agentId, connection.Peer, line, cancellationToken)
                .ConfigureAwait(false);
            var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(response, JsonOptions) + "\n");
            if (bytes.Length > MaximumFrameBytes)
                throw new InvalidDataException("Broker gateway response exceeds its byte limit.");
            await connection.Stream.WriteAsync(bytes, cancellationToken).ConfigureAwait(false);
            await connection.Stream.FlushAsync(cancellationToken).ConfigureAwait(false);
        }
    }

    private static async Task<object> HandleRequestAsync(
        BrokerBackedHarnessGroup group,
        string agentId,
        BrokerNamedPipePeer peer,
        byte[] line,
        CancellationToken cancellationToken)
    {
        string requestId = string.Empty;
        try
        {
            using var document = JsonDocument.Parse(line, new JsonDocumentOptions { MaxDepth = 32 });
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Broker gateway request must be a JSON object.");
            var properties = root.EnumerateObject().ToArray();
            if (properties.Length != 4 ||
                properties.Select(property => property.Name).Distinct(StringComparer.Ordinal).Count() != 4 ||
                !root.TryGetProperty("version", out var version) || version.GetInt32() != 1 ||
                !root.TryGetProperty("requestId", out var id) || id.ValueKind != JsonValueKind.String ||
                !root.TryGetProperty("tool", out var tool) || tool.ValueKind != JsonValueKind.String ||
                !root.TryGetProperty("arguments", out var arguments) || arguments.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Broker gateway request envelope is invalid.");

            requestId = id.GetString()!;
            if (!Guid.TryParseExact(requestId, "D", out _))
                throw new InvalidDataException("Broker gateway request ID must be a GUID.");

            if (!await group.VerifyGatewayPeerAsync(agentId, peer.ProcessId, peer.ProcessStartedAtUtc,
                    peer.PackageSid, cancellationToken).ConfigureAwait(false))
                throw new UnauthorizedAccessException("Gateway peer is no longer authorized by its ACP Job Object and broker actor lease.");

            object result = tool.GetString() switch
            {
                "task.describe" => await DescribeAsync(group, agentId, arguments, cancellationToken).ConfigureAwait(false),
                "task.checkpoint.append" => await AppendCheckpointAsync(group, agentId, arguments, cancellationToken).ConfigureAwait(false),
                _ => throw new InvalidOperationException("Unknown or unavailable broker tool.")
            };
            return new { version = 1, requestId, ok = true, result };
        }
        catch (Exception exception) when (
            exception is ArgumentException or InvalidDataException or InvalidOperationException or
                UnauthorizedAccessException or JsonException or FormatException)
        {
            return new { version = 1, requestId, ok = false, error = exception.Message };
        }
    }

    private static async Task<object> DescribeAsync(
        BrokerBackedHarnessGroup group,
        string agentId,
        JsonElement arguments,
        CancellationToken cancellationToken)
    {
        if (arguments.EnumerateObject().Any())
            throw new InvalidDataException("task.describe accepts no arguments.");
        return await group.DescribeTaskAsync(agentId, cancellationToken).ConfigureAwait(false);
    }

    private static async Task<object> AppendCheckpointAsync(
        BrokerBackedHarnessGroup group,
        string agentId,
        JsonElement arguments,
        CancellationToken cancellationToken)
    {
        var properties = arguments.EnumerateObject().ToArray();
        if (properties.Length != 2 ||
            properties.Select(property => property.Name).Distinct(StringComparer.Ordinal).Count() != 2 ||
            !arguments.TryGetProperty("operationId", out var operationIdElement) ||
            operationIdElement.ValueKind != JsonValueKind.String ||
            !Guid.TryParseExact(operationIdElement.GetString(), "D", out var operationId) ||
            !arguments.TryGetProperty("checkpoint", out var checkpoint) ||
            checkpoint.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("task.checkpoint.append requires operationId and checkpoint only.");
        var result = await group.AppendCheckpointFromGatewayAsync(
            agentId, operationId, checkpoint, cancellationToken).ConfigureAwait(false);
        return new
        {
            disposition = result.Disposition.ToString(),
            responseJson = result.ResponseJson,
            auditSequence = result.AuditSequence,
            denyReason = result.Authorization?.Reason.ToString()
        };
    }

    private static async Task<byte[]?> ReadBoundedLineAsync(
        Stream stream, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (buffer.Length <= maximumBytes)
        {
            var read = await stream.ReadAsync(one.AsMemory(), cancellationToken).ConfigureAwait(false);
            if (read == 0)
                return buffer.Length == 0 ? null : throw new EndOfStreamException("Truncated broker gateway frame.");
            if (one[0] == (byte)'\n')
                return buffer.ToArray();
            if (one[0] != (byte)'\r')
                buffer.WriteByte(one[0]);
        }
        throw new InvalidDataException("Broker gateway frame exceeds its byte limit.");
    }
}
