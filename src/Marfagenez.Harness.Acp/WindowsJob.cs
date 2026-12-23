using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace Marfagenez.Harness.Acp;

/// <summary>Owns an ACP process tree for lifecycle cleanup. This is not a security sandbox.</summary>
internal sealed class WindowsJob : IDisposable
{
    private const int JobObjectBasicAccountingInformationClass = 1;
    private const int JobObjectExtendedLimitInformationClass = 9;
    private const uint ActiveProcessLimitFlag = 0x00000008;
    private const uint JobMemoryLimitFlag = 0x00000200;
    private const uint KillOnJobClose = 0x00002000;
    private SafeJobHandle? _handle;

    private WindowsJob(SafeJobHandle handle) => _handle = handle;

    public static WindowsJob CreateConfigured(int maximumActiveProcesses, long maximumJobMemoryBytes)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Windows Job Objects require Windows.");
        if (maximumActiveProcesses is < 1 or > 256)
            throw new ArgumentOutOfRangeException(nameof(maximumActiveProcesses));
        if (maximumJobMemoryBytes is < 268_435_456 or > 68_719_476_736)
            throw new ArgumentOutOfRangeException(nameof(maximumJobMemoryBytes));
        if (UIntPtr.Size == 4 && maximumJobMemoryBytes > uint.MaxValue)
            throw new PlatformNotSupportedException("The configured job memory limit requires a 64-bit Windows process.");

        var handle = CreateJobObjectW(IntPtr.Zero, null);
        if (handle.IsInvalid)
        {
            handle.Dispose();
            throw new Win32Exception(Marshal.GetLastWin32Error(), "CreateJobObjectW failed.");
        }

        try
        {
            var limits = new JobObjectExtendedLimitInformation
            {
                BasicLimitInformation = new JobObjectBasicLimitInformation
                {
                    LimitFlags = KillOnJobClose | ActiveProcessLimitFlag | JobMemoryLimitFlag,
                    ActiveProcessLimit = checked((uint)maximumActiveProcesses)
                },
                JobMemoryLimit = new UIntPtr(checked((ulong)maximumJobMemoryBytes))
            };
            var size = checked((uint)Marshal.SizeOf<JobObjectExtendedLimitInformation>());
            if (!SetInformationJobObject(handle, JobObjectExtendedLimitInformationClass, ref limits, size))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "SetInformationJobObject failed.");
            return new WindowsJob(handle);
        }
        catch
        {
            handle.Dispose();
            throw;
        }
    }

    public static WindowsJob CreateAndAssign(Process process)
    {
        ArgumentNullException.ThrowIfNull(process);
        var job = CreateConfigured(64, 4L * 1024 * 1024 * 1024);
        try
        {
            job.AssignAndVerify(process.Handle);
            return job;
        }
        catch
        {
            job.Dispose();
            throw;
        }
    }

    internal void AssignAndVerify(IntPtr processHandle)
    {
        using var lease = AcquireNativeHandle(out var jobHandle);
        if (!AssignProcessToJobObject(jobHandle, processHandle))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "AssignProcessToJobObject failed.");
        if (!IsProcessInJob(processHandle, jobHandle, out var inJob) || !inJob)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "ACP Job Object membership could not be verified.");
    }

    internal void VerifyMembership(IntPtr processHandle)
    {
        using var lease = AcquireNativeHandle(out var jobHandle);
        if (!IsProcessInJob(processHandle, jobHandle, out var inJob) || !inJob)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "ACP Job Object membership could not be verified.");
    }

    internal void TerminateAndWait(TimeSpan timeout, uint exitCode = 0xE0AC)
    {
        if (timeout <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(timeout));
        using var lease = AcquireNativeHandle(out var jobHandle);
        if (!TerminateJobObject(jobHandle, exitCode))
        {
            var error = Marshal.GetLastWin32Error();
            if (error is not (5 or 6))
                throw new Win32Exception(error, "TerminateJobObject failed.");
        }

        var deadline = DateTime.UtcNow + timeout;
        while (true)
        {
            var accounting = new JobObjectBasicAccountingInformation();
            if (!QueryInformationJobObject(jobHandle, JobObjectBasicAccountingInformationClass,
                    ref accounting, (uint)Marshal.SizeOf<JobObjectBasicAccountingInformation>(), out _))
                throw new Win32Exception(Marshal.GetLastWin32Error(), "QueryInformationJobObject failed.");
            if (accounting.ActiveProcesses == 0)
                return;
            if (DateTime.UtcNow >= deadline)
                throw new TimeoutException($"Job Object still contains {accounting.ActiveProcesses} process(es) after termination.");
            Thread.Sleep(20);
        }
    }

    internal IDisposable AcquireNativeHandle(out IntPtr nativeHandle)
    {
        var handle = _handle;
        if (handle is null || handle.IsClosed || handle.IsInvalid)
            throw new ObjectDisposedException(nameof(WindowsJob));
        var added = false;
        handle.DangerousAddRef(ref added);
        if (!added)
            throw new ObjectDisposedException(nameof(WindowsJob));
        nativeHandle = handle.DangerousGetHandle();
        return new HandleLease(handle);
    }

    public void Terminate(uint exitCode)
    {
        var handle = _handle;
        if (handle is null || handle.IsClosed || handle.IsInvalid)
            return;
        using var lease = AcquireNativeHandle(out var nativeHandle);
        if (!TerminateJobObject(nativeHandle, exitCode))
        {
            var error = Marshal.GetLastWin32Error();
            if (error is not (5 or 6)) // concurrent teardown / invalid handle
                throw new Win32Exception(error, "TerminateJobObject failed.");
        }
    }

    public void Dispose()
    {
        var handle = Interlocked.Exchange(ref _handle, null);
        handle?.Dispose();
    }

    private sealed class HandleLease : IDisposable
    {
        private SafeJobHandle? _handle;
        public HandleLease(SafeJobHandle handle) => _handle = handle;
        public void Dispose() => Interlocked.Exchange(ref _handle, null)?.DangerousRelease();
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct JobObjectBasicAccountingInformation
    {
        public long TotalUserTime;
        public long TotalKernelTime;
        public long ThisPeriodTotalUserTime;
        public long ThisPeriodTotalKernelTime;
        public uint TotalPageFaults;
        public uint TotalProcesses;
        public uint ActiveProcesses;
        public uint TotalTerminatedProcesses;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct JobObjectBasicLimitInformation
    {
        public long PerProcessUserTimeLimit;
        public long PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize;
        public UIntPtr MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass;
        public uint SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct IoCounters
    {
        public ulong ReadOperationCount;
        public ulong WriteOperationCount;
        public ulong OtherOperationCount;
        public ulong ReadTransferCount;
        public ulong WriteTransferCount;
        public ulong OtherTransferCount;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct JobObjectExtendedLimitInformation
    {
        public JobObjectBasicLimitInformation BasicLimitInformation;
        public IoCounters IoInfo;
        public UIntPtr ProcessMemoryLimit;
        public UIntPtr JobMemoryLimit;
        public UIntPtr PeakProcessMemoryUsed;
        public UIntPtr PeakJobMemoryUsed;
    }

    private sealed class SafeJobHandle : SafeHandleZeroOrMinusOneIsInvalid
    {
        private SafeJobHandle() : base(true) { }
        protected override bool ReleaseHandle() => CloseHandle(handle);
    }

    [DllImport("kernel32.dll", EntryPoint = "CreateJobObjectW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafeJobHandle CreateJobObjectW(IntPtr jobAttributes, string? name);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetInformationJobObject(SafeJobHandle job, int informationClass, ref JobObjectExtendedLimitInformation info, uint length);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool QueryInformationJobObject(IntPtr job, int informationClass,
        ref JobObjectBasicAccountingInformation information, uint length, out uint returnLength);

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
