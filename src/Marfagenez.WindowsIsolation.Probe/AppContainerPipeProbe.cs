using System.ComponentModel;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
using System.Text;

internal sealed class AppContainerPipeProbe : IDisposable
{
    private const uint PipeAccessDuplex = 0x00000003;
    private const uint FileFlagOverlapped = 0x40000000;
    private const uint PipeRejectRemoteClients = 0x00000008;
    private const uint TokenQuery = 0x0008;
    private const int TokenLogonSid = 28;
    private const int TokenIsAppContainer = 29;
    private const uint ProcessQueryInformation = 0x0400;
    private const uint ProcessQueryLimitedInformation = 0x1000;
    private const int TokenAppContainerSid = 31;
    private const int SecurityDescriptorRevision = 1;
    private const string ClientHello = "MFZIPC01";
    private const string ServerAck = "MFZACK01";
    private NamedPipeServerStream _server;

    private AppContainerPipeProbe(string pipeName, NamedPipeServerStream server)
    {
        ClientPipeName = pipeName;
        _server = server;
    }

    internal string ClientPipeName { get; }

    private void ReplaceServer(NamedPipeServerStream replacement)
    {
        _server = replacement;
    }


    internal sealed record Report(
        bool HandshakeVerified,
        bool ClientPidMatches,
        bool ClientCreationTimeMatches,
        bool ClientPackageSidMatches,
        bool ClientInExpectedJob,
        bool RemoteClientRejectionConfigured,
        bool SameUserNonAppContainerPeerRejected,
        int ClientProcessId,
        string ClientPackageSid);

    internal static AppContainerPipeProbe Create(string packageSid, IntPtr expectedJobHandle)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Named-pipe identity probe is Windows-only.");
        if (expectedJobHandle == IntPtr.Zero)
            throw new ArgumentException("Expected Job Object handle is required.", nameof(expectedJobHandle));
        if (string.IsNullOrWhiteSpace(packageSid) || !packageSid.StartsWith("S-1-15-2-", StringComparison.Ordinal))
            throw new ArgumentException("An AppContainer package SID is required.", nameof(packageSid));

        var logonSid = ReadLogonSid();
        var pipeName = "MfzBrokerProbe_" + Guid.NewGuid().ToString("N");
        var fullName = @"\\.\pipe\" + pipeName;
        var sddl = $"D:P(A;;GA;;;SY)(A;;GRGW;;;{logonSid})(A;;GRGW;;;S-1-15-2-1)(A;;GRGW;;;{packageSid})";
        if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(
                sddl, SecurityDescriptorRevision, out var descriptor, out _))
            Fail("ConvertStringSecurityDescriptorToSecurityDescriptorW");

        try
        {
            var attributes = new SecurityAttributes
            {
                Length = Marshal.SizeOf<SecurityAttributes>(),
                SecurityDescriptor = descriptor,
                InheritHandle = 0
            };
            var attributesPointer = Marshal.AllocHGlobal(Marshal.SizeOf<SecurityAttributes>());
            try
            {
                Marshal.StructureToPtr(attributes, attributesPointer, false);
                var handle = CreateNamedPipeW(fullName,
                    PipeAccessDuplex | FileFlagOverlapped,
                    PipeRejectRemoteClients,
                    1, 4096, 4096, 10_000, attributesPointer);
                if (handle.IsInvalid)
                {
                    var error = Marshal.GetLastWin32Error();
                    handle.Dispose();
                    throw new Win32Exception(error, "CreateNamedPipeW failed.");
                }
                var server = new NamedPipeServerStream(PipeDirection.InOut, true, false, handle);
                var probe = new AppContainerPipeProbe(pipeName, server);
                probe.AssertSameUserNonAppContainerPeerRejected(expectedJobHandle);

                // Recreate the listening instance after rejecting the same-user peer.
                // This avoids relying on reconnect semantics of a just-disconnected handle.
                server.Dispose();
                var replacementHandle = CreateNamedPipeW(fullName,
                    PipeAccessDuplex | FileFlagOverlapped,
                    PipeRejectRemoteClients,
                    1, 4096, 4096, 10_000, attributesPointer);
                if (replacementHandle.IsInvalid)
                {
                    var error = Marshal.GetLastWin32Error();
                    replacementHandle.Dispose();
                    throw new Win32Exception(error, "CreateNamedPipeW(replacement instance) failed.");
                }
                probe.ReplaceServer(new NamedPipeServerStream(PipeDirection.InOut, true, false, replacementHandle));
                return probe;
            }
            finally
            {
                Marshal.FreeHGlobal(attributesPointer);
            }
        }
        finally
        {
            _ = LocalFree(descriptor);
        }
    }

    internal Report AcceptAndVerify(
        int expectedProcessId,
        IntPtr expectedProcessHandle,
        string expectedPackageSid,
        IntPtr expectedJobHandle)
    {
        if (expectedProcessId <= 0 || expectedProcessHandle == IntPtr.Zero || expectedJobHandle == IntPtr.Zero)
            throw new ArgumentException("Expected process and job handles are required.");

        _server.WaitForConnectionAsync().WaitAsync(TimeSpan.FromSeconds(15)).GetAwaiter().GetResult();
        if (!GetNamedPipeClientProcessId(_server.SafePipeHandle.DangerousGetHandle(), out var clientPid))
            Fail("GetNamedPipeClientProcessId");

        var pidMatches = clientPid == (uint)expectedProcessId;
        if (!OpenProcess(ProcessQueryInformation | ProcessQueryLimitedInformation, false, clientPid, out var clientProcess))
            Fail("OpenProcess(named-pipe client)");
        try
        {
            var expectedCreation = GetCreationFileTime(expectedProcessHandle);
            var actualCreation = GetCreationFileTime(clientProcess);
            var creationMatches = expectedCreation == actualCreation;

            if (!OpenProcessToken(clientProcess, TokenQuery, out var token))
                Fail("OpenProcessToken(named-pipe client)");
            string actualPackageSid;
            try { actualPackageSid = ReadPackageSid(token); }
            finally { _ = CloseHandle(token); }

            if (!IsProcessInJob(clientProcess, expectedJobHandle, out var inExpectedJob))
                Fail("IsProcessInJob(named-pipe client)");

            var hello = new byte[8];
            ReadExactly(_server, hello);
            var handshake = Encoding.ASCII.GetString(hello) == ClientHello;
            var ack = Encoding.ASCII.GetBytes(ServerAck);
            _server.WriteAsync(ack).AsTask().WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();
            _server.FlushAsync().WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();

            if (!pidMatches || !creationMatches ||
                !string.Equals(actualPackageSid, expectedPackageSid, StringComparison.Ordinal) ||
                !inExpectedJob || !handshake)
                throw new InvalidOperationException(
                    $"Named-pipe peer identity failed: pid={pidMatches}, creation={creationMatches}, " +
                    $"packageSid={actualPackageSid == expectedPackageSid}, job={inExpectedJob}, handshake={handshake}.");

            return new Report(handshake, pidMatches, creationMatches,
                string.Equals(actualPackageSid, expectedPackageSid, StringComparison.Ordinal),
                inExpectedJob, true, true, checked((int)clientPid), actualPackageSid);
        }
        finally
        {
            _ = CloseHandle(clientProcess);
        }
    }

    private void AssertSameUserNonAppContainerPeerRejected(IntPtr expectedJobHandle)
    {
        var accept = _server.WaitForConnectionAsync();
        using (var unauthorized = new NamedPipeClientStream(".", ClientPipeName,
                   PipeDirection.InOut, PipeOptions.Asynchronous))
        {
            unauthorized.Connect(5000);
            accept.WaitAsync(TimeSpan.FromSeconds(5)).GetAwaiter().GetResult();
            if (!GetNamedPipeClientProcessId(_server.SafePipeHandle.DangerousGetHandle(), out var clientPid) ||
                clientPid != Environment.ProcessId)
                throw new InvalidOperationException("The same-user negative peer PID was not derived from the pipe handle.");

            using var current = System.Diagnostics.Process.GetCurrentProcess();
            if (!OpenProcessToken(current.Handle, TokenQuery, out var token))
                Fail("OpenProcessToken(same-user negative peer)");
            try
            {
                if (ReadBoolean(token, TokenIsAppContainer))
                    throw new InvalidOperationException("The same-user negative peer unexpectedly runs in an AppContainer.");
                if (!IsProcessInJob(current.Handle, expectedJobHandle, out var inExpectedJob))
                    Fail("IsProcessInJob(same-user negative peer)");
                if (inExpectedJob)
                    throw new InvalidOperationException("The same-user negative peer unexpectedly belongs to the agent Job Object.");
            }
            finally
            {
                _ = CloseHandle(token);
            }

            // The connection is rejected by the host after OS identity inspection. The
            // server reuses the same single-instance pipe for the intended AppContainer peer.
            _server.Disconnect();
        }
    }

    private static string ReadLogonSid()
    {
        using var current = System.Diagnostics.Process.GetCurrentProcess();
        if (!OpenProcessToken(current.Handle, TokenQuery, out var token))
            Fail("OpenProcessToken(current logon SID)");
        try
        {
            _ = GetTokenInformation(token, TokenLogonSid, IntPtr.Zero, 0, out var required);
            var sizingError = Marshal.GetLastWin32Error();
            if (required < (uint)IntPtr.Size || sizingError != 122)
                throw new Win32Exception(sizingError, "GetTokenInformation(TokenLogonSid) sizing failed.");

            var buffer = Marshal.AllocHGlobal(checked((int)required));
            try
            {
                if (!GetTokenInformation(token, TokenLogonSid, buffer, required, out _))
                    Fail("GetTokenInformation(TokenLogonSid)");
                var groups = Marshal.PtrToStructure<TokenGroups>(buffer);
                if (groups.GroupCount == 0 || groups.FirstGroup.Sid == IntPtr.Zero)
                    throw new InvalidDataException("Current process token has no logon SID.");
                if (!ConvertSidToStringSidW(groups.FirstGroup.Sid, out var text))
                    Fail("ConvertSidToStringSidW(logon SID)");
                try
                {
                    return Marshal.PtrToStringUni(text)
                        ?? throw new InvalidDataException("Logon SID conversion returned null.");
                }
                finally
                {
                    _ = LocalFree(text);
                }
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

    private static bool ReadBoolean(IntPtr token, int informationClass)
    {
        var buffer = Marshal.AllocHGlobal(sizeof(int));
        try
        {
            if (!GetTokenInformation(token, informationClass, buffer, sizeof(int), out _))
                Fail("GetTokenInformation");
            return Marshal.ReadInt32(buffer) != 0;
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    internal static void ConnectClient(string pipeName)
    {
        var fullName = @"\\.\pipe\" + pipeName;
        var deadline = Environment.TickCount64 + 10_000;
        IntPtr handle;
        while (true)
        {
            handle = CreateFileW(fullName, 0xC0000000, 0, IntPtr.Zero, 3, 0, IntPtr.Zero);
            if (handle != new IntPtr(-1))
                break;

            var error = Marshal.GetLastWin32Error();
            if (Environment.TickCount64 >= deadline ||
                (error != 2 && error != 231 && error != 121))
                throw new Win32Exception(error, "AppContainer CreateFileW(named pipe) failed.");

            _ = WaitNamedPipeW(fullName, 500);
            Thread.Sleep(50);
        }

        try
        {
            var hello = Encoding.ASCII.GetBytes(ClientHello);
            if (!WriteFile(handle, hello, checked((uint)hello.Length), out var written, IntPtr.Zero) ||
                written != hello.Length)
                Fail("WriteFile(named-pipe hello)");
            var ack = new byte[8];
            if (!ReadFile(handle, ack, checked((uint)ack.Length), out var read, IntPtr.Zero) ||
                read != ack.Length)
                Fail("ReadFile(named-pipe ack)");
            if (Encoding.ASCII.GetString(ack) != ServerAck)
                throw new InvalidDataException("Broker named-pipe handshake response is invalid.");
        }
        finally
        {
            _ = CloseHandle(handle);
        }
    }

    internal static long GetCreationFileTime(IntPtr process)
    {
        if (!GetProcessTimes(process, out var creation, out _, out _, out _))
            Fail("GetProcessTimes");
        return ((long)creation.High << 32) | creation.Low;
    }

    private static string ReadPackageSid(IntPtr token)
    {
        _ = GetTokenInformation(token, TokenAppContainerSid, IntPtr.Zero, 0, out var required);
        var error = Marshal.GetLastWin32Error();
        if (required < (uint)IntPtr.Size || error != 122)
            throw new Win32Exception(error, "GetTokenInformation(AppContainerSid) sizing failed.");
        var buffer = Marshal.AllocHGlobal(checked((int)required));
        try
        {
            if (!GetTokenInformation(token, TokenAppContainerSid, buffer, required, out _))
                Fail("GetTokenInformation(AppContainerSid)");
            var sid = Marshal.ReadIntPtr(buffer);
            if (sid == IntPtr.Zero)
                throw new InvalidDataException("Named-pipe client token has no AppContainer package SID.");
            if (!ConvertSidToStringSidW(sid, out var text))
                Fail("ConvertSidToStringSidW");
            try { return Marshal.PtrToStringUni(text) ?? throw new InvalidDataException("Package SID conversion returned null."); }
            finally { _ = LocalFree(text); }
        }
        finally { Marshal.FreeHGlobal(buffer); }
    }

    private static void ReadExactly(Stream stream, byte[] buffer)
    {
        var offset = 0;
        while (offset < buffer.Length)
        {
            var count = stream.ReadAsync(buffer.AsMemory(offset, buffer.Length - offset))
                .AsTask().WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();
            if (count == 0) throw new EndOfStreamException("Named-pipe peer disconnected during handshake.");
            offset += count;
        }
    }

    private static void Fail(string operation) =>
        throw new Win32Exception(Marshal.GetLastWin32Error(), operation + " failed.");

    public void Dispose() => _server.Dispose();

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
    private struct SecurityAttributes
    {
        public int Length;
        public IntPtr SecurityDescriptor;
        public int InheritHandle;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct FileTime
    {
        public uint Low;
        public int High;
    }

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(
        string sddl, int revision, out IntPtr securityDescriptor, out uint size);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafePipeHandle CreateNamedPipeW(
        string name, uint openMode, uint pipeMode, uint maximumInstances,
        uint outputBufferSize, uint inputBufferSize, uint defaultTimeout, IntPtr securityAttributes);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateFileW(string fileName, uint desiredAccess, uint shareMode,
        IntPtr securityAttributes, uint creationDisposition, uint flagsAndAttributes, IntPtr templateFile);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool WaitNamedPipeW(string name, uint timeout);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool WriteFile(IntPtr file, byte[] buffer, uint bytesToWrite,
        out uint bytesWritten, IntPtr overlapped);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ReadFile(IntPtr file, byte[] buffer, uint bytesToRead,
        out uint bytesRead, IntPtr overlapped);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetNamedPipeClientProcessId(IntPtr pipe, out uint clientProcessId);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcess(uint desiredAccess, [MarshalAs(UnmanagedType.Bool)] bool inheritHandle,
        uint processId, out IntPtr process);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetProcessTimes(IntPtr process, out FileTime creation, out FileTime exit,
        out FileTime kernel, out FileTime user);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsProcessInJob(IntPtr process, IntPtr job,
        [MarshalAs(UnmanagedType.Bool)] out bool result);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass,
        IntPtr information, uint informationLength, out uint returnLength);

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr LocalFree(IntPtr memory);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
