using System.Globalization;
using Microsoft.Win32.SafeHandles;
using System.Runtime.InteropServices;
using System.ComponentModel;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading.Channels;

namespace Marfagenez.Harness.Acp;

/// <summary>
/// A narrow ACP v1 stdio process adapter. It does not provide an OS sandbox,
/// filesystem service, terminal service, MCP registration, or automatic grants.
/// </summary>
public sealed class AcpProcessSession : IAsyncDisposable
{
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private readonly Process _process;
    private readonly WindowsJob _job;
    private readonly int _processId;
    private readonly DateTimeOffset _processStartTimeUtc;
    private readonly Stream _input;
    private readonly Stream _output;
    private readonly StreamReader _stderrReader;
    private readonly WindowsAppContainerRunContext? _appContainerContext;
    private readonly SemaphoreSlim _writeLock = new(1, 1);
    private readonly SemaphoreSlim _promptLock = new(1, 1);
    private readonly ConcurrentDictionary<long, TaskCompletionSource<JsonElement>> _pending = new();
    private readonly Channel<AcpSessionEvent> _events = Channel.CreateBounded<AcpSessionEvent>(
        new BoundedChannelOptions(64)
        {
            FullMode = BoundedChannelFullMode.Wait,
            SingleReader = false,
            SingleWriter = true
        });
    private readonly CancellationTokenSource _lifetime = new();
    private readonly Task _readerTask;
    private readonly Task _stderrTask;
    private readonly int _maximumMessageBytes;
    private readonly TimeSpan _requestTimeout;
    private readonly TimeSpan _permissionPolicyTimeout;
    private readonly TimeSpan _cancellationGracePeriod;
    private readonly Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>> _permissionPolicy;
    private readonly IReadOnlyList<AcpMcpServerConfig> _mcpServers;
    private readonly object _stateGate = new();
    private readonly object _stderrGate = new();
    private readonly StringBuilder _stderrTail = new();
    private readonly int _stderrTailLimit = 16 * 1024;

    private long _nextRequestId;
    private CancellationTokenSource? _activePromptCancellation;
    private string? _sessionId;
    private bool _disposed;
    private bool _hasExited;
    private int? _exitCode;
    private Exception? _terminalFailure;

    private AcpProcessSession(
        Process process,
        WindowsJob job,
        Stream input,
        Stream output,
        StreamReader stderrReader,
        WindowsAppContainerRunContext? appContainerContext,
        int maximumMessageBytes,
        TimeSpan requestTimeout,
        TimeSpan permissionPolicyTimeout,
        TimeSpan cancellationGracePeriod,
        IReadOnlyList<AcpMcpServerConfig> mcpServers,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy)
    {
        _process = process;
        _job = job;
        _processId = process.Id;
        _processStartTimeUtc = new DateTimeOffset(process.StartTime.ToUniversalTime());
        _input = input;
        _output = output;
        _stderrReader = stderrReader;
        _appContainerContext = appContainerContext;
        _maximumMessageBytes = maximumMessageBytes;
        _requestTimeout = requestTimeout;
        _permissionPolicyTimeout = permissionPolicyTimeout;
        _cancellationGracePeriod = cancellationGracePeriod;
        _mcpServers = mcpServers;
        _permissionPolicy = permissionPolicy ?? DefaultPermissionPolicyAsync;
        _process.Exited += OnRootProcessExited;
        if (_process.HasExited)
            OnRootProcessExited(_process, EventArgs.Empty);
        _readerTask = Task.Run(ReadLoopAsync);
        _stderrTask = Task.Run(DrainStderrAsync);
    }

    private void OnRootProcessExited(object? sender, EventArgs args)
    {
        try { _job.Terminate(0xE0AC); }
        catch (ObjectDisposedException) { }
        catch (Win32Exception) { }
    }

    internal string? GetDescendantProcessIdentityFailure(
        SafeProcessHandle processHandle,
        int expectedProcessId,
        DateTimeOffset expectedStartTimeUtc)
    {
        ArgumentNullException.ThrowIfNull(processHandle);
        if (processHandle.IsInvalid || processHandle.IsClosed || HasExited)
            return "GATEWAY_PROCESS_HANDLE_INVALID_OR_AGENT_NOT_LIVE";
        var nativeHandle = processHandle.DangerousGetHandle();
        var actualProcessId = GetProcessId(nativeHandle);
        if (actualProcessId == 0)
            return "GATEWAY_PROCESS_HANDLE_ID_QUERY_FAILED";
        if (actualProcessId != (uint)expectedProcessId)
            return "GATEWAY_PROCESS_HANDLE_PID_MISMATCH";

        var wait = WaitForSingleObject(nativeHandle, 0);
        if (wait == 0)
        {
            if (GetExitCodeProcess(nativeHandle, out var exitCode))
                return "GATEWAY_PROCESS_EXITED_" + exitCode.ToString(CultureInfo.InvariantCulture);
            return "GATEWAY_PROCESS_EXITED";
        }
        if (wait != 258)
            return "GATEWAY_PROCESS_LIVENESS_QUERY_FAILED";

        if (!GetProcessTimes(nativeHandle, out var creation, out _, out _, out _))
            return "GATEWAY_PROCESS_CREATION_TIME_QUERY_FAILED";
        var actualCreationFileTime = ((long)creation.High << 32) | creation.Low;
        var expectedCreationFileTime = expectedStartTimeUtc.UtcDateTime.ToFileTimeUtc();
        if (actualCreationFileTime != expectedCreationFileTime)
            return "GATEWAY_PROCESS_CREATION_TIME_MISMATCH";

        try
        {
            _job.VerifyMembership(nativeHandle);
            return null;
        }
        catch (Win32Exception)
        {
            return "GATEWAY_NOT_IN_EXACT_AGENT_JOB";
        }
    }

    internal bool VerifyDescendantProcessIdentity(int processId, DateTimeOffset expectedStartTimeUtc) =>
        GetDescendantProcessIdentityFailure(processId, expectedStartTimeUtc) is null;

    internal string? GetDescendantProcessIdentityFailure(int processId, DateTimeOffset expectedStartTimeUtc)
    {
        if (processId <= 0 || HasExited)
            return "ACP_AGENT_NOT_LIVE_OR_INVALID_GATEWAY_PID";
        try
        {
            using var process = Process.GetProcessById(processId);
            if (process.HasExited)
                return "GATEWAY_PROCESS_EXITED";
            if (!GetProcessTimes(process.Handle, out var creation, out _, out _, out _))
                return "GATEWAY_PROCESS_CREATION_TIME_QUERY_FAILED";
            var actualCreationFileTime = ((long)creation.High << 32) | creation.Low;
            var expectedCreationFileTime = expectedStartTimeUtc.UtcDateTime.ToFileTimeUtc();
            if (actualCreationFileTime != expectedCreationFileTime)
                return "GATEWAY_PROCESS_CREATION_TIME_MISMATCH";
            try
            {
                _job.VerifyMembership(process.Handle);
            }
            catch (Win32Exception)
            {
                return "GATEWAY_NOT_IN_EXACT_AGENT_JOB";
            }
            return null;
        }
        catch (ArgumentException) { return "GATEWAY_PID_NOT_FOUND_OR_REUSED"; }
        catch (InvalidOperationException) { return "GATEWAY_PROCESS_IDENTITY_UNAVAILABLE"; }
        catch (Win32Exception) { return "GATEWAY_PROCESS_QUERY_DENIED"; }
        catch (UnauthorizedAccessException) { return "GATEWAY_PROCESS_QUERY_UNAUTHORIZED"; }
    }

    public AcpAgentCapabilities? Capabilities { get; private set; }
    public string? SessionId => _sessionId;
    public int ProcessId => _processId;
    public DateTimeOffset ProcessStartTimeUtc => _processStartTimeUtc;
    public bool HasExited => _hasExited || (!_disposed && _process.HasExited);
    public int? ExitCode => _hasExited ? _exitCode : (!_disposed && _process.HasExited ? _process.ExitCode : null);

    public static async Task<AcpProcessSession> StartAsync(
        AcpLaunchSpec spec,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(spec);
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("The ACP process adapter is Windows-only.");
        ValidateLaunchSpec(spec);

        WindowsJob? job = null;
        WindowsProcessLaunch? launch = null;
        AcpProcessSession? session = null;
        var appContainerContext = spec.AppContainerContext;
        try
        {
            cancellationToken.ThrowIfCancellationRequested();
            job = WindowsJob.CreateConfigured(spec.MaximumActiveProcesses, spec.MaximumJobMemoryBytes);
            launch = WindowsNativeProcessLauncher.Start(spec, job);
            session = new AcpProcessSession(launch.Process, job,
                launch.StandardInput, launch.StandardOutput, launch.StandardError,
                appContainerContext, spec.MaximumMessageBytes, spec.RequestTimeout, spec.PermissionPolicyTimeout,
                spec.CancellationGracePeriod, spec.McpServers, permissionPolicy);
            launch = null; // Session now owns the process and all three stdio endpoints.
            job = null; // Session now owns the Job Object.
            appContainerContext = null; // Session now owns the AppContainer profile/workspace.

            using var initializeTimeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            initializeTimeout.CancelAfter(spec.InitializeTimeout);
            await session.InitializeAsync(initializeTimeout.Token).ConfigureAwait(false);
            return session;
        }
        catch (Exception startError)
        {
            if (session is not null)
            {
                await session.DisposeAsync().ConfigureAwait(false);
            }
            else
            {
                if (job is not null)
                {
                    try { job.TerminateAndWait(TimeSpan.FromSeconds(5), 1); }
                    catch (ObjectDisposedException) { }
                    catch (Win32Exception) { }
                    catch (TimeoutException) { }
                    job.Dispose();
                }
                if (launch is not null)
                {
                    launch.StandardInput.Dispose();
                    try { await launch.Process.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false); }
                    catch (TimeoutException)
                    {
                        try { if (!launch.Process.HasExited) launch.Process.Kill(entireProcessTree: true); }
                        catch (InvalidOperationException) { }
                        catch (Win32Exception) { }
                    }
                    launch.StandardOutput.Dispose();
                    launch.StandardError.Dispose();
                    launch.Process.Dispose();
                }
                try { appContainerContext?.Dispose(); }
                catch (Exception cleanupError) { throw new AggregateException(startError, cleanupError); }
            }
            throw;
        }
    }

    public async Task<string> CreateSessionAsync(string workingDirectory, CancellationToken cancellationToken = default)
    {
        EnsureActive();
        ValidateLocalDirectory(workingDirectory, nameof(workingDirectory));
        ValidateAppContainerWorkingDirectory(workingDirectory);

        var response = await RequestAsync(
            "session/new",
            new JsonObject
            {
                ["cwd"] = Path.GetFullPath(workingDirectory),
                ["mcpServers"] = BuildMcpServers()
            },
            cancellationToken).ConfigureAwait(false);

        var sessionId = GetRequiredString(response, "sessionId");
        _sessionId = sessionId;
        if (response.TryGetProperty("meta", out var responseMeta) &&
            responseMeta.ValueKind == JsonValueKind.Object &&
            responseMeta.TryGetProperty("extensionResults", out var extensionResults))
        {
            var diagnostic = new JsonObject
            {
                ["extensionResults"] = JsonNode.Parse(extensionResults.GetRawText())
            };
            var encoded = diagnostic.ToJsonString();
            if (Encoding.UTF8.GetByteCount(encoded) > 16 * 1024)
                encoded = encoded[..Math.Min(encoded.Length, 4096)];
            await PublishEventAsync(new AcpSessionEvent(
                "session_extension_results", sessionId, JsonDocument.Parse(encoded).RootElement.Clone()))
                .ConfigureAwait(false);
        }
        return sessionId;
    }

    public async Task LoadSessionAsync(
        string sessionId,
        string workingDirectory,
        CancellationToken cancellationToken = default)
    {
        EnsureActive();
        ArgumentException.ThrowIfNullOrWhiteSpace(sessionId);
        ValidateLocalDirectory(workingDirectory, nameof(workingDirectory));
        ValidateAppContainerWorkingDirectory(workingDirectory);

        if (Capabilities?.LoadSession != true)
            throw new NotSupportedException("The ACP agent did not advertise loadSession.");

        await RequestAsync(
            "session/load",
            new JsonObject
            {
                ["sessionId"] = sessionId,
                ["cwd"] = Path.GetFullPath(workingDirectory),
                ["mcpServers"] = BuildMcpServers()
            },
            cancellationToken).ConfigureAwait(false);

        _sessionId = sessionId;
    }

    public async Task ResumeSessionAsync(
        string sessionId,
        string workingDirectory,
        CancellationToken cancellationToken = default)
    {
        EnsureActive();
        ArgumentException.ThrowIfNullOrWhiteSpace(sessionId);
        ValidateLocalDirectory(workingDirectory, nameof(workingDirectory));

        if (Capabilities?.CanResume != true)
            throw new NotSupportedException("The ACP agent did not advertise session resume.");

        await RequestAsync(
            "session/resume",
            new JsonObject
            {
                ["sessionId"] = sessionId,
                ["cwd"] = Path.GetFullPath(workingDirectory),
                ["mcpServers"] = BuildMcpServers()
            },
            cancellationToken).ConfigureAwait(false);

        _sessionId = sessionId;
    }

    public async Task<string> PromptAsync(
        string text,
        CancellationToken cancellationToken = default)
    {
        EnsureActive();
        ArgumentException.ThrowIfNullOrWhiteSpace(_sessionId);
        ArgumentNullException.ThrowIfNull(text);
        cancellationToken.ThrowIfCancellationRequested();

        await _promptLock.WaitAsync(cancellationToken).ConfigureAwait(false);
        var promptCancellation = new CancellationTokenSource();
        lock (_stateGate)
        {
            _activePromptCancellation = promptCancellation;
        }

        try
        {
            var request = new JsonObject
            {
                ["sessionId"] = _sessionId,
                ["prompt"] = new JsonArray
                {
                    new JsonObject
                    {
                        ["type"] = "text",
                        ["text"] = text
                    }
                }
            };

            var responseTask = RequestAsync("session/prompt", request, _lifetime.Token);
            if (cancellationToken.CanBeCanceled)
            {
                var cancellationTask = Task.Delay(Timeout.InfiniteTimeSpan, cancellationToken);
                var completed = await Task.WhenAny(responseTask, cancellationTask).ConfigureAwait(false);
                if (completed != responseTask)
                {
                    await CancelPromptAsync(_sessionId!, promptCancellation).ConfigureAwait(false);
                    await responseTask.WaitAsync(_cancellationGracePeriod, _lifetime.Token).ConfigureAwait(false);
                }
            }

            var response = await responseTask.ConfigureAwait(false);
            return GetRequiredString(response, "stopReason");
        }
        catch (TimeoutException exception)
        {
            var failure = new AcpProtocolException(
                $"ACP request did not complete within its bound. Agent stderr tail: {GetStderrTail()}",
                exception);
            FailConnection(failure);
            throw failure;
        }
        finally
        {
            lock (_stateGate)
            {
                if (ReferenceEquals(_activePromptCancellation, promptCancellation))
                    _activePromptCancellation = null;
            }
            promptCancellation.Dispose();
            _promptLock.Release();
        }
    }

    public IAsyncEnumerable<AcpSessionEvent> ReadEventsAsync(CancellationToken cancellationToken = default) =>
        _events.Reader.ReadAllAsync(cancellationToken);

    private async Task InitializeAsync(CancellationToken cancellationToken)
    {
        var response = await RequestAsync(
            "initialize",
            new JsonObject
            {
                ["protocolVersion"] = 1,
                ["clientCapabilities"] = new JsonObject(),
                ["clientInfo"] = new JsonObject
                {
                    ["name"] = "marfagenez",
                    ["title"] = "Marfagenez Research Control Plane",
                    ["version"] = "0.1.0"
                }
            },
            cancellationToken).ConfigureAwait(false);

        if (!response.TryGetProperty("protocolVersion", out var version) ||
            version.ValueKind != JsonValueKind.Number ||
            version.GetInt32() != 1)
            throw new AcpProtocolException("The ACP agent did not negotiate protocol version 1.");

        var agentCapabilities = response.TryGetProperty("agentCapabilities", out var capabilities)
            ? capabilities
            : default;
        var sessionCapabilities = agentCapabilities.ValueKind == JsonValueKind.Object &&
                                  agentCapabilities.TryGetProperty("sessionCapabilities", out var nested)
            ? nested
            : default;
        var agentInfo = response.TryGetProperty("agentInfo", out var info) ? info : default;

        Capabilities = new AcpAgentCapabilities(
            1,
            ReadBoolean(agentCapabilities, "loadSession"),
            ReadObject(sessionCapabilities, "resume"),
            ReadObject(sessionCapabilities, "close"),
            ReadString(agentInfo, "name"),
            ReadString(agentInfo, "version"));
    }

    private async Task<JsonElement> RequestAsync(
        string method,
        JsonObject parameters,
        CancellationToken cancellationToken)
    {
        EnsureActive();
        var id = Interlocked.Increment(ref _nextRequestId);
        var completion = new TaskCompletionSource<JsonElement>(TaskCreationOptions.RunContinuationsAsynchronously);
        if (!_pending.TryAdd(id, completion))
            throw new InvalidOperationException("Duplicate internal ACP request ID.");

        var message = new JsonObject
        {
            ["jsonrpc"] = "2.0",
            ["id"] = id,
            ["method"] = method,
            ["params"] = parameters
        };

        using var requestTimeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        requestTimeout.CancelAfter(_requestTimeout);
        try
        {
            await SendJsonAsync(message, requestTimeout.Token).ConfigureAwait(false);
            return await completion.Task.WaitAsync(requestTimeout.Token).ConfigureAwait(false);
        }
        catch (OperationCanceledException exception) when (
            !_lifetime.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
        {
            var timeout = new TimeoutException($"ACP method '{method}' exceeded its configured request timeout.", exception);
            FailConnection(timeout);
            throw new AcpProtocolException(timeout.Message, timeout);
        }
        finally
        {
            _pending.TryRemove(id, out _);
        }
    }

    private Task SendNotificationAsync(string method, JsonObject parameters, CancellationToken cancellationToken) =>
        SendJsonAsync(
            new JsonObject
            {
                ["jsonrpc"] = "2.0",
                ["method"] = method,
                ["params"] = parameters
            },
            cancellationToken);

    private async Task SendJsonAsync(JsonNode message, CancellationToken cancellationToken)
    {
        EnsureActive();
        var json = JsonSerializer.SerializeToUtf8Bytes(message);
        if (json.Length > _maximumMessageBytes)
            throw new AcpProtocolException("Outbound ACP message exceeded the configured byte limit.");

        await _writeLock.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            await _input.WriteAsync(json, cancellationToken).ConfigureAwait(false);
            await _input.WriteAsync(new byte[] { (byte)'\n' }, cancellationToken).ConfigureAwait(false);
            await _input.FlushAsync(cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            _writeLock.Release();
        }
    }

    private async Task ReadLoopAsync()
    {
        var lineReader = new BoundedLineReader(_output, _maximumMessageBytes);
        Exception? failure = null;
        try
        {
            while (!_lifetime.IsCancellationRequested)
            {
                var line = await lineReader.ReadLineAsync(_lifetime.Token).ConfigureAwait(false);
                if (line is null)
                    break;
                if (line.Length == 0)
                    continue;

                using var document = JsonDocument.Parse(line, new JsonDocumentOptions { MaxDepth = 64 });
                var root = document.RootElement;
                if (root.ValueKind != JsonValueKind.Object ||
                    !root.TryGetProperty("jsonrpc", out var version) ||
                    version.ValueKind != JsonValueKind.String ||
                    version.GetString() != "2.0")
                    throw new AcpProtocolException("ACP stdout contained a non-JSON-RPC 2.0 message.");

                var hasMethod = root.TryGetProperty("method", out var methodElement);
                var hasId = root.TryGetProperty("id", out var idElement);

                if (hasMethod && hasId)
                {
                    await HandleAgentRequestAsync(idElement.Clone(), methodElement.GetString() ?? string.Empty,
                        root.TryGetProperty("params", out var parameters) ? parameters.Clone() : default)
                        .ConfigureAwait(false);
                }
                else if (hasId && !hasMethod)
                {
                    HandleAgentResponse(idElement, root);
                }
                else if (hasMethod)
                {
                    await HandleAgentNotificationAsync(methodElement.GetString() ?? string.Empty,
                        root.TryGetProperty("params", out var notificationParameters)
                            ? notificationParameters.Clone()
                            : default)
                        .ConfigureAwait(false);
                }
                else
                {
                    throw new AcpProtocolException("ACP message had neither a method nor a response ID.");
                }
            }

            if (!_lifetime.IsCancellationRequested && _pending.Count > 0)
            {
                var exitCode = _process.HasExited
                    ? _process.ExitCode.ToString(System.Globalization.CultureInfo.InvariantCulture)
                    : "not-exited";
                throw new EndOfStreamException(
                    $"ACP agent closed stdout while requests were pending. Exit code: {exitCode}. Agent stderr tail: {GetStderrTail()}");
            }
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested)
        {
        }
        catch (Exception exception)
        {
            failure = exception;
            FailConnection(exception);
        }
        finally
        {
            _events.Writer.TryComplete(failure);
            if (failure is not null)
                FailPending(failure);
            else if (!_lifetime.IsCancellationRequested)
                FailPending(new EndOfStreamException("ACP agent closed its stdout stream."));
        }
    }

    private void HandleAgentResponse(JsonElement idElement, JsonElement message)
    {
        if (idElement.ValueKind != JsonValueKind.Number || !idElement.TryGetInt64(out var id))
            throw new AcpProtocolException("ACP response IDs must match the client's integer request IDs.");

        if (!_pending.TryGetValue(id, out var completion))
            return;

        if (message.TryGetProperty("error", out var error))
        {
            var code = error.TryGetProperty("code", out var errorCode) && errorCode.TryGetInt32(out var parsedCode)
                ? parsedCode
                : -32000;
            var description = error.TryGetProperty("message", out var errorMessage)
                ? errorMessage.GetString() ?? "Unspecified ACP error."
                : "Unspecified ACP error.";
            if (error.TryGetProperty("data", out var errorData) && errorData.ValueKind == JsonValueKind.String)
            {
                var detail = errorData.GetString();
                if (!string.IsNullOrWhiteSpace(detail))
                    description += ": " + detail[..Math.Min(detail.Length, 1024)];
            }
            completion.TrySetException(new AcpProtocolException(
                $"ACP agent returned error {code}: {description}. Agent stderr tail: {GetStderrTail()}"));
            return;
        }

        if (!message.TryGetProperty("result", out var result))
            throw new AcpProtocolException("ACP response contained neither result nor error.");
        completion.TrySetResult(result.Clone());
    }

    private async Task HandleAgentRequestAsync(JsonElement id, string method, JsonElement parameters)
    {
        if (method == "session/request_permission")
        {
            await PublishEventAsync(new AcpSessionEvent(
                "permission_request",
                ReadString(parameters, "sessionId"),
                parameters.Clone())).ConfigureAwait(false);

            CancellationToken promptToken;
            lock (_stateGate)
                promptToken = _activePromptCancellation?.Token ?? _lifetime.Token;

            AcpPermissionDecision decision;
            using (var policyTimeout = CancellationTokenSource.CreateLinkedTokenSource(promptToken, _lifetime.Token))
            {
                policyTimeout.CancelAfter(_permissionPolicyTimeout);
                try
                {
                    var policyTask = _permissionPolicy(parameters, policyTimeout.Token).AsTask();
                    decision = await policyTask.WaitAsync(policyTimeout.Token).ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    decision = AcpPermissionDecision.Cancelled();
                }
            }

            JsonObject outcome;
            if (promptToken.IsCancellationRequested || decision.Kind == AcpPermissionDecisionKind.Cancelled)
            {
                outcome = new JsonObject { ["outcome"] = "cancelled" };
            }
            else if (decision.Kind == AcpPermissionDecisionKind.RejectOnce &&
                     !string.IsNullOrWhiteSpace(decision.OptionId) &&
                     ContainsPermissionOption(parameters, decision.OptionId, "reject_once"))
            {
                outcome = new JsonObject
                {
                    ["outcome"] = "selected",
                    ["optionId"] = decision.OptionId
                };
            }
            else
            {
                outcome = new JsonObject { ["outcome"] = "cancelled" };
            }

            await SendJsonAsync(
                new JsonObject
                {
                    ["jsonrpc"] = "2.0",
                    ["id"] = JsonNode.Parse(id.GetRawText()),
                    ["result"] = new JsonObject { ["outcome"] = outcome }
                },
                _lifetime.Token).ConfigureAwait(false);
            return;
        }

        using var minimal = JsonDocument.Parse(JsonSerializer.Serialize(new { method }));
        await PublishEventAsync(new AcpSessionEvent(
            "unsupported_agent_request",
            ReadString(parameters, "sessionId"),
            minimal.RootElement.Clone())).ConfigureAwait(false);

        await SendJsonAsync(
            new JsonObject
            {
                ["jsonrpc"] = "2.0",
                ["id"] = JsonNode.Parse(id.GetRawText()),
                ["error"] = new JsonObject
                {
                    ["code"] = -32601,
                    ["message"] = "Client method is not implemented or was not advertised."
                }
            },
            _lifetime.Token).ConfigureAwait(false);
    }

    private async Task HandleAgentNotificationAsync(string method, JsonElement parameters)
    {
        if (method == "session/update")
        {
            var update = parameters.ValueKind == JsonValueKind.Object &&
                         parameters.TryGetProperty("update", out var updateElement)
                ? updateElement
                : default;
            var kind = ReadString(update, "sessionUpdate") ?? "unknown_update";
            if (kind == "agent_thought_chunk")
            {
                var redacted = new JsonObject
                {
                    ["sessionId"] = ReadString(parameters, "sessionId"),
                    ["update"] = new JsonObject
                    {
                        ["sessionUpdate"] = kind,
                        ["messageId"] = ReadString(update, "messageId"),
                        ["redacted"] = true
                    }
                };
                using var sanitized = JsonDocument.Parse(redacted.ToJsonString());
                await PublishEventAsync(new AcpSessionEvent(
                    kind,
                    ReadString(parameters, "sessionId"),
                    sanitized.RootElement.Clone(),
                    Redacted: true)).ConfigureAwait(false);
                return;
            }

            await PublishEventAsync(new AcpSessionEvent(
                kind,
                ReadString(parameters, "sessionId"),
                parameters.Clone())).ConfigureAwait(false);
            return;
        }

        using var genericPayload = JsonDocument.Parse("{}");
        await PublishEventAsync(new AcpSessionEvent(
            "agent_notification:" + method,
            ReadString(parameters, "sessionId"),
            genericPayload.RootElement.Clone())).ConfigureAwait(false);
    }

    private Task PublishEventAsync(AcpSessionEvent item)
    {
        if (!_events.Writer.TryWrite(item))
            throw new AcpProtocolException("ACP event queue reached its fixed capacity; observation was not silently dropped.");
        return Task.CompletedTask;
    }

    private async Task CancelPromptAsync(string sessionId, CancellationTokenSource promptCancellation)
    {
        await SendNotificationAsync(
            "session/cancel",
            new JsonObject { ["sessionId"] = sessionId },
            _lifetime.Token).ConfigureAwait(false);
        promptCancellation.Cancel();
    }

    private static ValueTask<AcpPermissionDecision> DefaultPermissionPolicyAsync(
        JsonElement request,
        CancellationToken cancellationToken)
    {
        if (cancellationToken.IsCancellationRequested)
            return ValueTask.FromResult(AcpPermissionDecision.Cancelled());

        if (request.ValueKind == JsonValueKind.Object &&
            request.TryGetProperty("options", out var options) &&
            options.ValueKind == JsonValueKind.Array)
        {
            foreach (var option in options.EnumerateArray())
            {
                if (ReadString(option, "kind") == "reject_once")
                {
                    var optionId = ReadString(option, "optionId");
                    if (!string.IsNullOrWhiteSpace(optionId))
                        return ValueTask.FromResult(AcpPermissionDecision.RejectOnce(optionId));
                }
            }
        }

        return ValueTask.FromResult(AcpPermissionDecision.Cancelled());
    }

    private static bool ContainsPermissionOption(JsonElement request, string optionId, string expectedKind)
    {
        if (request.ValueKind != JsonValueKind.Object ||
            !request.TryGetProperty("options", out var options) ||
            options.ValueKind != JsonValueKind.Array)
            return false;

        return options.EnumerateArray().Any(option =>
            ReadString(option, "optionId") == optionId &&
            ReadString(option, "kind") == expectedKind);
    }

    private async Task DrainStderrAsync()
    {
        var reader = _stderrReader;
        var buffer = new char[2048];
        try
        {
            while (true)
            {
                var count = await reader.ReadAsync(buffer.AsMemory(), _lifetime.Token).ConfigureAwait(false);
                if (count == 0)
                    break;
                lock (_stderrGate)
                {
                    _stderrTail.Append(buffer, 0, count);
                    if (_stderrTail.Length > _stderrTailLimit)
                        _stderrTail.Remove(0, _stderrTail.Length - _stderrTailLimit);
                }
            }
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested)
        {
        }
        catch (ObjectDisposedException)
        {
        }
    }

    private string GetStderrTail()
    {
        lock (_stderrGate)
            return _stderrTail.ToString();
    }

    private void FailConnection(Exception exception)
    {
        _terminalFailure ??= exception;
        try { _lifetime.Cancel(); } catch (ObjectDisposedException) { }
        try { _job.Terminate(1); } catch (ObjectDisposedException) { } catch (Win32Exception) { }
        FailPending(exception);
    }

    private void FailPending(Exception exception)
    {
        foreach (var pending in _pending.Values)
            pending.TrySetException(exception);
    }

    private void EnsureActive()
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (_terminalFailure is not null)
            throw new AcpProtocolException("ACP process connection is no longer usable.", _terminalFailure);
        if (_process.HasExited)
            throw new AcpProtocolException($"ACP process exited with code {_process.ExitCode}. Stderr tail: {GetStderrTail()}");
    }

    private JsonArray BuildMcpServers()
    {
        var servers = new JsonArray();
        foreach (var server in _mcpServers)
        {
            var item = new JsonObject
            {
                ["name"] = server.Name,
                ["command"] = server.Command,
                ["args"] = new JsonArray(server.Arguments.Select(argument => (JsonNode?)JsonValue.Create(argument)).ToArray())
            };
            var environment = new JsonArray();
            foreach (var pair in server.Environment.OrderBy(pair => pair.Key, StringComparer.Ordinal))
                environment.Add(new JsonObject { ["name"] = pair.Key, ["value"] = pair.Value });
            item["env"] = environment;
            servers.Add(item);
        }
        return servers;
    }

    private static void ValidateLaunchSpec(AcpLaunchSpec spec)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("The ACP process adapter is Windows-only.");

        if (spec.InitializeTimeout <= TimeSpan.Zero ||
            spec.RequestTimeout <= TimeSpan.Zero ||
            spec.PermissionPolicyTimeout <= TimeSpan.Zero ||
            spec.CancellationGracePeriod <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(spec), "All ACP timeouts must be positive.");

        if (spec.MaximumMessageBytes is < 1024 or > 16 * 1024 * 1024)
            throw new ArgumentOutOfRangeException(nameof(spec), "ACP message limit must be between 1 KiB and 16 MiB.");
        if (spec.MaximumActiveProcesses is < 1 or > 256)
            throw new ArgumentOutOfRangeException(nameof(spec), "ACP job process limit must be between 1 and 256.");
        if (spec.MaximumJobMemoryBytes is < 268_435_456 or > 68_719_476_736)
            throw new ArgumentOutOfRangeException(nameof(spec), "ACP job memory limit must be between 256 MiB and 64 GiB.");
        if (UIntPtr.Size == 4 && spec.MaximumJobMemoryBytes > uint.MaxValue)
            throw new PlatformNotSupportedException("The configured ACP job memory limit requires a 64-bit Windows process.");

        if (spec.McpServers is null || spec.McpServers.Count > 8)
            throw new ArgumentOutOfRangeException(nameof(spec), "At most eight explicitly configured MCP servers are permitted.");
        var serverNames = new HashSet<string>(StringComparer.Ordinal);
        foreach (var server in spec.McpServers)
        {
            if (server is null || string.IsNullOrWhiteSpace(server.Name) || server.Name.Length > 64 ||
                !server.Name.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_') ||
                !serverNames.Add(server.Name))
                throw new ArgumentException("MCP server names must be unique bounded ASCII identifiers.", nameof(spec));
            ValidateExecutable(server.Command);
            if (server.Arguments is null || server.Arguments.Count > 32 ||
                server.Arguments.Any(argument => argument is null || argument.Length > 2048 || argument.Contains('\0')))
                throw new ArgumentException("MCP server arguments exceed the bounded configuration contract.", nameof(spec));
            if (server.Environment is null || server.Environment.Count > 16)
                throw new ArgumentException("MCP server environment exceeds the bounded configuration contract.", nameof(spec));
            var environmentNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var pair in server.Environment)
            {
                if (string.IsNullOrWhiteSpace(pair.Key) || pair.Key.Length > 64 || !environmentNames.Add(pair.Key) ||
                    !pair.Key.All(character => char.IsAsciiLetterOrDigit(character) || character == '_') ||
                    pair.Value is null || pair.Value.Length > 4096 || pair.Value.Contains('\0') ||
                    pair.Value.Contains('\r') || pair.Value.Contains('\n'))
                    throw new ArgumentException("MCP server environment contains an invalid key or value.", nameof(spec));
            }
        }

        if (spec.AppContainerContext is { } configuredAppContainer)
        {
            var allowedRoots = new[]
            {
                configuredAppContainer.WorkspacePath,
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                Environment.GetFolderPath(Environment.SpecialFolder.Windows)
            }.Where(path => !string.IsNullOrWhiteSpace(path));
            if (spec.McpServers.Any(server => !allowedRoots.Any(root => IsWithinDirectory(server.Command, root))))
                throw new ArgumentException("AppContainer MCP executables must be staged in the run workspace or installed under Program Files/Windows.", nameof(spec));
        }

        ValidateExecutable(spec.ExecutablePath);
        ValidateLocalDirectory(spec.WorkingDirectory, nameof(spec.WorkingDirectory));
        if (spec.AppContainerContext is { } appContainer)
        {
            appContainer.EnsureUsable();
            if (!IsWithinDirectory(spec.WorkingDirectory, appContainer.WorkspacePath))
                throw new ArgumentException("AppContainer working directory must be inside its per-run workspace.", nameof(spec.WorkingDirectory));

            var executableRoots = new[]
            {
                appContainer.WorkspacePath,
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                Environment.GetFolderPath(Environment.SpecialFolder.Windows)
            }.Where(path => !string.IsNullOrWhiteSpace(path));
            if (!executableRoots.Any(root => IsWithinDirectory(spec.ExecutablePath, root)))
                throw new ArgumentException("AppContainer executable must be staged in the run workspace or installed under Program Files/Windows.", nameof(spec.ExecutablePath));
        }
    }

    private void ValidateAppContainerWorkingDirectory(string workingDirectory)
    {
        if (_appContainerContext is not null &&
            !IsWithinDirectory(workingDirectory, _appContainerContext.WorkspacePath))
            throw new ArgumentException("ACP session working directory must remain inside the AppContainer run workspace.", nameof(workingDirectory));
    }

    private static bool IsWithinDirectory(string path, string root)
    {
        var fullPath = Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        var fullRoot = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        return string.Equals(fullPath, fullRoot, StringComparison.OrdinalIgnoreCase) ||
            fullPath.StartsWith(fullRoot + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase) ||
            fullPath.StartsWith(fullRoot + Path.AltDirectorySeparatorChar, StringComparison.OrdinalIgnoreCase);
    }

    private static void ValidateExecutable(string path)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        if (!Path.IsPathFullyQualified(path) ||
            path.StartsWith(@"\\", StringComparison.Ordinal) ||
            !string.Equals(Path.GetExtension(path), ".exe", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("ACP executable must be an absolute local .exe path.", nameof(path));

        var fullPath = Path.GetFullPath(path);
        var root = Path.GetPathRoot(fullPath) ?? throw new ArgumentException("Executable path has no volume root.");
        if (new DriveInfo(root).DriveType != DriveType.Fixed)
            throw new ArgumentException("ACP executable must reside on a fixed local drive.");

        if (!File.Exists(fullPath))
            throw new FileNotFoundException("ACP executable was not found.", fullPath);

        var file = new FileInfo(fullPath);
        if ((file.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("ACP executable cannot be a reparse point.");

        ValidateNoReparseAncestors(Path.GetDirectoryName(fullPath)!);
    }

    private static void ValidateLocalDirectory(string path, string parameterName)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        if (!Path.IsPathFullyQualified(path) || path.StartsWith(@"\\", StringComparison.Ordinal))
            throw new ArgumentException("ACP working directory must be an absolute local path.", parameterName);

        var fullPath = Path.GetFullPath(path);
        var root = Path.GetPathRoot(fullPath) ?? throw new ArgumentException("Working directory has no volume root.");
        if (new DriveInfo(root).DriveType != DriveType.Fixed)
            throw new ArgumentException("ACP working directory must reside on a fixed local drive.", parameterName);
        if (!Directory.Exists(fullPath))
            throw new DirectoryNotFoundException($"ACP working directory does not exist: {fullPath}");

        ValidateNoReparseAncestors(fullPath);
    }

    private static void ValidateNoReparseAncestors(string path)
    {
        var current = new DirectoryInfo(path);
        while (current is not null)
        {
            if (current.Exists && (current.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new ArgumentException($"ACP path contains a reparse-point ancestor: {current.FullName}");
            current = current.Parent;
        }
    }

    private static bool ReadBoolean(JsonElement parent, string name) =>
        parent.ValueKind == JsonValueKind.Object &&
        parent.TryGetProperty(name, out var value) &&
        value.ValueKind == JsonValueKind.True;

    private static bool ReadObject(JsonElement parent, string name) =>
        parent.ValueKind == JsonValueKind.Object &&
        parent.TryGetProperty(name, out var value) &&
        value.ValueKind == JsonValueKind.Object;

    private static string? ReadString(JsonElement parent, string name) =>
        parent.ValueKind == JsonValueKind.Object &&
        parent.TryGetProperty(name, out var value) &&
        value.ValueKind == JsonValueKind.String
            ? value.GetString()
            : null;

    private static string GetRequiredString(JsonElement parent, string name)
    {
        var value = ReadString(parent, name);
        if (string.IsNullOrWhiteSpace(value))
            throw new AcpProtocolException($"ACP response is missing required string '{name}'.");
        return value;
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed)
            return;
        _disposed = true;

        try
        {
            try { _input.Dispose(); }
            catch (ObjectDisposedException) { }
            catch (IOException) { }

            try
            {
                using var gracefulTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(2));
                await _process.WaitForExitAsync(gracefulTimeout.Token).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                // The complete Job Object tree is terminated below after the graceful window.
            }

            // Terminate and drain the complete process tree before deleting its workspace.
            try { _job.TerminateAndWait(TimeSpan.FromSeconds(5), 1); }
            catch (ObjectDisposedException) { }
            catch (Win32Exception) { }
            catch (TimeoutException) { }
            finally { _job.Dispose(); }
            _process.Exited -= OnRootProcessExited;

            try
            {
                using var finalWait = new CancellationTokenSource(TimeSpan.FromSeconds(2));
                await _process.WaitForExitAsync(finalWait.Token).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                try { if (!_process.HasExited) _process.Kill(entireProcessTree: true); }
                catch (InvalidOperationException) { }
                catch (Win32Exception) { }
                try
                {
                    using var killTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(2));
                    await _process.WaitForExitAsync(killTimeout.Token).ConfigureAwait(false);
                }
                catch (OperationCanceledException) { }
            }

            try
            {
                _hasExited = _process.HasExited;
                _exitCode = _hasExited ? _process.ExitCode : null;
            }
            catch (InvalidOperationException)
            {
                _hasExited = false;
                _exitCode = null;
            }

            _lifetime.Cancel();
            try { await _readerTask.ConfigureAwait(false); } catch (OperationCanceledException) { }
            try { await _stderrTask.ConfigureAwait(false); } catch (OperationCanceledException) { }
            _events.Writer.TryComplete();
            FailPending(new ObjectDisposedException(nameof(AcpProcessSession)));
            _input.Dispose();
            _output.Dispose();
            _stderrReader.Dispose();
            _writeLock.Dispose();
            _promptLock.Dispose();
            _lifetime.Dispose();
            _process.Dispose();
        }
        finally
        {
            _appContainerContext?.Dispose();
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct NativeFileTime
    {
        public uint Low;
        public uint High;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint GetProcessId(IntPtr process);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetExitCodeProcess(IntPtr process, out uint exitCode);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetProcessTimes(
        IntPtr process,
        out NativeFileTime creation,
        out NativeFileTime exit,
        out NativeFileTime kernel,
        out NativeFileTime user);

    private sealed class BoundedLineReader
    {
        private readonly Stream _stream;
        private readonly int _maximumBytes;
        private readonly byte[] _buffer = new byte[8192];
        private readonly MemoryStream _line = new();
        private int _offset;
        private int _available;

        public BoundedLineReader(Stream stream, int maximumBytes)
        {
            _stream = stream;
            _maximumBytes = maximumBytes;
        }

        public async Task<string?> ReadLineAsync(CancellationToken cancellationToken)
        {
            _line.SetLength(0);
            while (true)
            {
                if (_offset >= _available)
                {
                    _available = await _stream.ReadAsync(_buffer.AsMemory(), cancellationToken).ConfigureAwait(false);
                    _offset = 0;
                    if (_available == 0)
                    {
                        if (_line.Length == 0)
                            return null;
                        throw new EndOfStreamException("ACP stdout ended in the middle of a JSONL message.");
                    }
                }

                var newline = Array.IndexOf(_buffer, (byte)'\n', _offset, _available - _offset);
                var take = newline >= 0 ? newline - _offset : _available - _offset;
                if (take > 0)
                    _line.Write(_buffer, _offset, take);
                _offset += take + (newline >= 0 ? 1 : 0);

                if (_line.Length > _maximumBytes)
                    throw new AcpProtocolException("ACP inbound JSONL message exceeded the configured byte limit.");

                if (newline >= 0)
                {
                    var bytes = _line.ToArray();
                    var length = bytes.Length > 0 && bytes[^1] == (byte)'\r' ? bytes.Length - 1 : bytes.Length;
                    try
                    {
                        return StrictUtf8.GetString(bytes, 0, length);
                    }
                    catch (DecoderFallbackException exception)
                    {
                        throw new AcpProtocolException("ACP stdout contained invalid UTF-8.", exception);
                    }
                }
            }
        }
    }
}
