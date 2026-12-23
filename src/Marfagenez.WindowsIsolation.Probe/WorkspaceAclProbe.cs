using System.Diagnostics;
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

    private sealed record ChildReport(
        bool WorkspaceReadSucceeded,
        bool WorkspaceWriteSucceeded,
        bool OutsideReadDenied,
        bool OutsideWriteDenied);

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

    internal static string[] BuildArguments(ProbePaths paths) =>
    [
        "--acl-child",
        paths.Workspace,
        paths.Marker,
        paths.OutsideSecret,
        paths.OutsideWrite,
        paths.Report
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
        if (args.Length != 6) return 80;
        try
        {
            var workspace = args[1];
            var marker = args[2];
            var outsideSecret = args[3];
            var outsideWrite = args[4];
            var reportPath = args[5];

            var readSucceeded = File.ReadAllText(marker) == "workspace-marker-v1";
            var childWritePath = Path.Combine(workspace, "child-write.txt");
            File.WriteAllText(childWritePath, "workspace-write-v1");
            var workspaceWriteSucceeded = File.Exists(childWritePath);
            var outsideReadDenied = IsAccessDenied(() => _ = File.ReadAllText(outsideSecret));
            var outsideWriteDenied = IsAccessDenied(() => File.WriteAllText(outsideWrite, "must-not-exist"));
            var report = new ChildReport(readSucceeded, workspaceWriteSucceeded, outsideReadDenied, outsideWriteDenied);
            File.WriteAllText(reportPath, JsonSerializer.Serialize(report));
            return readSucceeded && workspaceWriteSucceeded && outsideReadDenied && outsideWriteDenied ? 0 : 81;
        }
        catch
        {
            return 82;
        }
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
            !File.Exists(workspaceWrite) || File.Exists(paths.OutsideWrite))
            throw new InvalidOperationException("AppContainer workspace ACL acceptance failed: " +
                JsonSerializer.Serialize(report));
        return new
        {
            report.WorkspaceReadSucceeded,
            report.WorkspaceWriteSucceeded,
            report.OutsideReadDenied,
            report.OutsideWriteDenied,
            OutsideWriteTargetAbsent = !File.Exists(paths.OutsideWrite)
        };
    }

    internal static void Cleanup(ProbePaths paths)
    {
        if (Directory.Exists(paths.Root)) Directory.Delete(paths.Root, recursive: true);
    }
}
