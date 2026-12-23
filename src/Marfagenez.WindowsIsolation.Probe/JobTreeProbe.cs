using System.ComponentModel;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text.Json;

#pragma warning disable CS0649

internal static class JobTreeProbe
{
    private const int JobObjectExtendedLimitInformation = 9;
    private const uint KillOnJobClose = 0x00002000;

    public static int Node(string[] args)
    {
        if (args.Length != 3) return 64;
        var directory = args[1];
        var role = args[2];
        Directory.CreateDirectory(directory);
        if (role == "leaf")
        {
            File.WriteAllText(Path.Combine(directory, "leaf.ready"), Environment.ProcessId.ToString());
            Thread.Sleep(Timeout.Infinite);
            return 0;
        }
        if (role != "root") return 64;

        var gate = Path.Combine(directory, "root.go");
        var deadline = DateTime.UtcNow.AddSeconds(15);
        while (!File.Exists(gate))
        {
            if (DateTime.UtcNow >= deadline) return 65;
            Thread.Sleep(20);
        }

        var start = CreateSelfStartInfo("--job-tree-node", directory, "leaf");
        using var leaf = Process.Start(start) ?? throw new InvalidOperationException("Grandchild process did not start.");
        File.WriteAllText(Path.Combine(directory, "grandchild.pid"), leaf.Id.ToString());
        Thread.Sleep(Timeout.Infinite);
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
            Scope = "Disposable cooperative child/grandchild lifecycle probe. Confirms observed Job membership and both termination mechanisms; not a sandbox, hostile-process test, or H4 approval."
        };
    }

    private static object RunCase(bool explicitTerminate)
    {
        var directory = Path.Combine(Path.GetTempPath(), "mfz-job-tree-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        IntPtr job = IntPtr.Zero;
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

            child = Process.Start(CreateSelfStartInfo("--job-tree-node", directory, "root"))
                ?? throw new InvalidOperationException("Child process did not start.");
            if (!AssignProcessToJobObject(job, child.Handle))
                Fail("AssignProcessToJobObject");
            if (!IsProcessInJob(child.Handle, job, out var childInJob) || !childInJob)
                throw new InvalidOperationException("Child process is not in the expected Job Object.");

            File.WriteAllText(Path.Combine(directory, "root.go"), "go");
            WaitForFile(Path.Combine(directory, "grandchild.pid"), TimeSpan.FromSeconds(10));
            var pidText = File.ReadAllText(Path.Combine(directory, "grandchild.pid")).Trim();
            if (!int.TryParse(pidText, out var grandchildPid) || grandchildPid <= 0)
                throw new InvalidDataException("Grandchild PID report is invalid.");
            grandchild = Process.GetProcessById(grandchildPid);
            WaitForFile(Path.Combine(directory, "leaf.ready"), TimeSpan.FromSeconds(10));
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
                Passed = child.HasExited && grandchild.HasExited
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
                catch (System.ComponentModel.Win32Exception) { }
            }
            child?.Dispose();
            grandchild?.Dispose();
            try { Directory.Delete(directory, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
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
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsProcessInJob(IntPtr process, IntPtr job, [MarshalAs(UnmanagedType.Bool)] out bool result);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool TerminateJobObject(IntPtr job, uint exitCode);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);
}
