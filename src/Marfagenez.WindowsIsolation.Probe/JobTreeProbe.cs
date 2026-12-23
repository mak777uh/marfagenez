using System.ComponentModel;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;

#pragma warning disable CS0649

internal static class JobTreeProbe
{
    private const int JobObjectExtendedLimitInformation = 9;
    private const uint KillOnJobClose = 0x00002000;
    private const uint CreateSuspended = 0x00000004;
    private const uint CreateBreakawayFromJob = 0x01000000;
    private const uint ExtendedStartupInfoPresent = 0x00080000;
    private static readonly nuint JobListAttribute = (nuint)0x0002000D;

    public static int Node(string[] args)
    {
        if (args.Length != 3) return 64;
        var directory = args[1];
        var role = args[2];
        Directory.CreateDirectory(directory);
        if (role == "leaf")
        {
            File.WriteAllText(Path.Combine(directory, "leaf.ready"), Environment.ProcessId.ToString());
            Thread.Sleep(TimeSpan.FromSeconds(30));
            return 0;
        }
        if (role != "root") return 64;

        var parentJobContext = File.ReadAllText(Path.Combine(directory, "runner-job-context.txt")).Trim();
        if (!bool.TryParse(parentJobContext, out var runnerAlreadyInJob))
            throw new InvalidDataException("Runner Job Object context is invalid.");
        var breakaway = ProbeBreakawayFromCurrentJob(directory, runnerAlreadyInJob);
        File.WriteAllText(Path.Combine(directory, "breakaway.json"), JsonSerializer.Serialize(breakaway));

        var start = CreateSelfStartInfo("--job-tree-node", directory, "leaf");
        using var leaf = Process.Start(start) ?? throw new InvalidOperationException("Grandchild process did not start.");
        File.WriteAllText(Path.Combine(directory, "grandchild.pid"), leaf.Id.ToString());
        Thread.Sleep(TimeSpan.FromSeconds(30));
        return 0;
    }

    public static object Run()
    {
        if (!OperatingSystem.IsWindows() || !Environment.Is64BitProcess)
            throw new PlatformNotSupportedException("The process-tree probe requires Windows x64.");
        var terminate = RunCase(explicitTerminate: true);
        var close = RunCase(explicitTerminate: false);
        return new
        {
            SchemaVersion = 1,
            ExplicitTerminate = terminate,
            LastJobHandleClose = close,
            Scope = "Disposable cooperative child/grandchild lifecycle probe. Child is created suspended with creation-time Job Object assignment; confirms observed membership and both termination mechanisms. Not a sandbox, hostile-process test, or H4 approval."
        };
    }

    private static object RunCase(bool explicitTerminate)
    {
        var directory = Path.Combine(Path.GetTempPath(), "mfz-job-tree-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        using var runnerProcess = Process.GetCurrentProcess();
        if (!IsProcessInJob(runnerProcess.Handle, IntPtr.Zero, out var runnerAlreadyInJob))
            Fail("IsProcessInJob(runner process)");
        File.WriteAllText(Path.Combine(directory, "runner-job-context.txt"), runnerAlreadyInJob.ToString());
        IntPtr job = IntPtr.Zero, attributes = IntPtr.Zero, jobList = IntPtr.Zero;
        IntPtr startupPointer = IntPtr.Zero, processHandle = IntPtr.Zero, threadHandle = IntPtr.Zero;
        Process? child = null;
        Process? grandchild = null;
        try
        {
            job = CreateJobObjectW(IntPtr.Zero, null);
            if (job == IntPtr.Zero) Fail("CreateJobObjectW");
            var limits = new JobExtendedLimitInformation
            {
                Basic = new JobBasicLimitInformation { Flags = KillOnJobClose }
            };
            if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation,
                    ref limits, (uint)Marshal.SizeOf<JobExtendedLimitInformation>()))
                Fail("SetInformationJobObject(KILL_ON_JOB_CLOSE)");

            nuint attributeBytes = 0;
            _ = InitializeProcThreadAttributeList(IntPtr.Zero, 1, 0, ref attributeBytes);
            var sizingError = Marshal.GetLastWin32Error();
            if (attributeBytes == 0 || sizingError != 122)
                throw new Win32Exception(sizingError, "Job-list attribute sizing failed.");
            attributes = Marshal.AllocHGlobal(checked((int)attributeBytes));
            if (!InitializeProcThreadAttributeList(attributes, 1, 0, ref attributeBytes))
                Fail("InitializeProcThreadAttributeList");
            jobList = Marshal.AllocHGlobal(IntPtr.Size);
            Marshal.WriteIntPtr(jobList, job);
            if (!UpdateProcThreadAttribute(attributes, 0, JobListAttribute, jobList,
                    (nuint)IntPtr.Size, IntPtr.Zero, IntPtr.Zero))
                Fail("UpdateProcThreadAttribute(JOB_LIST)");

            var startup = new StartupInfoEx
            {
                Startup = new StartupInfo { Cb = (uint)Marshal.SizeOf<StartupInfoEx>() },
                Attributes = attributes
            };
            startupPointer = Marshal.AllocHGlobal(Marshal.SizeOf<StartupInfoEx>());
            Marshal.StructureToPtr(startup, startupPointer, false);

            var executable = Environment.ProcessPath
                ?? throw new InvalidOperationException("Current executable path is unavailable.");
            var arguments = new List<string>();
            if (string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase))
                arguments.Add(Assembly.GetEntryAssembly()?.Location
                    ?? throw new InvalidOperationException("Entry assembly path is unavailable."));
            arguments.Add("--job-tree-node");
            arguments.Add(directory);
            arguments.Add("root");
            var commandLine = new StringBuilder(QuoteArgument(executable) + " " +
                string.Join(" ", arguments.Select(QuoteArgument)));

            if (!CreateProcessW(executable, commandLine, IntPtr.Zero, IntPtr.Zero, false,
                    CreateSuspended | ExtendedStartupInfoPresent, IntPtr.Zero,
                    Environment.CurrentDirectory, startupPointer, out var processInfo))
                Fail("CreateProcessW(CREATE_SUSPENDED + JOB_LIST)");
            processHandle = processInfo.Process;
            threadHandle = processInfo.Thread;

            // The child has not executed user-mode instructions yet. Verify creation-time
            // membership before allowing it to spawn the grandchild.
            if (!IsProcessInJob(processHandle, job, out var childInJob) || !childInJob)
                throw new InvalidOperationException("Suspended child is not in the expected Job Object.");
            child = Process.GetProcessById(checked((int)processInfo.ProcessId));

            DeleteProcThreadAttributeList(attributes);
            Marshal.FreeHGlobal(attributes);
            attributes = IntPtr.Zero;
            Marshal.FreeHGlobal(jobList);
            jobList = IntPtr.Zero;
            Marshal.FreeHGlobal(startupPointer);
            startupPointer = IntPtr.Zero;

            var previousSuspendCount = ResumeThread(threadHandle);
            if (previousSuspendCount == uint.MaxValue) Fail("ResumeThread");
            if (previousSuspendCount != 1)
                throw new InvalidOperationException("The primary thread did not have the expected single suspended count before resume.");
            if (!CloseHandle(threadHandle)) Fail("CloseHandle(primary thread)");
            threadHandle = IntPtr.Zero;

            var grandchildPid = WaitForProcessId(Path.Combine(directory, "grandchild.pid"), TimeSpan.FromSeconds(10));
            grandchild = Process.GetProcessById(grandchildPid);
            WaitForFile(Path.Combine(directory, "leaf.ready"), TimeSpan.FromSeconds(10));
            var breakawayPath = Path.Combine(directory, "breakaway.json");
            WaitForFile(breakawayPath, TimeSpan.FromSeconds(10));
            var breakaway = JsonSerializer.Deserialize<BreakawayResult>(File.ReadAllText(breakawayPath))
                ?? throw new InvalidDataException("Breakaway probe report is invalid.");
            if (!breakaway.ParentInAnyJob &&
                (!breakaway.Denied || breakaway.ErrorCode != 5 || breakaway.Created))
                throw new InvalidOperationException("CREATE_BREAKAWAY_FROM_JOB was not denied as expected: " + JsonSerializer.Serialize(breakaway));
            if (child.HasExited || grandchild.HasExited)
                throw new InvalidOperationException("A process exited before the termination test.");
            if (!IsProcessInJob(child.Handle, job, out childInJob) || !childInJob)
                throw new InvalidOperationException("Child left the expected Job Object.");
            if (!IsProcessInJob(grandchild.Handle, job, out var grandchildInJob) || !grandchildInJob)
                throw new InvalidOperationException("Grandchild is not in the expected Job Object.");

            if (explicitTerminate)
            {
                if (!TerminateJobObject(job, 0xE101))
                    Fail("TerminateJobObject");
            }
            else
            {
                if (!CloseHandle(job)) Fail("CloseHandle(JobObject)");
                job = IntPtr.Zero;
            }

            WaitForExit(child, TimeSpan.FromSeconds(8), "child");
            WaitForExit(grandchild, TimeSpan.FromSeconds(8), "grandchild");
            return new
            {
                Mechanism = explicitTerminate ? "TerminateJobObject" : "last-handle-close",
                ChildPid = child.Id,
                GrandchildPid = grandchild.Id,
                ChildObservedInJob = childInJob,
                GrandchildObservedInJob = grandchildInJob,
                ChildExited = child.HasExited,
                GrandchildExited = grandchild.HasExited,
                ChildExitCode = child.ExitCode,
                GrandchildExitCode = grandchild.ExitCode,
                Breakaway = breakaway,
                Passed = child.HasExited && grandchild.HasExited && (breakaway.Denied || breakaway.ParentInAnyJob)
            };
        }
        finally
        {
            if (job != IntPtr.Zero)
            {
                _ = TerminateJobObject(job, 0xE1FF);
                _ = CloseHandle(job);
            }
            if (child is { HasExited: false })
            {
                try { child.Kill(entireProcessTree: true); }
                catch (InvalidOperationException) { }
                catch (Win32Exception) { }
            }
            if (threadHandle != IntPtr.Zero) _ = CloseHandle(threadHandle);
            if (processHandle != IntPtr.Zero) _ = CloseHandle(processHandle);
            if (attributes != IntPtr.Zero)
            {
                DeleteProcThreadAttributeList(attributes);
                Marshal.FreeHGlobal(attributes);
            }
            if (jobList != IntPtr.Zero) Marshal.FreeHGlobal(jobList);
            if (startupPointer != IntPtr.Zero) Marshal.FreeHGlobal(startupPointer);
            if (grandchild is { HasExited: false })
            {
                try { grandchild.Kill(); }
                catch (InvalidOperationException) { }
                catch (Win32Exception) { }
            }
            child?.Dispose();
            grandchild?.Dispose();
            try { Directory.Delete(directory, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private sealed record BreakawayResult(bool Created, bool Denied, int ErrorCode, bool? InAnyJob, bool ParentInAnyJob, string Status);

    private static BreakawayResult ProbeBreakawayFromCurrentJob(string directory, bool parentInAnyJob)
    {
        var executable = Environment.ProcessPath
            ?? throw new InvalidOperationException("Current executable path is unavailable.");
        var args = new List<string>();
        if (string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase))
            args.Add(Assembly.GetEntryAssembly()?.Location
                ?? throw new InvalidOperationException("Entry assembly path is unavailable."));
        args.Add("--job-tree-node");
        args.Add(directory);
        args.Add("leaf");
        var commandLine = new StringBuilder(QuoteArgument(executable) + " " +
            string.Join(" ", args.Select(QuoteArgument)));
        var startup = new StartupInfo { Cb = (uint)Marshal.SizeOf<StartupInfo>() };
        var startupPointer = Marshal.AllocHGlobal(Marshal.SizeOf<StartupInfo>());
        Marshal.StructureToPtr(startup, startupPointer, false);
        try
        {
            if (!CreateProcessW(executable, commandLine, IntPtr.Zero, IntPtr.Zero, false,
                    CreateSuspended | CreateBreakawayFromJob, IntPtr.Zero,
                    Environment.CurrentDirectory, startupPointer, out var processInfo))
            {
                var error = Marshal.GetLastWin32Error();
                return new BreakawayResult(false, error == 5 && !parentInAnyJob, error, null, parentInAnyJob,
                    parentInAnyJob ? "inconclusive-parent-already-in-job" :
                    error == 5 ? "denied-as-expected" : "unexpected-create-error");
            }

            var terminated = false;
            try
            {
                if (!IsProcessInJob(processInfo.Process, IntPtr.Zero, out var inAnyJob))
                    Fail("IsProcessInJob(breakaway child)");
                if (!TerminateProcess(processInfo.Process, 0xE1B0))
                    Fail("TerminateProcess(breakaway child)");
                var wait = WaitForSingleObject(processInfo.Process, 5000);
                if (wait != 0) throw new TimeoutException("Suspended breakaway child did not terminate.");
                terminated = true;
                return new BreakawayResult(true, false, 0, inAnyJob, parentInAnyJob,
                    parentInAnyJob ? "inconclusive-parent-already-in-job" :
                    inAnyJob ? "created-but-still-in-a-job" : "breakaway-succeeded");
            }
            finally
            {
                if (!terminated)
                {
                    _ = TerminateProcess(processInfo.Process, 0xE1B0);
                    _ = WaitForSingleObject(processInfo.Process, 5000);
                }
                _ = CloseHandle(processInfo.Thread);
                _ = CloseHandle(processInfo.Process);
            }
        }
        finally
        {
            Marshal.FreeHGlobal(startupPointer);
        }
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

    private static ProcessStartInfo CreateSelfStartInfo(params string[] args)
    {
        var executable = Environment.ProcessPath
            ?? throw new InvalidOperationException("Current executable path is unavailable.");
        var start = new ProcessStartInfo
        {
            FileName = executable,
            UseShellExecute = false,
            CreateNoWindow = true,
            WorkingDirectory = Environment.CurrentDirectory
        };
        if (string.Equals(Path.GetFileNameWithoutExtension(executable), "dotnet", StringComparison.OrdinalIgnoreCase))
            start.ArgumentList.Add(Assembly.GetEntryAssembly()?.Location
                ?? throw new InvalidOperationException("Entry assembly path is unavailable."));
        foreach (var arg in args) start.ArgumentList.Add(arg);
        return start;
    }

    private static int WaitForProcessId(string path, TimeSpan timeout)
    {
        var deadline = DateTime.UtcNow + timeout;
        while (DateTime.UtcNow < deadline)
        {
            if (File.Exists(path))
            {
                try
                {
                    if (int.TryParse(File.ReadAllText(path).Trim(), out var pid) && pid > 0)
                        return pid;
                }
                catch (IOException) { }
            }
            Thread.Sleep(20);
        }
        throw new TimeoutException("Timed out waiting for a complete child/grandchild PID report.");
    }

    private static void WaitForFile(string path, TimeSpan timeout)
    {
        var deadline = DateTime.UtcNow + timeout;
        while (!File.Exists(path))
        {
            if (DateTime.UtcNow >= deadline)
                throw new TimeoutException("Timed out waiting for child/grandchild readiness evidence.");
            Thread.Sleep(20);
        }
    }

    private static void WaitForExit(Process process, TimeSpan timeout, string label)
    {
        try { process.WaitForExitAsync().WaitAsync(timeout).GetAwaiter().GetResult(); }
        catch (TimeoutException) { throw new TimeoutException($"Job Object failed to terminate the {label} process."); }
    }

    private static void Fail(string operation) =>
        throw new Win32Exception(Marshal.GetLastWin32Error(), operation + " failed.");

    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfo
    {
        public uint Cb;
        public IntPtr Reserved, Desktop, Title;
        public uint X, Y, XSize, YSize, XCountChars, YCountChars, FillAttribute, Flags;
        public ushort ShowWindow, Reserved2;
        public IntPtr Reserved2Pointer, StdInput, StdOutput, StdError;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct StartupInfoEx
    {
        public StartupInfo Startup;
        public IntPtr Attributes;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct ProcessInformation
    {
        public IntPtr Process, Thread;
        public uint ProcessId, ThreadId;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct JobBasicLimitInformation
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
        public uint Flags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct IoCounters
    {
        public ulong ReadOperationCount, WriteOperationCount, OtherOperationCount;
        public ulong ReadTransferCount, WriteTransferCount, OtherTransferCount;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct JobExtendedLimitInformation
    {
        public JobBasicLimitInformation Basic;
        public IoCounters Io;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("kernel32.dll", EntryPoint = "CreateJobObjectW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateJobObjectW(IntPtr attributes, string? name);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetInformationJobObject(IntPtr job, int informationClass, ref JobExtendedLimitInformation info, uint length);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, uint flags, ref nuint size);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool UpdateProcThreadAttribute(IntPtr list, uint flags, nuint attribute, IntPtr value, nuint size, IntPtr previous, IntPtr returned);
    [DllImport("kernel32.dll")]
    private static extern void DeleteProcThreadAttributeList(IntPtr list);
    [DllImport("kernel32.dll", EntryPoint = "CreateProcessW", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreateProcessW(string application, StringBuilder commandLine, IntPtr processAttributes, IntPtr threadAttributes, [MarshalAs(UnmanagedType.Bool)] bool inheritHandles, uint creationFlags, IntPtr environment, string currentDirectory, IntPtr startupInfo, out ProcessInformation processInformation);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsProcessInJob(IntPtr process, IntPtr job, [MarshalAs(UnmanagedType.Bool)] out bool result);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool TerminateJobObject(IntPtr job, uint exitCode);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool TerminateProcess(IntPtr process, uint exitCode);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
