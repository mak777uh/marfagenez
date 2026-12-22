using System.Runtime.InteropServices;
using Marfagenez.CodeIntelligence;

internal static class Program
{
    private static int _assertions;

    private static int Main()
    {
        var tempRoot = Path.Combine(Path.GetTempPath(), "marfagenez-code-intelligence-tests-" + Guid.NewGuid().ToString("N"));
        var outsideRoot = tempRoot + "-outside";
        Directory.CreateDirectory(tempRoot);
        Directory.CreateDirectory(outsideRoot);

        try
        {
            TestInventoryAndPolicy(tempRoot);
            TestSnapshotDeterminism(tempRoot);
            TestContentChangeCreatesNewSnapshot(tempRoot);
            TestSizeLimit(tempRoot);
            TestUntrustedPathRejection();
            TestReparsePointBoundary(tempRoot, outsideRoot);
            TestHardLinkBoundary(tempRoot, outsideRoot);

            Console.WriteLine($"PASS: {_assertions} assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            TryDeleteDirectory(tempRoot);
            TryDeleteDirectory(outsideRoot);
        }
    }

    private static void TestInventoryAndPolicy(string root)
    {
        Write(root, "src/Hello.cs", "public class Hello { }\n");
        Write(root, "docs/overview.md", "# Overview\n");
        Write(root, ".env", "TOKEN=do-not-index\n");
        Write(root, ".env.example", "TOKEN=replace-me\n");
        Write(root, "secrets.json", "{ \"token\": \"do-not-index\" }");
        Write(root, ".git/config", "[core]\n");
        Write(root, "marfagenez1/GOAL.md", "immutable archive marker");
        Write(root, "node_modules/package/index.js", "module.exports = 1;");
        Write(root, "obj/Generated.cs", "generated");
        Write(root, "bin/Debug/app.dll.txt", "build output");
        Write(root, "src/Makefile", "all: build\n");

        var manifest = WorkspaceScanner.Scan(root);

        Assert(manifest.Files.Any(file => file.RelativePath == "src/Hello.cs" && file.Language == "csharp"),
            "C# source is inventoried.");
        Assert(manifest.Files.Any(file => file.RelativePath == "docs/overview.md" && file.Language == "markdown"),
            "Markdown source is inventoried.");
        Assert(manifest.Files.Any(file => file.RelativePath == ".env.example"),
            "Safe environment example is retained.");
        Assert(!manifest.Files.Any(file => file.RelativePath == ".env"),
            "Environment secrets are excluded.");
        Assert(!manifest.Files.Any(file => file.RelativePath == "secrets.json"),
            "Secret files are excluded.");
        Assert(!manifest.Files.Any(file => file.RelativePath.StartsWith(".git/", StringComparison.OrdinalIgnoreCase)),
            "Git internals are excluded.");
        Assert(!manifest.Files.Any(file => file.RelativePath.StartsWith("marfagenez1/", StringComparison.OrdinalIgnoreCase)),
            "Immutable historical archive is excluded.");
        Assert(!manifest.Files.Any(file => file.RelativePath.StartsWith("node_modules/", StringComparison.OrdinalIgnoreCase)),
            "Node dependency trees are excluded.");
        Assert(!manifest.Files.Any(file => file.RelativePath.StartsWith("obj/", StringComparison.OrdinalIgnoreCase)),
            "Generated object trees are excluded.");
        Assert(manifest.CoverageState == "PARTIAL",
            "Declared exclusions produce partial coverage, not a complete claim.");
        Assert(manifest.Files.All(file => file.Sha256.Length == 64),
            "Every inventoried file has a SHA-256 digest.");
        Assert(!manifest.GetType().GetProperties().Any(property =>
                property.Name.Contains("AbsolutePath", StringComparison.OrdinalIgnoreCase) ||
                property.Name.Contains("WorkspaceRoot", StringComparison.OrdinalIgnoreCase)),
            "Manifest does not expose an absolute workspace path.");
    }

    private static void TestSnapshotDeterminism(string root)
    {
        var first = WorkspaceScanner.Scan(root);
        var second = WorkspaceScanner.Scan(root);

        Assert(first.WorkspaceId == second.WorkspaceId, "Workspace identity is stable.");
        Assert(first.SnapshotId == second.SnapshotId, "Unchanged workspace snapshot digest is deterministic.");
        Assert(first.Files.Select(file => file.RelativePath).SequenceEqual(
                second.Files.Select(file => file.RelativePath)),
            "File ordering is deterministic.");
    }

    private static void TestContentChangeCreatesNewSnapshot(string root)
    {
        var before = WorkspaceScanner.Scan(root);
        Write(root, "src/Hello.cs", "public class Hello { public int Value => 7; }\n");
        var after = WorkspaceScanner.Scan(root);

        Assert(before.SnapshotId != after.SnapshotId, "Content changes produce a new snapshot id.");
        Assert(before.WorkspaceId == after.WorkspaceId, "Content changes do not change workspace identity.");
    }

    private static void TestSizeLimit(string root)
    {
        var sizeRoot = Path.Combine(root, "size-limit-case");
        Directory.CreateDirectory(sizeRoot);
        Write(sizeRoot, "large.txt", new string('x', 256));

        var manifest = WorkspaceScanner.Scan(sizeRoot, maxFileBytes: 32);
        Assert(manifest.Files.Count == 0, "Files over the configured size limit are not hashed.");
        Assert(manifest.ExcludedPaths.Any(item =>
                item.RelativePath == "large.txt" && item.Reason == "file_too_large"),
            "Oversize files have an explicit exclusion reason.");
        Assert(manifest.CoverageState == "PARTIAL", "Oversize exclusion is visible in coverage.");
    }

    private static void TestUntrustedPathRejection()
    {
        AssertThrows<ArgumentException>(() => WorkspaceScanner.Scan(@"\\server\share"),
            "UNC workspaces are rejected.");
        AssertThrows<ArgumentException>(() => WorkspaceScanner.Scan(@"\\?\C:\workspace"),
            "Windows device paths are rejected.");
    }

    private static void TestReparsePointBoundary(string root, string outsideRoot)
    {
        Write(outsideRoot, "secret.txt", "outside-workspace secret");
        var link = Path.Combine(root, "external-link");

        try
        {
            Directory.CreateSymbolicLink(link, outsideRoot);
        }
        catch (Exception exception) when (exception is UnauthorizedAccessException or IOException or PlatformNotSupportedException)
        {
            Console.WriteLine($"SKIP: directory symlink test unavailable ({exception.GetType().Name}).");
            return;
        }

        var manifest = WorkspaceScanner.Scan(root);
        Assert(!manifest.Files.Any(file => file.RelativePath.StartsWith("external-link/", StringComparison.OrdinalIgnoreCase)),
            "Directory reparse points are not traversed.");
        Assert(manifest.ExcludedPaths.Any(item =>
                item.RelativePath == "external-link" && item.Reason == "reparse_point"),
            "Directory reparse point is recorded as excluded.");
        Directory.Delete(link);
    }

    private static void TestHardLinkBoundary(string root, string outsideRoot)
    {
        var source = Path.Combine(outsideRoot, "hard-link-source.txt");
        var link = Path.Combine(root, "hard-link.txt");
        File.WriteAllText(source, "outside hard-link content");

        if (!CreateHardLinkW(link, source, IntPtr.Zero))
        {
            Console.WriteLine($"SKIP: hard-link test unavailable (Win32 error {Marshal.GetLastWin32Error()}).");
            return;
        }

        var manifest = WorkspaceScanner.Scan(root);
        Assert(!manifest.Files.Any(file => file.RelativePath == "hard-link.txt"),
            "Hard-linked files are not hashed.");
        Assert(manifest.ExcludedPaths.Any(item =>
                item.RelativePath == "hard-link.txt" && item.Reason == "hard_link_or_multiple_links"),
            "Hard-link exclusion is explicit.");
        File.Delete(link);
    }

    private static void Write(string root, string relativePath, string content)
    {
        var path = Path.Combine(root, relativePath.Replace('/', Path.DirectorySeparatorChar));
        var parent = Path.GetDirectoryName(path);
        if (!string.IsNullOrEmpty(parent))
        {
            Directory.CreateDirectory(parent);
        }

        File.WriteAllText(path, content);
    }

    private static void Assert(bool condition, string message)
    {
        _assertions++;
        if (!condition)
        {
            throw new InvalidOperationException("Assertion failed: " + message);
        }
    }

    private static void AssertThrows<TException>(Action action, string message)
        where TException : Exception
    {
        try
        {
            action();
        }
        catch (TException)
        {
            Assert(true, message);
            return;
        }

        Assert(false, message);
    }

    private static void TryDeleteDirectory(string path)
    {
        try
        {
            if (Directory.Exists(path))
            {
                Directory.Delete(path, recursive: true);
            }
        }
        catch (IOException)
        {
            // Temporary test cleanup is best-effort; it is outside the repository.
        }
        catch (UnauthorizedAccessException)
        {
            // Temporary test cleanup is best-effort; it is outside the repository.
        }
    }

    [DllImport("kernel32.dll", EntryPoint = "CreateHardLinkW", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CreateHardLinkW(string newFileName, string existingFileName, IntPtr securityAttributes);
}
