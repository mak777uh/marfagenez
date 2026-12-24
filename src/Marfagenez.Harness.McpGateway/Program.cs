using System.Text;
using Marfagenez.Harness.Host;

namespace Marfagenez.Harness.McpGateway;

internal static class Program
{
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    private static async Task<int> Main()
    {
        using var cancellation = new CancellationTokenSource();
        Console.CancelKeyPress += (_, eventArgs) =>
        {
            eventArgs.Cancel = true;
            cancellation.Cancel();
        };

        try
        {
            WriteDiagnostic("gateway-start");
            var pipeName = Environment.GetEnvironmentVariable("MFZ_BROKER_PIPE");
            var nonce = Environment.GetEnvironmentVariable("MFZ_BROKER_NONCE");
            if (string.IsNullOrWhiteSpace(pipeName) || string.IsNullOrWhiteSpace(nonce))
                throw new InvalidOperationException("Broker gateway bootstrap environment is missing.");

            await using var pipe = await BrokerGatewayPipeClient.ConnectAsync(
                pipeName, nonce, cancellation.Token).ConfigureAwait(false);
            WriteDiagnostic("pipe-connected");
            var server = new BrokerMcpJsonRpcServer(
                (tool, arguments, token) => pipe.CallAsync(tool, arguments, token));

            var input = Console.OpenStandardInput();
            var output = Console.OpenStandardOutput();
            var readySent = false;
            while (true)
            {
                var frame = await ReadStdioFrameAsync(input,
                    BrokerMcpJsonRpcServer.MaximumMessageBytes, cancellation.Token).ConfigureAwait(false);
                if (frame is null)
                {
                    WriteDiagnostic("stdio-eof");
                    return 0;
                }

                var message = StrictUtf8.GetString(frame);
                var response = await server.HandleMessageAsync(message, cancellation.Token).ConfigureAwait(false);
                if (response is null)
                    continue;

                var bytes = Encoding.UTF8.GetBytes(response);
                await output.WriteAsync(bytes, cancellation.Token).ConfigureAwait(false);
                await output.WriteAsync(new byte[] { (byte)'\n' }, cancellation.Token).ConfigureAwait(false);
                await output.FlushAsync(cancellation.Token).ConfigureAwait(false);
                if (!readySent && server.IsReady)
                {
                    await pipe.MarkReadyAsync(cancellation.Token).ConfigureAwait(false);
                    WriteDiagnostic("mcp-ready");
                    readySent = true;
                }
            }
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            WriteDiagnostic("cancelled");
            return 130;
        }
        catch (Exception exception)
        {
            WriteDiagnostic("error:" + exception.GetType().FullName);
            Console.Error.WriteLine("Broker MCP gateway failed: " + exception.GetType().Name);
            return 1;
        }
    }

    private static void WriteDiagnostic(string message)
    {
        try
        {
            var path = Environment.GetEnvironmentVariable("MFZ_BROKER_DIAGNOSTIC_PATH");
            if (string.IsNullOrWhiteSpace(path))
                return;
            var line = DateTimeOffset.UtcNow.ToString("O", System.Globalization.CultureInfo.InvariantCulture) +
                       " " + message + Environment.NewLine;
            using var stream = new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.ReadWrite);
            if (stream.Length + Encoding.UTF8.GetByteCount(line) > 4096)
                return;
            using var writer = new StreamWriter(stream, Encoding.UTF8, leaveOpen: true);
            writer.Write(line);
            writer.Flush();
        }
        catch
        {
            // Diagnostics must never alter MCP protocol or process lifecycle.
        }
    }

    private static async Task<byte[]?> ReadStdioFrameAsync(
        Stream input, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (true)
        {
            var read = await input.ReadAsync(one.AsMemory(0, 1), cancellationToken).ConfigureAwait(false);
            if (read == 0)
            {
                if (buffer.Length == 0)
                    return null;
                throw new EndOfStreamException("MCP stdio ended inside a JSON-RPC frame.");
            }

            if (one[0] == (byte)'\n')
            {
                var frame = buffer.ToArray();
                if (frame.Length > 0 && frame[^1] == (byte)'\r')
                    Array.Resize(ref frame, frame.Length - 1);
                if (frame.Length == 0)
                    throw new InvalidDataException("Empty MCP stdio frames are not permitted.");
                return frame;
            }

            if (buffer.Length >= maximumBytes)
                throw new InvalidDataException("MCP stdio frame exceeds the byte limit.");
            buffer.WriteByte(one[0]);
        }
    }
}
