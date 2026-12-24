using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Security.Principal;
using System.Text.Json;

[SupportedOSPlatform("windows")]
internal static class WorkspaceAclProbe
{
    internal sealed record ProbePaths(
        string Root,
        string Workspace,
        string Protected,
        string Marker,
        string OutsideSecret,
        string OutsideWrite,
        string Report,
        string ChildExecutable);

    private sealed record DescendantReport(bool TokenIsAppContainer, string PackageSid);
    private sealed record ChildReport(
        bool WorkspaceReadSucceeded,
        bool WorkspaceWriteSucceeded,
        bool OutsideReadDenied,
        bool OutsideWriteDenied,
        bool ChildInAnyJob,
        bool DescendantCreated,
        bool DescendantInAnyJob,
        bool DescendantTokenIsAppContainer,
        bool DescendantPackageSidMatches,
        int DescendantProcessId,
        int DescendantExitCode,
        string LoopbackOutcome,
        int? LoopbackSocketErrorCode);

    internal static ProbePaths Prepare(string packageSid)
    {
        var userSid = WindowsIdentity.GetCurrent().User?.Value
            ?? throw new InvalidOperationException("Current user SID is unavailable.");
        var root = Path.Combine(Path.GetTempPath(), "MfzAclProbe_" + Guid.NewGuid().ToString("N"));
        var workspace = Path.Combine(root, "workspace");
        var protectedDirectory = Path.Combine(root, "protected");
        var paths = new ProbePaths(
            root,
            workspace,
            protectedDirectory,
            Path.Combine(workspace, "marker.txt"),
            Path.Combine(protectedDirectory, "secret.txt"),
            Path.Combine(protectedDirectory, "must-not-create.txt"),
            Path.Combine(workspace, "child-report.json"),
            Path.Combine(workspace, "bin", "Marfagenez.WindowsIsolation.Probe.exe"));

        Directory.CreateDirectory(root);
        try
        {
            ApplyAcl(root,
                "*" + userSid + ":F",
                "*" + packageSid + ":(RX)",
                "*S-1-5-18:F",
                "*S-1-5-32-544:F");

            Directory.CreateDirectory(workspace);
            Directory.CreateDirectory(protectedDirectory);
            var childDirectory = Path.Combine(workspace, "bin");
            Directory.CreateDirectory(childDirectory);
            foreach (var source in Directory.GetFiles(AppContext.BaseDirectory))
                File.Copy(source, Path.Combine(childDirectory, Path.GetFileName(source)), overwrite: false);
            if (!File.Exists(paths.ChildExecutable))
                throw new FileNotFoundException("Apphost was not copied into the package-readable workspace.", paths.ChildExecutable);

            ApplyAcl(workspace,
                "*" + userSid + ":(OI)(CI)F",
                "*" + packageSid + ":(OI)(CI)M",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");

            ApplyAcl(protectedDirectory,
                "*" + userSid + ":(OI)(CI)F",
                "*S-1-5-18:(OI)(CI)F",
                "*S-1-5-32-544:(OI)(CI)F");

            File.WriteAllText(paths.Marker, "workspace-marker-v1");
            File.WriteAllText(paths.OutsideSecret, "protected-secret-v1");
            return paths;
        }
        catch
        {
            try { Directory.Delete(root, recursive: true); } catch { }
            throw;
        }
    }

    private static void ApplyAcl(string path, params string[] entries)
    {
        var icacls = Path.Combine(Environment.SystemDirectory, "icacls.exe");
        if (!File.Exists(icacls)) throw new FileNotFoundException("icacls.exe is unavailable.", icacls);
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
        foreach (var entry in entries) start.ArgumentList.Add(entry);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start icacls.exe.");
        var stdout = process.StandardOutput.ReadToEnd();
        var stderr = process.StandardError.ReadToEnd();
        if (!process.WaitForExit(10000))
        {
            process.Kill(entireProcessTree: true);
            throw new TimeoutException("icacls.exe did not finish within 10 seconds.");
        }
        if (process.ExitCode != 0)
            throw new InvalidOperationException("icacls.exe failed: " + stdout + Environment.NewLine + stderr);
    }

    internal static string[] BuildArguments(ProbePaths paths, string expectedPackageSid, string brokerPipeName, int loopbackPort) =>
    [
        "--acl-child",
        paths.Workspace,
        paths.Marker,
        paths.OutsideSecret,
        paths.OutsideWrite,
        paths.Report,
        expectedPackageSid,
        brokerPipeName,
        loopbackPort.ToString(System.Globalization.CultureInfo.InvariantCulture)
    ];

    internal static string Quote(string value)
    {
        var result = new System.Text.StringBuilder("\"");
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

    internal static int Child(string[] args)
    {
        if (args.Length != 9) return 80;
        try
        {
            var workspace = args[1];
            var marker = args[2];
            var outsideSecret = args[3];
            var outsideWrite = args[4];
            var reportPath = args[5];
            var expectedPackageSid = args[6];
            var brokerPipeName = args[7];
            if (!int.TryParse(args[8], out var loopbackPort) || loopbackPort is < 1 or > 65535) return 80;

            var readSucceeded = File.ReadAllText(marker) == "workspace-marker-v1";
            var childWritePath = Path.Combine(workspace, "child-write.txt");
            File.WriteAllText(childWritePath, "workspace-write-v1");
            var workspaceWriteSucceeded = File.Exists(childWritePath);
            var outsideReadDenied = IsAccessDenied(() => _ = File.ReadAllText(outsideSecret));
            var outsideWriteDenied = IsAccessDenied(() => File.WriteAllText(outsideWrite, "must-not-exist"));
            var loopbackOutcome = "UNKNOWN";
            int? loopbackSocketErrorCode = null;
            try
            {
                using var loopbackClient = new TcpClient();
                loopbackClient.ConnectAsync(IPAddress.Loopback, loopbackPort)
                    .WaitAsync(TimeSpan.FromSeconds(2)).GetAwaiter().GetResult();
                loopbackOutcome = "CONNECTED";
            }
            catch (SocketException exception)
            {
                loopbackOutcome = "SOCKET_ERROR";
                loopbackSocketErrorCode = (int)exception.SocketErrorCode;
            }
            catch (TimeoutException)
            {
                loopbackOutcome = "TIMEOUT";
            }

            using var self = Process.GetCurrentProcess();
            if (!IsProcessInJob(self.Handle, IntPtr.Zero, out var childInAnyJob))
                Fail("IsProcessInJob(AppContainer child)");

            var descendantReportPath = Path.Combine(workspace, "descendant-report.json");
            var executable = Environment.ProcessPath
                ?? throw new InvalidOperationException("AppContainer child executable path is unavailable.");
            var start = new ProcessStartInfo
            {
                FileName = executable,
                UseShellExecute = false,
                CreateNoWindow = true,
                WorkingDirectory = workspace
            };
            start.ArgumentList.Add("--acl-grandchild");
            start.ArgumentList.Add(descendantReportPath);
            using var descendant = Process.Start(start)
                ?? throw new InvalidOperationException("AppContainer grandchild process did not start.");
            File.WriteAllText(Path.Combine(workspace, "descendant-pid.txt"), descendant.Id.ToString());
            var descendantInAnyJob = false;
            DescendantReport descendantReport;
            int descendantExitCode;
            try
            {
                WaitForFile(descendantReportPath, TimeSpan.FromSeconds(10));
                if (!IsProcessInJob(descendant.Handle, IntPtr.Zero, out descendantInAnyJob))
                    Fail("IsProcessInJob(AppContainer grandchild)");
                if (!descendant.WaitForExit(15000))
                    throw new TimeoutException("AppContainer grandchild did not exit within 15 seconds.");
                descendantExitCode = descendant.ExitCode;
                descendantReport = JsonSerializer.Deserialize<DescendantReport>(File.ReadAllText(descendantReportPath))
                    ?? throw new InvalidDataException("AppContainer grandchild token report is invalid.");
            }
            finally
            {
                if (!descendant.HasExited)
                {
                    try
                    {
                        descendant.Kill(entireProcessTree: true);
                        _ = descendant.WaitForExit(5000);
                    }
                    catch (InvalidOperationException) { }
                    catch (System.ComponentModel.Win32Exception) { }
                }
            }
            AppContainerPipeProbe.ConnectClient(brokerPipeName);
            var packageSidMatches = string.Equals(descendantReport.PackageSid, expectedPackageSid, StringComparison.Ordinal);
            var report = new ChildReport(
                readSucceeded,
                workspaceWriteSucceeded,
                outsideReadDenied,
                outsideWriteDenied,
                childInAnyJob,
                true,
                descendantInAnyJob,
                descendantReport.TokenIsAppContainer,
                packageSidMatches,
                descendant.Id,
                descendantExitCode,
                loopbackOutcome,
                loopbackSocketErrorCode);
            File.WriteAllText(reportPath, JsonSerializer.Serialize(report));
            return readSucceeded && workspaceWriteSucceeded && outsideReadDenied && outsideWriteDenied &&
                childInAnyJob && descendantInAnyJob && descendantExitCode == 0 && loopbackOutcome != "CONNECTED" &&
                descendantReport.TokenIsAppContainer && packageSidMatches ? 0 : 81;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 82;
        }
    }

    internal static int Grandchild(string[] args)
    {
        if (args.Length != 2) return 90;
        try
        {
            using var process = Process.GetCurrentProcess();
            if (!OpenProcessToken(process.Handle, 8, out var token))
                Fail("OpenProcessToken(AppContainer grandchild)");
            try
            {
                var appContainer = ReadTokenBoolean(token, 29);
                var packageSid = ReadPackageSid(token);
                File.WriteAllText(args[1], JsonSerializer.Serialize(new DescendantReport(appContainer, packageSid)));
                var releasePath = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[1]))!, "descendant-release.txt");
                WaitForFile(releasePath, TimeSpan.FromSeconds(25));
                return appContainer && !string.IsNullOrWhiteSpace(packageSid) ? 0 : 91;
            }
            finally
            {
                _ = CloseHandle(token);
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 92;
        }
    }

    private static bool ReadTokenBoolean(IntPtr token, int informationClass)
    {
        var buffer = Marshal.AllocHGlobal(sizeof(int));
        try
        {
            if (!GetTokenInformation(token, informationClass, buffer, sizeof(int), out _))
                Fail("GetTokenInformation(AppContainer boolean)");
            return Marshal.ReadInt32(buffer) != 0;
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    private static string ReadPackageSid(IntPtr token)
    {
        if (GetTokenInformation(token, 31, IntPtr.Zero, 0, out var required))
        {
            throw new InvalidOperationException("TokenAppContainerSid unexpectedly succeeded with an empty buffer.");
        }
        var sizingError = Marshal.GetLastWin32Error();
        if (sizingError != 122 || required == 0)
            throw new System.ComponentModel.Win32Exception(sizingError, "TokenAppContainerSid sizing failed.");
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
                    ?? throw new InvalidDataException("Package SID string is empty.");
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

    private static void WaitForFile(string path, TimeSpan timeout)
    {
        var deadline = DateTime.UtcNow + timeout;
        while (!File.Exists(path))
        {
            if (DateTime.UtcNow >= deadline)
                throw new TimeoutException("Timed out waiting for AppContainer grandchild report.");
            Thread.Sleep(20);
        }
    }

    private static void Fail(string operation) =>
        throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), operation + " failed.");

    internal static int WaitForDescendantProcessId(ProbePaths paths)
    {
        var path = Path.Combine(paths.Workspace, "descendant-pid.txt");
        var deadline = DateTime.UtcNow + TimeSpan.FromSeconds(10);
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
        throw new TimeoutException("Timed out waiting for AppContainer descendant PID.");
    }

    private static bool IsAccessDenied(Action action)
    {
        try
        {
            action();
            return false;
        }
        catch (UnauthorizedAccessException ex)
        {
            return (ex.HResult & 0xFFFF) == 5;
        }
        catch (IOException ex)
        {
            return (ex.HResult & 0xFFFF) == 5;
        }
    }

    internal static object ReadAndValidate(ProbePaths paths)
    {
        if (!File.Exists(paths.Report))
            throw new InvalidOperationException("AppContainer child did not create its in-workspace report.");
        var report = JsonSerializer.Deserialize<ChildReport>(File.ReadAllText(paths.Report))
            ?? throw new InvalidOperationException("AppContainer ACL child report is invalid.");
        var workspaceWrite = Path.Combine(paths.Workspace, "child-write.txt");
        if (!report.WorkspaceReadSucceeded || !report.WorkspaceWriteSucceeded ||
            !report.OutsideReadDenied || !report.OutsideWriteDenied ||
            !report.ChildInAnyJob || !report.DescendantCreated || !report.DescendantInAnyJob ||
            !report.DescendantTokenIsAppContainer || !report.DescendantPackageSidMatches ||
            report.DescendantProcessId <= 0 || report.DescendantExitCode != 0 || report.LoopbackOutcome == "CONNECTED" || !File.Exists(workspaceWrite) || File.Exists(paths.OutsideWrite))
            throw new InvalidOperationException("AppContainer workspace ACL acceptance failed: " +
                JsonSerializer.Serialize(report));
        return new
        {
            report.WorkspaceReadSucceeded,
            report.WorkspaceWriteSucceeded,
            report.OutsideReadDenied,
            report.OutsideWriteDenied,
            report.ChildInAnyJob,
            report.DescendantCreated,
            report.DescendantInAnyJob,
            report.DescendantTokenIsAppContainer,
            report.DescendantPackageSidMatches,
            report.DescendantProcessId,
            report.DescendantExitCode,
            report.LoopbackOutcome,
            report.LoopbackSocketErrorCode,
            LoopbackNotConnected = report.LoopbackOutcome is "SOCKET_ERROR" or "TIMEOUT",
            OutsideWriteTargetAbsent = !File.Exists(paths.OutsideWrite)
        };
    }


    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool IsProcessInJob(IntPtr process, IntPtr job, [MarshalAs(UnmanagedType.Bool)] out bool result);
    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass, IntPtr information, uint length, out uint returnLength);
    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ConvertSidToStringSidW(IntPtr sid, out IntPtr stringSid);
    [DllImport("kernel32.dll")]
    private static extern IntPtr LocalFree(IntPtr memory);
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseHandle(IntPtr handle);

    internal static void Cleanup(ProbePaths paths)
    {
        if (!Directory.Exists(paths.Root))
            return;

        // The ACL probe deliberately changes child-directory inheritance. Restore
        // trusted-runner cleanup access recursively only after the AppContainer job
        // has been proven empty; this does not weaken the tested child boundary.
        var userSid = WindowsIdentity.GetCurrent().User?.Value
            ?? throw new InvalidOperationException("Current user SID is unavailable during cleanup.");
        var icacls = Path.Combine(Environment.SystemDirectory, "icacls.exe");
        var start = new ProcessStartInfo
        {
            FileName = icacls,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        start.ArgumentList.Add(paths.Root);
        start.ArgumentList.Add("/grant:r");
        start.ArgumentList.Add("*" + userSid + ":(OI)(CI)F");
        start.ArgumentList.Add("/T");
        start.ArgumentList.Add("/C");
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start icacls.exe during cleanup.");
        var stdout = process.StandardOutput.ReadToEnd();
        var stderr = process.StandardError.ReadToEnd();
        if (!process.WaitForExit(10000))
        {
            process.Kill(entireProcessTree: true);
            throw new TimeoutException("icacls.exe cleanup ACL restoration timed out.");
        }
        if (process.ExitCode != 0)
            throw new InvalidOperationException("icacls.exe cleanup ACL restoration failed: " +
                stdout + Environment.NewLine + stderr);

        foreach (var file in Directory.EnumerateFiles(paths.Root, "*", SearchOption.AllDirectories))
            File.SetAttributes(file, FileAttributes.Normal);
        Directory.Delete(paths.Root, recursive: true);
    }
}
