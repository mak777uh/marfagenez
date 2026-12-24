using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;
using Marfagenez.Harness.Acp;
using Marfagenez.Harness.Broker;

namespace Marfagenez.Harness.Host;

/// <summary>
/// Binds the trusted ACP process/session supervisor to broker-owned task and lease authority.
/// Actor session digests remain internal to the trusted host and are never returned to a harness.
/// </summary>
public sealed class BrokerBackedHarnessGroup : IAsyncDisposable
{
    private readonly BrokerIdempotencyLedger _ledger;
    private readonly HarnessGroupSupervisor _group;
    private readonly string _hostInstanceId;
    private readonly Dictionary<string, BrokerTaskActorSession> _actorSessions = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _packageSids = new(StringComparer.Ordinal);
    private readonly Dictionary<string, GatewayHostSession> _gatewaySessions = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly BrokerTaskRunDescriptor _task;
    private readonly CancellationTokenSource _monitorCancellation = new();
    private readonly Task _monitorTask;
    private int _disposeStarted;
    private bool _disposed;
    public string? LastSupervisorError { get; private set; }

    private sealed class GatewayHostSession : IAsyncDisposable
    {
        private readonly BrokerNamedPipeEndpoint _endpoint;
        private readonly CancellationTokenSource _cancellation;
        private readonly Task _serverTask;
        private int _disposed;

        internal GatewayHostSession(
            BrokerNamedPipeEndpoint endpoint,
            CancellationTokenSource cancellation,
            Task serverTask,
            AcpMcpServerSpec serverSpec)
        {
            _endpoint = endpoint;
            _cancellation = cancellation;
            _serverTask = serverTask;
            ServerSpec = serverSpec;
        }

        internal AcpMcpServerSpec ServerSpec { get; }
        internal bool HasTerminated => _serverTask.IsCompleted;
        internal string? Failure => _serverTask.Exception?.GetBaseException().Message;

        public async ValueTask DisposeAsync()
        {
            if (Interlocked.Exchange(ref _disposed, 1) != 0)
                return;
            _cancellation.Cancel();
            await _endpoint.DisposeAsync().ConfigureAwait(false);
            try
            {
                await _serverTask.WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
            }
            catch (OperationCanceledException) { }
            catch (TimeoutException)
            {
                throw new TimeoutException("Broker gateway server did not stop within five seconds.");
            }
            finally
            {
                _cancellation.Dispose();
            }
        }
    }

    private GatewayHostSession CreateGatewaySession(
        string agentId,
        string packageSid,
        string workingDirectory)
    {
        var sourceDirectory = AppContext.BaseDirectory;
        var sourceExecutable = Path.Combine(sourceDirectory, "Marfagenez.Broker.McpGateway.exe");
        if (!File.Exists(sourceExecutable))
            throw new FileNotFoundException("Trusted broker MCP gateway apphost is not packaged with the Host.", sourceExecutable);

        var gatewayDirectory = Path.Combine(workingDirectory, ".mfz-broker-gateway");
        Directory.CreateDirectory(gatewayDirectory);
        foreach (var source in Directory.EnumerateFiles(sourceDirectory, "Marfagenez.Broker.McpGateway.*"))
            File.Copy(source, Path.Combine(gatewayDirectory, Path.GetFileName(source)), overwrite: true);
        var executable = Path.Combine(gatewayDirectory, Path.GetFileName(sourceExecutable));

        var endpoint = BrokerNamedPipeEndpoint.Create(packageSid,
            (pid, started, sid, token) => VerifyGatewayPeerAsync(agentId, pid, started, sid, token));
        var cancellation = new CancellationTokenSource();
        var serverTask = Task.Run(() => BrokerGatewayServer.RunAsync(this, agentId, endpoint, cancellation.Token));
        var serverSpec = new AcpMcpServerSpec(
            "marfagenez-broker",
            executable,
            ["--pipe-name", endpoint.PipeName, "--nonce", endpoint.Nonce],
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase));
        return new GatewayHostSession(endpoint, cancellation, serverTask, serverSpec);
    }

    private BrokerBackedHarnessGroup(BrokerIdempotencyLedger ledger, BrokerTaskRunDescriptor task, string hostInstanceId)
    {
        _ledger = ledger;
        _task = task;
        _hostInstanceId = hostInstanceId;
        _group = new HarnessGroupSupervisor();
        _monitorTask = Task.Run(MonitorAsync);
    }

    public string TaskRunId => _task.TaskRunId;
    public string RunId => _task.RunId;
    public string TaskId => _task.TaskId;
    public int Attempt => _task.Attempt;
    public string MainAgentId => _task.MainAgentId;

    public static async Task<BrokerBackedHarnessGroup> CreateAsync(
        BrokerIdempotencyLedger ledger, string runId, string taskRunId, string mainAgentId,
        string hostInstanceId, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(ledger);
        if (string.IsNullOrWhiteSpace(hostInstanceId) || hostInstanceId.Length > 128 ||
            hostInstanceId.Any(character => !(char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-')))
            throw new ArgumentException("Host instance ID must be a bounded opaque identifier.", nameof(hostInstanceId));
        var task = await ledger.CreateTaskRunAsync(runId, taskRunId, mainAgentId, cancellationToken)
            .ConfigureAwait(false);
        return new BrokerBackedHarnessGroup(ledger, task, hostInstanceId);
    }

    public async Task<HarnessAgentSnapshot> StartMainAsync(
        AcpLaunchSpec launchSpec, string workingDirectory, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(launchSpec);
        var appContainerContext = launchSpec.AppContainerContext;
        try
        {
            await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
            try
            {
                ThrowIfDisposed();
                if (_actorSessions.ContainsKey(_task.MainAgentId))
                    throw new InvalidOperationException("Broker-backed main agent is already started.");
                var packageSid = appContainerContext?.PackageSid
                    ?? throw new InvalidOperationException("Broker-backed agents require a per-agent AppContainer package SID.");
                var gateway = CreateGatewaySession(_task.MainAgentId, packageSid, workingDirectory);
                _gatewaySessions.Add(_task.MainAgentId, gateway);
                var launchWithGateway = launchSpec with { BrokerMcpServers = [gateway.ServerSpec] };
                try
                {
                    var snapshot = await _group.StartMainAsync(_task.MainAgentId, launchWithGateway, workingDirectory,
                        cancellationToken).ConfigureAwait(false);
                    if (!await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false))
                        throw new InvalidOperationException("Main ACP process identity failed verification before lease issuance.");
                    var actorSession = await _ledger.IssueTaskAgentSessionAsync(
                        _task.TaskRunId, _task.MainAgentId, snapshot.ProcessId, snapshot.ProcessStartedAtUtc,
                        snapshot.NativeSessionId, _hostInstanceId, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Add(_task.MainAgentId, actorSession);
                    _packageSids.Add(_task.MainAgentId, packageSid);
                    return snapshot;
                }
                catch (Exception failure)
                {
                    try
                    {
                        await FailClosedCoreAsync().ConfigureAwait(false);
                    }
                    catch (Exception cleanup)
                    {
                        throw new AggregateException("Main harness start failed and fail-closed cleanup also failed.", failure, cleanup);
                    }
                    throw;
                }
            }
            finally
            {
                _gate.Release();
            }
        }
        catch
        {
            appContainerContext?.Dispose();
            throw;
        }
    }
    public async Task<HarnessAgentSnapshot> StartWorkerAsync(
        string agentId, HarnessAgentRole role, AcpLaunchSpec launchSpec, string workingDirectory,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(launchSpec);
        var appContainerContext = launchSpec.AppContainerContext;
        try
        {
            if (!Enum.IsDefined(role) || role == HarnessAgentRole.Main)
                throw new ArgumentOutOfRangeException(nameof(role), "A valid non-Main worker role is required.");
            await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
            try
            {
                ThrowIfDisposed();
                if (!_actorSessions.ContainsKey(_task.MainAgentId))
                    throw new InvalidOperationException("A broker-backed worker requires an active leased Main agent.");
                var packageSid = appContainerContext?.PackageSid
                    ?? throw new InvalidOperationException("Broker-backed agents require a per-agent AppContainer package SID.");
                var gateway = CreateGatewaySession(agentId, packageSid, workingDirectory);
                _gatewaySessions.Add(agentId, gateway);
                var launchWithGateway = launchSpec with { BrokerMcpServers = [gateway.ServerSpec] };
                HarnessAgentSnapshot snapshot;
                try
                {
                    snapshot = await _group.StartWorkerAsync(agentId, role, _task.MainAgentId, launchWithGateway,
                        workingDirectory, cancellationToken).ConfigureAwait(false);
                }
                catch
                {
                    _gatewaySessions.Remove(agentId);
                    await gateway.DisposeAsync().ConfigureAwait(false);
                    throw;
                }
                try
                {
                    await _ledger.RegisterTaskAgentAsync(_task.TaskRunId, agentId, role.ToString(),
                        _task.MainAgentId, cancellationToken).ConfigureAwait(false);
                    if (!await _group.VerifyProcessIdentityAsync(agentId, cancellationToken).ConfigureAwait(false))
                        throw new InvalidOperationException("Worker ACP process identity failed verification before lease issuance.");
                    var actorSession = await _ledger.IssueTaskAgentSessionAsync(
                        _task.TaskRunId, agentId, snapshot.ProcessId, snapshot.ProcessStartedAtUtc,
                        snapshot.NativeSessionId, _hostInstanceId, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Add(agentId, actorSession);
                    _packageSids.Add(agentId, packageSid);
                    return snapshot;
                }
                catch (Exception failure)
                {
                    try
                    {
                        await FailClosedCoreAsync().ConfigureAwait(false);
                    }
                    catch (Exception cleanup)
                    {
                        throw new AggregateException("Worker registration failed and fail-closed cleanup also failed.", failure, cleanup);
                    }
                    throw;
                }
            }
            finally
            {
                _gate.Release();
            }
        }
        catch
        {
            appContainerContext?.Dispose();
            throw;
        }
    }
    /// <summary>
    /// Authenticates a gateway process using the package SID read from its OS token
    /// and exact membership in the owning ACP agent's Job Object. The observed SID
    /// must come from the trusted named-pipe peer inspector, never MCP arguments.
    /// </summary>
    internal async Task<bool> VerifyGatewayPeerAsync(
        string agentId,
        int processId,
        DateTimeOffset processStartedAtUtc,
        string observedPackageSid,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentException.ThrowIfNullOrWhiteSpace(observedPackageSid);
        if (processId <= 0)
            return false;

        // A gateway may connect immediately after session/new while the trusted
        // host is still issuing the actor lease. Wait briefly for that binding;
        // never accept the peer on process/package identity alone.
        for (var attempt = 0; attempt < 100; attempt++)
        {
            string? expectedPackageSid = null;
            bool actorReady;
            await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
            try
            {
                if (_disposed)
                    return false;
                actorReady = _actorSessions.ContainsKey(agentId);
                if (actorReady)
                    _packageSids.TryGetValue(agentId, out expectedPackageSid);
            }
            finally
            {
                _gate.Release();
            }

            if (actorReady && expectedPackageSid is not null)
            {
                if (!string.Equals(expectedPackageSid, observedPackageSid, StringComparison.Ordinal))
                    return false;
                if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
                    return false;
                return await _group.VerifyDescendantProcessIdentityAsync(
                    agentId, processId, processStartedAtUtc, cancellationToken).ConfigureAwait(false);
            }

            await Task.Delay(TimeSpan.FromMilliseconds(50), cancellationToken).ConfigureAwait(false);
        }
        return false;
    }

    internal async Task<BrokerTaskDescription> DescribeTaskAsync(
        string agentId,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        BrokerTaskActorSession actorSession;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_actorSessions.TryGetValue(agentId, out actorSession!))
                throw new UnauthorizedAccessException("Task description requires a current broker actor session.");
        }
        finally
        {
            _gate.Release();
        }
        return await _ledger.DescribeTaskForActorAsync(_task.TaskRunId, actorSession, cancellationToken)
            .ConfigureAwait(false);
    }

    internal async Task<BrokerLedgerResult> AppendCheckpointFromGatewayAsync(
        string agentId,
        Guid operationId,
        JsonElement checkpointElement,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        if (operationId == Guid.Empty || checkpointElement.ValueKind != JsonValueKind.Object)
            throw new ArgumentException("Gateway checkpoint request identity or payload is invalid.");

        BrokerTaskActorSession actorSession;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_actorSessions.TryGetValue(agentId, out actorSession!))
                throw new UnauthorizedAccessException("Checkpoint append requires a current broker actor session.");
        }
        finally
        {
            _gate.Release();
        }

        var options = new JsonSerializerOptions(JsonSerializerDefaults.Web)
        {
            MaxDepth = 16,
            UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow
        };
        var checkpoint = JsonSerializer.Deserialize<BrokerTaskCheckpoint>(
            checkpointElement.GetRawText(), options)
            ?? throw new InvalidDataException("Gateway checkpoint payload is invalid.");
        checkpoint = checkpoint with
        {
            TaskRunId = _task.TaskRunId,
            TaskId = _task.TaskId,
            RunId = _task.RunId,
            Attempt = _task.Attempt,
            AgentId = agentId,
            Role = actorSession.Role,
            AgentLeaseEpoch = actorSession.LeaseEpoch
        };
        var canonicalCheckpoint = BrokerTaskJournalRules.SerializeCanonicalCheckpoint(checkpoint);
        using var checkpointDocument = JsonDocument.Parse(canonicalCheckpoint);
        var envelope = JsonSerializer.SerializeToUtf8Bytes(new
        {
            schemaVersion = 1,
            taskId = _task.TaskId,
            runId = _task.RunId,
            attempt = _task.Attempt,
            operationId,
            bindingDigest = _task.BindingDigest,
            operation = BrokerOperations.TaskCheckpointAppend,
            arguments = new { checkpoint = checkpointDocument.RootElement }
        }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
        var parsed = BrokerWireCodec.Parse(envelope);
        if (!parsed.IsValid || parsed.Request is null)
            throw new InvalidDataException("Broker rejected the canonical gateway checkpoint envelope.");
        return await AppendCheckpointAsync(agentId, parsed.Request, cancellationToken).ConfigureAwait(false);
    }

    public async Task<BrokerLedgerResult> AppendCheckpointAsync(
        string agentId, BrokerWireRequest request, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentNullException.ThrowIfNull(request);
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            throw new InvalidOperationException("Checkpoint denied because no live broker lease is bound to this harness process.");
        BrokerTaskActorSession actorSession;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_actorSessions.TryGetValue(agentId, out actorSession!))
                throw new InvalidOperationException("No broker-issued actor session is active for this harness agent.");
        }
        finally
        {
            _gate.Release();
        }
        return await _ledger.AppendTaskCheckpointAsync(request, actorSession, cancellationToken).ConfigureAwait(false);
    }

    public async Task<string> PromptAsync(string agentId, string prompt, CancellationToken cancellationToken = default)
    {
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            throw new InvalidOperationException("Prompt denied because no live broker lease is bound to this harness process.");
        return await _group.PromptAsync(agentId, prompt, cancellationToken).ConfigureAwait(false);
    }

    public async IAsyncEnumerable<AcpSessionEvent> ReadEventsAsync(
        string agentId, [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            throw new InvalidOperationException("Event stream unavailable because no live broker lease is bound to this harness process.");
        await foreach (var item in _group.ReadEventsAsync(agentId, cancellationToken).ConfigureAwait(false))
            yield return item;
    }

    public async Task<IReadOnlyList<HarnessAgentSnapshot>> GetSnapshotAsync(CancellationToken cancellationToken = default)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            var snapshot = await _group.GetSnapshotAsync(cancellationToken).ConfigureAwait(false);
            var mainLive = snapshot.Any(agent => agent.AgentId == _task.MainAgentId && agent.IsAlive) &&
                await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false);
            if (!mainLive)
            {
                await FailClosedCoreAsync().ConfigureAwait(false);
                return Array.Empty<HarnessAgentSnapshot>();
            }
            var failedGateway = _gatewaySessions.FirstOrDefault(pair => pair.Value.HasTerminated);
            if (!string.IsNullOrEmpty(failedGateway.Key))
            {
                LastSupervisorError = failedGateway.Value.Failure ?? "A broker gateway endpoint exited unexpectedly.";
                await FailClosedCoreAsync().ConfigureAwait(false);
                return Array.Empty<HarnessAgentSnapshot>();
            }
            var liveIds = snapshot.Where(agent => agent.IsAlive).Select(agent => agent.AgentId).ToHashSet(StringComparer.Ordinal);
            var stale = _actorSessions.Where(pair => !liveIds.Contains(pair.Key)).ToArray();
            try
            {
                foreach (var pair in stale)
                {
                    await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, pair.Value, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Remove(pair.Key);
                    _packageSids.Remove(pair.Key);
                    if (_gatewaySessions.Remove(pair.Key, out var staleGateway))
                        await staleGateway.DisposeAsync().ConfigureAwait(false);
                }
            }
            catch
            {
                await FailClosedCoreAsync().ConfigureAwait(false);
                throw;
            }
            return snapshot;
        }
        finally
        {
            _gate.Release();
        }
    }
    public async Task StopAgentAsync(string agentId, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        if (string.Equals(agentId, _task.MainAgentId, StringComparison.Ordinal))
        {
            await FailClosedAsync(cancellationToken).ConfigureAwait(false);
            return;
        }
        GatewayHostSession? gateway = null;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (_actorSessions.TryGetValue(agentId, out var actorSession))
            {
                await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, actorSession, cancellationToken).ConfigureAwait(false);
                _actorSessions.Remove(agentId);
                _packageSids.Remove(agentId);
            }
            _gatewaySessions.Remove(agentId, out gateway);
        }
        finally
        {
            _gate.Release();
        }
        if (gateway is not null)
            await gateway.DisposeAsync().ConfigureAwait(false);
        await _group.StopAgentAsync(agentId, cancellationToken).ConfigureAwait(false);
    }
    public async ValueTask DisposeAsync()
    {
        if (Interlocked.Exchange(ref _disposeStarted, 1) != 0)
        {
            await _monitorTask.ConfigureAwait(false);
            return;
        }

        _monitorCancellation.Cancel();
        Exception? failure = null;
        try
        {
            await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            failure = exception;
            LastSupervisorError = exception.Message;
        }

        try
        {
            await _monitorTask.ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            failure = failure is null ? exception : new AggregateException(failure, exception);
            LastSupervisorError = failure.Message;
        }
        finally
        {
            _monitorCancellation.Dispose();
        }

        if (failure is not null)
            throw failure;
    }

    private async Task MonitorAsync()
    {
        var cancellationToken = _monitorCancellation.Token;
        try
        {
            while (true)
            {
                await Task.Delay(TimeSpan.FromMilliseconds(250), cancellationToken).ConfigureAwait(false);
                try
                {
                    var snapshot = await GetSnapshotAsync(cancellationToken).ConfigureAwait(false);
                    if (snapshot.Count == 0)
                        return;
                }
                catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception exception)
                {
                    LastSupervisorError = exception.Message;
                    try
                    {
                        await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
                    }
                    catch (Exception cleanupError)
                    {
                        LastSupervisorError = new AggregateException(exception, cleanupError).Message;
                    }
                    return;
                }
            }
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
        }
    }

    private async Task<bool> IsLeasedAgentLiveAsync(string agentId, CancellationToken cancellationToken)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_actorSessions.ContainsKey(agentId))
                return false;
        }
        finally
        {
            _gate.Release();
        }
        if (!await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false))
        {
            await FailClosedAsync(cancellationToken).ConfigureAwait(false);
            return false;
        }
        if (await _group.VerifyProcessIdentityAsync(agentId, cancellationToken).ConfigureAwait(false))
            return true;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            if (_actorSessions.TryGetValue(agentId, out var stale))
            {
                try
                {
                    await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, stale, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Remove(agentId);
                    _packageSids.Remove(agentId);
                    if (_gatewaySessions.Remove(agentId, out var staleGateway))
                        await staleGateway.DisposeAsync().ConfigureAwait(false);
                }
                catch
                {
                    await FailClosedCoreAsync().ConfigureAwait(false);
                    throw;
                }
            }
        }
        finally
        {
            _gate.Release();
        }
        return false;
    }

    private async Task FailClosedAsync(CancellationToken cancellationToken)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            if (_disposed)
                return;
            await FailClosedCoreAsync().ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    private async Task FailClosedCoreAsync()
    {
        _disposed = true;
        var sessions = _actorSessions.ToArray();
        _actorSessions.Clear();
        _packageSids.Clear();
        var gateways = _gatewaySessions.Values.ToArray();
        _gatewaySessions.Clear();
        List<Exception>? errors = null;
        foreach (var pair in sessions)
        {
            try
            {
                await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, pair.Value).ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                (errors ??= []).Add(exception);
            }
        }
        foreach (var gateway in gateways)
        {
            try
            {
                await gateway.DisposeAsync().ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                (errors ??= []).Add(exception);
            }
        }
        try
        {
            await _ledger.RevokeRunAsync(_task.RunId).ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            (errors ??= []).Add(exception);
        }
        try
        {
            await _group.DisposeAsync().ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            (errors ??= []).Add(exception);
        }
        if (errors is not null)
            throw new AggregateException("Broker-backed harness fail-closed cleanup encountered errors.", errors);
    }

    private void ThrowIfDisposed()
    {
        if (_disposed)
            throw new ObjectDisposedException(nameof(BrokerBackedHarnessGroup));
    }
}
