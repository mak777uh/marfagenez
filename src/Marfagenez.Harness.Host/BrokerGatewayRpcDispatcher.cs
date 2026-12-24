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
        var initialFailure = await _group.GetGatewayPeerVerificationFailureAsync(
            _agentId, peer, cancellationToken).ConfigureAwait(false);
        if (initialFailure is not null)
            throw new UnauthorizedAccessException(
                "Gateway pipe connection is not bound to a live broker lease: " + initialFailure);

        return await BrokerNamedPipeRpcServer.RunAsync(
            connection.Stream,
            async (request, token) =>
            {
                var currentFailure = await _group.GetGatewayPeerVerificationFailureAsync(
                    _agentId, peer, token).ConfigureAwait(false);
                if (currentFailure is not null)
                    return BrokerGatewayPipeProtocol.SerializeFailure(
                        BrokerGatewayPipeProtocol.ParseRequest(request).RequestId, "denied", currentFailure);
                return await _group.DispatchGatewayRequestAsync(_agentId, request, token)
                    .ConfigureAwait(false);
            },
            cancellationToken).ConfigureAwait(false);
    }
}
