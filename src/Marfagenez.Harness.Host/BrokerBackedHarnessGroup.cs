using System.Runtime.CompilerServices;
using System.Text;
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
    private readonly string? _gatewayPackageDirectory;
    private readonly Dictionary<string, BrokerTaskActorSession> _actorSessions = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _packageSids = new(StringComparer.Ordinal);
    private readonly Dictionary<string, GatewayRuntime> _gatewayRuntimes = new(StringComparer.Ordinal);

    private sealed record PendingGateway(
        BrokerNamedPipeEndpoint Endpoint,
        CancellationTokenSource AcceptCancellation,
        Task<BrokerNamedPipeConnection> AcceptTask,
        AcpLaunchSpec LaunchSpec,
        string DiagnosticPath);

    private sealed class GatewayRuntime(
        BrokerNamedPipeConnection connection,
        CancellationTokenSource cancellation) : IAsyncDisposable
    {
        internal BrokerNamedPipeConnection Connection { get; } = connection;
        internal CancellationTokenSource Cancellation { get; } = cancellation;
        internal Task<long>? DispatchTask { get; set; }
        private int _disposeStarted;

        public async ValueTask DisposeAsync()
        {
            if (Interlocked.Exchange(ref _disposeStarted, 1) != 0)
                return;
            List<Exception>? failures = null;
            try
            {
                try { Cancellation.Cancel(); }
                catch (Exception exception) { (failures ??= []).Add(exception); }
                try { await Connection.DisposeAsync().ConfigureAwait(false); }
                catch (Exception exception) { (failures ??= []).Add(exception); }
                if (DispatchTask is not null)
                {
                    try
                    {
                        await DispatchTask.WaitAsync(TimeSpan.FromSeconds(5)).ConfigureAwait(false);
                    }
                    catch (Exception exception) when (Cancellation.IsCancellationRequested &&
                        (exception is OperationCanceledException or IOException or ObjectDisposedException))
                    {
                    }
                    catch (Exception exception)
                    {
                        (failures ??= []).Add(exception);
                    }
                }
            }
            finally
            {
                Cancellation.Dispose();
            }
            if (failures is not null)
                throw new AggregateException("Gateway runtime cleanup encountered errors.", failures);
        }
    }
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly BrokerTaskRunDescriptor _task;
    private static readonly JsonSerializerOptions GatewayCheckpointJsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 16
    };

    private sealed record GatewayCheckpointPayload(
        long CheckpointSequence,
        string Phase,
        string Objective,
        IReadOnlyList<string> CompletedItems,
        IReadOnlyList<string> NextActions,
        IReadOnlyList<string> OpenQuestions,
        IReadOnlyList<string> Decisions,
        IReadOnlyList<string> FileClaims,
        IReadOnlyList<string> AcceptanceCriteria,
        IReadOnlyList<BrokerTaskTestResult> TestResults,
        IReadOnlyList<string> EvidenceSnapshotIds,
        string? RepositoryCommit,
        string? WorktreePatchDigest,
        BrokerTaskResourceUse ResourceUse,
        DateTimeOffset CreatedAtUtc);

    private readonly CancellationTokenSource _monitorCancellation = new();
    private readonly Task _monitorTask;
    private int _disposeStarted;
    private bool _disposed;
    public string? LastSupervisorError { get; private set; }

    private BrokerBackedHarnessGroup(
        BrokerIdempotencyLedger ledger,
        BrokerTaskRunDescriptor task,
        string hostInstanceId,
        string? gatewayPackageDirectory)
    {
        _ledger = ledger;
        _task = task;
        _hostInstanceId = hostInstanceId;
        _gatewayPackageDirectory = gatewayPackageDirectory;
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
        string hostInstanceId, CancellationToken cancellationToken = default,
        string? gatewayPackageDirectory = null)
    {
        ArgumentNullException.ThrowIfNull(ledger);
        if (string.IsNullOrWhiteSpace(hostInstanceId) || hostInstanceId.Length > 128 ||
            hostInstanceId.Any(character => !(char.IsAsciiLetterOrDigit(character) || character is '.' or '_' or '-')))
            throw new ArgumentException("Host instance ID must be a bounded opaque identifier.", nameof(hostInstanceId));
        var configuredGatewayDirectory = gatewayPackageDirectory ??
            Environment.GetEnvironmentVariable("MFZ_BROKER_MCP_GATEWAY_PACKAGE");
        if (configuredGatewayDirectory is not null &&
            (!Path.IsPathFullyQualified(configuredGatewayDirectory) || !Directory.Exists(configuredGatewayDirectory)))
            throw new ArgumentException("Gateway package directory must be an existing absolute directory.", nameof(gatewayPackageDirectory));
        var gatewayRoot = configuredGatewayDirectory is null ? null : Path.GetFullPath(configuredGatewayDirectory);
        var task = await ledger.CreateTaskRunAsync(runId, taskRunId, mainAgentId, cancellationToken)
            .ConfigureAwait(false);
        return new BrokerBackedHarnessGroup(ledger, task, hostInstanceId, gatewayRoot);
    }

    public async Task<HarnessAgentSnapshot> StartMainAsync(
        AcpLaunchSpec launchSpec, string workingDirectory, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(launchSpec);
        var appContainerContext = launchSpec.AppContainerContext;
        PendingGateway? pendingGateway = null;
        HarnessAgentSnapshot snapshot;
        try
        {
            await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
            try
            {
                ThrowIfDisposed();
                if (_actorSessions.ContainsKey(_task.MainAgentId))
                    throw new InvalidOperationException("Broker-backed main agent is already started.");
                try
                {
                    var packageSid = appContainerContext?.PackageSid
                        ?? throw new InvalidOperationException("Broker-backed agents require a per-agent AppContainer package SID.");
                    pendingGateway = await PrepareGatewayAsync(
                        _task.MainAgentId, launchSpec, packageSid, cancellationToken).ConfigureAwait(false);
                    var effectiveLaunchSpec = pendingGateway?.LaunchSpec ?? launchSpec;
                    snapshot = await _group.StartMainAsync(_task.MainAgentId, effectiveLaunchSpec,
                        workingDirectory, cancellationToken).ConfigureAwait(false);
                    if (!await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false))
                        throw new InvalidOperationException("Main ACP process identity failed verification before lease issuance.");
                    var actorSession = await _ledger.IssueTaskAgentSessionAsync(
                        _task.TaskRunId, _task.MainAgentId, snapshot.ProcessId, snapshot.ProcessStartedAtUtc,
                        snapshot.NativeSessionId, _hostInstanceId, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Add(_task.MainAgentId, actorSession);
                    _packageSids.Add(_task.MainAgentId, packageSid);
                }
                catch (Exception failure)
                {
                    await CleanupAfterStartFailureAsync(
                        failure, pendingGateway, "Main harness start failed and fail-closed cleanup also failed.")
                        .ConfigureAwait(false);
                    throw;
                }
            }
            finally
            {
                _gate.Release();
            }

            try
            {
                if (pendingGateway is not null)
                    await ActivateGatewayAsync(_task.MainAgentId, pendingGateway, cancellationToken).ConfigureAwait(false);
                else
                    _group.CompletePendingGatewayIdentityWindow(_task.MainAgentId);
            }
            catch (Exception failure)
            {
                try
                {
                    await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException("Main gateway activation failed and fail-closed cleanup also failed.", failure, cleanup);
                }
                throw;
            }
            return snapshot;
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
        PendingGateway? pendingGateway = null;
        HarnessAgentSnapshot snapshot;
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
                try
                {
                    var packageSid = appContainerContext?.PackageSid
                        ?? throw new InvalidOperationException("Broker-backed agents require a per-agent AppContainer package SID.");
                    pendingGateway = await PrepareGatewayAsync(
                        agentId, launchSpec, packageSid, cancellationToken).ConfigureAwait(false);
                    var effectiveLaunchSpec = pendingGateway?.LaunchSpec ?? launchSpec;
                    snapshot = await _group.StartWorkerAsync(agentId, role, _task.MainAgentId, effectiveLaunchSpec,
                        workingDirectory, cancellationToken).ConfigureAwait(false);
                    await _ledger.RegisterTaskAgentAsync(_task.TaskRunId, agentId, role.ToString(),
                        _task.MainAgentId, cancellationToken).ConfigureAwait(false);
                    if (!await _group.VerifyProcessIdentityAsync(agentId, cancellationToken).ConfigureAwait(false))
                        throw new InvalidOperationException("Worker ACP process identity failed verification before lease issuance.");
                    var actorSession = await _ledger.IssueTaskAgentSessionAsync(
                        _task.TaskRunId, agentId, snapshot.ProcessId, snapshot.ProcessStartedAtUtc,
                        snapshot.NativeSessionId, _hostInstanceId, cancellationToken).ConfigureAwait(false);
                    _actorSessions.Add(agentId, actorSession);
                    _packageSids.Add(agentId, packageSid);
                }
                catch (Exception failure)
                {
                    await CleanupAfterStartFailureAsync(
                        failure, pendingGateway, "Worker start failed and fail-closed cleanup also failed.")
                        .ConfigureAwait(false);
                    throw;
                }
            }
            finally
            {
                _gate.Release();
            }

            try
            {
                if (pendingGateway is not null)
                    await ActivateGatewayAsync(agentId, pendingGateway, cancellationToken).ConfigureAwait(false);
                else
                    _group.CompletePendingGatewayIdentityWindow(agentId);
            }
            catch (Exception failure)
            {
                try
                {
                    await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException("Worker gateway activation failed and fail-closed cleanup also failed.", failure, cleanup);
                }
                throw;
            }
            return snapshot;
        }
        catch
        {
            appContainerContext?.Dispose();
            throw;
        }
    }

    /// <summary>
    /// Pre-lease identity phase for the MCP bootstrap race: proves that the OS-authenticated
    /// peer is a descendant of this exact ACP agent and has the expected package SID.
    /// This grants no tool authority. The caller must keep the connection pending and
    /// re-run VerifyGatewayPeerAsync after actor-session issuance before starting RPC dispatch.
    /// </summary>
    internal async Task<bool> VerifyGatewayPeerIdentityAsync(
        string agentId,
        int processId,
        DateTimeOffset processStartedAtUtc,
        string observedPackageSid,
        string expectedPackageSid,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentException.ThrowIfNullOrWhiteSpace(observedPackageSid);
        ArgumentException.ThrowIfNullOrWhiteSpace(expectedPackageSid);
        if (processId <= 0 ||
            !string.Equals(observedPackageSid, expectedPackageSid, StringComparison.Ordinal))
            return false;

        cancellationToken.ThrowIfCancellationRequested();
        return _group.VerifyPendingDescendantProcessIdentity(
            agentId, processId, processStartedAtUtc);
    }

    /// <summary>
    /// Authenticates a gateway process against the live broker lease, the package SID
    /// read from its OS token and exact membership in the owning ACP agent's Job Object.
    /// The observed SID comes from the trusted named-pipe peer inspector, never MCP arguments.
    /// </summary>
    internal async Task<bool> VerifyGatewayPeerAsync(
        string agentId,
        int processId,
        DateTimeOffset processStartedAtUtc,
        string observedPackageSid,
        CancellationToken cancellationToken = default) =>
        await GetGatewayPeerVerificationFailureAsync(
            agentId, processId, processStartedAtUtc, observedPackageSid, cancellationToken)
            .ConfigureAwait(false) is null;

    internal async Task<string?> GetGatewayPeerVerificationFailureAsync(
        string agentId,
        BrokerNamedPipePeer peer,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentNullException.ThrowIfNull(peer);
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            return "AGENT_LEASE_OR_ACP_PROCESS_NOT_LIVE";

        string expectedPackageSid;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_packageSids.TryGetValue(agentId, out expectedPackageSid!))
                return "AGENT_PACKAGE_SID_NOT_REGISTERED";
        }
        finally
        {
            _gate.Release();
        }

        if (!string.Equals(expectedPackageSid, peer.PackageSid, StringComparison.Ordinal))
            return "GATEWAY_PACKAGE_SID_MISMATCH";
        return await _group.GetDescendantProcessIdentityFailureAsync(
            agentId, peer.ProcessHandle, peer.ProcessId, peer.ProcessStartedAtUtc, cancellationToken)
            .ConfigureAwait(false);
    }

    internal async Task<string?> GetGatewayPeerVerificationFailureAsync(
        string agentId,
        int processId,
        DateTimeOffset processStartedAtUtc,
        string observedPackageSid,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        ArgumentException.ThrowIfNullOrWhiteSpace(observedPackageSid);
        if (processId <= 0)
            return "INVALID_GATEWAY_PID";
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            return "AGENT_LEASE_OR_ACP_PROCESS_NOT_LIVE";

        string expectedPackageSid;
        await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            ThrowIfDisposed();
            if (!_packageSids.TryGetValue(agentId, out expectedPackageSid!))
                return "AGENT_PACKAGE_SID_NOT_REGISTERED";
        }
        finally
        {
            _gate.Release();
        }

        if (!string.Equals(expectedPackageSid, observedPackageSid, StringComparison.Ordinal))
            return "GATEWAY_PACKAGE_SID_MISMATCH";
        return await _group.GetDescendantProcessIdentityFailureAsync(
            agentId, processId, processStartedAtUtc, cancellationToken).ConfigureAwait(false);
    }

    internal async Task<ReadOnlyMemory<byte>> DispatchGatewayRequestAsync(
        string agentId,
        ReadOnlyMemory<byte> utf8Request,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        var request = BrokerGatewayPipeProtocol.ParseRequest(utf8Request);
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "NO_ACTIVE_LEASE");

        try
        {
            switch (request.Tool)
            {
                case BrokerOperations.TaskDescribe:
                {
                    if (request.Arguments.EnumerateObject().Any())
                        return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "INVALID_ARGUMENTS");

                    BrokerTaskActorSession describeActorSession;
                    await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
                    try
                    {
                        ThrowIfDisposed();
                        if (!_actorSessions.TryGetValue(agentId, out describeActorSession!))
                            return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "AUTHORITY_REVOKED");
                    }
                    finally
                    {
                        _gate.Release();
                    }

                    var description = _task.Description;
                    var describeResult = description is null
                        ? JsonSerializer.SerializeToElement(new { })
                        : JsonSerializer.SerializeToElement(new
                        {
                            objective = description.Objective,
                            scope = description.Scope,
                            acceptance = description.AcceptanceCriteria,
                            nonGoals = description.NonGoals
                        });
                    var describeResultJson = describeResult.GetRawText();
                    var describeQuotaArguments = JsonSerializer.SerializeToElement(new
                    {
                        contentLength = Encoding.UTF8.GetByteCount(describeResultJson)
                    });
                    var describeWireRequest = new BrokerWireRequest(
                        1, _task.TaskId, _task.RunId, _task.Attempt, request.RequestId,
                        _task.BindingDigest, BrokerOperations.TaskDescribe, describeQuotaArguments);
                    var describeResultLedger = await _ledger.ExecuteAuthorizedAsync(
                        describeWireRequest,
                        async (connection, transaction, token) =>
                        {
                            var quota = await BrokerIdempotencyLedger.ReadOperationQuotaAsync(
                                connection, transaction, describeWireRequest, token).ConfigureAwait(false);
                            return JsonSerializer.Serialize(new
                            {
                                schemaVersion = 1,
                                operationId = describeWireRequest.OperationId.ToString("D"),
                                bindingDigest = describeWireRequest.BindingDigest,
                                decision = description is null ? "unavailable" : "allowed",
                                operation = describeWireRequest.Operation,
                                reasonCode = description is null ? "TASK_DESCRIPTION_UNAVAILABLE" : "NONE",
                                result = describeResult,
                                quota = new
                                {
                                    requestsRemaining = quota.RequestsRemaining,
                                    bytesReadRemaining = quota.BytesReadRemaining,
                                    artifactBytesRemaining = quota.ArtifactBytesRemaining,
                                    artifactsRemaining = quota.ArtifactsRemaining
                                }
                            });
                        },
                        cancellationToken,
                        (connection, transaction, _, token) =>
                            BrokerIdempotencyLedger.IsTaskActorSessionActiveAsync(
                                connection, transaction, _task.TaskRunId, _task.RunId,
                                _task.TaskId, _task.Attempt, describeActorSession, token))
                        .ConfigureAwait(false);
                    if (describeResultLedger.Disposition is not (BrokerLedgerDisposition.Executed or BrokerLedgerDisposition.Replayed) ||
                        string.IsNullOrWhiteSpace(describeResultLedger.ResponseJson))
                        return BrokerGatewayPipeProtocol.SerializeFailure(
                            request.RequestId, "denied",
                            describeResultLedger.Disposition == BrokerLedgerDisposition.Conflict
                                ? "IDEMPOTENCY_CONFLICT"
                                : "TASK_DESCRIBE_DENIED");

                    using var describeDocument = JsonDocument.Parse(describeResultLedger.ResponseJson);
                    var decision = describeDocument.RootElement.GetProperty("decision").GetString();
                    if (decision != "allowed")
                        return BrokerGatewayPipeProtocol.SerializeFailure(
                            request.RequestId, "unavailable", "TASK_DESCRIPTION_UNAVAILABLE");
                    return BrokerGatewayPipeProtocol.SerializeSuccess(
                        request.RequestId, describeDocument.RootElement.GetProperty("result"));
                }

                case BrokerOperations.EvidenceRead:
                    if (!HasOnlyJsonProperties(request.Arguments, "sourceId", "offset", "maxBytes") ||
                        !request.Arguments.TryGetProperty("sourceId", out var sourceId) ||
                        sourceId.ValueKind != JsonValueKind.String ||
                        sourceId.GetString() is not { Length: > 0 and <= 128 } ||
                        !request.Arguments.TryGetProperty("offset", out var offset) ||
                        !offset.TryGetInt64(out var offsetValue) || offsetValue < 0 ||
                        !request.Arguments.TryGetProperty("maxBytes", out var maximum) ||
                        !maximum.TryGetInt32(out var maximumBytes) ||
                        maximumBytes is < 1 or > BrokerEvidenceSnapshotCatalog.MaximumReadBytes)
                        return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "INVALID_ARGUMENTS");

                    var evidence = await ReadEvidenceAsync(agentId, sourceId.GetString()!,
                        offsetValue, maximumBytes, request.RequestId, cancellationToken).ConfigureAwait(false);
                    if (evidence.Disposition is BrokerEvidenceReadDisposition.Read or BrokerEvidenceReadDisposition.Replayed)
                    {
                        if (evidence.Source is null)
                            throw new InvalidDataException("Successful evidence read omitted its source descriptor.");
                        var result = JsonSerializer.SerializeToElement(new
                        {
                            sourceId = evidence.Source.SourceId,
                            contentDigest = evidence.Source.ContentDigest,
                            byteLength = evidence.Source.ByteLength,
                            mediaType = evidence.Source.MediaType,
                            snapshotVersion = evidence.Source.SnapshotVersion,
                            provenance = evidence.Source.Provenance,
                            capturedAtUtc = evidence.Source.CapturedAtUtc,
                            validationStatus = evidence.Source.ValidationStatus,
                            offset = evidence.Offset,
                            contentBase64 = Convert.ToBase64String(evidence.Content),
                            isComplete = evidence.IsComplete,
                            totalLength = evidence.TotalLength,
                            isReplay = evidence.IsReplay
                        });
                        return BrokerGatewayPipeProtocol.SerializeSuccess(request.RequestId, result);
                    }
                    return BrokerGatewayPipeProtocol.SerializeFailure(
                        request.RequestId,
                        evidence.Disposition == BrokerEvidenceReadDisposition.Unavailable ? "unavailable" : "denied",
                        evidence.Disposition switch
                        {
                            BrokerEvidenceReadDisposition.Denied => "EVIDENCE_READ_DENIED",
                            BrokerEvidenceReadDisposition.Unknown => "EVIDENCE_SOURCE_UNKNOWN",
                            BrokerEvidenceReadDisposition.Invalid => "EVIDENCE_READ_INVALID",
                            _ => "EVIDENCE_READ_UNAVAILABLE"
                        });

                case BrokerOperations.TaskCheckpointAppend:
                    if (!HasOnlyJsonProperties(request.Arguments, "checkpoint") ||
                        !request.Arguments.TryGetProperty("checkpoint", out var checkpoint) ||
                        checkpoint.ValueKind != JsonValueKind.Object)
                        return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "INVALID_ARGUMENTS");

                    var append = await AppendGatewayCheckpointAsync(
                        agentId, request.RequestId, checkpoint, cancellationToken).ConfigureAwait(false);
                    if (append.Disposition is BrokerLedgerDisposition.Executed or BrokerLedgerDisposition.Replayed)
                    {
                        if (string.IsNullOrWhiteSpace(append.ResponseJson))
                            throw new InvalidDataException("Successful checkpoint append omitted its response.");
                        using var response = JsonDocument.Parse(append.ResponseJson);
                        if (response.RootElement.ValueKind != JsonValueKind.Object)
                            throw new InvalidDataException("Checkpoint append response is not an object.");
                        return BrokerGatewayPipeProtocol.SerializeSuccess(request.RequestId, response.RootElement);
                    }
                    return BrokerGatewayPipeProtocol.SerializeFailure(
                        request.RequestId, "denied",
                        append.Disposition == BrokerLedgerDisposition.Conflict
                            ? "IDEMPOTENCY_CONFLICT"
                            : "CHECKPOINT_APPEND_DENIED");

                default:
                    return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "UNKNOWN_TOOL");
            }
        }
        catch (InvalidOperationException)
        {
            return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "AUTHORITY_REVOKED");
        }
        catch (ArgumentException)
        {
            return BrokerGatewayPipeProtocol.SerializeFailure(request.RequestId, "denied", "INVALID_ARGUMENTS");
        }
    }

    private static bool HasOnlyJsonProperties(JsonElement element, params string[] allowed)
    {
        if (element.ValueKind != JsonValueKind.Object || !HasUniqueJsonProperties(element))
            return false;
        var names = new HashSet<string>(allowed, StringComparer.Ordinal);
        return element.EnumerateObject().All(property => names.Contains(property.Name));
    }

    public async Task<BrokerEvidenceReadResult> ReadEvidenceAsync(
        string agentId,
        string sourceId,
        long offset,
        int maximumBytes,
        Guid operationId,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        if (!await IsLeasedAgentLiveAsync(agentId, cancellationToken).ConfigureAwait(false))
            throw new InvalidOperationException("Evidence read denied because no live broker lease is bound to this harness process.");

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

        var request = new BrokerEvidenceReadRequest(
            _task.TaskId, _task.RunId, _task.Attempt, _task.BindingDigest,
            operationId, sourceId, offset, maximumBytes);
        return await _ledger.ResolveEvidenceSnapshotAsync(
            request, _task.TaskRunId, actorSession, cancellationToken).ConfigureAwait(false);
    }

    public async Task<BrokerLedgerResult> AppendGatewayCheckpointAsync(
        string agentId,
        Guid operationId,
        JsonElement checkpointPayload,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        if (operationId == Guid.Empty || checkpointPayload.ValueKind != JsonValueKind.Object ||
            Encoding.UTF8.GetByteCount(checkpointPayload.GetRawText()) > BrokerTaskJournalRules.MaximumCheckpointBytes ||
            !HasUniqueJsonProperties(checkpointPayload))
            throw new ArgumentException("Gateway checkpoint payload is invalid or oversized.", nameof(checkpointPayload));

        GatewayCheckpointPayload payload;
        try
        {
            payload = JsonSerializer.Deserialize<GatewayCheckpointPayload>(
                checkpointPayload.GetRawText(), GatewayCheckpointJsonOptions)
                ?? throw new JsonException("Gateway checkpoint payload is empty.");
        }
        catch (JsonException exception)
        {
            throw new ArgumentException("Gateway checkpoint payload does not match the closed schema.",
                nameof(checkpointPayload), exception);
        }

        if (payload.CreatedAtUtc == default)
            throw new ArgumentException("Gateway checkpoint timestamp is required.", nameof(checkpointPayload));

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

        var snapshots = await _group.GetSnapshotAsync(cancellationToken).ConfigureAwait(false);
        var agent = snapshots.SingleOrDefault(item =>
            string.Equals(item.AgentId, agentId, StringComparison.Ordinal))
            ?? throw new InvalidOperationException("The gateway agent is not present in the supervised harness group.");

        var checkpoint = new BrokerTaskCheckpoint(
            BrokerTaskJournalRules.CurrentSchemaVersion,
            _task.TaskRunId,
            _task.TaskId,
            _task.RunId,
            _task.Attempt,
            agentId,
            agent.Role.ToString(),
            actorSession.LeaseEpoch,
            payload.CheckpointSequence,
            payload.Phase,
            payload.Objective,
            payload.CompletedItems,
            payload.NextActions,
            payload.OpenQuestions,
            payload.Decisions,
            payload.FileClaims,
            payload.AcceptanceCriteria,
            payload.TestResults,
            payload.EvidenceSnapshotIds,
            payload.RepositoryCommit,
            payload.WorktreePatchDigest,
            payload.ResourceUse,
            payload.CreatedAtUtc);
        byte[] canonicalCheckpoint;
        try
        {
            canonicalCheckpoint = BrokerTaskJournalRules.SerializeCanonicalCheckpoint(checkpoint);
        }
        catch (InvalidDataException exception)
        {
            throw new ArgumentException("Gateway checkpoint payload does not satisfy the journal contract.",
                nameof(checkpointPayload), exception);
        }
        using var checkpointDocument = JsonDocument.Parse(canonicalCheckpoint);
        var arguments = JsonSerializer.SerializeToElement(new
        {
            checkpoint = checkpointDocument.RootElement
        });
        var request = new BrokerWireRequest(
            1, _task.TaskId, _task.RunId, _task.Attempt, operationId, _task.BindingDigest,
            BrokerOperations.TaskCheckpointAppend, arguments);
        return await AppendCheckpointAsync(agentId, request, cancellationToken).ConfigureAwait(false);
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
            if (snapshot.Count == 0 && !_actorSessions.ContainsKey(_task.MainAgentId))
                return snapshot;
            var mainLive = snapshot.Any(agent => agent.AgentId == _task.MainAgentId && agent.IsAlive) &&
                await _group.VerifyProcessIdentityAsync(_task.MainAgentId, cancellationToken).ConfigureAwait(false);
            if (!mainLive)
            {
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
    private async Task CleanupAfterStartFailureAsync(
        Exception startFailure,
        PendingGateway? pendingGateway,
        string message)
    {
        List<Exception>? cleanupFailures = null;
        if (pendingGateway is not null)
        {
            try
            {
                await DisposePendingGatewayAsync(pendingGateway).ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                (cleanupFailures ??= []).Add(exception);
            }
        }
        try
        {
            await FailClosedCoreAsync().ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            (cleanupFailures ??= []).Add(exception);
        }
        if (cleanupFailures is not null)
            throw new AggregateException(message, new[] { startFailure }.Concat(cleanupFailures));
    }

    private static string ReadBoundedGatewayDiagnostic(string path)
    {
        try
        {
            if (!File.Exists(path))
                return "<no-diagnostic-file>";
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            var length = (int)Math.Min(stream.Length, 4096);
            var bytes = new byte[length];
            var read = stream.Read(bytes, 0, bytes.Length);
            return Encoding.UTF8.GetString(bytes, 0, read).Replace("\r", " ").Replace("\n", " | ");
        }
        catch (Exception exception)
        {
            return "<diagnostic-read-failed:" + exception.GetType().Name + ">";
        }
    }

    private async Task<PendingGateway?> PrepareGatewayAsync(
        string agentId,
        AcpLaunchSpec launchSpec,
        string packageSid,
        CancellationToken cancellationToken)
    {
        if (_gatewayPackageDirectory is null)
            return null;
        var appContainerContext = launchSpec.AppContainerContext
            ?? throw new InvalidOperationException("The Broker MCP Gateway requires an AppContainer launch context.");
        if (!string.Equals(appContainerContext.PackageSid, packageSid, StringComparison.Ordinal))
            throw new InvalidOperationException("Gateway package SID does not match the launch AppContainer.");
        if (launchSpec.McpServers.Any(server =>
                string.Equals(server.Name, "broker-gateway", StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("The launch spec already contains a broker-gateway MCP server.");

        if (launchSpec.McpServers.Count >= 8)
            throw new InvalidOperationException("No MCP server slot remains for the required broker-gateway endpoint.");

        var endpoint = BrokerNamedPipeEndpoint.Create(packageSid,
            async (processId, processStartedAtUtc, observedPackageSid, token) =>
            {
                token.ThrowIfCancellationRequested();
                return await VerifyGatewayPeerIdentityAsync(
                    agentId, processId, processStartedAtUtc, observedPackageSid, packageSid, token)
                    .ConfigureAwait(false);
            });
        CancellationTokenSource? acceptCancellation = null;
        try
        {
            var staged = await BrokerMcpGatewayStager.StageAsync(
                _gatewayPackageDirectory, appContainerContext.WorkspacePath,
                endpoint.PipeName, endpoint.Nonce, cancellationToken).ConfigureAwait(false);
            var configuredServers = launchSpec.McpServers.Append(staged.ServerConfig).ToArray();
            var configuredLaunchSpec = launchSpec with { McpServers = configuredServers };
            acceptCancellation = CancellationTokenSource.CreateLinkedTokenSource(
                _monitorCancellation.Token, cancellationToken);
            var acceptTask = endpoint.AcceptAuthenticatedClientAsync(acceptCancellation.Token);
            return new PendingGateway(endpoint, acceptCancellation, acceptTask, configuredLaunchSpec,
                Path.Combine(staged.StagedDirectory, "gateway.diagnostic.log"));
        }
        catch (Exception failure)
        {
            List<Exception>? cleanupFailures = null;
            try { acceptCancellation?.Cancel(); }
            catch (Exception cleanup) { (cleanupFailures ??= []).Add(cleanup); }
            try { await endpoint.DisposeAsync().ConfigureAwait(false); }
            catch (Exception cleanup) { (cleanupFailures ??= []).Add(cleanup); }
            try { acceptCancellation?.Dispose(); }
            catch (Exception cleanup) { (cleanupFailures ??= []).Add(cleanup); }
            if (cleanupFailures is not null)
                throw new AggregateException("Gateway staging failed and endpoint cleanup also failed.",
                    new[] { failure }.Concat(cleanupFailures));
            throw;
        }
    }

    private async Task ActivateGatewayAsync(
        string agentId,
        PendingGateway pending,
        CancellationToken cancellationToken)
    {
        BrokerNamedPipeConnection? connection = null;
        try
        {
            connection = await pending.AcceptTask.WaitAsync(
                TimeSpan.FromSeconds(30), cancellationToken).ConfigureAwait(false);
        }
        catch (Exception failure)
        {
            var diagnostic = ReadBoundedGatewayDiagnostic(pending.DiagnosticPath);
            try
            {
                await DisposePendingGatewayAsync(pending).ConfigureAwait(false);
            }
            catch (Exception cleanup)
            {
                throw new AggregateException(
                    "Gateway accept failed; gateway-diagnostic=" + diagnostic +
                    "; pending endpoint cleanup also failed.", failure, cleanup);
            }
            throw new InvalidOperationException(
                "Gateway authenticated pipe accept failed; gateway-diagnostic=" + diagnostic, failure);
        }

        GatewayRuntime? runtime = null;
        try
        {
            await pending.Endpoint.DisposeAsync().ConfigureAwait(false);
            pending.AcceptCancellation.Dispose();
            var peerFailure = await GetGatewayPeerVerificationFailureAsync(
                agentId, connection.Peer, cancellationToken).ConfigureAwait(false);
            if (peerFailure is not null)
                throw new UnauthorizedAccessException(
                    "Accepted Gateway connection is not bound to the active broker lease: " + peerFailure +
                    "; gateway-diagnostic=" + ReadBoundedGatewayDiagnostic(pending.DiagnosticPath));

            _group.CompletePendingGatewayIdentityWindow(agentId);
            runtime = new GatewayRuntime(
                connection, CancellationTokenSource.CreateLinkedTokenSource(_monitorCancellation.Token));
            var dispatcher = new BrokerGatewayRpcDispatcher(this, agentId);
            await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
            try
            {
                ThrowIfDisposed();
                if (!_actorSessions.ContainsKey(agentId))
                    throw new InvalidOperationException("Gateway activation lost its broker actor session.");
                _gatewayRuntimes.Add(agentId, runtime);
                runtime.DispatchTask = dispatcher.RunAsync(connection, runtime.Cancellation.Token);
                connection = null;
            }
            finally
            {
                _gate.Release();
            }
            _ = ObserveGatewayDispatchAsync(agentId, runtime);
        }
        catch
        {
            if (runtime is not null)
                await runtime.DisposeAsync().ConfigureAwait(false);
            else if (connection is not null)
                await connection.DisposeAsync().ConfigureAwait(false);
            try
            {
                await pending.Endpoint.DisposeAsync().ConfigureAwait(false);
            }
            finally
            {
                pending.AcceptCancellation.Dispose();
            }
            throw;
        }
    }

    private static async Task DisposePendingGatewayAsync(
        PendingGateway pending,
        BrokerNamedPipeConnection? acceptedConnection = null)
    {
        List<Exception>? failures = null;
        try { pending.AcceptCancellation.Cancel(); }
        catch (ObjectDisposedException) { }
        catch (Exception exception) { (failures ??= []).Add(exception); }

        try { await pending.Endpoint.DisposeAsync().ConfigureAwait(false); }
        catch (Exception exception) { (failures ??= []).Add(exception); }

        if (acceptedConnection is not null)
        {
            try { await acceptedConnection.DisposeAsync().ConfigureAwait(false); }
            catch (Exception exception) { (failures ??= []).Add(exception); }
        }
        else
        {
            BrokerNamedPipeConnection? accepted = null;
            try
            {
                accepted = await pending.AcceptTask.WaitAsync(TimeSpan.FromSeconds(2)).ConfigureAwait(false);
            }
            catch (Exception)
            {
                // The accept task is canceled or faulted after endpoint disposal; no live connection remains to own.
            }
            if (accepted is not null)
            {
                try { await accepted.DisposeAsync().ConfigureAwait(false); }
                catch (Exception exception) { (failures ??= []).Add(exception); }
            }
        }

        try { pending.AcceptCancellation.Dispose(); }
        catch (Exception exception) { (failures ??= []).Add(exception); }
        if (failures is not null)
            throw new AggregateException("Pending Gateway cleanup encountered errors.", failures);
    }

    private async Task ObserveGatewayDispatchAsync(string agentId, GatewayRuntime runtime)
    {
        try
        {
            if (runtime.DispatchTask is null)
                return;
            await runtime.DispatchTask.ConfigureAwait(false);
            if (!runtime.Cancellation.IsCancellationRequested)
            {
                LastSupervisorError = $"Broker MCP Gateway for agent '{agentId}' disconnected unexpectedly.";
                await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
            }
        }
        catch (Exception) when (runtime.Cancellation.IsCancellationRequested)
        {
        }
        catch (Exception exception)
        {
            LastSupervisorError = $"Broker MCP Gateway for agent '{agentId}' failed: {exception.Message}";
            try
            {
                await FailClosedAsync(CancellationToken.None).ConfigureAwait(false);
            }
            catch (Exception cleanup)
            {
                LastSupervisorError += $" Fail-closed cleanup also failed: {cleanup.Message}";
            }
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
        GatewayRuntime? gatewayRuntime = null;
        Exception? gatewayCancelFailure = null;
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
            if (_gatewayRuntimes.Remove(agentId, out var removedGateway))
            {
                gatewayRuntime = removedGateway;
                try { removedGateway.Cancellation.Cancel(); }
                catch (Exception exception) { gatewayCancelFailure = exception; }
            }
        }
        finally
        {
            _gate.Release();
        }
        Exception? gatewayFailure = gatewayCancelFailure;
        if (gatewayRuntime is not null)
        {
            try
            {
                await gatewayRuntime.DisposeAsync().ConfigureAwait(false);
            }
            catch (Exception exception)
            {
                gatewayFailure = gatewayFailure is null
                    ? exception
                    : new AggregateException(gatewayFailure, exception);
            }
        }
        try
        {
            await _group.StopAgentAsync(agentId, cancellationToken).ConfigureAwait(false);
        }
        catch (Exception stopFailure) when (gatewayFailure is not null)
        {
            throw new AggregateException("Gateway disposal and worker process stop both failed.", gatewayFailure, stopFailure);
        }
        if (gatewayFailure is not null)
            throw new InvalidOperationException("Gateway disposal failed after the worker process was stopped.", gatewayFailure);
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
                    await _gate.WaitAsync(cancellationToken).ConfigureAwait(false);
                    bool mainLeaseIssued;
                    try
                    {
                        if (_disposed)
                            return;
                        mainLeaseIssued = _actorSessions.ContainsKey(_task.MainAgentId);
                    }
                    finally
                    {
                        _gate.Release();
                    }
                    if (!mainLeaseIssued)
                        continue;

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

    private static bool HasUniqueJsonProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
                if (!names.Add(property.Name) || !HasUniqueJsonProperties(property.Value))
                    return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                if (!HasUniqueJsonProperties(item))
                    return false;
        }
        return true;
    }

    private async Task FailClosedCoreAsync()
    {
        _disposed = true;
        _monitorCancellation.Cancel();
        var sessions = _actorSessions.ToArray();
        _actorSessions.Clear();
        _packageSids.Clear();
        var gateways = _gatewayRuntimes.Values.ToArray();
        _gatewayRuntimes.Clear();
        List<Exception>? errors = null;
        foreach (var gateway in gateways)
        {
            try { gateway.Cancellation.Cancel(); }
            catch (Exception exception) { (errors ??= []).Add(exception); }
        }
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
