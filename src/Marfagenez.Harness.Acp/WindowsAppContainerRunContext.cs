using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Security.Principal;
using Microsoft.Win32.SafeHandles;

namespace Marfagenez.Harness.Acp;

/// <summary>
/// Owns one disposable, zero-capability AppContainer profile and a per-run workspace.
/// Ownership transfers to AcpProcessSession when StartAsync succeeds.
/// This is an initial AppContainer profile/workspace primitive, not a complete H4 approval.
/// </summary>
public sealed class WindowsAppContainerRunContext : IDisposable
{
    private const int MaximumStagedFiles = 100_000;
    private const long MaximumStagedBytes = 1024L * 1024 * 1024;
    private readonly SafeSidHandle _sid;
    private int _disposed;

    private WindowsAppContainerRunContext(
        string profileName,
        string packageSid,
        SafeSidHandle sid,
        string rootPath,
        string workspacePath,
        string localAppDataPath,
        string roamingAppDataPath,
        string userProfilePath,
        string tempPath)
    {
        ProfileName = profileName;
        PackageSid = packageSid;
        _sid = sid;
        RootPath = rootPath;
        WorkspacePath = workspacePath;
        LocalAppDataPath = localAppDataPath;
        RoamingAppDataPath = roamingAppDataPath;
        UserProfilePath = userProfilePath;
        TempPath = tempPath;
    }

    public string ProfileName { get; }
    public string PackageSid { get; }
    public string RootPath { get; }
    public string WorkspacePath { get; }
    public string LocalAppDataPath { get; }
    public string RoamingAppDataPath { get; }
    public string UserProfilePath { get; }
    public string TempPath { get; }

    [SupportedOSPlatform("windows")]
    public static WindowsAppContainerRunContext Create()
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("AppContainer profiles require Windows.");

        var profileName = "MfzRun_" + Guid.NewGuid().ToString("N");
        var rootPath = Path.Combine(Path.GetTempPath(), "MfzAppContainerRun_" + Guid.NewGuid().ToString("N"));
        var workspacePath = Path.Combine(rootPath, "workspace");
        var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (string.IsNullOrWhiteSpace(localAppData))
            throw new InvalidOperationException("The current user's LocalApplicationData path is unavailable.");
        var localAppDataPath = Path.Combine(localAppData, "Packages", profileName, "AC");
        var roamingAppDataPath = Path.Combine(localAppDataPath, "Roaming");
        var userProfilePath = Path.Combine(workspacePath, "user-profile");
        var tempPath = Path.Combine(localAppDataPath, "Temp");
        EnsureLocalFixedPath(rootPath);
        EnsureLocalFixedPath(localAppDataPath);
        EnsureNoReparseAncestors(rootPath);
        EnsureNoReparseAncestors(localAppDataPath);

        IntPtr sidPointer = IntPtr.Zero;
        SafeSidHandle? safeSid = null;
        var profileCreated = false;
        try
        {
            var hresult = CreateAppContainerProfile(profileName, profileName,
                "Disposable Marfagenez ACP run with no declared capabilities.",
                IntPtr.Zero, 0, out sidPointer);
            if (hresult < 0)
                Marshal.ThrowExceptionForHR(hresult);
            profileCreated = true;
            if (sidPointer == IntPtr.Zero)
                throw new InvalidOperationException("CreateAppContainerProfile returned a null package SID.");

            safeSid = new SafeSidHandle(sidPointer);
            sidPointer = IntPtr.Zero;
            var packageSid = SidToString(safeSid.DangerousGetHandle());
            var userSid = WindowsIdentity.GetCurrent().User?.Value
                ?? throw new InvalidOperationException("Current user SID is unavailable.");

            Directory.CreateDirectory(rootPath);
            EnsureNoReparseAncestors(rootPath);
            ApplyAcl(rootPath,
                "*" + userSid + ":F",
                "*" + packageSid + ":(RX)",
                "*S-1-5-18:F",
                "*S-1-5-32-544:F");

            Directory.CreateDirectory(workspacePath);
            EnsureNoReparseAncestors(workspacePath);
            ApplyAcl(workspacePath,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");


            Directory.CreateDirectory(localAppDataPath);
            Directory.CreateDirectory(roamingAppDataPath);
            Directory.CreateDirectory(userProfilePath);
            Directory.CreateDirectory(tempPath);
            EnsureNoReparseAncestors(localAppDataPath);
            EnsureNoReparseAncestors(roamingAppDataPath);
            EnsureNoReparseAncestors(userProfilePath);
            EnsureNoReparseAncestors(tempPath);
            ApplyAcl(localAppDataPath,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");
            ApplyAcl(roamingAppDataPath,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");
            ApplyAcl(userProfilePath,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");
            ApplyAcl(tempPath,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");

            var context = new WindowsAppContainerRunContext(profileName, packageSid, safeSid,
                rootPath, workspacePath, localAppDataPath, roamingAppDataPath, userProfilePath, tempPath);
            safeSid = null;
            return context;
        }
        catch
        {
            safeSid?.Dispose();
            if (sidPointer != IntPtr.Zero) _ = FreeSid(sidPointer);
            if (profileCreated) _ = DeleteAppContainerProfile(profileName);
            try { if (Directory.Exists(rootPath)) Directory.Delete(rootPath, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            throw;
        }
    }

    /// <summary>Copies a trusted executable/dependency directory into the per-run writable workspace.</summary>
    public string StageDirectory(string sourceDirectory, string destinationName = "agent")
    {
        ThrowIfDisposed();
        if (string.IsNullOrWhiteSpace(destinationName) || destinationName.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
            destinationName is "." or ".." || destinationName.Contains(':') ||
            destinationName.Contains(Path.DirectorySeparatorChar) || destinationName.Contains(Path.AltDirectorySeparatorChar) ||
            destinationName.EndsWith(' ') || destinationName.EndsWith('.'))
            throw new ArgumentException("Staging directory name is invalid.", nameof(destinationName));

        var source = Path.GetFullPath(sourceDirectory);
        if (!Directory.Exists(source))
            throw new DirectoryNotFoundException(source);
        if (IsWithinPath(source, RootPath) || IsWithinPath(RootPath, source))
            throw new ArgumentException("Staging source cannot overlap the per-run AppContainer root.", nameof(sourceDirectory));
        EnsureNoReparseAncestors(source);
        if ((File.GetAttributes(source) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Staging refuses a reparse-point source directory.");
        var destination = Path.Combine(WorkspacePath, destinationName);
        if (Directory.Exists(destination) || File.Exists(destination))
            throw new IOException("Staging destination already exists.");

        Directory.CreateDirectory(destination);
        var pending = new Stack<(string Source, string Destination)>();
        var stagedFiles = 0;
        long stagedBytes = 0;
        pending.Push((source, destination));
        while (pending.Count > 0)
        {
            var current = pending.Pop();
            foreach (var entry in Directory.EnumerateFileSystemEntries(current.Source))
            {
                var attributes = File.GetAttributes(entry);
                if ((attributes & FileAttributes.ReparsePoint) != 0)
                    throw new IOException("Staging refuses reparse-point files or directories: " + entry);
                var target = Path.Combine(current.Destination, Path.GetFileName(entry));
                if ((attributes & FileAttributes.Directory) != 0)
                {
                    Directory.CreateDirectory(target);
                    pending.Push((entry, target));
                }
                else
                {
                    var length = new FileInfo(entry).Length;
                    if (++stagedFiles > MaximumStagedFiles)
                        throw new IOException("Staging exceeded the per-run file-count limit.");
                    stagedBytes = checked(stagedBytes + length);
                    if (stagedBytes > MaximumStagedBytes)
                        throw new IOException("Staging exceeded the 1 GiB per-run byte limit.");
                    File.Copy(entry, target, overwrite: false);
                }
            }
        }
        return destination;
    }

    internal IDisposable AcquireSidHandle(out IntPtr sid)
    {
        ThrowIfDisposed();
        var added = false;
        _sid.DangerousAddRef(ref added);
        if (!added)
            throw new ObjectDisposedException(nameof(WindowsAppContainerRunContext));
        sid = _sid.DangerousGetHandle();
        return new SidLease(_sid);
    }

    internal void EnsureUsable() => ThrowIfDisposed();

    private void ThrowIfDisposed()
    {
        if (Volatile.Read(ref _disposed) != 0)
            throw new ObjectDisposedException(nameof(WindowsAppContainerRunContext));
    }

    public void Dispose()
    {
        if (Interlocked.Exchange(ref _disposed, 1) != 0)
            return;

        Exception? cleanupError = null;
        var profileDeleteDeadline = DateTime.UtcNow + TimeSpan.FromSeconds(5);
        while (true)
        {
            var hresult = DeleteAppContainerProfile(ProfileName);
            if (hresult >= 0 || hresult == unchecked((int)0x80070002))
                break;
            if (DateTime.UtcNow >= profileDeleteDeadline)
            {
                cleanupError = Marshal.GetExceptionForHR(hresult) ?? new Win32Exception(hresult);
                break;
            }
            Thread.Sleep(100);
        }

        var deleteDeadline = DateTime.UtcNow + TimeSpan.FromSeconds(5);
        while (Directory.Exists(RootPath))
        {
            try
            {
                Directory.Delete(RootPath, recursive: true);
                break;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                if (DateTime.UtcNow >= deleteDeadline)
                {
                    cleanupError ??= ex;
                    break;
                }
                Thread.Sleep(50);
            }
        }
        _sid.Dispose();
        if (cleanupError is not null)
            throw new InvalidOperationException("AppContainer run-context cleanup was incomplete.", cleanupError);
    }

    private static void EnsureNoReparseAncestors(string path)
    {
        var current = Path.GetFullPath(path);
        while (!Directory.Exists(current))
        {
            var parent = Path.GetDirectoryName(current);
            if (string.IsNullOrEmpty(parent) || string.Equals(parent, current, StringComparison.OrdinalIgnoreCase))
                throw new DirectoryNotFoundException("No existing parent directory for path: " + path);
            current = parent;
        }

        while (true)
        {
            if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                throw new IOException("AppContainer path contains a reparse-point ancestor: " + current);
            var parent = Path.GetDirectoryName(current);
            if (string.IsNullOrEmpty(parent) || string.Equals(parent, current, StringComparison.OrdinalIgnoreCase))
                break;
            current = parent;
        }
    }

    private static void EnsureLocalFixedPath(string path)
    {
        var fullPath = Path.GetFullPath(path);
        var root = Path.GetPathRoot(fullPath);
        if (string.IsNullOrWhiteSpace(root) || root.StartsWith(@"\\", StringComparison.Ordinal) ||
            new DriveInfo(root).DriveType != DriveType.Fixed)
            throw new IOException("AppContainer workspace and profile data must use local fixed-drive paths.");
    }

    private static bool IsWithinPath(string path, string root)
    {
        var fullPath = Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        var fullRoot = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        return string.Equals(fullPath, fullRoot, StringComparison.OrdinalIgnoreCase) ||
            fullPath.StartsWith(fullRoot + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase);
    }

    private static void ApplyAcl(string path, params string[] entries)
    {
        var icacls = Path.Combine(Environment.SystemDirectory, "icacls.exe");
        if (!File.Exists(icacls))
            throw new FileNotFoundException("icacls.exe is unavailable.", icacls);
        var start = new ProcessStartInfo
        {
            FileName = icacls,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        start.ArgumentList.Add(path);
        start.ArgumentList.Add("/inheritance:r");
        start.ArgumentList.Add("/grant:r");
        foreach (var entry in entries)
            start.ArgumentList.Add(entry);

        using var process = Process.Start(start)
            ?? throw new InvalidOperationException("Could not start icacls.exe.");
        var stdoutTask = process.StandardOutput.ReadToEndAsync();
        var stderrTask = process.StandardError.ReadToEndAsync();
        if (!process.WaitForExit(10000))
        {
            try
            {
                process.Kill(entireProcessTree: true);
                _ = process.WaitForExit(5000);
            }
            catch (InvalidOperationException) { }
            throw new TimeoutException("icacls.exe did not finish within 10 seconds.");
        }
        Task.WaitAll(stdoutTask, stderrTask);
        if (process.ExitCode != 0)
            throw new InvalidOperationException("icacls.exe failed: " +
                stdoutTask.Result + Environment.NewLine + stderrTask.Result);
    }

    private static string SidToString(IntPtr sid)
    {
        if (!ConvertSidToStringSidW(sid, out var text))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "ConvertSidToStringSidW failed.");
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

    private sealed class SafeSidHandle : SafeHandleZeroOrMinusOneIsInvalid
    {
        public SafeSidHandle(IntPtr sid) : base(true) => SetHandle(sid);
        protected override bool ReleaseHandle() => FreeSid(handle) == IntPtr.Zero;
    }

    private sealed class SidLease : IDisposable
    {
        private SafeSidHandle? _sid;
        public SidLease(SafeSidHandle sid) => _sid = sid;
        public void Dispose() => Interlocked.Exchange(ref _sid, null)?.DangerousRelease();
    }

    [DllImport("userenv.dll", CharSet = CharSet.Unicode)]
    private static extern int CreateAppContainerProfile(string appContainerName, string displayName,
        string description, IntPtr capabilities, uint capabilityCount, out IntPtr appContainerSid);

    [DllImport("userenv.dll", CharSet = CharSet.Unicode)]
    private static extern int DeleteAppContainerProfile(string appContainerName);

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);

    [DllImport("advapi32.dll")]
    private static extern IntPtr FreeSid(IntPtr sid);

    [DllImport("kernel32.dll")]
    private static extern IntPtr LocalFree(IntPtr memory);
}
