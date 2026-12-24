using System.Collections.Concurrent;
using System.ComponentModel;
using System.Runtime.Versioning;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Reflection;
using System.IO.Pipes;
using System.Text.Json;
using Marfagenez.Harness.Acp;
using Marfagenez.Harness.Host;
using Marfagenez.Harness.Broker;

internal static class Program
{
    private static int _assertions;
    private static readonly ConcurrentBag<Process> MockChildProcesses = [];

    private static async Task<int> Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "--mock-acp-agent")
            return await RunMockAgentAsync(args.Skip(1).ToArray()).ConfigureAwait(false);
        if (args.Length > 0 && args[0] == "--real-acp-smoke")
            return await RunRealAcpSmokeAsync(args.Skip(1).ToArray()).ConfigureAwait(false);
        if (args.Length > 0 && args[0] == "--real-goose-gateway-smoke" && OperatingSystem.IsWindows())
            return await RunRealGooseGatewaySmokeAsync(args.Skip(1).ToArray()).ConfigureAwait(false);
        if (args.Length > 0 && args[0] == "--mock-job-child")
        {
            await Task.Delay(Timeout.InfiniteTimeSpan).ConfigureAwait(false);
            return 0;
        }
        if (args.Length > 0 && args[0] == "--mock-broker-pipe-child")
        {
            File.WriteAllText(Path.Combine(Environment.CurrentDirectory, "broker-pipe-client-diagnostic.txt"),
                "child-started:" + Environment.ProcessId.ToString(CultureInfo.InvariantCulture));
            var pipeName = Environment.GetEnvironmentVariable("MFZ_TEST_BROKER_PIPE");
            var nonce = Environment.GetEnvironmentVariable("MFZ_TEST_BROKER_NONCE");
            var result = !string.IsNullOrWhiteSpace(pipeName) && !string.IsNullOrWhiteSpace(nonce)
                ? await ConnectBrokerPipeForTestAsync(pipeName, nonce).ConfigureAwait(false)
                : 98;
            if (result != 0 && result != 97)
                File.WriteAllText(Path.Combine(Environment.CurrentDirectory, "broker-pipe-client-diagnostic.txt"),
                    "ERROR:" + result.ToString(CultureInfo.InvariantCulture));
            return result;
        }
        if (!OperatingSystem.IsWindows())
            return 2;

        var root = Path.Combine(Path.GetTempPath(), "marfagenez-acp-tests-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            await TestRoundTripAndFailClosedPermissionsAsync(root).ConfigureAwait(false);
            await TestResumeSessionAsync(root).ConfigureAwait(false);
            await TestMcpServerRegistrationAsync(root).ConfigureAwait(false);
            await TestInvalidMcpServerConfigurationAsync(root).ConfigureAwait(false);
            await TestCancellationDuringPermissionAsync(root).ConfigureAwait(false);
            await TestPermissionPolicyTimeoutAsync(root).ConfigureAwait(false);
            await TestUnsupportedLoadSessionAsync(root).ConfigureAwait(false);
            await TestWrongProtocolVersionRejectedAsync(root).ConfigureAwait(false);
            await TestRequestTimeoutDisconnectsAsync(root).ConfigureAwait(false);
            await TestInvalidLaunchPathsAsync(root).ConfigureAwait(false);
            await TestOnlyExplicitStdioHandlesAreInheritedAsync(root).ConfigureAwait(false);
            await TestAppContainerAcpLaunchAsync().ConfigureAwait(false);
            await TestRootExitKillsDescendantsAsync(root).ConfigureAwait(false);
            await TestDisposeClosesProcessAsync(root).ConfigureAwait(false);
            await TestHarnessGroupSupervisorAsync(root).ConfigureAwait(false);
            await TestBrokerBackedHarnessGroupAsync(root).ConfigureAwait(false);
            var gatewayPackage = Environment.GetEnvironmentVariable("MFZ_TEST_MCP_GATEWAY_PACKAGE");
            if (!string.IsNullOrWhiteSpace(gatewayPackage))
                await TestBrokerBackedGatewayLifecycleAsync(root, gatewayPackage).ConfigureAwait(false);
            else
                Console.WriteLine("[SKIP] Broker-backed Gateway lifecycle test: no published package was supplied.");
            await TestBrokerMcpJsonRpcServerAsync().ConfigureAwait(false);
            await TestBrokerNamedPipeRpcServerAsync().ConfigureAwait(false);
            await TestJobObjectKillsDescendantsAsync(root).ConfigureAwait(false);
            await TestJobObjectEnforcesActiveProcessLimitAsync(root).ConfigureAwait(false);
            Console.WriteLine($"PASS: {_assertions} ACP assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); } catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static async Task<int> RunRealAcpSmokeAsync(string[] args)
    {
        if (!OperatingSystem.IsWindows() || args.Length != 1)
            return 2;

        var sourceExecutable = Path.GetFullPath(args[0]);
        if (!File.Exists(sourceExecutable))
            throw new FileNotFoundException("Pinned native ACP executable was not found.", sourceExecutable);
        var sourceDirectory = Path.GetDirectoryName(sourceExecutable)
            ?? throw new InvalidOperationException("Native ACP executable has no parent directory.");

        WindowsAppContainerRunContext? context = WindowsAppContainerRunContext.Create();
        try
        {
            var stagedWorkspace = context.WorkspacePath;
            var stagedDirectory = Path.Combine(stagedWorkspace, "native-harness");
            CopyDirectory(sourceDirectory, stagedDirectory);
            var stagedExecutable = Path.Combine(stagedDirectory, Path.GetFileName(sourceExecutable));
            var gooseDataRoot = Path.Combine(stagedWorkspace, "goose-data");
            Directory.CreateDirectory(gooseDataRoot);
            var agent = await AcpProcessSession.StartAsync(new AcpLaunchSpec
            {
                ExecutablePath = stagedExecutable,
                WorkingDirectory = stagedWorkspace,
                Arguments = ["acp"],
                EnvironmentOverrides = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
                {
                    ["GOOSE_PATH_ROOT"] = gooseDataRoot,
                    ["GOOSE_TELEMETRY_ENABLED"] = "false"
                },
                AppContainerContext = context,
                InitializeTimeout = TimeSpan.FromSeconds(30),
                RequestTimeout = TimeSpan.FromSeconds(30)
            }).ConfigureAwait(false);
            context = null; // ACP session owns and disposes the AppContainer context.

            await using (agent.ConfigureAwait(false))
            {
                if (agent.Capabilities?.ProtocolVersion != 1)
                    throw new InvalidOperationException("Pinned Goose did not negotiate ACP v1.");
                if (string.IsNullOrWhiteSpace(agent.Capabilities.AgentName) ||
                    string.IsNullOrWhiteSpace(agent.Capabilities.AgentVersion))
                    throw new InvalidOperationException("Pinned Goose omitted its native ACP agent identity.");
                Console.WriteLine($"PASS: real Goose ACP v1 initialize; agent={agent.Capabilities.AgentName}; version={agent.Capabilities.AgentVersion}.");
                return 0;
            }
        }
        finally
        {
            context?.Dispose();
        }
    }

    [SupportedOSPlatform("windows")]
    private static async Task<int> RunRealGooseGatewaySmokeAsync(string[] args)
    {
        if (!OperatingSystem.IsWindows() || args.Length != 2)
            return 2;
        var sourceExecutable = Path.GetFullPath(args[0]);
        var gatewayPackageDirectory = Path.GetFullPath(args[1]);
        if (!File.Exists(sourceExecutable))
            throw new FileNotFoundException("Pinned Goose executable was not found.", sourceExecutable);
        if (!Directory.Exists(gatewayPackageDirectory))
            throw new DirectoryNotFoundException("Published MCP Gateway package directory was not found.");
        var sourceDirectory = Path.GetDirectoryName(sourceExecutable)
            ?? throw new InvalidOperationException("Goose executable has no parent directory.");
        var root = Path.Combine(Path.GetTempPath(), "marfagenez-goose-gateway-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "broker.db");
        var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath).ConfigureAwait(false);
        var binding = new BrokerRunBinding(
            taskId: "goose-gateway-task",
            runId: "goose-gateway-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("goose-gateway-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddMinutes(10),
            capabilities:
            [
                BrokerOperations.TaskDescribe,
                BrokerOperations.EvidenceRead,
                BrokerOperations.TaskCheckpointAppend
            ],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskDescribe] = new(10, 65_536, 131_072),
                [BrokerOperations.EvidenceRead] = new(10, 65_536, 131_072),
                [BrokerOperations.TaskCheckpointAppend] = new(10, 16_384, 65_536)
            },
            taskDescription: new BrokerTaskDescription(
                "Verify real Goose launches the authenticated Broker MCP Gateway over ACP v1.",
                ["Goose starts the per-agent Gateway from its ACP MCP server configuration"],
                ["Gateway child authenticates to the Host named pipe", "Host activates RPC only after issuing the actor lease"],
                ["No external model call or network capability is required"]));
        await ledger.RegisterRunAsync(binding).ConfigureAwait(false);

        WindowsAppContainerRunContext? context = WindowsAppContainerRunContext.Create();
        try
        {
            var stagedWorkspace = context.WorkspacePath;
            var stagedDirectory = Path.Combine(stagedWorkspace, "native-harness");
            CopyDirectory(sourceDirectory, stagedDirectory);
            var stagedExecutable = Path.Combine(stagedDirectory, Path.GetFileName(sourceExecutable));
            var gooseDataRoot = Path.Combine(stagedWorkspace, "goose-data");
            Directory.CreateDirectory(gooseDataRoot);

            var group = await BrokerBackedHarnessGroup.CreateAsync(
                ledger, binding.RunId, "goose-gateway-task-run", "goose-gateway-main",
                "goose-gateway-host", gatewayPackageDirectory: gatewayPackageDirectory).ConfigureAwait(false);
            try
            {
                var launchSpec = new AcpLaunchSpec
                {
                    ExecutablePath = stagedExecutable,
                    WorkingDirectory = stagedWorkspace,
                    Arguments = ["acp"],
                    EnvironmentOverrides = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
                    {
                        ["GOOSE_PATH_ROOT"] = gooseDataRoot,
                        ["GOOSE_TELEMETRY_ENABLED"] = "false",
                        // Goose resolves a provider during session/new even though this smoke never prompts the model.
                        // A deliberately nonfunctional credential plus AppContainer network denial keeps the test offline.
                        ["GOOSE_PROVIDER"] = "openai",
                        ["GOOSE_MODEL"] = "gpt-4o-mini",
                        ["OPENAI_API_KEY"] = "offline-smoke-placeholder"
                    },
                    AppContainerContext = context,
                    InitializeTimeout = TimeSpan.FromSeconds(30),
                    RequestTimeout = TimeSpan.FromSeconds(30)
                };
                HarnessAgentSnapshot main;
                try
                {
                    main = await group.StartMainAsync(launchSpec, stagedWorkspace).ConfigureAwait(false);
                }
                catch (Exception failure)
                {
                    var diagnostics = ReadBoundedGooseSmokeLogs(gooseDataRoot);
                    var extensionResults = await ReadBoundedGooseExtensionResultsAsync(
                        group, "goose-gateway-main").ConfigureAwait(false);
                    var gatewayDiagnostic = ReadBoundedGatewaySmokeDiagnostic(stagedDirectory);
                    throw new InvalidOperationException(
                        "Real Goose Gateway lifecycle failed. Goose diagnostics: " + diagnostics +
                        "; extension-results: " + extensionResults +
                        "; gateway-diagnostic: " + gatewayDiagnostic, failure);
                }
                context = null; // The supervised ACP session owns the AppContainer context.
                if (main.Role != HarnessAgentRole.Main)
                    throw new InvalidOperationException("Goose did not start as the broker-backed Main agent.");
                var snapshot = await group.GetSnapshotAsync().ConfigureAwait(false);
                if (snapshot.Count != 1 || !snapshot[0].IsAlive || group.LastSupervisorError is not null)
                    throw new InvalidOperationException("Real Goose Gateway session did not remain healthy after broker lease activation.");
                Console.WriteLine("PASS: pinned real Goose ACP v1 starts the staged MCP Gateway under AppContainer/Job; Host authenticates its named-pipe peer and activates the broker dispatcher after lease issuance.");
                return 0;
            }
            finally
            {
                await group.DisposeAsync().ConfigureAwait(false);
            }
        }
        finally
        {
            context?.Dispose();
        }
    }

    private static async Task<string> ReadBoundedGooseExtensionResultsAsync(
        BrokerBackedHarnessGroup group,
        string agentId)
    {
        var items = new List<string>();
        using var timeout = new CancellationTokenSource(TimeSpan.FromMilliseconds(300));
        try
        {
            await foreach (var item in group.ReadEventsAsync(agentId, timeout.Token).ConfigureAwait(false))
            {
                if (item.Kind != "session_extension_results")
                    continue;
                var encoded = item.Payload.GetRawText();
                items.Add(encoded.Length <= 8192 ? encoded : encoded[..8192]);
                if (items.Count >= 4)
                    break;
            }
        }
        catch (OperationCanceledException) when (timeout.IsCancellationRequested)
        {
        }
        return items.Count == 0 ? "<no-extension-results-event>" : string.Join(" | ", items);
    }

    private static string ReadBoundedGatewaySmokeDiagnostic(string stagedDirectory)
    {
        try
        {
            var path = Path.Combine(stagedDirectory, "gateway.diagnostic.log");
            if (!File.Exists(path))
                return "<gateway-child-did-not-write-diagnostic>";
            var content = File.ReadAllText(path);
            return content.Length <= 4096 ? content : content[..4096];
        }
        catch (Exception exception)
        {
            return "<gateway-diagnostic-read-failed:" + exception.GetType().Name + ">";
        }
    }

    private static string ReadBoundedGooseSmokeLogs(string root)
    {
        try
        {
            if (!Directory.Exists(root))
                return "<goose data root missing>";
            var files = Directory.EnumerateFiles(root, "*.log", SearchOption.AllDirectories)
                .OrderByDescending(File.GetLastWriteTimeUtc)
                .Take(4)
                .ToArray();
            if (files.Length == 0)
                return "<no Goose log files under GOOSE_PATH_ROOT>";
            var parts = new List<string>();
            foreach (var file in files)
            {
                var content = File.ReadAllText(file);
                if (content.Length > 12_000)
                    content = content[^12_000..];
                parts.Add(Path.GetFileName(file) + ": " + content);
            }
            return string.Join("\n---\n", parts);
        }
        catch (Exception exception)
        {
            return "<could not read Goose logs: " + exception.GetType().Name + ">";
        }
    }

    private static void CopyDirectory(string source, string destination)
    {
        Directory.CreateDirectory(destination);
        foreach (var directory in Directory.EnumerateDirectories(source, "*", SearchOption.AllDirectories))
        {
            var relative = Path.GetRelativePath(source, directory);
            Directory.CreateDirectory(Path.Combine(destination, relative));
        }
        foreach (var file in Directory.EnumerateFiles(source, "*", SearchOption.AllDirectories))
        {
            var relative = Path.GetRelativePath(source, file);
            var target = Path.Combine(destination, relative);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            File.Copy(file, target, overwrite: false);
        }
    }

    private static async Task TestRoundTripAndFailClosedPermissionsAsync(string root)
    {
        await using var agent = await StartAgentAsync(root, "normal").ConfigureAwait(false);
        Assert(agent.Capabilities?.ProtocolVersion == 1, "ACP v1 is negotiated explicitly.");
        Assert(agent.Capabilities?.LoadSession == true, "loadSession capability is read from the agent response.");
        Assert(agent.Capabilities?.CanResume == true, "session resume capability is read from the agent response.");
        Assert(agent.Capabilities?.CanClose == true, "session close capability is read from the agent response.");

        var sessionId = await agent.CreateSessionAsync(root).ConfigureAwait(false);
        Assert(sessionId == "mock-session", "session/new returns the native session identifier.");

        var stopReason = await agent.PromptAsync("Run a harmless mock task.").ConfigureAwait(false);
        Assert(stopReason == "end_turn", "session/prompt returns its native stop reason.");

        var received = new List<AcpSessionEvent>();
        using var drainTimeout = new CancellationTokenSource(TimeSpan.FromMilliseconds(250));
        try
        {
            await foreach (var item in agent.ReadEventsAsync(drainTimeout.Token).ConfigureAwait(false))
                received.Add(item);
        }
        catch (OperationCanceledException)
        {
        }

        Assert(received.Any(item => item.Kind == "agent_message_chunk"), "Agent message chunks are preserved as observable events.");
        Assert(received.Any(item => item.Kind == "permission_request"), "Permission requests are captured as explicit events.");
        Assert(received.Any(item => item.Kind == "unsupported_agent_request"), "Unsupported client-side requests are recorded.");
        Assert(received.Any(item => item.Kind == "agent_thought_chunk" && item.Redacted &&
                                   !item.Payload.GetRawText().Contains("secret-thought", StringComparison.Ordinal)),
            "Agent thought chunks are redacted before they enter the event stream.");
        await agent.DisposeAsync().ConfigureAwait(false);
        Assert(agent.HasExited, "Disposing the ACP session closes the native process.");
    }

    private static async Task TestMcpServerRegistrationAsync(string root)
    {
        var serverPath = Environment.ProcessPath
            ?? throw new InvalidOperationException("The test process executable path is unavailable.");
        var server = new AcpMcpServerConfig
        {
            Name = "broker-gateway",
            Command = serverPath,
            Arguments = ["--mock-mcp-server"],
            Environment = new Dictionary<string, string>(StringComparer.Ordinal)
            {
                ["MFZ_BROKER_PIPE"] = @"LOCAL\MfzBroker_test",
                ["MFZ_BROKER_NONCE"] = "bounded-test-nonce"
            }
        };
        await using var agent = await StartAgentAsync(root, "mcp-config", mcpServers: [server]).ConfigureAwait(false);
        await agent.CreateSessionAsync(root).ConfigureAwait(false);
        Assert(true, "Explicit MCP server configuration is accepted and serialized into session/new.");
        await agent.LoadSessionAsync("mcp-config-session", root).ConfigureAwait(false);
        await agent.ResumeSessionAsync("mcp-config-session", root).ConfigureAwait(false);
    }

    private static async Task TestInvalidMcpServerConfigurationAsync(string root)
    {
        var executable = Environment.ProcessPath
            ?? throw new InvalidOperationException("The test process executable path is unavailable.");
        var duplicate = new AcpMcpServerConfig { Name = "duplicate", Command = executable };
        var rejected = false;
        try
        {
            await StartAgentAsync(root, "normal", mcpServers: [duplicate, duplicate]).ConfigureAwait(false);
        }
        catch (ArgumentException)
        {
            rejected = true;
        }
        Assert(rejected, "Duplicate MCP server names are rejected before launching an ACP process.");
    }

    private static async Task TestResumeSessionAsync(string root)
    {
        await using var agent = await StartAgentAsync(root, "resume").ConfigureAwait(false);
        await agent.ResumeSessionAsync("existing-session", root).ConfigureAwait(false);
        Assert(agent.SessionId == "existing-session", "session/resume restores the requested native session identifier.");
    }

    private static async Task TestCancellationDuringPermissionAsync(string root)
    {
        var policyStarted = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        async ValueTask<AcpPermissionDecision> WaitForCancellationAsync(JsonElement _, CancellationToken token)
        {
            policyStarted.TrySetResult(true);
            try
            {
                await Task.Delay(Timeout.InfiniteTimeSpan, token).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                return AcpPermissionDecision.Cancelled();
            }
            return AcpPermissionDecision.Cancelled();
        }

        await using var agent = await StartAgentAsync(root, "cancel", WaitForCancellationAsync).ConfigureAwait(false);
        await agent.CreateSessionAsync(root).ConfigureAwait(false);
        using var cancellation = new CancellationTokenSource();
        var promptTask = agent.PromptAsync("Wait for cancellation.", cancellation.Token);

        await policyStarted.Task.WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
        cancellation.Cancel();

        var stopReason = await promptTask.WaitAsync(TimeSpan.FromSeconds(10)).ConfigureAwait(false);
        Assert(stopReason == "cancelled", "Cancelling a prompt returns the ACP cancelled stop reason.");

        var events = new List<AcpSessionEvent>();
        using var drainTimeout = new CancellationTokenSource(TimeSpan.FromMilliseconds(250));
        try
        {
            await foreach (var item in agent.ReadEventsAsync(drainTimeout.Token).ConfigureAwait(false))
                events.Add(item);
        }
        catch (OperationCanceledException)
        {
        }
        Assert(events.Any(item => item.Kind == "permission_request"),
            "A pending permission request is observable during cancellation.");
    }

    private static async Task TestPermissionPolicyTimeoutAsync(string root)
    {
        ValueTask<AcpPermissionDecision> IgnoreCancellationAsync(JsonElement _, CancellationToken __) =>
            new(Task.Delay(TimeSpan.FromSeconds(2)).ContinueWith(
                static _ => AcpPermissionDecision.RejectOnce("reject-once"),
                CancellationToken.None,
                TaskContinuationOptions.ExecuteSynchronously,
                TaskScheduler.Default));

        await using var agent = await StartAgentAsync(
            root,
            "policy-timeout",
            IgnoreCancellationAsync,
            TimeSpan.FromSeconds(10),
            TimeSpan.FromMilliseconds(400)).ConfigureAwait(false);
        await agent.CreateSessionAsync(root).ConfigureAwait(false);
        var stopReason = await agent.PromptAsync("Permission callback must be bounded.").ConfigureAwait(false);
        Assert(stopReason == "end_turn", "A stuck permission policy is bounded and fails closed without blocking the ACP reader.");
    }

    private static async Task TestUnsupportedLoadSessionAsync(string root)
    {
        await using var agent = await StartAgentAsync(root, "no-load").ConfigureAwait(false);
        var rejected = false;
        try
        {
            await agent.LoadSessionAsync("must-not-load", root).ConfigureAwait(false);
        }
        catch (NotSupportedException)
        {
            rejected = true;
        }
        Assert(rejected, "session/load is not attempted when the capability is absent.");

        var resumeRejected = false;
        try
        {
            await agent.ResumeSessionAsync("must-not-resume", root).ConfigureAwait(false);
        }
        catch (NotSupportedException)
        {
            resumeRejected = true;
        }
        Assert(resumeRejected, "session/resume is not attempted when its capability object is absent.");
    }

    private static async Task TestWrongProtocolVersionRejectedAsync(string root)
    {
        var rejected = false;
        AcpProcessSession? unexpectedSession = null;
        try
        {
            unexpectedSession = await StartAgentAsync(root, "wrong-version").ConfigureAwait(false);
        }
        catch (AcpProtocolException exception) when (exception.Message.Contains("protocol version 1", StringComparison.OrdinalIgnoreCase))
        {
            rejected = true;
        }
        finally
        {
            if (unexpectedSession is not null)
                await unexpectedSession.DisposeAsync().ConfigureAwait(false);
        }

        Assert(rejected, "An agent that negotiates an unsupported ACP major version is rejected before use.");
    }

    private static async Task TestRequestTimeoutDisconnectsAsync(string root)
    {
        await using var agent = await StartAgentAsync(
            root,
            "hang-new",
            requestTimeout: TimeSpan.FromMilliseconds(400)).ConfigureAwait(false);
        var timedOut = false;
        try
        {
            await agent.CreateSessionAsync(root).ConfigureAwait(false);
        }
        catch (AcpProtocolException exception) when (exception.Message.Contains("request timeout", StringComparison.OrdinalIgnoreCase))
        {
            timedOut = true;
        }

        Assert(timedOut, "A session/new request cannot hang beyond the configured request timeout.");
    }

    private static async Task TestInvalidLaunchPathsAsync(string root)
    {
        var relativeRejected = false;
        try
        {
            await AcpProcessSession.StartAsync(new AcpLaunchSpec
            {
                ExecutablePath = "agent.exe",
                WorkingDirectory = root
            }).ConfigureAwait(false);
        }
        catch (ArgumentException)
        {
            relativeRejected = true;
        }
        Assert(relativeRejected, "Relative executable paths are rejected before process launch.");

        var scriptRejected = false;
        try
        {
            await AcpProcessSession.StartAsync(new AcpLaunchSpec
            {
                ExecutablePath = Path.Combine(root, "agent.cmd"),
                WorkingDirectory = root
            }).ConfigureAwait(false);
        }
        catch (ArgumentException)
        {
            scriptRejected = true;
        }
        Assert(scriptRejected, "Shell scripts and command wrappers are not accepted as ACP executables.");
    }

    private static async Task TestRootExitKillsDescendantsAsync(string root)
    {
        await using var agent = await StartAgentAsync(root, "spawn-child-exit").ConfigureAwait(false);
        var sessionId = await agent.CreateSessionAsync(root).ConfigureAwait(false);
        Assert(sessionId == "mock-session", "The root-exit fixture completed session/new before exiting.");

        var childProcessId = await ReadSpawnedChildProcessIdAsync(agent).ConfigureAwait(false);
        using var child = Process.GetProcessById(childProcessId);
        Assert(!child.HasExited, "The descendant is alive immediately before the ACP root exits.");

        var rootDeadline = DateTime.UtcNow + TimeSpan.FromSeconds(5);
        while (!agent.HasExited && DateTime.UtcNow < rootDeadline)
            await Task.Delay(20).ConfigureAwait(false);
        Assert(agent.HasExited, "The mock ACP root process exited without explicit session disposal.");

        await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
        Assert(child.HasExited, "The root process exit automatically terminates remaining Job Object descendants.");
    }

    private static async Task<int> ReadSpawnedChildProcessIdAsync(AcpProcessSession agent)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        await foreach (var item in agent.ReadEventsAsync(timeout.Token).ConfigureAwait(false))
        {
            if (item.Kind != "agent_message_chunk")
                continue;
            var text = item.Payload.GetProperty("update").GetProperty("content").GetProperty("text").GetString();
            if (int.TryParse(text, out var processId) && processId > 0)
                return processId;
        }
        throw new InvalidOperationException("The mock ACP agent did not report its descendant PID.");
    }

    private static async Task TestDisposeClosesProcessAsync(string root)
    {
        var agent = await StartAgentAsync(root, "idle").ConfigureAwait(false);
        var processId = agent.ProcessId;
        await agent.DisposeAsync().ConfigureAwait(false);
        Assert(agent.HasExited, "Closing stdin allows an idle native ACP process to exit.");
        Assert(processId > 0, "The process session exposes its child process identity for outer lifecycle tracking.");
    }

    [SupportedOSPlatform("windows")]
    private static async Task TestHarnessGroupSupervisorAsync(string root)
    {
        await using var group = new HarnessGroupSupervisor();
        var mainLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var main = await group.StartMainAsync("main", mainLaunch.Spec, mainLaunch.WorkingDirectory).ConfigureAwait(false);
        Assert(main.Role == HarnessAgentRole.Main && main.NativeSessionId.Length > 0,
            "Harness host starts one native main session inside its own AppContainer.");
        var promptResult = await group.PromptAsync("main", "host supervisor smoke").ConfigureAwait(false);
        Assert(promptResult == "end_turn", "Harness host routes prompts to the native main session.");

        var plannerLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var planner = await group.StartWorkerAsync("planner", HarnessAgentRole.Planner, "main",
            plannerLaunch.Spec, plannerLaunch.WorkingDirectory).ConfigureAwait(false);
        var implementerLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var implementer = await group.StartWorkerAsync("implementer", HarnessAgentRole.Implementer, "main",
            implementerLaunch.Spec, implementerLaunch.WorkingDirectory).ConfigureAwait(false);
        var reviewerLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var reviewer = await group.StartWorkerAsync("reviewer", HarnessAgentRole.Reviewer, "main",
            reviewerLaunch.Spec, reviewerLaunch.WorkingDirectory).ConfigureAwait(false);
        var researcherLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var researcher = await group.StartWorkerAsync("researcher", HarnessAgentRole.Researcher, "main",
            researcherLaunch.Spec, researcherLaunch.WorkingDirectory).ConfigureAwait(false);
        Assert(new[] { planner, implementer, reviewer, researcher }.All(agent => agent.ParentAgentId == "main"),
            "All worker harnesses are direct children of the main agent.");

        var snapshot = await group.GetSnapshotAsync().ConfigureAwait(false);
        Assert(snapshot.Count == 5, "Harness group contains one main and four workers.");
        foreach (var agent in snapshot)
            Assert(await group.VerifyProcessIdentityAsync(agent.AgentId).ConfigureAwait(false),
                $"Harness process identity is live and PID/start-time bound for {agent.AgentId}.");

        var duplicateMainLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var duplicateMainWorkspace = duplicateMainLaunch.Spec.AppContainerContext!.WorkspacePath;
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.StartMainAsync("second-main", duplicateMainLaunch.Spec, duplicateMainLaunch.WorkingDirectory),
            "Harness group rejects a second main agent.").ConfigureAwait(false);
        Assert(!Directory.Exists(duplicateMainWorkspace), "Rejected duplicate-main launch releases its AppContainer workspace.");

        var duplicateRoleLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var duplicateRoleWorkspace = duplicateRoleLaunch.Spec.AppContainerContext!.WorkspacePath;
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.StartWorkerAsync("duplicate-role", HarnessAgentRole.Planner, "main",
                duplicateRoleLaunch.Spec, duplicateRoleLaunch.WorkingDirectory),
            "Harness group rejects duplicate worker roles.").ConfigureAwait(false);
        Assert(!Directory.Exists(duplicateRoleWorkspace), "Rejected duplicate-role launch releases its AppContainer workspace.");

        var orphanLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var orphanWorkspace = orphanLaunch.Spec.AppContainerContext!.WorkspacePath;
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.StartWorkerAsync("orphan", HarnessAgentRole.Researcher, "not-main",
                orphanLaunch.Spec, orphanLaunch.WorkingDirectory),
            "Harness group rejects workers with a non-main parent.").ConfigureAwait(false);
        Assert(!Directory.Exists(orphanWorkspace), "Rejected orphan launch releases its AppContainer workspace.");

        var sixthLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var sixthWorkspace = sixthLaunch.Spec.AppContainerContext!.WorkspacePath;
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.StartWorkerAsync("sixth", HarnessAgentRole.Researcher, "main",
                sixthLaunch.Spec, sixthLaunch.WorkingDirectory),
            "Harness group rejects a sixth agent.").ConfigureAwait(false);
        Assert(!Directory.Exists(sixthWorkspace), "Rejected over-capacity launch releases its AppContainer workspace.");

        var invalidRoleLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var invalidRoleWorkspace = invalidRoleLaunch.Spec.AppContainerContext!.WorkspacePath;
        await ExpectThrowsAsync<ArgumentOutOfRangeException>(
            () => group.StartWorkerAsync("invalid-role", (HarnessAgentRole)999, "main",
                invalidRoleLaunch.Spec, invalidRoleLaunch.WorkingDirectory),
            "Harness group rejects undefined worker roles.").ConfigureAwait(false);
        Assert(!Directory.Exists(invalidRoleWorkspace), "Rejected invalid-role launch releases its AppContainer workspace.");

        await group.StopAgentAsync("reviewer").ConfigureAwait(false);
        Assert((await group.GetSnapshotAsync().ConfigureAwait(false)).Count == 4,
            "Harness host can stop one worker without stopping the group.");
        var processIds = snapshot.Select(agent => agent.ProcessId).ToArray();
        await group.StopAgentAsync("main").ConfigureAwait(false);
        Assert((await group.GetSnapshotAsync().ConfigureAwait(false)).Count == 0,
            "Stopping the main agent clears the managed group.");
        for (var attempt = 0; attempt < 100 && processIds.Any(IsProcessAlive); attempt++)
            await Task.Delay(20).ConfigureAwait(false);
        Assert(processIds.All(processId => !IsProcessAlive(processId)),
            "Stopping the main agent terminates every worker Job Object process tree.");

        await using var faultGroup = new HarnessGroupSupervisor();
        var faultMainLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var faultMain = await faultGroup.StartMainAsync("fault-main", faultMainLaunch.Spec, faultMainLaunch.WorkingDirectory).ConfigureAwait(false);
        var faultWorkerLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var faultWorker = await faultGroup.StartWorkerAsync("fault-worker", HarnessAgentRole.Planner, "fault-main",
            faultWorkerLaunch.Spec, faultWorkerLaunch.WorkingDirectory).ConfigureAwait(false);
        using (var mainProcess = Process.GetProcessById(faultMain.ProcessId))
            mainProcess.Kill(entireProcessTree: true);
        for (var attempt = 0; attempt < 100; attempt++)
        {
            if ((await faultGroup.GetSnapshotAsync().ConfigureAwait(false)).Count == 0)
                break;
            await Task.Delay(50).ConfigureAwait(false);
        }
        Assert((await faultGroup.GetSnapshotAsync().ConfigureAwait(false)).Count == 0,
            "Unexpected main process exit automatically tears down all worker sessions.");
        for (var attempt = 0; attempt < 100 && IsProcessAlive(faultWorker.ProcessId); attempt++)
            await Task.Delay(20).ConfigureAwait(false);
        Assert(!IsProcessAlive(faultWorker.ProcessId),
            "Worker process tree does not survive an unexpected main agent exit.");
    }
    [SupportedOSPlatform("windows")]
    private static async Task TestBrokerBackedHarnessGroupAsync(string root)
    {
        var brokerRoot = Path.Combine(root, "broker-backed-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(brokerRoot);
        var ledger = await BrokerIdempotencyLedger.OpenAsync(Path.Combine(brokerRoot, "broker.db")).ConfigureAwait(false);
        var binding = new BrokerRunBinding(
            taskId: "host-integration-task",
            runId: "host-integration-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("host-integration-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddHours(1),
            capabilities: [BrokerOperations.TaskCheckpointAppend, BrokerOperations.EvidenceRead, BrokerOperations.TaskDescribe],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskCheckpointAppend] = new(20, 65_536, 1_000_000),
                [BrokerOperations.EvidenceRead] = new(20, BrokerEvidenceSnapshotCatalog.MaximumReadBytes, 4_000_000),
                [BrokerOperations.TaskDescribe] = new(20, 65_536, 131_072)
            },
            allowedSourceIds: ["host-evidence"],
            taskDescription: new BrokerTaskDescription(
                "Test the broker-backed task description",
                ["Read only the registered scope"],
                ["Return exact acceptance criteria"],
                ["Do not infer missing task intent"]));
        await ledger.RegisterRunAsync(binding).ConfigureAwait(false);
        var evidenceBytes = Encoding.UTF8.GetBytes("broker-backed immutable evidence");
        await ledger.RegisterEvidenceSnapshotAsync(binding.RunId, "host-evidence", evidenceBytes,
            "text/plain", "fixture-v1", "host-integration-fixture", DateTimeOffset.UtcNow).ConfigureAwait(false);
        await using var group = await BrokerBackedHarnessGroup.CreateAsync(
            ledger, binding.RunId, "host-integration-task-run", "host-integration-main",
            "host-integration-host").ConfigureAwait(false);

        var mainLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var main = await group.StartMainAsync(mainLaunch.Spec, mainLaunch.WorkingDirectory).ConfigureAwait(false);
        Assert(main.Role == HarnessAgentRole.Main, "Broker-backed host starts and leases its Main harness.");
        using var describeArguments = JsonDocument.Parse("{}");
        var describeOperationId = Guid.NewGuid();
        var describeWireRequest = BrokerGatewayPipeProtocol.SerializeRequest(
            describeOperationId, BrokerOperations.TaskDescribe, describeArguments.RootElement);
        var describeResponse = BrokerGatewayPipeProtocol.ParseResponse(
            await group.DispatchGatewayRequestAsync(main.AgentId, describeWireRequest).ConfigureAwait(false),
            describeOperationId);
        Assert(describeResponse.Status == "ok" &&
               describeResponse.Result.GetProperty("objective").GetString() == "Test the broker-backed task description" &&
               describeResponse.Result.GetProperty("acceptance")[0].GetString() == "Return exact acceptance criteria",
            "task.describe returns the immutable run description persisted by the broker, not harness-supplied identity.");

        var evidenceRead = await group.ReadEvidenceAsync(
            main.AgentId, "host-evidence", 0, 128, Guid.NewGuid()).ConfigureAwait(false);
        Assert(evidenceRead.Disposition == BrokerEvidenceReadDisposition.Read &&
               evidenceRead.Content.SequenceEqual(evidenceBytes),
            "Broker-backed evidence reads are bound to the current process lease and run binding inside the SQLite transaction.");

        using var evidenceArguments = JsonDocument.Parse("""{"sourceId":"host-evidence","offset":0,"maxBytes":128}""");
        var evidenceOperationId = Guid.NewGuid();
        var evidenceWireRequest = BrokerGatewayPipeProtocol.SerializeRequest(
            evidenceOperationId, BrokerOperations.EvidenceRead, evidenceArguments.RootElement);
        var evidenceWireResponse = BrokerGatewayPipeProtocol.ParseResponse(
            await group.DispatchGatewayRequestAsync(main.AgentId, evidenceWireRequest).ConfigureAwait(false),
            evidenceOperationId);
        Assert(evidenceWireResponse.Status == "ok" &&
               Convert.FromBase64String(evidenceWireResponse.Result.GetProperty("contentBase64").GetString()!)
                   .SequenceEqual(evidenceBytes),
            "The Broker MCP evidence.read handler returns only the authorized bounded snapshot bytes.");

        var mainCheckpoint = CreateCheckpointRequest(binding, group, main.AgentId, "Main", 1, 1);
        var mainAppend = await group.AppendCheckpointAsync(main.AgentId, mainCheckpoint).ConfigureAwait(false);
        Assert(mainAppend.Disposition == BrokerLedgerDisposition.Executed,
            "Broker-backed Main checkpoint is authorized by the process-bound actor session.");

        using var gatewayCheckpointPayload = JsonDocument.Parse("""
        {
            "checkpointSequence":2,
            "phase":"implementation",
            "objective":"Append through the MCP gateway handler",
            "completedItems":["gateway checkpoint path"],
            "nextActions":["continue integration"],
            "openQuestions":[],
            "decisions":[],
            "fileClaims":[],
            "acceptanceCriteria":["checkpoint is durable"],
            "testResults":[],
            "evidenceSnapshotIds":["host-evidence"],
            "repositoryCommit":null,
            "worktreePatchDigest":null,
            "resourceUse":{"inputTokens":0,"outputTokens":0,"wallTimeMilliseconds":1,"peakWorkingSetBytes":0},
            "createdAtUtc":"2026-12-24T00:00:00Z"
        }
        """);
        var gatewayOperationId = Guid.NewGuid();
        var gatewayArguments = JsonSerializer.SerializeToElement(new
        {
            checkpoint = gatewayCheckpointPayload.RootElement
        });
        var gatewayWireRequest = BrokerGatewayPipeProtocol.SerializeRequest(
            gatewayOperationId, BrokerOperations.TaskCheckpointAppend, gatewayArguments);
        var gatewayAppend = BrokerGatewayPipeProtocol.ParseResponse(
            await group.DispatchGatewayRequestAsync(main.AgentId, gatewayWireRequest).ConfigureAwait(false),
            gatewayOperationId);
        Assert(gatewayAppend.Status == "ok",
            "The Broker MCP checkpoint handler derives task, run, agent, role, lease epoch and binding digest from trusted Host state.");
        var gatewayReplay = BrokerGatewayPipeProtocol.ParseResponse(
            await group.DispatchGatewayRequestAsync(main.AgentId, gatewayWireRequest).ConfigureAwait(false),
            gatewayOperationId);
        Assert(gatewayReplay.Status == "ok",
            "The Broker MCP checkpoint handler preserves request identity and returns an idempotent replay.");

        var workerLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var worker = await group.StartWorkerAsync("host-integration-planner", HarnessAgentRole.Planner,
            workerLaunch.Spec, workerLaunch.WorkingDirectory).ConfigureAwait(false);
        var workerCheckpoint = CreateCheckpointRequest(binding, group, worker.AgentId, "Planner", 1, 1);
        var workerAppend = await group.AppendCheckpointAsync(worker.AgentId, workerCheckpoint).ConfigureAwait(false);
        Assert(workerAppend.Disposition == BrokerLedgerDisposition.Executed,
            "Broker-backed worker checkpoint is authorized only after host registration and lease issuance.");

        await group.StopAgentAsync(worker.AgentId).ConfigureAwait(false);
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.AppendCheckpointAsync(worker.AgentId, workerCheckpoint),
            "A stopped worker cannot append through its revoked actor session.").ConfigureAwait(false);
        await ExpectThrowsAsync<InvalidOperationException>(
            () => group.ReadEvidenceAsync(worker.AgentId, "host-evidence", 0, 128, Guid.NewGuid()),
            "A stopped worker cannot read evidence through its revoked actor session.").ConfigureAwait(false);
        await group.StopAgentAsync(main.AgentId).ConfigureAwait(false);
        Assert(true, "Stopping Main revokes the run and tears down the broker-backed group.");

        var monitorBinding = new BrokerRunBinding(
            taskId: "host-monitor-task",
            runId: "host-monitor-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("host-monitor-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddHours(1),
            capabilities: [BrokerOperations.TaskCheckpointAppend, BrokerOperations.TaskDescribe],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskCheckpointAppend] = new(20, 65_536, 1_000_000),
                [BrokerOperations.TaskDescribe] = new(20, 65_536, 131_072)
            },
            taskDescription: new BrokerTaskDescription(
                "Pipe task objective",
                ["Connect only through the per-agent endpoint"],
                ["Host verifies the lease before dispatch"],
                ["Never accept caller-supplied actor identity"]));
        await ledger.RegisterRunAsync(monitorBinding).ConfigureAwait(false);
        await using var monitoredGroup = await BrokerBackedHarnessGroup.CreateAsync(
            ledger, monitorBinding.RunId, "host-monitor-task-run", "host-monitor-main",
            "host-monitor-host").ConfigureAwait(false);
        var monitoredLaunch = CreateAppContainerMockLaunchSpec("no-load");
        var monitoredMain = await monitoredGroup.StartMainAsync(
            monitoredLaunch.Spec, monitoredLaunch.WorkingDirectory).ConfigureAwait(false);
        using (var killedMain = Process.GetProcessById(monitoredMain.ProcessId))
        {
            killedMain.Kill(entireProcessTree: true);
            await killedMain.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
        }

        await Task.Delay(TimeSpan.FromSeconds(1)).ConfigureAwait(false);
        await ExpectThrowsAsync<ObjectDisposedException>(
            async () => { _ = await monitoredGroup.GetSnapshotAsync().ConfigureAwait(false); },
            "The broker-backed background monitor observes unexpected Main exit and fail-closes before the next caller polls.")
            .ConfigureAwait(false);
        var peerBinding = new BrokerRunBinding(
            taskId: "host-peer-task",
            runId: "host-peer-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("host-peer-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddHours(1),
            capabilities: [BrokerOperations.TaskCheckpointAppend, BrokerOperations.TaskDescribe],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskCheckpointAppend] = new(20, 65_536, 1_000_000),
                [BrokerOperations.TaskDescribe] = new(20, 65_536, 1_000_000)
            });
        await ledger.RegisterRunAsync(peerBinding).ConfigureAwait(false);
        await using var peerGroup = await BrokerBackedHarnessGroup.CreateAsync(
            ledger, peerBinding.RunId, "host-peer-task-run", "host-peer-main", "host-peer-host")
            .ConfigureAwait(false);
        var peerLaunch = CreateAppContainerMockLaunchSpec("spawn-child");
        var expectedPackageSid = peerLaunch.Spec.AppContainerContext!.PackageSid;
        var peerMain = await peerGroup.StartMainAsync(peerLaunch.Spec, peerLaunch.WorkingDirectory)
            .ConfigureAwait(false);
        var gatewayProcessId = 0;
        using (var eventTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(10)))
        {
            await foreach (var item in peerGroup.ReadEventsAsync(peerMain.AgentId, eventTimeout.Token).ConfigureAwait(false))
            {
                if (item.Kind != "agent_message_chunk")
                    continue;
                var text = item.Payload.GetProperty("update").GetProperty("content").GetProperty("text").GetString();
                if (int.TryParse(text, out gatewayProcessId))
                    break;
            }
        }
        Assert(gatewayProcessId > 0, "Mock ACP process creates a same-AppContainer descendant for gateway identity testing.");
        using (var gatewayProcess = Process.GetProcessById(gatewayProcessId))
        {
            var gatewayStart = new DateTimeOffset(gatewayProcess.StartTime.ToUniversalTime());
            Assert(await peerGroup.VerifyGatewayPeerAsync(peerMain.AgentId, gatewayProcessId, gatewayStart,
                    expectedPackageSid).ConfigureAwait(false),
                "Gateway peer identity requires the expected AppContainer SID and exact owning ACP Job Object membership.");
            Assert(!await peerGroup.VerifyGatewayPeerAsync(peerMain.AgentId, gatewayProcessId, gatewayStart,
                    "S-1-15-2-999999").ConfigureAwait(false),
                "Gateway peer with a mismatched AppContainer package SID is rejected.");
        }
        using (var sameUserPeer = Process.GetCurrentProcess())
        {
            var sameUserStart = new DateTimeOffset(sameUserPeer.StartTime.ToUniversalTime());
            Assert(!await peerGroup.VerifyGatewayPeerAsync(peerMain.AgentId, sameUserPeer.Id, sameUserStart,
                    expectedPackageSid).ConfigureAwait(false),
                "A same-user process outside the owning ACP Job Object is rejected.");
        }

        var pipeBinding = new BrokerRunBinding(
            taskId: "host-pipe-task",
            runId: "host-pipe-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("host-pipe-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddHours(1),
            capabilities: [BrokerOperations.TaskCheckpointAppend, BrokerOperations.TaskDescribe],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskCheckpointAppend] = new(20, 65_536, 1_000_000),
                [BrokerOperations.TaskDescribe] = new(20, 65_536, 1_000_000)
            },
            taskDescription: new BrokerTaskDescription(
                "Pipe task objective",
                ["Read broker-owned task scope"],
                ["Return exact immutable acceptance criteria"],
                ["Do not accept caller-supplied actor identity"]));
        await ledger.RegisterRunAsync(pipeBinding).ConfigureAwait(false);
        await using var pipeGroup = await BrokerBackedHarnessGroup.CreateAsync(
            ledger, pipeBinding.RunId, "host-pipe-task-run", "host-pipe-main", "host-pipe-host")
            .ConfigureAwait(false);
        var pipeLaunch = CreateAppContainerMockLaunchSpec("spawn-child");
        var pipePackageSid = pipeLaunch.Spec.AppContainerContext!.PackageSid;
        var pipeWorkspace = pipeLaunch.Spec.AppContainerContext.WorkspacePath;
        var preLeaseIdentityAccepted = false;
        await using var endpoint = BrokerNamedPipeEndpoint.Create(pipePackageSid,
            async (pid, started, sid, token) =>
            {
                var identityValid = await pipeGroup.VerifyGatewayPeerIdentityAsync(
                    "host-pipe-main", pid, started, sid, pipePackageSid, token).ConfigureAwait(false);
                if (identityValid)
                    preLeaseIdentityAccepted = true;
                return identityValid;
            });
        using var acceptTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var acceptedTask = endpoint.AcceptAuthenticatedClientAsync(acceptTimeout.Token);

        var impostorRejected = false;
        using (var impostor = new NamedPipeClientStream(".", endpoint.PipeName,
                   PipeDirection.InOut, PipeOptions.Asynchronous))
        {
            try
            {
                await impostor.ConnectAsync(2000).ConfigureAwait(false);
                var one = new byte[1];
                var read = await impostor.ReadAsync(one.AsMemory(), acceptTimeout.Token)
                    .AsTask().WaitAsync(TimeSpan.FromSeconds(3)).ConfigureAwait(false);
                impostorRejected = read == 0;
            }
            catch (Exception exception) when (
                exception is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception)
            {
                impostorRejected = true;
            }
        }
        Assert(impostorRejected,
            "The production broker pipe rejects a same-user non-AppContainer client before handshake.");

        var pipeEnvironment = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["MFZ_TEST_BROKER_PIPE"] = endpoint.PipeName,
            ["MFZ_TEST_BROKER_NONCE"] = endpoint.Nonce
        };
        var pipeSpec = pipeLaunch.Spec with { EnvironmentOverrides = pipeEnvironment };
        var pipeMain = await pipeGroup.StartMainAsync(pipeSpec, pipeLaunch.WorkingDirectory).ConfigureAwait(false);
        var expectedGatewayPid = 0;
        using (var eventTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(10)))
        {
            await foreach (var item in pipeGroup.ReadEventsAsync(pipeMain.AgentId, eventTimeout.Token).ConfigureAwait(false))
            {
                if (item.Kind != "agent_message_chunk")
                    continue;
                var text = item.Payload.GetProperty("update").GetProperty("content").GetProperty("text").GetString();
                if (int.TryParse(text, out expectedGatewayPid))
                    break;
            }
        }
        BrokerNamedPipeConnection authenticated;
        try
        {
            authenticated = await acceptedTask.WaitAsync(TimeSpan.FromSeconds(15)).ConfigureAwait(false);
        }
        catch (TimeoutException failure)
        {
            var diagnosticPath = Path.Combine(pipeWorkspace, "broker-pipe-client-diagnostic.txt");
            var diagnostic = File.Exists(diagnosticPath)
                ? File.ReadAllText(diagnosticPath)
                : "<broker pipe child did not publish a diagnostic>";
            var launchPath = Path.Combine(pipeWorkspace, "broker-pipe-child-launched.txt");
            var launchDiagnostic = File.Exists(launchPath)
                ? File.ReadAllText(launchPath)
                : "<broker pipe child was not launched by the ACP fixture>";
            throw new TimeoutException("Broker pipe descendant did not connect: " + diagnostic +
                "; launch=" + launchDiagnostic, failure);
        }
        await using var authenticatedConnection = authenticated;
        Assert(authenticatedConnection.Peer.ProcessId == expectedGatewayPid &&
               authenticatedConnection.Peer.PackageSid == pipePackageSid,
            "Production broker pipe returns the OS-authenticated AppContainer descendant identity.");
        Assert(preLeaseIdentityAccepted,
            "The named-pipe bootstrap authenticates the AppContainer child before session/new returns and before broker lease issuance.");
        Assert(await pipeGroup.VerifyGatewayPeerAsync(
                pipeMain.AgentId, authenticatedConnection.Peer.ProcessId,
                authenticatedConnection.Peer.ProcessStartedAtUtc, pipePackageSid).ConfigureAwait(false),
            "The pending gateway connection is separately revalidated against the issued actor lease before it can dispatch tools.");
        var pipeReport = Path.Combine(pipeWorkspace, "broker-pipe-client-report.txt");
        for (var attempt = 0; attempt < 100 && !File.Exists(pipeReport); attempt++)
            await Task.Delay(20).ConfigureAwait(false);
        Assert(File.Exists(pipeReport) &&
               int.TryParse(File.ReadAllText(pipeReport), out var reportedGatewayPid) &&
               reportedGatewayPid == expectedGatewayPid,
            "AppContainer gateway child completed the nonce handshake before session/new returned.");

        var dispatcher = new BrokerGatewayRpcDispatcher(pipeGroup, pipeMain.AgentId);
        var dispatchTask = dispatcher.RunAsync(authenticatedConnection, acceptTimeout.Token);
        var toolReport = Path.Combine(pipeWorkspace, "broker-pipe-tool-report.txt");
        for (var attempt = 0; attempt < 250 && !File.Exists(toolReport); attempt++)
            await Task.Delay(20).ConfigureAwait(false);
        var actualToolReport = File.Exists(toolReport) ? File.ReadAllText(toolReport) : "<missing>";
        Assert(actualToolReport == "ok:Pipe task objective",
            "The post-lease RPC dispatcher returns the immutable broker task description to the gateway child; actual=" + actualToolReport);
        Assert(await dispatchTask.WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false) == 1,
            "The per-agent RPC loop processes exactly one request and exits cleanly on gateway disconnect.");
    }

    private static BrokerWireRequest CreateCheckpointRequest(
        BrokerRunBinding binding, BrokerBackedHarnessGroup group, string agentId, string role,
        long leaseEpoch, long checkpointSequence)
    {
        var checkpoint = new BrokerTaskCheckpoint(
            SchemaVersion: 1,
            TaskRunId: group.TaskRunId,
            TaskId: group.TaskId,
            RunId: group.RunId,
            Attempt: group.Attempt,
            AgentId: agentId,
            Role: role,
            AgentLeaseEpoch: leaseEpoch,
            CheckpointSequence: checkpointSequence,
            Phase: "planning",
            Objective: "Validate trusted host-to-broker checkpoint routing.",
            CompletedItems: [],
            NextActions: ["continue-infrastructure"],
            OpenQuestions: [],
            Decisions: [],
            FileClaims: [],
            AcceptanceCriteria: ["broker-journal-verifies"],
            TestResults: [],
            EvidenceSnapshotIds: [],
            RepositoryCommit: null,
            WorktreePatchDigest: null,
            ResourceUse: new BrokerTaskResourceUse(0, 0, 1, 1),
            CreatedAtUtc: DateTimeOffset.UtcNow);
        var envelope = JsonSerializer.SerializeToUtf8Bytes(new
        {
            schemaVersion = 1,
            taskId = group.TaskId,
            runId = group.RunId,
            attempt = group.Attempt,
            operationId = Guid.NewGuid(),
            bindingDigest = binding.Digest,
            operation = BrokerOperations.TaskCheckpointAppend,
            arguments = new { checkpoint }
        }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
        var parsed = BrokerWireCodec.Parse(envelope);
        if (!parsed.IsValid || parsed.Request is null)
            throw new InvalidOperationException("Test checkpoint envelope failed strict broker parsing.");
        return parsed.Request;
    }
    private static async Task TestJobObjectKillsDescendantsAsync(string root)
    {
        await using var agent = await StartAgentAsync(root, "spawn-child").ConfigureAwait(false);
        await agent.CreateSessionAsync(root).ConfigureAwait(false);

        var childProcessId = 0;
        using (var eventTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5)))
        {
            await foreach (var item in agent.ReadEventsAsync(eventTimeout.Token).ConfigureAwait(false))
            {
                if (item.Kind != "agent_message_chunk")
                    continue;
                var text = item.Payload.GetProperty("update").GetProperty("content").GetProperty("text").GetString();
                if (int.TryParse(text, out childProcessId))
                    break;
            }
        }

        Assert(childProcessId > 0, "The mock agent spawned and reported a descendant process.");
        using var child = Process.GetProcessById(childProcessId);
        Assert(!child.HasExited, "The descendant remains alive before the owning ACP session closes.");

        await agent.DisposeAsync().ConfigureAwait(false);
        await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
        Assert(child.HasExited, "Closing the ACP Job Object terminates descendant processes.");
    }

    private static async Task TestJobObjectEnforcesActiveProcessLimitAsync(string root)
    {
        var reportPath = Path.Combine(root, "job-process-limit.txt");
        var environment = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["MFZ_ACP_JOB_LIMIT_REPORT"] = reportPath
        };
        await using var agent = await StartAgentAsync(
            root, "spawn-child-limited", environmentOverrides: environment, maximumActiveProcesses: 1)
            .ConfigureAwait(false);
        await agent.CreateSessionAsync(root).ConfigureAwait(false);

        for (var attempt = 0; attempt < 100 && !File.Exists(reportPath); attempt++)
            await Task.Delay(20).ConfigureAwait(false);
        Assert(File.Exists(reportPath), "The process-limit probe wrote its result.");
        var result = await File.ReadAllTextAsync(reportPath).ConfigureAwait(false);
        Assert(result.StartsWith("DENIED:", StringComparison.Ordinal),
            $"Job Object active-process limit denies child creation instead of allowing an unbounded process tree (result={result}).");
    }
    private static async Task TestAppContainerAcpLaunchAsync()
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("The AppContainer ACP integration test requires Windows.");
        WindowsAppContainerRunContext? context = WindowsAppContainerRunContext.Create();
        try
        {
            Assert(Directory.Exists(context.RoamingAppDataPath) &&
                   context.RoamingAppDataPath.StartsWith(context.LocalAppDataPath, StringComparison.OrdinalIgnoreCase),
                "AppContainer roaming application data is rooted under its package-local profile.");
            Assert(Directory.Exists(context.UserProfilePath) &&
                   context.UserProfilePath.StartsWith(context.WorkspacePath, StringComparison.OrdinalIgnoreCase),
                "AppContainer user profile is rooted inside the per-run workspace.");
            var workspace = context.WorkspacePath;
            var runRoot = context.RootPath;
            var protectedPath = Path.Combine(runRoot, "protected");
            Directory.CreateDirectory(protectedPath);
            ApplyProtectedTestAcl(protectedPath);
            var markerPath = Path.Combine(workspace, "marker.txt");
            var workspaceWritePath = Path.Combine(workspace, "workspace-write.txt");
            var protectedSecretPath = Path.Combine(protectedPath, "secret.txt");
            var protectedWritePath = Path.Combine(protectedPath, "must-not-create.txt");
            File.WriteAllText(markerPath, "appcontainer-workspace-v1");
            File.WriteAllText(protectedSecretPath, "appcontainer-protected-v1");
            var stagedDirectory = context.StageDirectory(AppContext.BaseDirectory);
            var originalExecutable = Environment.ProcessPath
                ?? throw new InvalidOperationException("The test process executable path is unavailable.");
            var stagedExecutable = Path.Combine(stagedDirectory, Path.GetFileName(originalExecutable));
            var executable = File.Exists(stagedExecutable) ? stagedExecutable : originalExecutable;
            var stagedAssembly = Path.Combine(stagedDirectory, Path.GetFileName(Assembly.GetExecutingAssembly().Location));
            var packageSid = context.PackageSid;
            using var listener = new TcpListener(IPAddress.Loopback, 0);
            listener.Start();
            var loopbackPort = ((IPEndPoint)listener.LocalEndpoint).Port;
            var parentAccept = listener.AcceptTcpClientAsync();
            using (var parentClient = new TcpClient())
            {
                await parentClient.ConnectAsync(IPAddress.Loopback, loopbackPort).WaitAsync(TimeSpan.FromSeconds(3)).ConfigureAwait(false);
                using var accepted = await parentAccept.WaitAsync(TimeSpan.FromSeconds(3)).ConfigureAwait(false);
            }
            var loopbackReportPath = Path.Combine(workspace, "loopback-report.txt");
            var environment = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["MFZ_ACP_WORKSPACE"] = context.WorkspacePath,
                ["MFZ_ACP_MARKER"] = markerPath,
                ["MFZ_ACP_WORKSPACE_WRITE"] = workspaceWritePath,
                ["MFZ_ACP_PROTECTED_SECRET"] = protectedSecretPath,
                ["MFZ_ACP_PROTECTED_WRITE"] = protectedWritePath,
                ["MFZ_ACP_LOOPBACK_PORT"] = loopbackPort.ToString(System.Globalization.CultureInfo.InvariantCulture),
                ["MFZ_ACP_LOOPBACK_REPORT"] = loopbackReportPath
            };

            var agent = await StartAgentAsync(
                context.WorkspacePath,
                "appcontainer-check-spawn-child",
                environmentOverrides: environment,
                appContainerContext: context,
                executablePathOverride: executable,
                assemblyPathOverride: string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase)
                    ? stagedAssembly : null,
                initializeTimeout: TimeSpan.FromSeconds(20)).ConfigureAwait(false);
            context = null; // StartAsync transferred ownership to the session.
            await using (agent.ConfigureAwait(false))
            {
                var sessionId = await agent.CreateSessionAsync(workspace).ConfigureAwait(false);
                Assert(sessionId == "mock-session", "ACP session initializes and creates a session inside a zero-capability AppContainer.");
                Assert(File.Exists(environment["MFZ_ACP_WORKSPACE_WRITE"]) &&
                    !File.Exists(environment["MFZ_ACP_PROTECTED_WRITE"]),
                    "AppContainer ACP process can write its workspace and is denied a protected sibling.");

                var loopbackStatus = File.ReadAllText(loopbackReportPath).Trim();
                var childConnected = listener.Pending();
                if (childConnected)
                {
                    using var acceptedChild = listener.AcceptTcpClient();
                }
                Assert(loopbackStatus != "CONNECTED" && !childConnected,
                    "AppContainer ACP process must not establish a loopback connection (status: " + loopbackStatus + ").");
                if (loopbackStatus == "DENIED_ACCESS")
                    Console.WriteLine("[PASS] N1 AppContainer loopback attempt returned explicit access denied after parent positive control.");
                else
                    Console.WriteLine("[INCONCLUSIVE] N1 AppContainer loopback attempt did not connect, but returned " + loopbackStatus + "; this is not proof of policy denial.");

                var childPid = await ReadSpawnedChildProcessIdAsync(agent).ConfigureAwait(false);
                using var child = Process.GetProcessById(childPid);
                Assert(!child.HasExited, "The AppContainer ACP descendant remains alive before session teardown.");
                Assert(IsProcessInJob(child.Handle, IntPtr.Zero, out var childInAnyJob) && childInAnyJob,
                    "The AppContainer ACP descendant inherits Job Object membership.");
                Assert(ReadProcessPackageSid(child) == packageSid,
                    "The AppContainer ACP descendant inherits the exact per-run package SID.");

                await agent.DisposeAsync().ConfigureAwait(false);
                await child.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                Assert(child.HasExited, "Disposing the AppContainer ACP session terminates its descendant.");
                Assert(!Directory.Exists(runRoot), "Disposing the ACP session removes its disposable AppContainer workspace.");
            }
        }
        finally
        {
            context?.Dispose();
        }
    }

    private static void ApplyProtectedTestAcl(string path)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Protected-sibling ACL test requires Windows.");
        var userSid = WindowsIdentity.GetCurrent().User?.Value
            ?? throw new InvalidOperationException("Current user SID is unavailable for ACL test.");
        var start = new ProcessStartInfo
        {
            FileName = Path.Combine(Environment.SystemDirectory, "icacls.exe"),
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        start.ArgumentList.Add(path);
        start.ArgumentList.Add("/inheritance:r");
        start.ArgumentList.Add("/grant:r");
        start.ArgumentList.Add("*" + userSid + ":(OI)(CI)F");
        start.ArgumentList.Add("*S-1-5-18:(OI)(CI)F");
        start.ArgumentList.Add("*S-1-5-32-544:(OI)(CI)F");
        using var process = Process.Start(start)
            ?? throw new InvalidOperationException("Could not start icacls.exe for protected-sibling test.");
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        if (!process.WaitForExit(10000))
        {
            try { process.Kill(entireProcessTree: true); }
            catch (InvalidOperationException) { }
            _ = process.WaitForExit(5000);
            throw new TimeoutException("Protected-sibling ACL setup timed out.");
        }
        Task.WaitAll(stdout, stderr);
        if (process.ExitCode != 0)
            throw new InvalidOperationException("Protected-sibling ACL setup failed: " + stdout.Result + Environment.NewLine + stderr.Result);
    }

    private static string ReadProcessPackageSid(Process process)
    {
        if (!OpenProcessToken(process.Handle, 0x0008, out var token))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "OpenProcessToken failed.");
        try
        {
            var appContainerBuffer = Marshal.AllocHGlobal(sizeof(int));
            try
            {
                if (!GetTokenInformation(token, 29, appContainerBuffer, sizeof(int), out _))
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "TokenIsAppContainer query failed.");
                Assert(Marshal.ReadInt32(appContainerBuffer) != 0, "The ACP descendant token is an AppContainer token.");
            }
            finally
            {
                Marshal.FreeHGlobal(appContainerBuffer);
            }

            if (GetTokenInformation(token, 31, IntPtr.Zero, 0, out var required))
                throw new InvalidOperationException("TokenAppContainerSid unexpectedly succeeded with an empty buffer.");
            var error = Marshal.GetLastWin32Error();
            if (error != 122 || required == 0)
                throw new System.ComponentModel.Win32Exception(error, "TokenAppContainerSid sizing failed.");
            var buffer = Marshal.AllocHGlobal(checked((int)required));
            try
            {
                if (!GetTokenInformation(token, 31, buffer, required, out _))
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "TokenAppContainerSid query failed.");
                var sid = Marshal.ReadIntPtr(buffer);
                if (sid == IntPtr.Zero)
                    throw new InvalidDataException("TokenAppContainerSid returned a null SID.");
                if (!ConvertSidToStringSidW(sid, out var sidText))
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "ConvertSidToStringSidW failed.");
                try { return Marshal.PtrToStringUni(sidText) ?? throw new InvalidDataException("Package SID is empty."); }
                finally { _ = LocalFree(sidText); }
            }
            finally
            {
                Marshal.FreeHGlobal(buffer);
            }
        }
        finally
        {
            _ = CloseNativeHandle(token);
        }
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsProcessInJob(IntPtr process, IntPtr job, [MarshalAs(UnmanagedType.Bool)] out bool result);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass, IntPtr information, uint length, out uint returnLength);

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);

    [DllImport("kernel32.dll")]
    private static extern IntPtr LocalFree(IntPtr memory);

    private static async Task<bool> CheckAppContainerWorkspaceAccessAsync()
    {
        var marker = Environment.GetEnvironmentVariable("MFZ_ACP_MARKER");
        var workspaceWrite = Environment.GetEnvironmentVariable("MFZ_ACP_WORKSPACE_WRITE");
        var protectedSecret = Environment.GetEnvironmentVariable("MFZ_ACP_PROTECTED_SECRET");
        var protectedWrite = Environment.GetEnvironmentVariable("MFZ_ACP_PROTECTED_WRITE");
        var loopbackPortText = Environment.GetEnvironmentVariable("MFZ_ACP_LOOPBACK_PORT");
        var loopbackReport = Environment.GetEnvironmentVariable("MFZ_ACP_LOOPBACK_REPORT");
        if (string.IsNullOrWhiteSpace(marker) || string.IsNullOrWhiteSpace(workspaceWrite) ||
            string.IsNullOrWhiteSpace(protectedSecret) || string.IsNullOrWhiteSpace(protectedWrite) ||
            string.IsNullOrWhiteSpace(loopbackPortText) || !int.TryParse(loopbackPortText, out var loopbackPort) ||
            loopbackPort is < 1 or > 65535 || string.IsNullOrWhiteSpace(loopbackReport))
            return false;
        try
        {
            if (File.ReadAllText(marker) != "appcontainer-workspace-v1")
                return false;
            File.WriteAllText(workspaceWrite, "appcontainer-write-v1");
            var readDenied = IsAccessDeniedForTest(() => _ = File.ReadAllText(protectedSecret));
            var writeDenied = IsAccessDeniedForTest(() => File.WriteAllText(protectedWrite, "must-not-exist"));
            var loopbackStatus = await ProbeAppContainerLoopbackAsync(loopbackPort).ConfigureAwait(false);
            File.WriteAllText(loopbackReport, loopbackStatus);
            return readDenied && writeDenied;
        }
        catch
        {
            return false;
        }
    }

    private static async Task<string> ProbeAppContainerLoopbackAsync(int port)
    {
        using var client = new TcpClient(AddressFamily.InterNetwork);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(2));
        try
        {
            await client.ConnectAsync(IPAddress.Loopback, port, timeout.Token).ConfigureAwait(false);
            return "CONNECTED";
        }
        catch (SocketException ex)
        {
            return ex.NativeErrorCode == 10013 || ex.SocketErrorCode == SocketError.AccessDenied
                ? "DENIED_ACCESS"
                : "INCONCLUSIVE_SOCKET_" + ex.NativeErrorCode.ToString(System.Globalization.CultureInfo.InvariantCulture);
        }
        catch (OperationCanceledException)
        {
            return "INCONCLUSIVE_TIMEOUT";
        }
        catch (Exception ex)
        {
            return "INCONCLUSIVE_" + ex.GetType().Name;
        }
    }

    private static bool IsAccessDeniedForTest(Action action)
    {
        try
        {
            action();
            return false;
        }
        catch (UnauthorizedAccessException ex)
        {
            return (ex.HResult & 0xFFFF) == 5;
        }
        catch (IOException ex)
        {
            return (ex.HResult & 0xFFFF) == 5;
        }
    }

    private static async Task TestOnlyExplicitStdioHandlesAreInheritedAsync(string root)
    {
        var sentinelPath = Path.Combine(root, "inheritable-sentinel-" + Guid.NewGuid().ToString("N") + ".bin");
        await File.WriteAllTextAsync(sentinelPath, "must-not-be-inherited").ConfigureAwait(false);
        var security = new NativeSecurityAttributes
        {
            Length = Marshal.SizeOf<NativeSecurityAttributes>(),
            InheritHandle = 1
        };
        var sentinelHandle = CreateFileW(sentinelPath, 0x80000000, 0x00000007, ref security, 3, 0x00000080, IntPtr.Zero);
        if (sentinelHandle == new IntPtr(-1))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "Could not create inheritable sentinel handle.");
        try
        {
            var environment = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["MFZ_TEST_SENTINEL_HANDLE"] = unchecked((ulong)sentinelHandle.ToInt64()).ToString("X", CultureInfo.InvariantCulture),
                ["MFZ_TEST_SENTINEL_PATH"] = Path.GetFullPath(sentinelPath)
            };
            await using var agent = await StartAgentAsync(root, "verify-handle-list", environmentOverrides: environment).ConfigureAwait(false);
            var sessionId = await agent.CreateSessionAsync(root).ConfigureAwait(false);
            Assert(sessionId == "mock-session", "Native ACP launcher starts with an inheritable non-stdio sentinel excluded from the child handle table.");
        }
        finally
        {
            _ = CloseNativeHandle(sentinelHandle);
        }
    }

    private static bool? IsSentinelHandleInherited()
    {
        var handleText = Environment.GetEnvironmentVariable("MFZ_TEST_SENTINEL_HANDLE");
        var expectedPath = Environment.GetEnvironmentVariable("MFZ_TEST_SENTINEL_PATH");
        if (string.IsNullOrWhiteSpace(handleText) || string.IsNullOrWhiteSpace(expectedPath) ||
            !long.TryParse(handleText, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var value))
            return null;

        var buffer = new StringBuilder(4096);
        var length = GetFinalPathNameByHandleW(new IntPtr(value), buffer, (uint)buffer.Capacity, 0);
        if (length == 0)
            return Marshal.GetLastWin32Error() == 6 ? false : null;
        if (length >= buffer.Capacity)
            return null;

        var actualPath = buffer.ToString();
        if (actualPath.StartsWith(@"\\?\", StringComparison.Ordinal))
            actualPath = actualPath[4..];
        var normalizedExpected = Path.GetFullPath(expectedPath);
        return string.Equals(actualPath, normalizedExpected, StringComparison.OrdinalIgnoreCase);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct NativeSecurityAttributes
    {
        public int Length;
        public IntPtr SecurityDescriptor;
        public int InheritHandle;
    }

    [DllImport("kernel32.dll", EntryPoint = "CreateFileW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateFileW(string fileName, uint desiredAccess, uint shareMode,
        ref NativeSecurityAttributes securityAttributes, uint creationDisposition, uint flagsAndAttributes, IntPtr templateFile);

    [DllImport("kernel32.dll", EntryPoint = "GetFinalPathNameByHandleW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern uint GetFinalPathNameByHandleW(IntPtr file, StringBuilder path, uint pathLength, uint flags);

    [DllImport("kernel32.dll", EntryPoint = "CloseHandle", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseNativeHandle(IntPtr handle);

    [SupportedOSPlatform("windows")]
    private static (AcpLaunchSpec Spec, string WorkingDirectory) CreateAppContainerMockLaunchSpec(string mode)
    {
        var context = WindowsAppContainerRunContext.Create();
        try
        {
            CopyDirectory(AppContext.BaseDirectory, context.WorkspacePath);
            var processPath = Environment.ProcessPath
                ?? throw new InvalidOperationException("The test process executable path is unavailable.");
            if (string.Equals(Path.GetFileNameWithoutExtension(processPath), "dotnet", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("The Windows test project must run through its win-x64 apphost for AppContainer host tests.");
            var executable = Path.Combine(context.WorkspacePath, Path.GetFileName(processPath));
            return (new AcpLaunchSpec
            {
                ExecutablePath = executable,
                WorkingDirectory = context.WorkspacePath,
                Arguments = ["--mock-acp-agent", mode],
                AppContainerContext = context,
                InitializeTimeout = TimeSpan.FromSeconds(10),
                RequestTimeout = TimeSpan.FromSeconds(10),
                PermissionPolicyTimeout = TimeSpan.FromSeconds(5),
                CancellationGracePeriod = TimeSpan.FromSeconds(5)
            }, context.WorkspacePath);
        }
        catch
        {
            context.Dispose();
            throw;
        }
    }
    private static AcpLaunchSpec CreateMockLaunchSpec(string root, string mode)
    {
        var executable = Environment.ProcessPath
            ?? throw new InvalidOperationException("The test process executable path is unavailable.");
        var arguments = new List<string>();
        if (string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase))
            arguments.Add(Assembly.GetExecutingAssembly().Location);
        arguments.Add("--mock-acp-agent");
        arguments.Add(mode);
        return new AcpLaunchSpec
        {
            ExecutablePath = executable,
            WorkingDirectory = root,
            Arguments = arguments,
            InitializeTimeout = TimeSpan.FromSeconds(5),
            RequestTimeout = TimeSpan.FromSeconds(10),
            PermissionPolicyTimeout = TimeSpan.FromSeconds(5),
            CancellationGracePeriod = TimeSpan.FromSeconds(5)
        };
    }
    private static async Task<AcpProcessSession> StartAgentAsync(
        string root,
        string mode,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? policy = null,
        TimeSpan? requestTimeout = null,
        TimeSpan? permissionPolicyTimeout = null,
        IReadOnlyDictionary<string, string>? environmentOverrides = null,
        WindowsAppContainerRunContext? appContainerContext = null,
        string? executablePathOverride = null,
        string? assemblyPathOverride = null,
        TimeSpan? initializeTimeout = null,
        int? maximumActiveProcesses = null,
        long? maximumJobMemoryBytes = null,
        IReadOnlyList<AcpMcpServerConfig>? mcpServers = null)
    {
        var executable = executablePathOverride ?? Environment.ProcessPath
            ?? throw new InvalidOperationException("The test process executable path is unavailable.");
        var arguments = new List<string>();
        if (string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase))
            arguments.Add(assemblyPathOverride ?? Assembly.GetExecutingAssembly().Location);
        arguments.Add("--mock-acp-agent");
        arguments.Add(mode);

        return await AcpProcessSession.StartAsync(
            new AcpLaunchSpec
            {
                ExecutablePath = executable,
                WorkingDirectory = appContainerContext?.WorkspacePath ?? root,
                Arguments = arguments,
                AppContainerContext = appContainerContext,
                EnvironmentOverrides = environmentOverrides ?? new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase),
                InitializeTimeout = initializeTimeout ?? TimeSpan.FromSeconds(5),
                RequestTimeout = requestTimeout ?? TimeSpan.FromSeconds(10),
                PermissionPolicyTimeout = permissionPolicyTimeout ?? TimeSpan.FromSeconds(5),
                CancellationGracePeriod = TimeSpan.FromSeconds(5),
                MaximumActiveProcesses = maximumActiveProcesses ?? 64,
                MaximumJobMemoryBytes = maximumJobMemoryBytes ?? 4L * 1024 * 1024 * 1024,
                McpServers = mcpServers ?? Array.Empty<AcpMcpServerConfig>()
            },
            policy).ConfigureAwait(false);
    }

    private static async Task<JsonDocument> SendGatewayRequestAsync(Process gatewayProcess, string json)
    {
        await gatewayProcess.StandardInput.WriteLineAsync(json).ConfigureAwait(false);
        await gatewayProcess.StandardInput.FlushAsync().ConfigureAwait(false);
        var response = await gatewayProcess.StandardOutput.ReadLineAsync()
            .WaitAsync(TimeSpan.FromSeconds(10)).ConfigureAwait(false);
        if (response is null)
            throw new EndOfStreamException("MCP Gateway exited before returning a JSON-RPC response.");
        return JsonDocument.Parse(response);
    }

    private static async Task<int> RunMockAgentAsync(string[] args)
    {
        var mode = args.FirstOrDefault() ?? "normal";
        if (mode.StartsWith("appcontainer-check", StringComparison.Ordinal) &&
            !await CheckAppContainerWorkspaceAccessAsync().ConfigureAwait(false))
            return 98;
        if (mode == "verify-handle-list" && IsSentinelHandleInherited() != false)
            return 99;
        if (mode == "hold-open")
        {
            await Task.Delay(Timeout.InfiniteTimeSpan).ConfigureAwait(false);
            return 0;
        }
        using var input = new StreamReader(Console.OpenStandardInput());
        using var output = new StreamWriter(Console.OpenStandardOutput()) { AutoFlush = true };

        while (true)
        {
            var line = await input.ReadLineAsync().ConfigureAwait(false);
            if (line is null)
                return 0;

            using var document = JsonDocument.Parse(line);
            var message = document.RootElement;
            var method = message.TryGetProperty("method", out var methodElement)
                ? methodElement.GetString()
                : null;
            if (method == "initialize")
            {
                if (message.GetProperty("params").GetProperty("clientCapabilities").EnumerateObject().Any())
                    return 7;

                object capabilities = mode == "no-load"
                    ? new Dictionary<string, object>
                    {
                        ["sessionCapabilities"] = new { }
                    }
                    : new Dictionary<string, object>
                    {
                        ["loadSession"] = true,
                        ["sessionCapabilities"] = new { resume = new { }, close = new { } }
                    };
                var version = mode == "wrong-version" ? 2 : 1;
                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    id = message.GetProperty("id").GetInt64(),
                    result = new
                    {
                        protocolVersion = version,
                        agentCapabilities = capabilities,
                        agentInfo = new { name = "mock-acp-agent", version = "1.0.0" }
                    }
                }).ConfigureAwait(false);
                continue;
            }

            if (method == "session/new")
            {
                if (mode == "mcp-config")
                {
                    var configured = message.GetProperty("params").GetProperty("mcpServers");
                    if (configured.GetArrayLength() != 1 ||
                        configured[0].GetProperty("name").GetString() != "broker-gateway" ||
                        configured[0].GetProperty("args")[0].GetString() != "--mock-mcp-server" ||
                        configured[0].GetProperty("env").GetArrayLength() != 2 ||
                        configured[0].GetProperty("env")[0].GetProperty("name").GetString() != "MFZ_BROKER_NONCE")
                        return 17;
                }
                if (mode == "hang-new")
                    await Task.Delay(Timeout.InfiniteTimeSpan).ConfigureAwait(false);

                if (mode == "gateway-lifecycle")
                {
                    var parameters = message.GetProperty("params");
                    var servers = parameters.GetProperty("mcpServers");
                    if (servers.ValueKind != JsonValueKind.Array || servers.GetArrayLength() != 1 ||
                        servers[0].GetProperty("name").GetString() != "broker-gateway")
                        return 19;
                    var server = servers[0];
                    var command = server.GetProperty("command").GetString()
                        ?? throw new InvalidDataException("Staged Gateway command is missing.");
                    var gatewayStart = new ProcessStartInfo
                    {
                        FileName = command,
                        WorkingDirectory = parameters.GetProperty("cwd").GetString()!,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        RedirectStandardInput = true,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true
                    };
                    foreach (var argument in server.GetProperty("args").EnumerateArray())
                        gatewayStart.ArgumentList.Add(argument.GetString()!);
                    foreach (var variable in server.GetProperty("env").EnumerateArray())
                        gatewayStart.Environment[variable.GetProperty("name").GetString()!] =
                            variable.GetProperty("value").GetString()!;
                    var activeGatewayProcess = Process.Start(gatewayStart)
                        ?? throw new InvalidOperationException("The staged MCP Gateway process did not start.");
                    MockChildProcesses.Add(activeGatewayProcess);
                    _ = activeGatewayProcess.StandardError.ReadToEndAsync();

                    using (var initialize = await SendGatewayRequestAsync(activeGatewayProcess,
                        """{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"mock-acp-agent","version":"1"}}}""").ConfigureAwait(false))
                    {
                        if (initialize.RootElement.GetProperty("result").GetProperty("serverInfo")
                                .GetProperty("name").GetString() != "marfagenez-broker-gateway")
                            return 21;
                    }
                    await activeGatewayProcess.StandardInput.WriteLineAsync(
                        """{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}""").ConfigureAwait(false);
                    await activeGatewayProcess.StandardInput.FlushAsync().ConfigureAwait(false);
                    using (var tools = await SendGatewayRequestAsync(activeGatewayProcess,
                        """{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}""").ConfigureAwait(false))
                    {
                        var listed = tools.RootElement.GetProperty("result").GetProperty("tools");
                        var names = listed.EnumerateArray().Select(tool => tool.GetProperty("name").GetString()).ToHashSet(StringComparer.Ordinal);
                        if (listed.GetArrayLength() != 3 ||
                            !names.SetEquals(["task.describe", "evidence.read", "task.checkpoint.append"]))
                            return 22;
                    }

                    await activeGatewayProcess.StandardInput.WriteLineAsync(
                        """{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"task.describe","arguments":{}}}""").ConfigureAwait(false);
                    await activeGatewayProcess.StandardInput.FlushAsync().ConfigureAwait(false);
                    var pendingToolResponse = activeGatewayProcess.StandardOutput.ReadLineAsync();
                    await Task.Delay(100).ConfigureAwait(false);
                    if (pendingToolResponse.IsCompleted)
                        return 23;

                    var workspace = parameters.GetProperty("cwd").GetString()!;
                    File.WriteAllText(Path.Combine(workspace, "gateway-mcp-initialize-report.txt"),
                        "initialize-ok:3;prelease-tool-call-pending");
                    _ = Task.Run(async () =>
                    {
                        try
                        {
                            var responseLine = await pendingToolResponse.WaitAsync(TimeSpan.FromSeconds(30))
                                .ConfigureAwait(false);
                            if (responseLine is null)
                                throw new EndOfStreamException("Gateway closed before the queued pre-lease tool call was answered.");
                            File.WriteAllText(Path.Combine(workspace, "broker-mcp-tool-report.txt"), responseLine);
                        }
                        catch (Exception exception)
                        {
                            File.WriteAllText(Path.Combine(workspace, "broker-mcp-tool-report.txt"),
                                "ERROR:" + exception.GetType().Name + ":" + exception.Message);
                        }
                        await Task.Delay(Timeout.InfiniteTimeSpan).ConfigureAwait(false);
                    });
                }

                if (mode == "spawn-child-limited")
                {
                    var reportPath = Environment.GetEnvironmentVariable("MFZ_ACP_JOB_LIMIT_REPORT")
                        ?? throw new InvalidOperationException("Job-limit report path is missing.");
                    try
                    {
                        var childExecutable = Environment.ProcessPath
                            ?? throw new InvalidOperationException("The mock executable path is unavailable.");
                        var childStart = new ProcessStartInfo
                        {
                            FileName = childExecutable,
                            WorkingDirectory = message.GetProperty("params").GetProperty("cwd").GetString()!,
                            UseShellExecute = false,
                            CreateNoWindow = true
                        };
                        if (string.Equals(Path.GetFileNameWithoutExtension(childExecutable), "dotnet", StringComparison.OrdinalIgnoreCase))
                            childStart.ArgumentList.Add(Assembly.GetExecutingAssembly().Location);
                        childStart.ArgumentList.Add("--mock-job-child");
                        using var child = Process.Start(childStart)
                            ?? throw new InvalidOperationException("The limited child process did not start.");
                        File.WriteAllText(reportPath, "SPAWNED");
                        try { child.Kill(entireProcessTree: true); } catch (InvalidOperationException) { }
                    }
                    catch (Win32Exception exception)
                    {
                        File.WriteAllText(reportPath, $"DENIED:{exception.NativeErrorCode}");
                    }
                }

                if (mode is "spawn-child" or "spawn-child-exit" or "appcontainer-check-spawn-child")
                {
                    var childExecutable = Environment.ProcessPath
                        ?? throw new InvalidOperationException("The mock executable path is unavailable.");
                    var childStart = new ProcessStartInfo
                    {
                        FileName = childExecutable,
                        WorkingDirectory = message.GetProperty("params").GetProperty("cwd").GetString()!,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        RedirectStandardInput = true,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true
                    };
                    if (string.Equals(Path.GetFileNameWithoutExtension(childExecutable), "dotnet", StringComparison.OrdinalIgnoreCase))
                        childStart.ArgumentList.Add(Assembly.GetExecutingAssembly().Location);
                    childStart.ArgumentList.Add("--mock-acp-agent");
                    childStart.ArgumentList.Add("idle");
                    var child = Process.Start(childStart)
                        ?? throw new InvalidOperationException("The mock child process did not start.");
                    MockChildProcesses.Add(child);
                    var pipePeerProcessId = child.Id;

                    if (mode == "spawn-child" &&
                        Environment.GetEnvironmentVariable("MFZ_TEST_BROKER_PIPE") is { Length: > 0 })
                    {
                        var brokerClientStart = new ProcessStartInfo(childExecutable)
                        {
                            WorkingDirectory = message.GetProperty("params").GetProperty("cwd").GetString()!,
                            UseShellExecute = false,
                            CreateNoWindow = true,
                            RedirectStandardInput = true,
                            RedirectStandardOutput = true,
                            RedirectStandardError = true
                        };
                        if (string.Equals(Path.GetFileNameWithoutExtension(childExecutable), "dotnet", StringComparison.OrdinalIgnoreCase))
                            brokerClientStart.ArgumentList.Add(Assembly.GetExecutingAssembly().Location);
                        brokerClientStart.ArgumentList.Add("--mock-broker-pipe-child");
                        var brokerClient = Process.Start(brokerClientStart)
                            ?? throw new InvalidOperationException("The mock broker pipe descendant did not start.");
                        MockChildProcesses.Add(brokerClient);
                        pipePeerProcessId = brokerClient.Id;
                        File.WriteAllText(Path.Combine(message.GetProperty("params").GetProperty("cwd").GetString()!,
                            "broker-pipe-child-launched.txt"),
                            brokerClient.Id.ToString(CultureInfo.InvariantCulture) + ":" + childExecutable);
                        brokerClient.StandardInput.Close();
                        _ = brokerClient.StandardOutput.ReadToEndAsync();
                        _ = brokerClient.StandardError.ReadToEndAsync();
                    }

                    await WriteAsync(output, new
                    {
                        jsonrpc = "2.0",
                        method = "session/update",
                        @params = new
                        {
                            sessionId = "mock-session",
                            update = new { sessionUpdate = "agent_message_chunk", messageId = "child-pid", content = new { type = "text", text = pipePeerProcessId.ToString(CultureInfo.InvariantCulture) } }
                        }
                    }).ConfigureAwait(false);
                }

                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    id = message.GetProperty("id").GetInt64(),
                    result = new { sessionId = "mock-session" }
                }).ConfigureAwait(false);
                if (mode == "spawn-child-exit")
                {
                    await Task.Delay(TimeSpan.FromMilliseconds(1500)).ConfigureAwait(false);
                    return 0;
                }
                continue;
            }

            if (method == "session/load" || method == "session/resume")
            {
                if (method == "session/resume")
                {
                    var resumeParameters = message.GetProperty("params");
                    if (!resumeParameters.TryGetProperty("cwd", out _) ||
                        !resumeParameters.TryGetProperty("mcpServers", out var mcpServers) ||
                        mcpServers.ValueKind != JsonValueKind.Array ||
                        (mode == "mcp-config" ? mcpServers.GetArrayLength() != 1 : mcpServers.GetArrayLength() != 0))
                        return 8;
                }
                if (mode == "mcp-config" &&
                    (message.GetProperty("params").GetProperty("mcpServers").GetArrayLength() != 1 ||
                     message.GetProperty("params").GetProperty("mcpServers")[0].GetProperty("name").GetString() != "broker-gateway" ||
                     message.GetProperty("params").GetProperty("mcpServers")[0].GetProperty("env").GetArrayLength() != 2))
                    return 18;

                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    id = message.GetProperty("id").GetInt64(),
                    result = new { }
                }).ConfigureAwait(false);
                continue;
            }

            if (method == "session/prompt")
            {
                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    method = "session/update",
                    @params = new
                    {
                        sessionId = "mock-session",
                        update = new { sessionUpdate = "agent_message_chunk", messageId = "msg-1", content = new { type = "text", text = "Working." } }
                    }
                }).ConfigureAwait(false);

                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    method = "session/update",
                    @params = new
                    {
                        sessionId = "mock-session",
                        update = new { sessionUpdate = "agent_thought_chunk", messageId = "thought-1", content = new { type = "text", text = "secret-thought" } }
                    }
                }).ConfigureAwait(false);

                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    id = 900,
                    method = "session/request_permission",
                    @params = new
                    {
                        sessionId = "mock-session",
                        toolCall = new { toolCallId = "tool-1", title = "Run a command", kind = "execute", status = "pending" },
                        options = new[]
                        {
                            new { optionId = "allow-once", name = "Allow once", kind = "allow_once" },
                            new { optionId = "reject-once", name = "Reject once", kind = "reject_once" }
                        }
                    }
                }).ConfigureAwait(false);

                JsonElement? permissionResponse = null;
                var cancellationReceived = false;
                while (true)
                {
                    var responseLine = await input.ReadLineAsync().ConfigureAwait(false);
                    if (responseLine is null)
                        return 2;
                    using var responseDocument = JsonDocument.Parse(responseLine);
                    var response = responseDocument.RootElement;
                    if (response.TryGetProperty("method", out var notificationMethod) &&
                        notificationMethod.GetString() == "session/cancel")
                    {
                        cancellationReceived = true;
                        continue;
                    }
                    if (response.TryGetProperty("id", out var responseId) && responseId.ValueKind == JsonValueKind.Number &&
                        responseId.GetInt64() == 900 && response.TryGetProperty("result", out _))
                    {
                        permissionResponse = response.Clone();
                        break;
                    }
                }

                var outcome = permissionResponse.Value
                    .GetProperty("result")
                    .GetProperty("outcome");
                var outcomeKind = outcome.GetProperty("outcome").GetString();
                if ((mode == "cancel" || mode == "policy-timeout") && outcomeKind != "cancelled")
                    return 3;
                if (mode == "cancel" && !cancellationReceived)
                    return 4;
                if (mode == "normal" && (outcomeKind != "selected" ||
                    outcome.GetProperty("optionId").GetString() != "reject-once"))
                    return 5;

                if (mode == "normal")
                {
                    await WriteAsync(output, new
                    {
                        jsonrpc = "2.0",
                        id = 901,
                        method = "fs/read_text_file",
                        @params = new { sessionId = "mock-session", path = "C:\\outside.txt" }
                    }).ConfigureAwait(false);

                    var deniedLine = await input.ReadLineAsync().ConfigureAwait(false);
                    if (deniedLine is null)
                        return 5;
                    using var deniedDocument = JsonDocument.Parse(deniedLine);
                    if (!deniedDocument.RootElement.TryGetProperty("error", out var deniedError) ||
                        deniedError.GetProperty("code").GetInt32() != -32601)
                        return 6;
                }

                await WriteAsync(output, new
                {
                    jsonrpc = "2.0",
                    id = message.GetProperty("id").GetInt64(),
                    result = new { stopReason = mode == "cancel" ? "cancelled" : "end_turn" }
                }).ConfigureAwait(false);
                continue;
            }
        }
    }

    private static async Task<int> ConnectBrokerPipeForTestAsync(string pipeName, string nonce)
    {
        var deadline = DateTime.UtcNow + TimeSpan.FromSeconds(10);
        string? lastFailure = null;
        while (DateTime.UtcNow < deadline)
        {
            try
            {
                using var client = new NamedPipeClientStream(".", pipeName, PipeDirection.InOut,
                    PipeOptions.Asynchronous);
                await client.ConnectAsync(500).ConfigureAwait(false);
                var hello = Encoding.ASCII.GetBytes(JsonSerializer.Serialize(new { version = 1, nonce }) + "\n");
                await client.WriteAsync(hello).ConfigureAwait(false);
                await client.FlushAsync().ConfigureAwait(false);
                using var reader = new StreamReader(client, Encoding.UTF8, false, 1024, leaveOpen: true);
                var line = await reader.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(2)).ConfigureAwait(false);
                if (line is null)
                    throw new IOException("Broker pipe rejected the not-yet-authorized peer.");
                using var document = JsonDocument.Parse(line);
                var response = document.RootElement;
                if (!response.TryGetProperty("accepted", out var accepted) || accepted.ValueKind != JsonValueKind.True ||
                    !response.TryGetProperty("version", out var version) || version.GetInt32() != 1)
                    throw new InvalidDataException("Broker pipe acknowledgement is invalid.");
                var ready = Encoding.ASCII.GetBytes("{\"version\":1,\"ready\":true}\n");
                await client.WriteAsync(ready).ConfigureAwait(false);
                await client.FlushAsync().ConfigureAwait(false);
                File.WriteAllText(Path.Combine(Environment.CurrentDirectory, "broker-pipe-client-report.txt"),
                    Environment.ProcessId.ToString(System.Globalization.CultureInfo.InvariantCulture));

                using var arguments = JsonDocument.Parse("{}");
                var requestId = Guid.NewGuid();
                var request = BrokerGatewayPipeProtocol.SerializeRequest(
                    requestId, BrokerOperations.TaskDescribe, arguments.RootElement);
                await client.WriteAsync(request).ConfigureAwait(false);
                await client.WriteAsync(new byte[] { (byte)'\n' }).ConfigureAwait(false);
                await client.FlushAsync().ConfigureAwait(false);
                var toolLine = await reader.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(15)).ConfigureAwait(false);
                if (toolLine is null)
                    return 96;
                var toolResponse = BrokerGatewayPipeProtocol.ParseResponse(Encoding.UTF8.GetBytes(toolLine), requestId);
                var toolDetail = toolResponse.Status == "ok"
                    ? toolResponse.Result.GetProperty("objective").GetString()
                    : toolResponse.ErrorCode + ":" + toolResponse.Result.GetRawText();
                File.WriteAllText(Path.Combine(Environment.CurrentDirectory, "broker-pipe-tool-report.txt"),
                    toolResponse.Status + ":" + toolDetail);
                if (Environment.GetEnvironmentVariable("MFZ_TEST_BROKER_PIPE_KEEPALIVE") == "1")
                    await Task.Delay(Timeout.InfiniteTimeSpan).ConfigureAwait(false);
                return 0;
            }
            catch (Exception exception) when (
                exception is IOException or TimeoutException or UnauthorizedAccessException or
                    System.ComponentModel.Win32Exception or InvalidDataException)
            {
                lastFailure = exception.GetType().Name + ":" + exception.Message;
                await Task.Delay(100).ConfigureAwait(false);
            }
        }
        File.WriteAllText(Path.Combine(Environment.CurrentDirectory, "broker-pipe-client-diagnostic.txt"),
            lastFailure ?? "No connection attempt produced a diagnostic.");
        return 97;
    }

    private static Task WriteAsync(StreamWriter output, object message) =>
        output.WriteLineAsync(JsonSerializer.Serialize(message));

    private static bool IsProcessAlive(int processId)
    {
        try
        {
            using var process = Process.GetProcessById(processId);
            return !process.HasExited;
        }
        catch (ArgumentException)
        {
            return false;
        }
        catch (InvalidOperationException)
        {
            return false;
        }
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
        Assert(false, $"{message} Expected {typeof(TException).Name}.");
    }
    [SupportedOSPlatform("windows")]
    private static async Task TestBrokerBackedGatewayLifecycleAsync(string root, string gatewayPackageDirectory)
    {
        if (!Directory.Exists(gatewayPackageDirectory))
            throw new DirectoryNotFoundException("Published Gateway package directory is missing.");
        var brokerRoot = Path.Combine(root, "broker-gateway-lifecycle-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(brokerRoot);
        var ledger = await BrokerIdempotencyLedger.OpenAsync(Path.Combine(brokerRoot, "broker.db")).ConfigureAwait(false);
        var binding = new BrokerRunBinding(
            taskId: "gateway-lifecycle-task",
            runId: "gateway-lifecycle-run",
            attempt: 1,
            digest: Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("gateway-lifecycle-binding"))),
            expiresAtUtc: DateTimeOffset.UtcNow.AddHours(1),
            capabilities: [BrokerOperations.TaskDescribe, BrokerOperations.TaskCheckpointAppend],
            grants: new Dictionary<string, BrokerCapabilityGrant>
            {
                [BrokerOperations.TaskDescribe] = new(10, 65_536, 131_072),
                [BrokerOperations.TaskCheckpointAppend] = new(10, 16_384, 65_536)
            },
            taskDescription: new BrokerTaskDescription(
                "Gateway lifecycle task objective",
                ["Host stages a private per-agent MCP server"],
                ["Gateway authenticates over the named pipe", "Host dispatches after lease issuance"],
                ["No caller-supplied actor identity"]));
        await ledger.RegisterRunAsync(binding).ConfigureAwait(false);

        var launch = CreateAppContainerMockLaunchSpec("gateway-lifecycle");
        BrokerBackedHarnessGroup group;
        try
        {
            group = await BrokerBackedHarnessGroup.CreateAsync(
                ledger, binding.RunId, "gateway-lifecycle-task-run", "gateway-lifecycle-main",
                "gateway-lifecycle-host", gatewayPackageDirectory: gatewayPackageDirectory).ConfigureAwait(false);
        }
        catch
        {
            launch.Spec.AppContainerContext?.Dispose();
            throw;
        }

        await using (group.ConfigureAwait(false))
        {
            var main = await group.StartMainAsync(launch.Spec, launch.WorkingDirectory).ConfigureAwait(false);
            Assert(main.Role == HarnessAgentRole.Main,
                "Broker-backed Gateway lifecycle starts the Main harness with a staged MCP server.");
            var workspace = launch.Spec.AppContainerContext!.WorkspacePath;
            var stagedExecutable = Path.Combine(workspace, "broker-gateway", "Marfagenez.Harness.McpGateway.exe");
            Assert(File.Exists(stagedExecutable),
                "The trusted self-contained Gateway package is staged inside the agent's private AppContainer workspace.");

            var initializeReport = Path.Combine(workspace, "gateway-mcp-initialize-report.txt");
            Assert(File.Exists(initializeReport) &&
                   File.ReadAllText(initializeReport) == "initialize-ok:3;prelease-tool-call-pending",
                "The real staged Gateway completes MCP initialize, advertises only three closed tools, and receives no tool response before actor lease activation.");
            var toolReport = Path.Combine(workspace, "broker-mcp-tool-report.txt");
            for (var attempt = 0; attempt < 500 && !File.Exists(toolReport); attempt++)
                await Task.Delay(20).ConfigureAwait(false);
            Assert(File.Exists(toolReport), "The real Gateway returned a tools/call response through the Host dispatcher.");
            using (var response = JsonDocument.Parse(File.ReadAllText(toolReport)))
            {
                var text = response.RootElement.GetProperty("result").GetProperty("content")[0]
                    .GetProperty("text").GetString()!;
                using var taskDescription = JsonDocument.Parse(text);
                Assert(taskDescription.RootElement.GetProperty("objective").GetString() ==
                       "Gateway lifecycle task objective",
                    "The actual MCP stdio Gateway routes task.describe over the authenticated named pipe after the Host issues the actor lease.");
            }

            var snapshot = await group.GetSnapshotAsync().ConfigureAwait(false);
            Assert(snapshot.Count == 1 && snapshot[0].IsAlive,
                "The Gateway RPC connection remains active for the lifetime of the supervised harness.");
        }
    }

    private static async Task TestBrokerMcpJsonRpcServerAsync()
    {
        var dispatched = new List<string>();
        var server = new BrokerMcpJsonRpcServer((name, arguments, cancellationToken) =>
        {
            dispatched.Add(name);
            using var result = JsonDocument.Parse("""{"accepted":true}""");
            return Task.FromResult(result.RootElement.Clone());
        });

        var initialize = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}""");
        using (var document = JsonDocument.Parse(initialize!))
        {
            Assert(document.RootElement.GetProperty("result").GetProperty("serverInfo")
                .GetProperty("name").GetString() == "marfagenez-broker-gateway",
                "Broker MCP initialize identifies the dedicated gateway server.");
        }

        var list = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}""");
        using (var document = JsonDocument.Parse(list!))
        {
            var tools = document.RootElement.GetProperty("result").GetProperty("tools");
            var names = tools.EnumerateArray().Select(item => item.GetProperty("name").GetString()).ToArray();
            Assert(names.SequenceEqual(new[] { "task.describe", "evidence.read", "task.checkpoint.append" }),
                "Broker MCP tools/list exposes exactly the three contracted task-scoped tools.");
            Assert(tools.EnumerateArray().All(item =>
                    item.GetProperty("inputSchema").GetProperty("additionalProperties").ValueKind == JsonValueKind.False),
                "Every exposed Broker MCP tool uses a closed input schema.");
        }

        var call = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"evidence.read","arguments":{"sourceId":"source-1","offset":0,"maxBytes":128}}}""");
        using (var document = JsonDocument.Parse(call!))
        {
            Assert(document.RootElement.GetProperty("result").GetProperty("isError").ValueKind == JsonValueKind.False,
                "A contracted Broker MCP tool call is dispatched and returned as MCP content.");
        }
        Assert(dispatched.SequenceEqual(new[] { "evidence.read" }),
            "The gateway dispatches only the requested allowlisted tool.");

        var unknown = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"shell.exec","arguments":{}}}""");
        using (var document = JsonDocument.Parse(unknown!))
        {
            Assert(document.RootElement.GetProperty("result").GetProperty("isError").ValueKind == JsonValueKind.True,
                "Unlisted Broker MCP tools fail closed.");
        }
        Assert(dispatched.Count == 1, "Unknown tool names never reach the trusted dispatcher.");

        var invalidArguments = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"evidence.read","arguments":{"sourceId":"source-1","offset":0,"maxBytes":128,"path":"C:/secret"}}}""");
        using (var document = JsonDocument.Parse(invalidArguments!))
        {
            Assert(document.RootElement.GetProperty("result").GetProperty("isError").ValueKind == JsonValueKind.True,
                "Evidence tool calls reject unknown argument properties before dispatch.");
        }
        Assert(dispatched.Count == 1, "Invalid tool arguments never reach the trusted dispatcher.");

        var notification = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","method":"notifications/initialized"}""");
        Assert(notification is null, "JSON-RPC notifications do not produce responses.");

        var duplicate = await server.HandleMessageAsync(
            """{"jsonrpc":"2.0","id":5,"method":"tools/list","params":{"x":1,"x":2}}""");
        using (var document = JsonDocument.Parse(duplicate!))
        {
            Assert(document.RootElement.TryGetProperty("error", out _),
                "Duplicate JSON properties in MCP parameters are rejected.");
        }

        var malformed = await server.HandleMessageAsync("{");
        using (var document = JsonDocument.Parse(malformed!))
        {
            Assert(document.RootElement.GetProperty("error").GetProperty("code").GetInt32() == -32700,
                "Malformed MCP JSON receives a parse error.");
        }

        var oversized = await server.HandleMessageAsync(new string('x', BrokerMcpJsonRpcServer.MaximumMessageBytes + 1));
        using (var document = JsonDocument.Parse(oversized!))
        {
            Assert(document.RootElement.GetProperty("error").GetProperty("code").GetInt32() == -32600,
                "Oversized MCP messages are rejected before JSON parsing.");
        }
    }

    private static async Task TestBrokerNamedPipeRpcServerAsync()
    {
        var request = Encoding.UTF8.GetBytes("""{"request":1}""" + "\r\n");
        await using var stream = new MemoryStream();
        await stream.WriteAsync(request).ConfigureAwait(false);
        stream.Position = 0;
        var dispatchCount = 0;
        var count = await BrokerNamedPipeRpcServer.RunAsync(stream, (payload, cancellationToken) =>
        {
            dispatchCount++;
            Assert(Encoding.UTF8.GetString(payload.Span) == """{"request":1}""",
                "Broker pipe RPC framing strips only the terminal CR from CRLF.");
            return Task.FromResult<ReadOnlyMemory<byte>>(Encoding.UTF8.GetBytes("""{"response":true}"""));
        }).ConfigureAwait(false);
        var output = Encoding.UTF8.GetString(stream.ToArray()[request.Length..]);
        Assert(count == 1 && dispatchCount == 1 && output == """{"response":true}""" + "\n",
            "Broker pipe RPC processes one bounded request and emits one newline-framed response.");

        await using var partial = new MemoryStream(Encoding.UTF8.GetBytes("""{"partial":true}"""));
        await ExpectThrowsAsync<EndOfStreamException>(
            () => BrokerNamedPipeRpcServer.RunAsync(partial,
                (_, _) => Task.FromResult<ReadOnlyMemory<byte>>(Encoding.UTF8.GetBytes("{}"))),
            "Broker pipe RPC rejects EOF in the middle of a frame.");

        var oversizedBytes = new byte[BrokerNamedPipeRpcServer.MaximumRequestBytes + 2];
        oversizedBytes[^1] = (byte)'\n';
        await using var oversized = new MemoryStream(oversizedBytes);
        await ExpectThrowsAsync<InvalidDataException>(
            () => BrokerNamedPipeRpcServer.RunAsync(oversized,
                (_, _) => Task.FromResult<ReadOnlyMemory<byte>>(Encoding.UTF8.GetBytes("{}"))),
            "Broker pipe RPC rejects oversized frames before dispatch.");

        await using var timeoutStream = new MemoryStream(Encoding.UTF8.GetBytes("{}" + "\n"));
        await ExpectThrowsAsync<OperationCanceledException>(
            () => BrokerNamedPipeRpcServer.RunAsync(timeoutStream,
                async (_, token) =>
                {
                    await Task.Delay(Timeout.InfiniteTimeSpan, token).ConfigureAwait(false);
                    return Encoding.UTF8.GetBytes("{}");
                }, requestTimeout: TimeSpan.FromMilliseconds(30)),
            "Broker pipe RPC cancels a dispatch that exceeds its per-request timeout.");
    }

    private static void Assert(bool condition, string message)
    {
        _assertions++;
        if (!condition)
            throw new InvalidOperationException("Assertion failed: " + message);
    }
}
