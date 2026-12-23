using System.Diagnostics;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Text.Json;
using Marfagenez.Harness.Acp;

namespace Marfagenez.Harness.Host;

public enum HarnessAgentRole
{
    Main,
    Planner,
    Implementer,
    Reviewer,
    Researcher
}

public sealed record HarnessAgentSnapshot(
    string AgentId,
    HarnessAgentRole Role,
    string? ParentAgentId,
    int ProcessId,
    DateTimeOffset ProcessStartedAtUtc,
    string NativeSessionId,
    string AgentName,
    string AgentVersion,
    bool IsAlive);

/// <summary>
/// Trusted outer-process supervisor for one main native harness and up to four
/// persistent worker harnesses. It coordinates ACP process/session lifecycles
/// without implementing an agent loop or replacing native harness tools/plugins.
/// Broker authorization and durable task recovery are separate integrations.
/// </summary>
public sealed class HarnessGroupSupervisor : IAsyncDisposable
{
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly Dictionary<string, ManagedAgent> _agents = new(StringComparer.Ordinal);
    private readonly CancellationTokenSource _monitorCancellation = new();
    private readonly Task _monitorTask;
    private string? _mainAgentId;
    private bool _disposed;

    public HarnessGroupSupervisor() => _monitorTask = Task.Run(MonitorMainAsync);

    public string? LastSupervisorError { get; private set; }

    public async Task<HarnessAgentSnapshot> StartMainAsync(
        string agentId,
        AcpLaunchSpec launchSpec,
        string workingDirectory,
        CancellationToken cancellationToken = default,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy = null)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (_mainAgentId is not null)
                throw new InvalidOperationException("A harness group may contain exactly one main agent.");
            var snapshot = await StartAgentCoreAsync(agentId, HarnessAgentRole.Main, null,
                launchSpec, workingDirectory, permissionPolicy, cancellationToken).ConfigureAwait(false);
            _mainAgentId = agentId;
            return snapshot;
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<HarnessAgentSnapshot> StartWorkerAsync(
        string agentId,
        HarnessAgentRole role,
        string parentAgentId,
        AcpLaunchSpec launchSpec,
        string workingDirectory,
        CancellationToken cancellationToken = default,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy = null)
    {
        if (!Enum.IsDefined(role))
            throw new ArgumentOutOfRangeException(nameof(role));
        if (role == HarnessAgentRole.Main)
            throw new ArgumentException("Worker role cannot be Main.", nameof(role));
        ArgumentException.ThrowIfNullOrWhiteSpace(parentAgentId);
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (_mainAgentId is null || !string.Equals(parentAgentId, _mainAgentId, StringComparison.Ordinal))
                throw new InvalidOperationException("Workers must be direct children of the active main agent.");
            if (_agents.Count >= 5)
                throw new InvalidOperationException("A harness group is limited to one main and four workers.");
            if (_agents.Values.Any(agent => agent.Role == role))
                throw new InvalidOperationException($"Worker role {role} is already occupied.");
            return await StartAgentCoreAsync(agentId, role, parentAgentId,
                launchSpec, workingDirectory, permissionPolicy, cancellationToken).ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<IReadOnlyList<HarnessAgentSnapshot>> GetSnapshotAsync(
        CancellationToken cancellationToken = default)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            return _agents.Values
                .OrderBy(agent => agent.Role == HarnessAgentRole.Main ? 0 : 1)
                .ThenBy(agent => agent.Role)
                .Select(CreateSnapshot)
                .ToArray();
        }
        finally
        {
            _gate.Release();
        }
    }

    /// <summary>
    /// Verifies both the retained ACP process handle and the PID/start-time pair.
    /// The start-time comparison prevents a reused PID from being mistaken for the original agent.
    /// </summary>
    public async Task<bool> VerifyProcessIdentityAsync(
        string agentId,
        CancellationToken cancellationToken = default)
    {
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_agents.TryGetValue(agentId, out var agent) || agent.Session.HasExited)
                return false;
            try
            {
                using var process = Process.GetProcessById(agent.Session.ProcessId);
                if (process.HasExited)
                    return false;
                var currentStart = new DateTimeOffset(process.StartTime.ToUniversalTime());
                return currentStart == agent.Session.ProcessStartTimeUtc;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
            catch (Win32Exception) { return false; }
            catch (UnauthorizedAccessException) { return false; }
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<string> PromptAsync(
        string agentId,
        string prompt,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentNullException.ThrowIfNull(prompt);
        AcpProcessSession session;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_agents.TryGetValue(agentId, out var agent))
                throw new KeyNotFoundException($"Harness agent {agentId} is not registered.");
            session = agent.Session;
        }
        finally
        {
            _gate.Release();
        }
        return await session.PromptAsync(prompt, cancellationToken).ConfigureAwait(false);
    }

    public async IAsyncEnumerable<AcpSessionEvent> ReadEventsAsync(
        string agentId,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        AcpProcessSession session;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_agents.TryGetValue(agentId, out var agent))
                throw new KeyNotFoundException($"Harness agent {agentId} is not registered.");
            session = agent.Session;
        }
        finally
        {
            _gate.Release();
        }
        await foreach (var sessionEvent in session.ReadEventsAsync(cancellationToken).ConfigureAwait(false))
            yield return sessionEvent;
    }
    public async Task StopAgentAsync(
        string agentId,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_agents.ContainsKey(agentId))
                return;
            if (string.Equals(agentId, _mainAgentId, StringComparison.Ordinal))
            {
                try
                {
                    await DisposeAgentsCoreAsync().ConfigureAwait(false);
                }
                finally
                {
                    _mainAgentId = null;
                }
                return;
            }
            var agent = _agents[agentId];
            _agents.Remove(agentId);
            await agent.Session.DisposeAsync().ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    public async ValueTask DisposeAsync()
    {
        Exception? cleanupError = null;
        await _gate.WaitAsync().ConfigureAwait(false);
        try
        {
            if (_disposed)
                return;
            _disposed = true;
            _monitorCancellation.Cancel();
            try
            {
                await DisposeAgentsCoreAsync().ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                cleanupError = exception;
            }
            _mainAgentId = null;
        }
        finally
        {
            _gate.Release();
        }
        try
        {
            await _monitorTask.ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (_monitorCancellation.IsCancellationRequested)
        {
        }
        catch (Exception exception)
        {
            LastSupervisorError = exception.Message;
        }
        finally
        {
            _monitorCancellation.Dispose();
        }
        if (cleanupError is not null)
            throw cleanupError;
    }

    private async Task<HarnessAgentSnapshot> StartAgentCoreAsync(
        string agentId,
        HarnessAgentRole role,
        string? parentAgentId,
        AcpLaunchSpec launchSpec,
        string workingDirectory,
        Func<JsonElement, CancellationToken, ValueTask<AcpPermissionDecision>>? permissionPolicy,
        CancellationToken cancellationToken)
    {
        ValidateAgentId(agentId);
        ArgumentNullException.ThrowIfNull(launchSpec);
        var appContainerContext = launchSpec.AppContainerContext
            ?? throw new InvalidOperationException("HarnessGroupSupervisor requires a per-agent AppContainer context.");
        ArgumentException.ThrowIfNullOrWhiteSpace(workingDirectory);
        if (!Path.IsPathFullyQualified(workingDirectory) || !Directory.Exists(workingDirectory))
            throw new ArgumentException("Harness working directory must be an existing absolute directory.", nameof(workingDirectory));
        if (_agents.ContainsKey(agentId))
            throw new InvalidOperationException($"Agent ID {agentId} is already registered in this group.");

        AcpProcessSession session;
        try
        {
            session = await AcpProcessSession.StartAsync(launchSpec, permissionPolicy, cancellationToken)
                .ConfigureAwait(false);
        }
        catch
        {
            appContainerContext.Dispose();
            throw;
        }
        try
        {
            var nativeSessionId = await session.CreateSessionAsync(workingDirectory, cancellationToken)
                .ConfigureAwait(false);
            var capabilities = session.Capabilities
                ?? throw new InvalidOperationException("ACP initialize completed without agent capabilities.");
            if (string.IsNullOrWhiteSpace(capabilities.AgentName) || string.IsNullOrWhiteSpace(capabilities.AgentVersion))
                throw new InvalidOperationException("ACP agent identity is incomplete.");
            var agent = new ManagedAgent(agentId, role, parentAgentId, session, nativeSessionId,
                capabilities.AgentName, capabilities.AgentVersion);
            _agents.Add(agentId, agent);
            return CreateSnapshot(agent);
        }
        catch
        {
            await session.DisposeAsync().ConfigureAwait(false);
            throw;
        }
    }

    private async Task DisposeAgentsCoreAsync()
    {
        List<Exception>? errors = null;
        foreach (var agent in _agents.Values.Reverse().ToArray())
        {
            _agents.Remove(agent.AgentId);
            try
            {
                await agent.Session.DisposeAsync().ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                (errors ??= []).Add(exception);
            }
        }
        if (errors is not null)
            throw new AggregateException("One or more harness sessions failed to dispose cleanly.", errors);
    }

    private async Task MonitorMainAsync()
    {
        try
        {
            while (true)
            {
                await Task.Delay(TimeSpan.FromMilliseconds(250), _monitorCancellation.Token).ConfigureAwait(false);
                await _gate.WaitAsync(_monitorCancellation.Token).ConfigureAwait(false);
                try
                {
                    if (_disposed)
                        return;
                    if (_mainAgentId is not null && _agents.TryGetValue(_mainAgentId, out var main) && main.Session.HasExited)
                    {
                        try
                        {
                            await DisposeAgentsCoreAsync().ConfigureAwait(false);
                        }
                        catch (Exception exception)
                        {
                            LastSupervisorError = exception.Message;
                        }
                        finally
                        {
                            _mainAgentId = null;
                        }
                    }
                }
                finally
                {
                    _gate.Release();
                }
            }
        }
        catch (OperationCanceledException) when (_monitorCancellation.IsCancellationRequested)
        {
        }
    }

    private static HarnessAgentSnapshot CreateSnapshot(ManagedAgent agent) => new(
        agent.AgentId, agent.Role, agent.ParentAgentId, agent.Session.ProcessId,
        agent.Session.ProcessStartTimeUtc, agent.NativeSessionId, agent.AgentName,
        agent.AgentVersion, !agent.Session.HasExited);

    private static void ValidateAgentId(string agentId)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        if (agentId.Length > 128 || agentId.Any(character =>
                !(char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-')))
            throw new ArgumentException("Agent ID must be 1–128 ASCII letters, digits, dot, underscore or hyphen.", nameof(agentId));
    }

    private void ThrowIfDisposed()
    {
        if (_disposed)
            throw new ObjectDisposedException(nameof(HarnessGroupSupervisor));
    }

    private sealed record ManagedAgent(
        string AgentId,
        HarnessAgentRole Role,
        string? ParentAgentId,
        AcpProcessSession Session,
        string NativeSessionId,
        string AgentName,
        string AgentVersion);
}
