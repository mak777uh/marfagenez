using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Net;
using System.Net.Sockets;

#pragma warning disable CS0649
internal static class Program
{
    private const uint Suspended = 4, UnicodeEnvironment = 0x400, ExtendedStartup = 0x80000;
    private const uint KillOnClose = 0x2000, TokenQuery = 8;
    private const int JobExtendedInfo = 9, TokenIsAppContainer = 29, TokenAppContainerSid = 31;
    private static readonly nuint JobListAttribute = (nuint)0x0002000D;
    private static readonly nuint SecurityCapabilitiesAttribute = (nuint)0x00020009;

    private static int Main(string[] args)
    {
        if (!OperatingSystem.IsWindows()) return 2;
        if (!Environment.Is64BitProcess) return 2;
        if (args.Length > 0 && args[0] == "--acl-child") return WorkspaceAclProbe.Child(args);
        if (args.Length > 0 && args[0] == "--acl-grandchild") return WorkspaceAclProbe.Grandchild(args);
        if (args.Length > 0 && args[0] == "--job-tree-node") return JobTreeProbe.Node(args);
        if (args.Length > 0 && args[0] == "--job-tree")
        {
            try { Console.WriteLine(JsonSerializer.Serialize(JobTreeProbe.Run())); return 0; }
            catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
        }
        try { Console.WriteLine(JsonSerializer.Serialize(Run())); return 0; }
        catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }

    private static object Run()
    {
        if (!OperatingSystem.IsWindows()) throw new PlatformNotSupportedException("The isolation probe is Windows-only.");
        var exe = Environment.ProcessPath ?? throw new InvalidOperationException("Current probe executable path is unavailable.");
        if (!File.Exists(exe)) throw new FileNotFoundException("Probe executable missing.", exe);
        var name = "MfzProbe_" + Guid.NewGuid().ToString("N");
        IntPtr sid = IntPtr.Zero, job = IntPtr.Zero, attrs = IntPtr.Zero, jobs = IntPtr.Zero;
        IntPtr caps = IntPtr.Zero, env = IntPtr.Zero, process = IntPtr.Zero, thread = IntPtr.Zero, token = IntPtr.Zero;
        uint childProcessId = 0;
        bool profile = false, created = false, resumed = false;
        WorkspaceAclProbe.ProbePaths? aclPaths = null;
        AppContainerPipeProbe? brokerPipe = null;
        try
        {
            var hr = CreateAppContainerProfile(name, "Marfagenez probe",
                "Disposable no-capability isolation probe", IntPtr.Zero, 0, out sid);
            if (hr < 0) Marshal.ThrowExceptionForHR(hr);
            profile = true;
            var expectedSid = SidString(sid);
            aclPaths = WorkspaceAclProbe.Prepare(expectedSid);
            exe = aclPaths.ChildExecutable;

            using var loopbackListener = new TcpListener(IPAddress.Loopback, 0);
            loopbackListener.Start();
            var loopbackPort = ((IPEndPoint)loopbackListener.LocalEndpoint).Port;
            using (var positiveControlClient = new TcpClient())
            {
                positiveControlClient.Connect(IPAddress.Loopback, loopbackPort);
                using var positiveControlAccepted = loopbackListener.AcceptTcpClient();
            }

            job = CreateJobObjectW(IntPtr.Zero, null);
            if (job == IntPtr.Zero) Fail("CreateJobObjectW");
            brokerPipe = AppContainerPipeProbe.Create(expectedSid, job);
            var limits = new JobExtendedLimitInformation
            {
                Basic = new JobBasicLimitInformation { Flags = KillOnClose }
            };
            if (!SetInformationJobObject(job, JobExtendedInfo, ref limits,
                    (uint)Marshal.SizeOf<JobExtendedLimitInformation>())) Fail("SetInformationJobObject");

            nuint bytes = 0;
            _ = InitializeProcThreadAttributeList(IntPtr.Zero, 2, 0, ref bytes);
            var sizingError = Marshal.GetLastWin32Error();
            if (bytes == 0 || sizingError != 122) throw new Win32Exception(sizingError, "Attribute-list sizing failed.");
            attrs = Marshal.AllocHGlobal(checked((int)bytes));
            if (!InitializeProcThreadAttributeList(attrs, 2, 0, ref bytes)) Fail("InitializeProcThreadAttributeList");

            jobs = Marshal.AllocHGlobal(IntPtr.Size);
            Marshal.WriteIntPtr(jobs, job);
            var sc = new SecurityCapabilities { AppContainerSid = sid };
            caps = Marshal.AllocHGlobal(Marshal.SizeOf<SecurityCapabilities>());
            Marshal.StructureToPtr(sc, caps, false);
            if (!UpdateProcThreadAttribute(attrs, 0, JobListAttribute, jobs, (nuint)IntPtr.Size, IntPtr.Zero, IntPtr.Zero))
                Fail("UpdateProcThreadAttribute(JOB_LIST)");
            if (!UpdateProcThreadAttribute(attrs, 0, SecurityCapabilitiesAttribute, caps,
                    (nuint)Marshal.SizeOf<SecurityCapabilities>(), IntPtr.Zero, IntPtr.Zero))
                Fail("UpdateProcThreadAttribute(SECURITY_CAPABILITIES)");

            var si = new StartupInfoEx
            {
                Startup = new StartupInfo { Cb = (uint)Marshal.SizeOf<StartupInfoEx>() },
                Attributes = attrs
            };
            var siPtr = Marshal.AllocHGlobal(Marshal.SizeOf<StartupInfoEx>());
            try
            {
                Marshal.StructureToPtr(si, siPtr, false);
                var root = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
                var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                if (string.IsNullOrWhiteSpace(localAppData))
                    throw new InvalidOperationException("The current user's LOCALAPPDATA path is unavailable.");
                var appContainerData = Path.Combine(localAppData, "Packages", name, "AC");
                var appContainerTemp = Path.Combine(appContainerData, "Temp");
                var environment = new SortedDictionary<string, string>(StringComparer.OrdinalIgnoreCase)
                {
                    ["LOCALAPPDATA"] = appContainerData,
                    ["PATH"] = Environment.SystemDirectory,
                    ["SystemRoot"] = root,
                    ["TEMP"] = appContainerTemp,
                    ["TMP"] = appContainerTemp,
                    ["WINDIR"] = root
                };
                var block = string.Join('\0', environment.Select(pair => pair.Key + "=" + pair.Value)) + "\0\0";
                env = Marshal.StringToHGlobalUni(block);
                var childArguments = WorkspaceAclProbe.BuildArguments(aclPaths, expectedSid, brokerPipe.ClientPipeName, loopbackPort);
                var commandLine = WorkspaceAclProbe.Quote(exe) + " " +
                    string.Join(" ", childArguments.Select(WorkspaceAclProbe.Quote));
                var cmd = new StringBuilder(commandLine);
                if (!CreateProcessW(exe, cmd, IntPtr.Zero, IntPtr.Zero, false,
                        Suspended | ExtendedStartup | UnicodeEnvironment, env,
                        Environment.SystemDirectory, siPtr, out var pi)) Fail("CreateProcessW");
                process = pi.Process; thread = pi.Thread; childProcessId = pi.ProcessId; created = true;
            }
            finally { Marshal.FreeHGlobal(siPtr); }

            if (!OpenProcessToken(process, TokenQuery, out token)) Fail("OpenProcessToken");
            var appContainer = ReadBoolean(token, TokenIsAppContainer);
            var actualSid = ReadPackageSid(token);
            if (!appContainer || actualSid != expectedSid)
                throw new InvalidOperationException("Suspended process token does not match the requested AppContainer SID.");
            if (!IsProcessInJob(process, job, out var inJob) || !inJob)
                throw new InvalidOperationException("Suspended process is not in the expected Job Object.");

            if (ResumeThread(thread) == uint.MaxValue) Fail("ResumeThread");
            resumed = true;
            // Observe the grandchild while its bounded hold-open interval is active;
            // the pipe handshake follows the child's wait for that grandchild to exit.
            var descendantPid = WorkspaceAclProbe.WaitForDescendantProcessId(aclPaths);
            using var descendantProcess = Process.GetProcessById(descendantPid);
            if (!IsProcessInJob(descendantProcess.Handle, job, out var descendantInExpectedJob) || !descendantInExpectedJob)
                throw new InvalidOperationException("AppContainer grandchild is not in the exact Job Object assigned to the initial child.");
            File.WriteAllText(Path.Combine(aclPaths.Workspace, "descendant-release.txt"), "host-verified");
            var brokerIpcReport = brokerPipe.AcceptAndVerify(checked((int)childProcessId), process, expectedSid, job);

            var wait = WaitForSingleObject(process, 20000);
            if (wait == 0x102)
            {
                _ = TerminateJobObject(job, 0xE001);
                _ = WaitForSingleObject(process, 5000);
                throw new TimeoutException("AppContainer ACL child or descendant timed out.");
            }
            if (wait != 0) Fail("WaitForSingleObject");
            if (!GetExitCodeProcess(process, out var exitCode)) Fail("GetExitCodeProcess");
            if (exitCode != 0) throw new InvalidOperationException("AppContainer child exit code: " + exitCode);
            WaitForJobEmpty(job, 5000);
            Console.WriteLine("[PASS] AppContainer Job Object reached zero active processes before workspace cleanup.");
            var aclReport = WorkspaceAclProbe.ReadAndValidate(aclPaths);
            var loopbackParentAcceptedConnection = loopbackListener.Pending();
            if (loopbackParentAcceptedConnection)
            {
                using var unexpectedClient = loopbackListener.AcceptTcpClient();
            }
            return new
            {
                SchemaVersion = 2, WindowsVersion = Environment.OSVersion.Version.ToString(),
                ProfileName = name, ExpectedPackageSid = expectedSid, ActualPackageSid = actualSid,
                TokenIsAppContainer = appContainer, ProcessInExpectedJob = inJob,
                CreationSuspended = true, ResumedAfterVerification = resumed, ChildExitCode = exitCode,
                WorkspaceAcl = aclReport,
                LoopbackParentAcceptedConnection = loopbackParentAcceptedConnection,
                BrokerIpc = brokerIpcReport,
                DescendantInExpectedJob = descendantInExpectedJob,
                JobEmptyBeforeWorkspaceCleanup = true,
                Scope = "No capabilities; disposable test root only; package SID granted access only to the test workspace; outside access denied by DACL; parent independently verifies the descendant against the exact Job Object handle; descendant token must carry the same AppContainer package SID; not an H4 approval."
            };
        }
        finally
        {
            if (created && process != IntPtr.Zero)
            {
                if (!resumed) _ = TerminateProcess(process, 0xE002);
                _ = WaitForSingleObject(process, 5000);
            }
            if (token != IntPtr.Zero) _ = CloseHandle(token);
            if (thread != IntPtr.Zero) _ = CloseHandle(thread);
            if (process != IntPtr.Zero) _ = CloseHandle(process);
            if (job != IntPtr.Zero)
            {
                _ = TerminateJobObject(job, 0xE003);
                WaitForJobEmpty(job, 5000);
                _ = CloseHandle(job);
            }
            if (attrs != IntPtr.Zero) { DeleteProcThreadAttributeList(attrs); Marshal.FreeHGlobal(attrs); }
            if (jobs != IntPtr.Zero) Marshal.FreeHGlobal(jobs);
            if (caps != IntPtr.Zero) Marshal.FreeHGlobal(caps);
            if (env != IntPtr.Zero) Marshal.FreeHGlobal(env);
            brokerPipe?.Dispose();
            if (aclPaths is not null) WorkspaceAclProbe.Cleanup(aclPaths);
            if (sid != IntPtr.Zero) _ = FreeSid(sid);
            if (profile)
            {
                var deleteHr = DeleteAppContainerProfile(name);
                if (deleteHr < 0) Console.Error.WriteLine("WARNING: AppContainer profile cleanup HRESULT 0x" + deleteHr.ToString("X8"));
            }
        }
    }

    private static void WaitForJobEmpty(IntPtr job, int timeoutMilliseconds)
    {
        var deadline = Environment.TickCount64 + timeoutMilliseconds;
        while (true)
        {
            if (!QueryInformationJobObject(job, 1, out var accounting,
                    checked((uint)Marshal.SizeOf<JobAccountingInformation>()), out _))
                Fail("QueryInformationJobObject(BasicAccountingInformation)");
            if (accounting.ActiveProcesses == 0)
                return;
            if (Environment.TickCount64 >= deadline)
                throw new TimeoutException("AppContainer Job Object did not become empty before workspace cleanup.");
            Thread.Sleep(50);
        }
    }

    private static bool ReadBoolean(IntPtr token, int kind)
    {
        var p = Marshal.AllocHGlobal(4);
        try { if (!GetTokenInformation(token, kind, p, 4, out _)) Fail("GetTokenInformation"); return Marshal.ReadInt32(p) != 0; }
        finally { Marshal.FreeHGlobal(p); }
    }
    private static string ReadPackageSid(IntPtr token)
    {
        // TokenAppContainerSid is variable-sized from the caller's perspective:
        // ask Windows for the exact required buffer size instead of assuming
        // that a pointer-sized allocation is sufficient.
        _ = GetTokenInformation(token, TokenAppContainerSid, IntPtr.Zero, 0, out var required);
        var sizingError = Marshal.GetLastWin32Error();
        if (required < (uint)IntPtr.Size || sizingError != 122)
            throw new Win32Exception(sizingError, "GetTokenInformation(AppContainerSid) sizing failed.");
        var p = Marshal.AllocHGlobal(checked((int)required));
        try
        {
            if (!GetTokenInformation(token, TokenAppContainerSid, p, required, out _))
                Fail("GetTokenInformation(AppContainerSid)");
            var sid = Marshal.ReadIntPtr(p);
            if (sid == IntPtr.Zero) throw new InvalidOperationException("Token has no package SID.");
            return SidString(sid);
        }
        finally { Marshal.FreeHGlobal(p); }
    }
    private static string SidString(IntPtr sid)
    {
        if (!ConvertSidToStringSidW(sid, out var p)) Fail("ConvertSidToStringSidW");
        try { return Marshal.PtrToStringUni(p) ?? throw new InvalidOperationException("SID conversion returned null."); }
        finally { _ = LocalFree(p); }
    }
    private static void Fail(string op) => throw new Win32Exception(Marshal.GetLastWin32Error(), op + " failed.");

    [StructLayout(LayoutKind.Sequential)] private struct JobAccountingInformation
    {
        public long TotalUserTime, TotalKernelTime, ThisPeriodTotalUserTime, ThisPeriodTotalKernelTime;
        public uint TotalPageFaultCount, TotalProcesses, ActiveProcesses, TotalTerminatedProcesses;
    }
    [StructLayout(LayoutKind.Sequential)] private struct SecurityCapabilities
    { public IntPtr AppContainerSid, Capabilities; public uint CapabilityCount, Reserved; }
    [StructLayout(LayoutKind.Sequential)] private struct StartupInfo
    {
        public uint Cb; public IntPtr Reserved, Desktop, Title;
        public uint X, Y, XSize, YSize, XCountChars, YCountChars, FillAttribute, Flags;
        public ushort ShowWindow, Reserved2; public IntPtr Reserved2Pointer, StdInput, StdOutput, StdError;
    }
    [StructLayout(LayoutKind.Sequential)] private struct StartupInfoEx
    { public StartupInfo Startup; public IntPtr Attributes; }
    [StructLayout(LayoutKind.Sequential)] private struct ProcessInfo
    { public IntPtr Process, Thread; public uint ProcessId, ThreadId; }
    [StructLayout(LayoutKind.Sequential)] private struct JobBasicLimitInformation
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit; public uint Flags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize; public uint ActiveProcessLimit;
        public UIntPtr Affinity; public uint PriorityClass, SchedulingClass;
    }
    [StructLayout(LayoutKind.Sequential)] private struct IoCounters
    { public ulong ReadOperationCount, WriteOperationCount, OtherOperationCount, ReadTransferCount, WriteTransferCount, OtherTransferCount; }
    [StructLayout(LayoutKind.Sequential)] private struct JobExtendedLimitInformation
    {
        public JobBasicLimitInformation Basic; public IoCounters Io;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("userenv.dll", CharSet = CharSet.Unicode)] private static extern int CreateAppContainerProfile(string name, string display, string description, IntPtr caps, uint count, out IntPtr sid);
    [DllImport("userenv.dll", CharSet = CharSet.Unicode)] private static extern int DeleteAppContainerProfile(string name);
    [DllImport("kernel32.dll", EntryPoint = "CreateJobObjectW", CharSet = CharSet.Unicode, SetLastError = true)] private static extern IntPtr CreateJobObjectW(IntPtr attrs, string? name);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool SetInformationJobObject(IntPtr job, int kind, ref JobExtendedLimitInformation info, uint length);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, uint flags, ref nuint size);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool UpdateProcThreadAttribute(IntPtr list, uint flags, nuint attr, IntPtr value, nuint size, IntPtr previous, IntPtr returned);
    [DllImport("kernel32.dll")] private static extern void DeleteProcThreadAttributeList(IntPtr list);
    [DllImport("kernel32.dll", EntryPoint = "CreateProcessW", CharSet = CharSet.Unicode, SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreateProcessW(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, [MarshalAs(UnmanagedType.Bool)] bool inherit, uint flags, IntPtr env, string cwd, IntPtr startup, out ProcessInfo info);
    [DllImport("kernel32.dll", SetLastError = true)] private static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll", SetLastError = true)] private static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool GetTokenInformation(IntPtr token, int kind, IntPtr info, uint length, out uint returned);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool IsProcessInJob(IntPtr process, IntPtr job, [MarshalAs(UnmanagedType.Bool)] out bool result);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool QueryInformationJobObject(IntPtr job, int informationClass,
        out JobAccountingInformation information, uint informationLength, out uint returnLength);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool TerminateJobObject(IntPtr job, uint code);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool TerminateProcess(IntPtr process, uint code);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool CloseHandle(IntPtr handle);
    [DllImport("advapi32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr text);
    [DllImport("kernel32.dll")] private static extern IntPtr LocalFree(IntPtr p);
    [DllImport("advapi32.dll")] private static extern IntPtr FreeSid(IntPtr sid);
}
