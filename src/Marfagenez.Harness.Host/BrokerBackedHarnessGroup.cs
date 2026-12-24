using System.Runtime.CompilerServices;
using System.Text.Json;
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
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly BrokerTaskRunDescriptor _task;
    private bool _disposed;

    private BrokerBackedHarnessGroup(
        BrokerIdempotencyLedger ledger, BrokerTaskRunDescriptor task, string hostInstanceId)
    {
        _ledger = ledger;
        _task = task;
        _hostInstanceId = hostInstanceId;
        _group = new HarnessGroupSupervisor();
    }

    public string TaskRunId => _task.TaskRunId;
    public string RunId => _task.RunId;
    public string TaskId => _task.TaskId;
    public int Attempt => _task.Attempt;
    public string MainAgentId => _task.MainAgentId;

    public static async Task<BrokerBackedHarnessGroup> CreateAsync(
        BrokerIdempotencyLedger ledger,
        string runId,
        string taskRunId,
        string mainAgentId,
        string hostInstanceId,
        CancellationToken cancellationToken = default)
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
        AcpLaunchSpec launchSpec, string workingDirectory,
        CancellationToken cancellationToken = default,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy = null)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (_actorSessions.ContainsKey(_task.MainAgentId))
                throw new InvalidOperationException("Broker-backed main agent is already started.");
            var snapshot = await _group.StartMainAsync(_task.MainAgentId, launchSpec, workingDirectory,
                cancellationToken, permissionPolicy).ConfigureAwait(false);
            try
            {
                if (!await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false))
                    throw new InvalidOperationException("Main ACP process identity failed verification before lease issuance.");
                var actorSession = await _ledger.IssueTaskAgentSessionAsync(
                    _task.TaskRunId, _task.MainAgentId, snapshot.ProcessId, snapshot.ProcessStartedAtUtc,
                    snapshot.NativeSessionId, _hostInstanceId, cancellationToken).ConfigureAwait(false);
                _actorSessions.Add(_task.MainAgentId, actorSession);
                return snapshot;
            }
            catch
            {
                await FailClosedAsync().ConfigureAwait(false);
                throw;
            }
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<HarnessAgentSnapshot> StartWorkerAsync(
        string agentId, HarnessAgentRole role, AcpLaunchSpec launchSpec, string workingDirectory,
        CancellationToken cancellationToken = default,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy = null)
    {
        if (role == HarnessAgentRole.Main)
            throw new ArgumentException("Worker role cannot be Main.", nameof(role));
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_actorSessions.ContainsKey(_task.MainAgentId))
                throw new InvalidOperationException("A broker-backed worker requires an active leased Main agent.");
            var snapshot = await _group.StartWorkerAsync(agentId, role, _task.MainAgentId, launchSpec,
                workingDirectory, cancellationToken, permissionPolicy).ConfigureAwait(false);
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
                return snapshot;
            }
            catch
            {
                await FailClosedAsync().ConfigureAwait(false);
                throw;
            }
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<BrokerLedgerResult> AppendCheckpointAsync(
        string agentId, BrokerWireRequest request, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentNullException.ThrowIfNull(request);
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
        if (!await _group.VerifyProcessIdentityAsync(agentId, cancellationToken).ConfigureAwait(false))
        {
            await RevokeActorSessionAsync(agentId, actorSession, cancellationToken).ConfigureAwait(false);
            throw new InvalidOperationException("Checkpoint denied because the bound ACP process identity is no longer live.");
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
        var snapshot = await _group.GetSnapshotAsync(cancellationToken).ConfigureAwait(false);
        var liveIds = snapshot.Select(agent => agent.AgentId).ToHashSet(StringComparer.Ordinal);
        KeyValuePair<string, BrokerTaskActorSession>[] stale;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            stale = _actorSessions.Where(pair => !liveIds.Contains(pair.Key)).ToArray();
            foreach (var pair in stale)
                _actorSessions.Remove(pair.Key);
        }
        finally
        {
            _gate.Release();
        }
        foreach (var pair in stale)
            await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, pair.Value, cancellationToken).ConfigureAwait(false);
        return snapshot;
    }

    public async Task StopAgentAsync(string agentId, CancellationToken cancellationToken = default)
    {
        BrokerTaskActorSession? actorSession = null;
        KeyValuePair<string, BrokerTaskActorSession>[] revokeAll = [];
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (string.Equals(agentId, _task.MainAgentId, StringComparison.Ordinal))
            {
                revokeAll = _actorSessions.ToArray();
                _actorSessions.Clear();
            }
            else if (_actorSessions.Remove(agentId, out var existing))
            {
                actorSession = existing;
            }
        }
        finally
        {
            _gate.Release();
        }
        if (revokeAll.Length > 0)
        {
            foreach (var pair in revokeAll)
                await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, pair.Value, cancellationToken).ConfigureAwait(false);
        }
        else if (actorSession is not null)
        {
            await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, actorSession, cancellationToken).ConfigureAwait(false);
        }
        await _group.StopAgentAsync(agentId, cancellationToken).ConfigureAwait(false);
    }

    public async ValueTask DisposeAsync()
    {
        KeyValuePair<string, BrokerTaskActorSession>[] sessions;
        await _gate.WaitAsync().ConfigureAwait(false);
        try
        {
            if (_disposed)
                return;
            _disposed = true;
            sessions = _actorSessions.ToArray();
            _actorSessions.Clear();
        }
        finally
        {
            _gate.Release();
        }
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
        _gate.Dispose();
        if (errors is not null)
            throw new AggregateException("Broker-backed harness group cleanup encountered errors.", errors);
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
        if (await _group.VerifyProcessIdentityAsync(agentId, cancellationToken).ConfigureAwait(false))
            return true;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            if (_actorSessions.Remove(agentId, out var actorSession))
                await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, actorSession, cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
        return false;
    }

    private async Task RevokeActorSessionAsync(
        string agentId, BrokerTaskActorSession actorSession, CancellationToken cancellationToken)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            if (_actorSessions.TryGetValue(agentId, out var current) && current == actorSession)
                _actorSessions.Remove(agentId);
        }
        finally
        {
            _gate.Release();
        }
        await _ledger.RevokeTaskAgentSessionAsync(_task.TaskRunId, actorSession, cancellationToken).ConfigureAwait(false);
    }

    private async Task FailClosedAsync()
    {
        try { await _ledger.RevokeRunAsync(_task.RunId).ConfigureAwait(false); } catch { }
        try { await _group.DisposeAsync().ConfigureAwait(false); } catch { }
        _actorSessions.Clear();
    }

    private void ThrowIfDisposed()
    {
        if (_disposed)
            throw new ObjectDisposedException(nameof(BrokerBackedHarnessGroup));
    }
}
