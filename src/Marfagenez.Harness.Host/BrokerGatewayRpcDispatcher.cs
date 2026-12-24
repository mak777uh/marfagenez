namespace Marfagenez.Harness.Host;

/// <summary>
/// Binds one already-authenticated named-pipe connection to one trusted agent ID.
/// It rechecks the broker lease and exact OS process identity before opening the
/// RPC loop; every individual tool call rechecks current authority again.
/// </summary>
internal sealed class BrokerGatewayRpcDispatcher
{
    private readonly BrokerBackedHarnessGroup _group;
    private readonly string _agentId;

    internal BrokerGatewayRpcDispatcher(BrokerBackedHarnessGroup group, string agentId)
    {
        _group = group ?? throw new ArgumentNullException(nameof(group));
        ArgumentException.ThrowIfNullOrWhiteSpace(agentId);
        _agentId = agentId;
    }

    internal async Task<long> RunAsync(
        BrokerNamedPipeConnection connection,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(connection);
        var peer = connection.Peer;
        if (!await _group.VerifyGatewayPeerAsync(
                _agentId, peer.ProcessId, peer.ProcessStartedAtUtc, peer.PackageSid, cancellationToken)
            .ConfigureAwait(false))
            throw new UnauthorizedAccessException("Gateway pipe connection is not bound to a live broker lease.");

        return await BrokerNamedPipeRpcServer.RunAsync(
            connection.Stream,
            (request, token) => _group.DispatchGatewayRequestAsync(_agentId, request, token),
            cancellationToken).ConfigureAwait(false);
    }
}
