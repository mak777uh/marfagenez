namespace Marfagenez.Harness.Host;

/// <summary>
/// Bounded sequential newline-framed RPC loop for an already authenticated
/// per-agent named-pipe connection. The caller must not start this loop until
/// the corresponding broker actor lease has been issued and revalidated.
/// </summary>
public static class BrokerNamedPipeRpcServer
{
    public const int MaximumRequestBytes = 1_048_576;
    public const int MaximumResponseBytes = 1_048_576;
    public static readonly TimeSpan DefaultRequestTimeout = TimeSpan.FromSeconds(30);

    public static async Task<long> RunAsync(
        Stream authenticatedStream,
        Func<ReadOnlyMemory<byte>, CancellationToken, Task<ReadOnlyMemory<byte>>> dispatch,
        CancellationToken cancellationToken = default,
        TimeSpan? requestTimeout = null)
    {
        ArgumentNullException.ThrowIfNull(authenticatedStream);
        ArgumentNullException.ThrowIfNull(dispatch);
        if (!authenticatedStream.CanRead || !authenticatedStream.CanWrite)
            throw new ArgumentException("Broker RPC stream must be duplex.", nameof(authenticatedStream));
        var timeout = requestTimeout ?? DefaultRequestTimeout;
        if (timeout <= TimeSpan.Zero || timeout > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(requestTimeout));

        long requests = 0;
        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var request = await ReadFrameAsync(authenticatedStream, MaximumRequestBytes, cancellationToken)
                .ConfigureAwait(false);
            if (request is null)
                return requests;

            using var requestCancellation = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            requestCancellation.CancelAfter(timeout);
            var response = await dispatch(request, requestCancellation.Token).ConfigureAwait(false);
            if (response.Length is 0 or > MaximumResponseBytes ||
                response.Span.IndexOf((byte)'\n') >= 0 ||
                response.Span.IndexOf((byte)'\r') >= 0)
                throw new InvalidDataException("Broker RPC dispatcher returned an invalid or oversized frame.");

            await authenticatedStream.WriteAsync(response, cancellationToken).ConfigureAwait(false);
            await authenticatedStream.WriteAsync(new byte[] { (byte)'\n' }, cancellationToken).ConfigureAwait(false);
            await authenticatedStream.FlushAsync(cancellationToken).ConfigureAwait(false);
            requests = checked(requests + 1);
        }
    }

    private static async Task<byte[]?> ReadFrameAsync(
        Stream stream, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (true)
        {
            var read = await stream.ReadAsync(one.AsMemory(0, 1), cancellationToken).ConfigureAwait(false);
            if (read == 0)
            {
                if (buffer.Length == 0)
                    return null;
                throw new EndOfStreamException("Broker RPC stream ended inside a frame.");
            }

            if (one[0] == (byte)'\n')
            {
                var frame = buffer.ToArray();
                if (frame.Length > 0 && frame[^1] == (byte)'\r')
                    Array.Resize(ref frame, frame.Length - 1);
                if (frame.Length == 0)
                    throw new InvalidDataException("Empty Broker RPC frames are not permitted.");
                return frame;
            }

            if (buffer.Length >= maximumBytes)
                throw new InvalidDataException("Broker RPC request exceeds the frame byte limit.");
            buffer.WriteByte(one[0]);
        }
    }
}
