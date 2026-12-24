using System.Security.Principal;
using System.ComponentModel;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

namespace Marfagenez.Harness.Host;

internal sealed record BrokerNamedPipePeer(
    int ProcessId,
    DateTimeOffset ProcessStartedAtUtc,
    string PackageSid,
    SafeProcessHandle ProcessHandle) : IDisposable
{
    public void Dispose() => ProcessHandle.Dispose();
}

internal sealed class BrokerNamedPipeConnection : IAsyncDisposable
{
    private NamedPipeServerStream? _stream;

    internal BrokerNamedPipeConnection(NamedPipeServerStream stream, BrokerNamedPipePeer peer)
    {
        _stream = stream;
        Peer = peer;
    }

    internal Stream Stream => _stream ?? throw new ObjectDisposedException(nameof(BrokerNamedPipeConnection));
    internal BrokerNamedPipePeer Peer { get; }

    public async ValueTask DisposeAsync()
    {
        var stream = Interlocked.Exchange(ref _stream, null);
        try
        {
            if (stream is not null)
                await stream.DisposeAsync().ConfigureAwait(false);
        }
        finally
        {
            Peer.Dispose();
        }
    }
}

/// <summary>
/// One-agent local named-pipe endpoint. It grants access only to the current logon
/// SID, ALL APPLICATION PACKAGES and the expected package SID, rejects remote
/// clients, authenticates the connected process token and delegates exact Job
/// Object/process-start verification to the trusted supervisor.
/// </summary>
internal sealed class BrokerNamedPipeEndpoint : IAsyncDisposable
{
    private const uint PipeAccessDuplex = 0x00000003;
    private const uint FileFlagOverlapped = 0x40000000;
    private const uint PipeRejectRemoteClients = 0x00000008;
    private const uint TokenQuery = 0x00000008;
    private const int TokenLogonSid = 28;
    private const int TokenIsAppContainer = 29;
    private const int TokenAppContainerSid = 31;
    private const uint ProcessQueryInformation = 0x00000400;
    private const uint ProcessQueryLimitedInformation = 0x00001000;
    private const uint ProcessSynchronize = 0x00100000;
    private const int ErrorInsufficientBuffer = 122;
    private const int MaximumHandshakeBytes = 4096;

    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private NamedPipeServerStream? _server;
    private readonly Func<int, DateTimeOffset, string, CancellationToken, Task<bool>> _verifyPeer;
    private int _acceptStarted;

    private BrokerNamedPipeEndpoint(
        string pipeName,
        string nonce,
        NamedPipeServerStream server,
        Func<int, DateTimeOffset, string, CancellationToken, Task<bool>> verifyPeer)
    {
        PipeName = pipeName;
        Nonce = nonce;
        _server = server;
        _verifyPeer = verifyPeer;
    }

    internal string PipeName { get; }
    internal string Nonce { get; }

    internal static BrokerNamedPipeEndpoint Create(
        string expectedPackageSid,
        Func<int, DateTimeOffset, string, CancellationToken, Task<bool>> verifyPeer)
    {
        ArgumentNullException.ThrowIfNull(verifyPeer);
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Broker named pipes require Windows.");
        if (!IsSidText(expectedPackageSid) || !expectedPackageSid.StartsWith("S-1-15-2-", StringComparison.Ordinal))
            throw new ArgumentException("A Windows AppContainer package SID is required.", nameof(expectedPackageSid));

        var pipeName = @"LOCAL\MfzBroker_" + Guid.NewGuid().ToString("N");
        var nonce = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(32));
        var ownerSid = WindowsIdentity.GetCurrent().Owner?.Value
            ?? throw new InvalidOperationException("The broker pipe owner SID is unavailable.");
        // Mirror the AppContainer controller-pipe pattern: current token owner
        // retains full control; only the exact package SID receives the minimum
        // read/write/synchronize mask (0x12019B). Do not grant ALL APPLICATION PACKAGES.
        var sddl = $"D:P(A;;GA;;;{ownerSid})(A;;0x12019B;;;{expectedPackageSid})";

        if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, out var descriptor, out _))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not create broker pipe security descriptor.");
        try
        {
            var security = new SecurityAttributes
            {
                Length = Marshal.SizeOf<SecurityAttributes>(),
                SecurityDescriptor = descriptor,
                InheritHandle = 0
            };
            var handle = CreateNamedPipeW(
                @"\\.\pipe\" + pipeName,
                PipeAccessDuplex | FileFlagOverlapped,
                PipeRejectRemoteClients,
                1,
                65_536,
                65_536,
                0,
                ref security);
            if (handle == new IntPtr(-1))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "CreateNamedPipeW failed.");
            var safeHandle = new SafePipeHandle(handle, ownsHandle: true);
            try
            {
                var server = new NamedPipeServerStream(PipeDirection.InOut, isAsync: true,
                    isConnected: false, safeHandle);
                return new BrokerNamedPipeEndpoint(pipeName, nonce, server, verifyPeer);
            }
            catch
            {
                safeHandle.Dispose();
                throw;
            }
        }
        finally
        {
            _ = LocalFree(descriptor);
        }
    }

    internal async Task<BrokerNamedPipeConnection> AcceptAuthenticatedClientAsync(
        CancellationToken cancellationToken = default)
    {
        if (Interlocked.Exchange(ref _acceptStarted, 1) != 0)
            throw new InvalidOperationException("This broker pipe endpoint accepts only one authenticated connection.");

        for (var attempt = 0; attempt < 16; attempt++)
        {
            var server = _server ?? throw new ObjectDisposedException(nameof(BrokerNamedPipeEndpoint));
            await server.WaitForConnectionAsync(cancellationToken).ConfigureAwait(false);
            BrokerNamedPipePeer? peer = null;
            try
            {
                peer = InspectPeer(server.SafePipeHandle);
                if (!await _verifyPeer(peer.ProcessId, peer.ProcessStartedAtUtc, peer.PackageSid, cancellationToken)
                        .ConfigureAwait(false))
                {
                    DisconnectIfConnected(server);
                    peer.Dispose();
                    peer = null;
                    continue;
                }

                var line = await ReadBoundedLineAsync(server, MaximumHandshakeBytes, cancellationToken)
                    .ConfigureAwait(false);
                if (!ValidateHandshake(line, Nonce))
                {
                    DisconnectIfConnected(server);
                    peer.Dispose();
                    peer = null;
                    continue;
                }

                var acknowledgement = Encoding.ASCII.GetBytes("{\"version\":1,\"accepted\":true}\n");
                await server.WriteAsync(acknowledgement, cancellationToken).ConfigureAwait(false);
                await server.FlushAsync(cancellationToken).ConfigureAwait(false);

                // Do not bind a broker actor to a stdio child until the MCP handshake
                // and closed tools/list have completed. A child that exits during a
                // modern/legacy compatibility retry is disconnected and the same
                // pipe instance accepts the retry process.
                var readyLine = await ReadBoundedLineAsync(server, MaximumHandshakeBytes, cancellationToken)
                    .ConfigureAwait(false);
                if (!ValidateReadyFrame(readyLine))
                {
                    DisconnectIfConnected(server);
                    peer.Dispose();
                    peer = null;
                    continue;
                }

                _server = null;
                var acceptedPeer = peer;
                peer = null;
                return new BrokerNamedPipeConnection(server, acceptedPeer);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                peer?.Dispose();
                throw;
            }
            catch (Exception exception) when (
                exception is IOException or InvalidDataException or JsonException or Win32Exception or
                    UnauthorizedAccessException)
            {
                peer?.Dispose();
                DisconnectIfConnected(server);
            }
            catch
            {
                peer?.Dispose();
                DisconnectIfConnected(server);
                throw;
            }
        }

        throw new UnauthorizedAccessException("No authenticated AppContainer gateway peer connected within the bounded rejection budget.");
    }

    private static void DisconnectIfConnected(NamedPipeServerStream server)
    {
        if (!server.IsConnected)
            return;
        try { server.Disconnect(); }
        catch (InvalidOperationException) { }
        catch (IOException) { }
    }

    private static async Task<byte[]> ReadBoundedLineAsync(
        Stream stream, int maximumBytes, CancellationToken cancellationToken)
    {
        using var buffer = new MemoryStream();
        var one = new byte[1];
        while (buffer.Length <= maximumBytes)
        {
            var read = await stream.ReadAsync(one.AsMemory(0, 1), cancellationToken).ConfigureAwait(false);
            if (read == 0)
                throw new EndOfStreamException("Broker pipe closed before completing its handshake.");
            if (one[0] == (byte)'\n')
                return buffer.ToArray();
            if (one[0] != (byte)'\r')
                buffer.WriteByte(one[0]);
        }
        throw new InvalidDataException("Broker pipe handshake exceeds its byte limit.");
    }

    private static bool ValidateReadyFrame(byte[] bytes)
    {
        try
        {
            using var document = JsonDocument.Parse(bytes, new JsonDocumentOptions
            {
                AllowTrailingCommas = false,
                CommentHandling = JsonCommentHandling.Disallow,
                MaxDepth = 4
            });
            var root = document.RootElement;
            return root.ValueKind == JsonValueKind.Object &&
                root.EnumerateObject().Count() == 2 &&
                root.TryGetProperty("version", out var version) &&
                version.TryGetInt32(out var versionNumber) && versionNumber == 1 &&
                root.TryGetProperty("ready", out var ready) &&
                ready.ValueKind == JsonValueKind.True;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static bool ValidateHandshake(byte[] bytes, string expectedNonce)
    {
        using var document = JsonDocument.Parse(bytes, new JsonDocumentOptions { MaxDepth = 4 });
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object)
            return false;
        var properties = root.EnumerateObject().ToArray();
        if (properties.Length != 2 ||
            properties.Select(property => property.Name).Distinct(StringComparer.Ordinal).Count() != 2 ||
            !root.TryGetProperty("version", out var version) || version.ValueKind != JsonValueKind.Number ||
            !version.TryGetInt32(out var versionNumber) || versionNumber != 1 ||
            !root.TryGetProperty("nonce", out var nonce) || nonce.ValueKind != JsonValueKind.String)
            return false;

        var actual = nonce.GetString();
        if (actual is null || actual.Length != expectedNonce.Length)
            return false;
        return CryptographicOperations.FixedTimeEquals(
            Encoding.ASCII.GetBytes(actual), Encoding.ASCII.GetBytes(expectedNonce));
    }

    private static BrokerNamedPipePeer InspectPeer(SafePipeHandle pipe)
    {
        if (!GetNamedPipeClientProcessId(pipe.DangerousGetHandle(), out var processId) || processId == 0)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "GetNamedPipeClientProcessId failed.");

        var rawProcess = OpenProcess(ProcessQueryInformation | ProcessQueryLimitedInformation | ProcessSynchronize, false, processId);
        if (rawProcess == IntPtr.Zero)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "OpenProcess(named-pipe client) failed.");
        var process = new SafeProcessHandle(rawProcess, ownsHandle: true);
        try
        {
            if (!GetProcessTimes(process.DangerousGetHandle(), out var creation, out _, out _, out _))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "GetProcessTimes(named-pipe client) failed.");
            var startedAt = DateTimeOffset.FromFileTime(creation.ToInt64()).ToUniversalTime();

            if (!OpenProcessToken(process.DangerousGetHandle(), TokenQuery, out var token))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "OpenProcessToken(named-pipe client) failed.");
            try
            {
                if (!ReadTokenBoolean(token, TokenIsAppContainer))
                    throw new UnauthorizedAccessException("Named-pipe peer is not an AppContainer process.");
                var packageSid = ReadPackageSid(token);
                return new BrokerNamedPipePeer(checked((int)processId), startedAt, packageSid, process);
            }
            finally
            {
                _ = CloseHandle(token);
            }
        }
        catch
        {
            process.Dispose();
            throw;
        }
    }

    private static string ReadCurrentLogonSid()
    {
        if (!OpenProcessToken(new IntPtr(-1), TokenQuery, out var token))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "OpenProcessToken(current host) failed.");
        try
        {
            var buffer = GetTokenInformationBuffer(token, TokenLogonSid);
            try
            {
                var groups = Marshal.PtrToStructure<TokenGroups>(buffer);
                if (groups.GroupCount == 0 || groups.FirstGroup.Sid == IntPtr.Zero)
                    throw new InvalidDataException("Host token does not contain a logon SID.");
                return SidToString(groups.FirstGroup.Sid);
            }
            finally
            {
                Marshal.FreeHGlobal(buffer);
            }
        }
        finally
        {
            _ = CloseHandle(token);
        }
    }

    private static string ReadPackageSid(IntPtr token)
    {
        var buffer = GetTokenInformationBuffer(token, TokenAppContainerSid);
        try
        {
            var sid = Marshal.ReadIntPtr(buffer);
            if (sid == IntPtr.Zero)
                throw new InvalidDataException("AppContainer token has a null package SID.");
            return SidToString(sid);
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    private static bool ReadTokenBoolean(IntPtr token, int informationClass)
    {
        var buffer = Marshal.AllocHGlobal(sizeof(int));
        try
        {
            if (!GetTokenInformation(token, informationClass, buffer, sizeof(int), out _))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "GetTokenInformation(AppContainer flag) failed.");
            return Marshal.ReadInt32(buffer) != 0;
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    private static IntPtr GetTokenInformationBuffer(IntPtr token, int informationClass)
    {
        _ = GetTokenInformation(token, informationClass, IntPtr.Zero, 0, out var required);
        var sizingError = Marshal.GetLastWin32Error();
        if (sizingError != ErrorInsufficientBuffer || required < (uint)IntPtr.Size)
            throw new Win32Exception(sizingError, "GetTokenInformation sizing failed.");
        var buffer = Marshal.AllocHGlobal(checked((int)required));
        if (!GetTokenInformation(token, informationClass, buffer, required, out _))
        {
            var error = Marshal.GetLastWin32Error();
            Marshal.FreeHGlobal(buffer);
            throw new Win32Exception(error, "GetTokenInformation failed.");
        }
        return buffer;
    }

    private static string SidToString(IntPtr sid)
    {
        if (!ConvertSidToStringSidW(sid, out var value))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "ConvertSidToStringSidW failed.");
        try
        {
            return Marshal.PtrToStringUni(value)
                ?? throw new InvalidDataException("SID conversion returned null.");
        }
        finally
        {
            _ = LocalFree(value);
        }
    }

    private static bool IsSidText(string value) =>
        value.Length is >= 9 and <= 184 &&
        value.StartsWith("S-1-", StringComparison.Ordinal) &&
        value.All(character => char.IsAsciiDigit(character) || character == 'S' || character == '-');

    public ValueTask DisposeAsync()
    {
        var server = Interlocked.Exchange(ref _server, null);
        return server is null ? ValueTask.CompletedTask : server.DisposeAsync();
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct SecurityAttributes
    {
        public int Length;
        public IntPtr SecurityDescriptor;
        public int InheritHandle;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct SidAndAttributes
    {
        public IntPtr Sid;
        public uint Attributes;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct TokenGroups
    {
        public uint GroupCount;
        public SidAndAttributes FirstGroup;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct NativeFileTime
    {
        public uint Low;
        public uint High;
        public long ToInt64() => ((long)High << 32) | Low;
    }

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(
        string sddl, uint revision, out IntPtr securityDescriptor, out uint size);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr LocalFree(IntPtr memory);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateNamedPipeW(
        string name, uint openMode, uint pipeMode, uint maximumInstances,
        uint outputBufferSize, uint inputBufferSize, uint defaultTimeout,
        ref SecurityAttributes securityAttributes);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetNamedPipeClientProcessId(IntPtr pipe, out uint clientProcessId);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint desiredAccess,
        [MarshalAs(UnmanagedType.Bool)] bool inheritHandle, uint processId);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetProcessTimes(IntPtr process, out NativeFileTime creation,
        out NativeFileTime exit, out NativeFileTime kernel, out NativeFileTime user);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcessToken(IntPtr process, uint desiredAccess, out IntPtr token);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass,
        IntPtr information, uint informationLength, out uint returnLength);

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
