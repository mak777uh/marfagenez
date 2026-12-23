using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace Marfagenez.Harness.Acp;

internal sealed record WindowsProcessLaunch(
    Process Process,
    Stream StandardInput,
    Stream StandardOutput,
    StreamReader StandardError);

/// <summary>
/// Creates a native ACP process suspended, assigns it to its Job Object at process
/// creation, and inherits only the three explicitly listed stdio pipe handles.
/// This is lifecycle containment, not a complete OS sandbox.
/// </summary>
internal static class WindowsNativeProcessLauncher
{
    private const uint CreateSuspended = 0x00000004;
    private const uint ExtendedStartupInfoPresent = 0x00080000;
    private const uint CreateUnicodeEnvironment = 0x00000400;
    private const uint CreateNoWindow = 0x08000000;
    private const uint StartfUseStdHandles = 0x00000100;
    private const uint HandleFlagInherit = 0x00000001;
    private const int ErrorInsufficientBuffer = 122;
    private static readonly nuint JobListAttribute = (nuint)0x0002000D;
    private static readonly nuint HandleListAttribute = (nuint)0x00020002;
    private static readonly nuint SecurityCapabilitiesAttribute = (nuint)0x00020009;
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    private static readonly string[] InheritedEnvironmentAllowlist =
    [
        "SystemRoot", "WINDIR", "TEMP", "TMP", "PATH", "PATHEXT",
        "COMSPEC", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
        "DOTNET_ROOT", "DOTNET_ROOT_X64", "DOTNET_MULTILEVEL_LOOKUP"
    ];

    public static WindowsProcessLaunch Start(AcpLaunchSpec spec, WindowsJob job)
    {
        ArgumentNullException.ThrowIfNull(spec);
        ArgumentNullException.ThrowIfNull(job);
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("The native ACP launcher is Windows-only.");

        var executable = Path.GetFullPath(spec.ExecutablePath);
        var workingDirectory = Path.GetFullPath(spec.WorkingDirectory);
        IntPtr childStdinRead = IntPtr.Zero, parentStdinWrite = IntPtr.Zero;
        IntPtr parentStdoutRead = IntPtr.Zero, childStdoutWrite = IntPtr.Zero;
        IntPtr parentStderrRead = IntPtr.Zero, childStderrWrite = IntPtr.Zero;
        IntPtr attributes = IntPtr.Zero, jobList = IntPtr.Zero, handleList = IntPtr.Zero;
        IntPtr startupPointer = IntPtr.Zero, environmentPointer = IntPtr.Zero, securityCapabilitiesPointer = IntPtr.Zero;
        IDisposable? appContainerSidLease = null;
        IntPtr nativeProcess = IntPtr.Zero, nativeThread = IntPtr.Zero;
        SafeFileHandle? stdinSafe = null, stdoutSafe = null, stderrSafe = null;
        FileStream? stdinStream = null, stdoutStream = null, stderrStream = null;
        StreamReader? stderrReader = null;
        Process? process = null;
        var attributeListInitialized = false;
        var processCreated = false;

        try
        {
            var security = new SecurityAttributes
            {
                Length = Marshal.SizeOf<SecurityAttributes>(),
                InheritHandle = 1
            };
            if (!CreatePipe(out childStdinRead, out parentStdinWrite, ref security, 0))
                Fail("CreatePipe(stdin)");
            if (!CreatePipe(out parentStdoutRead, out childStdoutWrite, ref security, 0))
                Fail("CreatePipe(stdout)");
            if (!CreatePipe(out parentStderrRead, out childStderrWrite, ref security, 0))
                Fail("CreatePipe(stderr)");

            if (!SetHandleInformation(parentStdinWrite, HandleFlagInherit, 0))
                Fail("SetHandleInformation(parent stdin)");
            if (!SetHandleInformation(parentStdoutRead, HandleFlagInherit, 0))
                Fail("SetHandleInformation(parent stdout)");
            if (!SetHandleInformation(parentStderrRead, HandleFlagInherit, 0))
                Fail("SetHandleInformation(parent stderr)");

            using var jobLease = job.AcquireNativeHandle(out var jobHandle);
            var appContainerContext = spec.AppContainerContext;
            var attributeCount = appContainerContext is null ? 2 : 3;
            nuint attributeBytes = 0;
            _ = InitializeProcThreadAttributeList(IntPtr.Zero, attributeCount, 0, ref attributeBytes);
            var sizingError = Marshal.GetLastWin32Error();
            if (attributeBytes == 0 || sizingError != ErrorInsufficientBuffer)
                throw new Win32Exception(sizingError, "PROC_THREAD_ATTRIBUTE_LIST sizing failed.");

            attributes = Marshal.AllocHGlobal(checked((int)attributeBytes));
            if (!InitializeProcThreadAttributeList(attributes, attributeCount, 0, ref attributeBytes))
                Fail("InitializeProcThreadAttributeList");
            attributeListInitialized = true;

            jobList = Marshal.AllocHGlobal(IntPtr.Size);
            Marshal.WriteIntPtr(jobList, jobHandle);
            if (!UpdateProcThreadAttribute(attributes, 0, JobListAttribute, jobList,
                    (nuint)IntPtr.Size, IntPtr.Zero, IntPtr.Zero))
                Fail("UpdateProcThreadAttribute(JOB_LIST)");

            // Windows requires PROC_THREAD_ATTRIBUTE_HANDLE_LIST entries to be unique and sorted.
            var inheritedHandles = new[] { childStdinRead, childStdoutWrite, childStderrWrite };
            Array.Sort(inheritedHandles, static (left, right) => left.ToInt64().CompareTo(right.ToInt64()));
            handleList = Marshal.AllocHGlobal(checked(IntPtr.Size * inheritedHandles.Length));
            for (var index = 0; index < inheritedHandles.Length; index++)
                Marshal.WriteIntPtr(handleList, index * IntPtr.Size, inheritedHandles[index]);
            if (!UpdateProcThreadAttribute(attributes, 0, HandleListAttribute, handleList,
                    (nuint)(IntPtr.Size * 3), IntPtr.Zero, IntPtr.Zero))
                Fail("UpdateProcThreadAttribute(HANDLE_LIST)");

            if (appContainerContext is not null)
            {
                appContainerSidLease = appContainerContext.AcquireSidHandle(out var packageSid);
                var securityCapabilities = new SecurityCapabilities
                {
                    AppContainerSid = packageSid,
                    Capabilities = IntPtr.Zero,
                    CapabilityCount = 0,
                    Reserved = 0
                };
                securityCapabilitiesPointer = Marshal.AllocHGlobal(Marshal.SizeOf<SecurityCapabilities>());
                Marshal.StructureToPtr(securityCapabilities, securityCapabilitiesPointer, false);
                if (!UpdateProcThreadAttribute(attributes, 0, SecurityCapabilitiesAttribute,
                        securityCapabilitiesPointer, (nuint)Marshal.SizeOf<SecurityCapabilities>(),
                        IntPtr.Zero, IntPtr.Zero))
                    Fail("UpdateProcThreadAttribute(SECURITY_CAPABILITIES)");
            }

            var startup = new StartupInfoEx
            {
                Startup = new StartupInfo
                {
                    Cb = (uint)Marshal.SizeOf<StartupInfoEx>(),
                    Flags = StartfUseStdHandles,
                    StdInput = childStdinRead,
                    StdOutput = childStdoutWrite,
                    StdError = childStderrWrite
                },
                Attributes = attributes
            };
            startupPointer = Marshal.AllocHGlobal(Marshal.SizeOf<StartupInfoEx>());
            Marshal.StructureToPtr(startup, startupPointer, false);

            var environment = BuildEnvironment(spec, appContainerContext);
            environmentPointer = Marshal.StringToHGlobalUni(environment);
            var commandLine = BuildCommandLine(executable, spec.Arguments);

            if (!CreateProcessW(executable, commandLine, IntPtr.Zero, IntPtr.Zero, true,
                    CreateSuspended | ExtendedStartupInfoPresent | CreateUnicodeEnvironment | CreateNoWindow,
                    environmentPointer, workingDirectory, startupPointer, out var processInfo))
                Fail("CreateProcessW(CREATE_SUSPENDED + JOB_LIST + HANDLE_LIST)");

            processCreated = true;
            nativeProcess = processInfo.Process;
            nativeThread = processInfo.Thread;

            // The primary thread has not run. Verify membership against the exact
            // parent-owned Job Object before any agent code can execute.
            job.VerifyMembership(nativeProcess);
            if (appContainerContext is not null)
                VerifyAppContainerToken(nativeProcess, appContainerContext.PackageSid);
            process = Process.GetProcessById(checked((int)processInfo.ProcessId));
            process.EnableRaisingEvents = true;

            // Wrap the three parent ends. Their inheritance flags were cleared above.
            stdinSafe = new SafeFileHandle(parentStdinWrite, ownsHandle: true);
            parentStdinWrite = IntPtr.Zero;
            stdinStream = new FileStream(stdinSafe, FileAccess.Write, 4096, isAsync: false);
            stdinSafe = null;

            stdoutSafe = new SafeFileHandle(parentStdoutRead, ownsHandle: true);
            parentStdoutRead = IntPtr.Zero;
            stdoutStream = new FileStream(stdoutSafe, FileAccess.Read, 4096, isAsync: false);
            stdoutSafe = null;

            stderrSafe = new SafeFileHandle(parentStderrRead, ownsHandle: true);
            parentStderrRead = IntPtr.Zero;
            stderrStream = new FileStream(stderrSafe, FileAccess.Read, 4096, isAsync: false);
            stderrSafe = null;
            stderrReader = new StreamReader(stderrStream, StrictUtf8, detectEncodingFromByteOrderMarks: false,
                bufferSize: 4096, leaveOpen: false);
            stderrStream = null;

            // The child owns its inherited copies after CreateProcess returns.
            CloseOwnedHandle(ref childStdinRead);
            CloseOwnedHandle(ref childStdoutWrite);
            CloseOwnedHandle(ref childStderrWrite);

            var previousSuspendCount = ResumeThread(nativeThread);
            if (previousSuspendCount == uint.MaxValue)
                Fail("ResumeThread");
            if (previousSuspendCount != 1)
                throw new InvalidOperationException("The ACP primary thread did not have the expected single suspended count.");

            CloseOwnedHandle(ref nativeThread);
            CloseOwnedHandle(ref nativeProcess);
            var result = new WindowsProcessLaunch(process, stdinStream, stdoutStream, stderrReader);
            process = null;
            stdinStream = null;
            stdoutStream = null;
            stderrReader = null;
            processCreated = false;
            return result;
        }
        catch
        {
            // If membership verification or stream setup fails, do not leave a
            // suspended or partially initialized process behind.
            if (nativeProcess != IntPtr.Zero)
            {
                _ = TerminateProcess(nativeProcess, 0xE0A1);
                _ = WaitForSingleObject(nativeProcess, 5000);
            }
            if (processCreated)
            {
                try { job.Terminate(0xE0A1); }
                catch (ObjectDisposedException) { }
                catch (Win32Exception) { }
            }
            process?.Dispose();
            stdinStream?.Dispose();
            stdoutStream?.Dispose();
            stderrReader?.Dispose();
            stderrStream?.Dispose();
            stdinSafe?.Dispose();
            stdoutSafe?.Dispose();
            stderrSafe?.Dispose();
            throw;
        }
        finally
        {
            CloseOwnedHandle(ref childStdinRead);
            CloseOwnedHandle(ref parentStdinWrite);
            CloseOwnedHandle(ref parentStdoutRead);
            CloseOwnedHandle(ref childStdoutWrite);
            CloseOwnedHandle(ref parentStderrRead);
            CloseOwnedHandle(ref childStderrWrite);
            CloseOwnedHandle(ref nativeThread);
            CloseOwnedHandle(ref nativeProcess);
            if (attributeListInitialized)
                DeleteProcThreadAttributeList(attributes);
            if (attributes != IntPtr.Zero) Marshal.FreeHGlobal(attributes);
            if (jobList != IntPtr.Zero) Marshal.FreeHGlobal(jobList);
            if (handleList != IntPtr.Zero) Marshal.FreeHGlobal(handleList);
            if (startupPointer != IntPtr.Zero) Marshal.FreeHGlobal(startupPointer);
            if (environmentPointer != IntPtr.Zero) Marshal.FreeHGlobal(environmentPointer);
            if (securityCapabilitiesPointer != IntPtr.Zero) Marshal.FreeHGlobal(securityCapabilitiesPointer);
            appContainerSidLease?.Dispose();
        }
    }

    private static void VerifyAppContainerToken(IntPtr processHandle, string expectedPackageSid)
    {
        if (!OpenProcessToken(processHandle, 0x0008, out var token))
            Fail("OpenProcessToken(suspended ACP child)");
        try
        {
            var appContainerBuffer = Marshal.AllocHGlobal(sizeof(int));
            try
            {
                if (!GetTokenInformation(token, 29, appContainerBuffer, sizeof(int), out _))
                    Fail("GetTokenInformation(TokenIsAppContainer)");
                if (Marshal.ReadInt32(appContainerBuffer) == 0)
                    throw new InvalidOperationException("The suspended ACP child is not running with an AppContainer token.");
            }
            finally
            {
                Marshal.FreeHGlobal(appContainerBuffer);
            }

            var actualPackageSid = ReadTokenPackageSid(token);
            if (!string.Equals(actualPackageSid, expectedPackageSid, StringComparison.Ordinal))
                throw new InvalidOperationException("The suspended ACP child package SID does not match the run context.");
            VerifyNoAppContainerCapabilities(token);
        }
        finally
        {
            _ = CloseHandle(token);
        }
    }

    private static void VerifyNoAppContainerCapabilities(IntPtr token)
    {
        if (GetTokenInformation(token, 30, IntPtr.Zero, 0, out var required))
            throw new InvalidOperationException("TokenCapabilities unexpectedly succeeded with an empty buffer.");
        var sizingError = Marshal.GetLastWin32Error();
        if (sizingError != ErrorInsufficientBuffer || required < sizeof(uint))
            throw new Win32Exception(sizingError, "TokenCapabilities sizing failed.");
        var buffer = Marshal.AllocHGlobal(checked((int)required));
        try
        {
            if (!GetTokenInformation(token, 30, buffer, required, out _))
                Fail("GetTokenInformation(TokenCapabilities)");
            var capabilityCount = unchecked((uint)Marshal.ReadInt32(buffer));
            if (capabilityCount != 0)
                throw new InvalidOperationException($"AppContainer ACP token unexpectedly has {capabilityCount} declared capabilities.");
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    private static string ReadTokenPackageSid(IntPtr token)
    {
        if (GetTokenInformation(token, 31, IntPtr.Zero, 0, out var required))
            throw new InvalidOperationException("TokenAppContainerSid unexpectedly succeeded with an empty buffer.");
        var sizingError = Marshal.GetLastWin32Error();
        if (sizingError != ErrorInsufficientBuffer || required == 0)
            throw new Win32Exception(sizingError, "TokenAppContainerSid sizing failed.");
        var buffer = Marshal.AllocHGlobal(checked((int)required));
        try
        {
            if (!GetTokenInformation(token, 31, buffer, required, out _))
                Fail("GetTokenInformation(TokenAppContainerSid)");
            var sid = Marshal.ReadIntPtr(buffer);
            if (sid == IntPtr.Zero)
                throw new InvalidDataException("TokenAppContainerSid returned a null SID.");
            if (!ConvertSidToStringSidW(sid, out var text))
                Fail("ConvertSidToStringSidW");
            try
            {
                return Marshal.PtrToStringUni(text)
                    ?? throw new InvalidDataException("AppContainer package SID string is empty.");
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

    private static string BuildEnvironment(AcpLaunchSpec spec, WindowsAppContainerRunContext? appContainerContext)
    {
        var values = new SortedDictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        if (appContainerContext is null)
        {
            foreach (var name in InheritedEnvironmentAllowlist)
            {
                var value = Environment.GetEnvironmentVariable(name);
                if (value is not null)
                    values[name] = value;
            }
        }
        else
        {
            var systemRoot = Environment.GetEnvironmentVariable("SystemRoot")
                ?? throw new InvalidOperationException("SystemRoot is unavailable for AppContainer launch.");
            values["SystemRoot"] = systemRoot;
            values["WINDIR"] = systemRoot;
            values["PATH"] = Environment.SystemDirectory;
            values["LOCALAPPDATA"] = appContainerContext.LocalAppDataPath;
            values["APPDATA"] = appContainerContext.RoamingAppDataPath;
            values["USERPROFILE"] = appContainerContext.UserProfilePath;
            values["TEMP"] = appContainerContext.TempPath;
            values["TMP"] = appContainerContext.TempPath;
            values["DOTNET_CLI_HOME"] = appContainerContext.LocalAppDataPath;
            values["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1";
            values["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1";
            if (string.Equals(Path.GetFileNameWithoutExtension(spec.ExecutablePath), "dotnet", StringComparison.OrdinalIgnoreCase))
            {
                var dotnetRoot = Path.GetDirectoryName(Path.GetFullPath(spec.ExecutablePath))
                    ?? throw new InvalidOperationException("dotnet.exe has no installation directory.");
                values["DOTNET_ROOT"] = dotnetRoot;
                values["DOTNET_ROOT_X64"] = dotnetRoot;
            }
        }

        foreach (var pair in spec.EnvironmentOverrides)
        {
            var key = pair.Key ?? throw new ArgumentException("Environment override key cannot be null.");
            var value = pair.Value ?? throw new ArgumentException("Environment override value cannot be null.");
            if (string.IsNullOrWhiteSpace(key) || key.Contains('=') || key.Contains('\0') || value.Contains('\0'))
                throw new ArgumentException("Environment overrides contain an invalid key or value.");
            if (appContainerContext is not null &&
                new[] { "SystemRoot", "WINDIR", "PATH", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE", "APPDATA", "DOTNET_CLI_HOME", "DOTNET_ROOT", "DOTNET_ROOT_X64" }
                    .Contains(key, StringComparer.OrdinalIgnoreCase))
                throw new ArgumentException("AppContainer launch environment cannot override a protected system/profile variable.");
            values[key] = value;
        }

        if (values.Count == 0)
            return "\0\0";
        var block = new StringBuilder();
        foreach (var pair in values)
            block.Append(pair.Key).Append('=').Append(pair.Value).Append('\0');
        block.Append('\0');
        return block.ToString();
    }

    private static StringBuilder BuildCommandLine(string executable, IReadOnlyList<string> arguments)
    {
        var commandLine = new StringBuilder(QuoteArgument(executable));
        foreach (var argument in arguments)
        {
            if (argument is null || argument.Contains('\0'))
                throw new ArgumentException("Process arguments must be non-null and cannot contain NUL.");
            commandLine.Append(' ').Append(QuoteArgument(argument));
        }
        if (commandLine.Length >= 32767)
            throw new ArgumentException("ACP command line exceeds the Windows CreateProcessW limit.");
        return commandLine;
    }

    private static string QuoteArgument(string value)
    {
        var result = new StringBuilder("\"");
        var slashes = 0;
        foreach (var ch in value)
        {
            if (ch == '\\')
            {
                slashes++;
                continue;
            }
            if (ch == '"')
            {
                result.Append('\\', slashes * 2 + 1);
                result.Append('"');
                slashes = 0;
                continue;
            }
            result.Append('\\', slashes);
            slashes = 0;
            result.Append(ch);
        }
        result.Append('\\', slashes * 2);
        result.Append('"');
        return result.ToString();
    }

    private static void CloseOwnedHandle(ref IntPtr handle)
    {
        if (handle == IntPtr.Zero || handle == new IntPtr(-1))
            return;
        _ = CloseHandle(handle);
        handle = IntPtr.Zero;
    }

    private static void Fail(string operation) =>
        throw new Win32Exception(Marshal.GetLastWin32Error(), operation + " failed.");

    [StructLayout(LayoutKind.Sequential)]
    private struct SecurityAttributes
    {
        public int Length;
        public IntPtr SecurityDescriptor;
        public int InheritHandle;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfo
    {
        public uint Cb;
        public IntPtr Reserved;
        public IntPtr Desktop;
        public IntPtr Title;
        public uint X;
        public uint Y;
        public uint XSize;
        public uint YSize;
        public uint XCountChars;
        public uint YCountChars;
        public uint FillAttribute;
        public uint Flags;
        public ushort ShowWindow;
        public ushort Reserved2;
        public IntPtr Reserved2Pointer;
        public IntPtr StdInput;
        public IntPtr StdOutput;
        public IntPtr StdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfoEx
    {
        public StartupInfo Startup;
        public IntPtr Attributes;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct SecurityCapabilities
    {
        public IntPtr AppContainerSid;
        public IntPtr Capabilities;
        public uint CapabilityCount;
        public uint Reserved;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessInformation
    {
        public IntPtr Process;
        public IntPtr Thread;
        public uint ProcessId;
        public uint ThreadId;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreatePipe(out IntPtr readPipe, out IntPtr writePipe,
        ref SecurityAttributes pipeAttributes, uint size);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetHandleInformation(IntPtr handle, uint mask, uint flags);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, uint flags, ref nuint size);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool UpdateProcThreadAttribute(IntPtr list, uint flags, nuint attribute, IntPtr value,
        nuint size, IntPtr previous, IntPtr returned);

    [DllImport("kernel32.dll")]
    private static extern void DeleteProcThreadAttributeList(IntPtr list);

    [DllImport("kernel32.dll", EntryPoint = "CreateProcessW", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreateProcessW(string application, StringBuilder commandLine,
        IntPtr processAttributes, IntPtr threadAttributes, [MarshalAs(UnmanagedType.Bool)] bool inheritHandles,
        uint creationFlags, IntPtr environment, string currentDirectory, IntPtr startupInfo,
        out ProcessInformation processInformation);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint ResumeThread(IntPtr thread);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool TerminateProcess(IntPtr process, uint exitCode);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);

    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass, IntPtr information,
        uint length, out uint returnLength);

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);

    [DllImport("kernel32.dll")]
    private static extern IntPtr LocalFree(IntPtr memory);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
