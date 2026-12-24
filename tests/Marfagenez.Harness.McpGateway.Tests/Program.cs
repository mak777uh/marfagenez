using System.IO.Pipes;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Marfagenez.Harness.Host;
using Marfagenez.Harness.McpGateway;

internal static class Program
{
    private static int _assertions;

    private static async Task<int> Main()
    {
        if (!OperatingSystem.IsWindows())
            return 2;
        try
        {
            await TestMcpReadinessGateAsync().ConfigureAwait(false);
            await TestAuthenticatedPipeRoundTripAsync().ConfigureAwait(false);
            await TestDeniedToolResponseAsync().ConfigureAwait(false);
            await TestRequestBindingMismatchAsync().ConfigureAwait(false);
            await TestInvalidBootstrapValuesAsync().ConfigureAwait(false);
            await TestGatewayPackageStagingAsync().ConfigureAwait(false);
            Console.WriteLine($"PASS: {_assertions} MCP gateway transport assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }

    private static async Task TestMcpReadinessGateAsync()
    {
        var server = new BrokerMcpJsonRpcServer((_, _, _) =>
            Task.FromResult(JsonDocument.Parse("{}").RootElement.Clone()));
        var initialize = JsonSerializer.Serialize(new
        {
            jsonrpc = "2.0",
            id = 1,
            method = "initialize",
            @params = new
            {
                protocolVersion = "2025-11-25",
                capabilities = new { },
                clientInfo = new { name = "gateway-test", version = "1" }
            }
        });
        _ = await server.HandleMessageAsync(initialize).ConfigureAwait(false);
        Assert(!server.IsReady, "MCP initialize alone does not activate the broker pipe.");
        _ = await server.HandleMessageAsync("""{"jsonrpc":"2.0","method":"notifications/initialized"}""")
            .ConfigureAwait(false);
        Assert(!server.IsReady, "The initialized notification alone does not activate the broker pipe before tool discovery.");
        _ = await server.HandleMessageAsync("""{"jsonrpc":"2.0","id":2,"method":"tools/list"}""")
            .ConfigureAwait(false);
        Assert(server.IsReady, "MCP readiness requires both initialize and the closed tools/list response.");
    }

    private static async Task TestAuthenticatedPipeRoundTripAsync()
    {
        var pipeName = NewPipeName();
        var nonce = NewNonce();
        await using var server = CreateServer(pipeName);
        var serverTask = Task.Run(async () =>
        {
            await server.WaitForConnectionAsync().ConfigureAwait(false);
            var hello = await ReadFrameAsync(server, 4096).ConfigureAwait(false);
            using (var document = JsonDocument.Parse(hello))
            {
                Assert(document.RootElement.GetProperty("version").GetInt32() == 1 &&
                       document.RootElement.GetProperty("nonce").GetString() == nonce,
                    "Gateway client sends the versioned nonce handshake.");
            }
            await WriteFrameAsync(server, """{"version":1,"accepted":true}""").ConfigureAwait(false);
            using (var ready = JsonDocument.Parse(await ReadFrameAsync(server, 4096).ConfigureAwait(false)))
                Assert(ready.RootElement.GetProperty("version").GetInt32() == 1 &&
                       ready.RootElement.GetProperty("ready").GetBoolean(),
                    "Gateway client signals readiness only after MCP initialization and tool discovery.");

            var requestBytes = await ReadFrameAsync(server, BrokerGatewayPipeProtocol.MaximumMessageBytes)
                .ConfigureAwait(false);
            var request = BrokerGatewayPipeProtocol.ParseRequest(requestBytes);
            Assert(request.Tool == "evidence.read" &&
                   request.Arguments.GetProperty("sourceId").GetString() == "source-1",
                "Gateway pipe request contains only the contracted tool and arguments.");
            using var result = JsonDocument.Parse("""{"sourceId":"source-1","content":"evidence"}""");
            var response = BrokerGatewayPipeProtocol.SerializeSuccess(request.RequestId, result.RootElement);
            await WriteFrameAsync(server, response).ConfigureAwait(false);
        });

        await using var client = await BrokerGatewayPipeClient.ConnectAsync(pipeName, nonce).ConfigureAwait(false);
        await client.MarkReadyAsync().ConfigureAwait(false);
        using var arguments = JsonDocument.Parse("""{"sourceId":"source-1","offset":0,"maxBytes":128}""");
        var result = await client.CallAsync("evidence.read", arguments.RootElement).ConfigureAwait(false);
        Assert(result.GetProperty("content").GetString() == "evidence",
            "Gateway client returns the matching broker response result.");
        await serverTask.ConfigureAwait(false);
    }

    private static async Task TestDeniedToolResponseAsync()
    {
        var pipeName = NewPipeName();
        var nonce = NewNonce();
        await using var server = CreateServer(pipeName);
        var serverTask = Task.Run(async () =>
        {
            await server.WaitForConnectionAsync().ConfigureAwait(false);
            _ = await ReadFrameAsync(server, 4096).ConfigureAwait(false);
            await WriteFrameAsync(server, """{"version":1,"accepted":true}""").ConfigureAwait(false);
            _ = await ReadFrameAsync(server, 4096).ConfigureAwait(false);
            var request = BrokerGatewayPipeProtocol.ParseRequest(
                await ReadFrameAsync(server, BrokerGatewayPipeProtocol.MaximumMessageBytes).ConfigureAwait(false));
            await WriteFrameAsync(server,
                BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "NOT_AUTHORIZED"))
                .ConfigureAwait(false);
        });

        await using var client = await BrokerGatewayPipeClient.ConnectAsync(pipeName, nonce).ConfigureAwait(false);
        await client.MarkReadyAsync().ConfigureAwait(false);
        using var arguments = JsonDocument.Parse("{}");
        await ExpectThrowsAsync<BrokerGatewayToolException>(
            () => client.CallAsync("task.describe", arguments.RootElement),
            "Broker denial is surfaced as a tool error, not an empty success.");
        await serverTask.ConfigureAwait(false);
    }

    private static async Task TestRequestBindingMismatchAsync()
    {
        var pipeName = NewPipeName();
        var nonce = NewNonce();
        await using var server = CreateServer(pipeName);
        var serverTask = Task.Run(async () =>
        {
            await server.WaitForConnectionAsync().ConfigureAwait(false);
            _ = await ReadFrameAsync(server, 4096).ConfigureAwait(false);
            await WriteFrameAsync(server, """{"version":1,"accepted":true}""").ConfigureAwait(false);
            _ = await ReadFrameAsync(server, 4096).ConfigureAwait(false);
            _ = BrokerGatewayPipeProtocol.ParseRequest(
                await ReadFrameAsync(server, BrokerGatewayPipeProtocol.MaximumMessageBytes).ConfigureAwait(false));
            using var result = JsonDocument.Parse("{}");
            await WriteFrameAsync(server,
                BrokerGatewayPipeProtocol.SerializeSuccess(Guid.NewGuid(), result.RootElement))
                .ConfigureAwait(false);
        });

        await using var client = await BrokerGatewayPipeClient.ConnectAsync(pipeName, nonce).ConfigureAwait(false);
        await client.MarkReadyAsync().ConfigureAwait(false);
        using var arguments = JsonDocument.Parse("{}");
        await ExpectThrowsAsync<InvalidDataException>(
            () => client.CallAsync("task.describe", arguments.RootElement),
            "Gateway client rejects a response bound to a different request ID.");
        await serverTask.ConfigureAwait(false);
    }

    private static async Task TestInvalidBootstrapValuesAsync()
    {
        await ExpectThrowsAsync<ArgumentException>(
            () => BrokerGatewayPipeClient.ConnectAsync("not-a-broker-pipe", NewNonce()),
            "Gateway client rejects arbitrary pipe names.");
        await ExpectThrowsAsync<ArgumentException>(
            () => BrokerGatewayPipeClient.ConnectAsync(NewPipeName(), "not-a-nonce"),
            "Gateway client rejects malformed bootstrap nonces.");
    }

    private static async Task TestGatewayPackageStagingAsync()
    {
        var root = Path.Combine(Path.GetTempPath(), "mfz-gateway-stage-" + Guid.NewGuid().ToString("N"));
        var package = Path.Combine(root, "package");
        var workspace = Path.Combine(root, "workspace");
        Directory.CreateDirectory(package);
        Directory.CreateDirectory(workspace);
        try
        {
            var executableBytes = new byte[] { 1, 2, 3, 4, 5 };
            var dependencyBytes = Encoding.UTF8.GetBytes("gateway dependency fixture");
            await File.WriteAllBytesAsync(
                Path.Combine(package, "Marfagenez.Harness.McpGateway.exe"), executableBytes).ConfigureAwait(false);
            await File.WriteAllBytesAsync(
                Path.Combine(package, "Marfagenez.Harness.McpGateway.dll"), dependencyBytes).ConfigureAwait(false);

            var pipeName = NewPipeName();
            var nonce = NewNonce();
            var staged = await BrokerMcpGatewayStager.StageAsync(package, workspace, pipeName, nonce)
                .ConfigureAwait(false);
            Assert(File.Exists(staged.ServerConfig.Command) &&
                   staged.ServerConfig.Command.StartsWith(staged.StagedDirectory, StringComparison.OrdinalIgnoreCase),
                "Gateway staging returns an executable path contained in the agent workspace.");
            Assert(File.ReadAllBytes(staged.ServerConfig.Command).SequenceEqual(executableBytes),
                "Gateway executable bytes are copied into the private workspace.");
            Assert(staged.Sha256ByRelativePath.Count == 2 &&
                   staged.Sha256ByRelativePath.ContainsKey("Marfagenez.Harness.McpGateway.exe"),
                "Gateway staging records content hashes for the complete package.");
            Assert(staged.ServerConfig.Name == "broker-gateway" &&
                   staged.ServerConfig.Environment["MFZ_BROKER_PIPE"] == pipeName &&
                   staged.ServerConfig.Environment["MFZ_BROKER_NONCE"] == nonce,
                "Gateway staging returns an explicit ACP v1 stdio registration with bootstrap-only environment.");
            Assert(staged.ServerConfig.Arguments.Count == 0,
                "Gateway staging does not put credentials or identity on the command line.");

            await ExpectThrowsAsync<IOException>(
                () => BrokerMcpGatewayStager.StageAsync(package, workspace, pipeName, nonce),
                "Gateway staging refuses to overwrite an existing workspace package.");
            Assert(File.Exists(staged.ServerConfig.Command),
                "Refused staging does not delete or mutate the existing package.");

            var incomplete = Path.Combine(root, "incomplete");
            Directory.CreateDirectory(incomplete);
            await File.WriteAllTextAsync(Path.Combine(incomplete, "dependency.dll"), "missing executable")
                .ConfigureAwait(false);
            await ExpectThrowsAsync<InvalidDataException>(
                () => BrokerMcpGatewayStager.StageAsync(incomplete, workspace, NewPipeName(), NewNonce()),
                "Gateway staging rejects a package without its executable.");
        }
        finally
        {
            if (Directory.Exists(root))
                Directory.Delete(root, recursive: true);
        }
    }

    private static NamedPipeServerStream CreateServer(string pipeName) =>
        new(pipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous);

    private static string NewPipeName() => @"LOCAL\MfzBroker_" + Guid.NewGuid().ToString("N");
    private static string NewNonce() => Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(32));

    private static async Task<byte[]> ReadFrameAsync(Stream stream, int maximumBytes)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (true)
        {
            var read = await stream.ReadAsync(one.AsMemory()).ConfigureAwait(false);
            if (read == 0)
                throw new EndOfStreamException();
            if (one[0] == (byte)'\n')
                return buffer.ToArray();
            if (buffer.Length >= maximumBytes)
                throw new InvalidDataException("Test pipe frame exceeded its limit.");
            buffer.WriteByte(one[0]);
        }
    }

    private static async Task WriteFrameAsync(Stream stream, string message) =>
        await WriteFrameAsync(stream, Encoding.UTF8.GetBytes(message)).ConfigureAwait(false);

    private static async Task WriteFrameAsync(Stream stream, ReadOnlyMemory<byte> message)
    {
        await stream.WriteAsync(message).ConfigureAwait(false);
        await stream.WriteAsync(new byte[] { (byte)'\n' }).ConfigureAwait(false);
        await stream.FlushAsync().ConfigureAwait(false);
    }

    private static async Task ExpectThrowsAsync<TException>(Func<Task> action, string message)
        where TException : Exception
    {
        try
        {
            await action().ConfigureAwait(false);
        }
        catch (TException)
        {
            Assert(true, message);
            return;
        }
        Assert(false, $"Expected {typeof(TException).Name}: {message}");
    }

    private static void Assert(bool condition, string message)
    {
        _assertions++;
        if (!condition)
            throw new InvalidOperationException("Assertion failed: " + message);
    }
}
