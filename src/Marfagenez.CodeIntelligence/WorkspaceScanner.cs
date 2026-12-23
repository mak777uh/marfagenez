using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Marfagenez.CodeIntelligence;

public static class WorkspaceScanner
{
    public const long DefaultMaxFileBytes = 4L * 1024 * 1024;

    private static readonly HashSet<string> ExcludedDirectoryNames = new(StringComparer.OrdinalIgnoreCase)
    {
        ".git", ".hg", ".svn", ".vs", ".idea", ".git-credentials",
        ".venv", "venv", "__pycache__", "node_modules",
        "bin", "obj", "target", "dist", "build", "testresults",
        "coverage", ".next", ".turbo", ".cache", ".terraform",
        ".ssh", ".aws", ".azure", ".gnupg", ".config", "appdata",
        "credentials", "secrets", "marfagenez1"
    };

    private static readonly HashSet<string> SafeEnvironmentExamples = new(StringComparer.OrdinalIgnoreCase)
    {
        ".env.example", ".env.sample", ".env.template"
    };

    private static readonly HashSet<string> SensitiveFileNames = new(StringComparer.OrdinalIgnoreCase)
    {
        ".env", ".npmrc", ".pypirc", "credentials.json", "secrets.json",
        "id_rsa", "id_ed25519", "authorized_keys", "terraform.tfstate"
    };

    public static SnapshotManifest Scan(
        string workspacePath,
        long maxFileBytes = DefaultMaxFileBytes)
    {
        if (maxFileBytes <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(maxFileBytes), "Maximum file size must be positive.");
        }

        var workspaceRoot = WindowsFileGuard.ValidateWorkspaceRoot(workspacePath);
        if (IsImmutableArchiveWorkspace(workspaceRoot))
        {
            throw new ArgumentException("The immutable marfagenez1 archive cannot be indexed as a workspace.", nameof(workspacePath));
        }

        var workspaceId = HashText(workspaceRoot.ToUpperInvariant());

        var files = new List<FileSnapshot>();
        var excluded = new List<ExcludedPath>();
        var warnings = new List<ScanWarning>();
        var pendingDirectories = new Stack<string>();
        pendingDirectories.Push(workspaceRoot);

        while (pendingDirectories.Count > 0)
        {
            var currentDirectory = pendingDirectories.Pop();
            var relativeDirectory = MakeRelativePath(workspaceRoot, currentDirectory);

            string[] childDirectories;
            try
            {
                childDirectories = Directory
                    .EnumerateDirectories(currentDirectory, "*", SearchOption.TopDirectoryOnly)
                    .OrderBy(path => Path.GetFileName(path), StringComparer.OrdinalIgnoreCase)
                    .ThenBy(path => Path.GetFileName(path), StringComparer.Ordinal)
                    .ToArray();
            }
            catch (UnauthorizedAccessException)
            {
                warnings.Add(new ScanWarning(relativeDirectory, "directory_access_denied"));
                continue;
            }
            catch (IOException)
            {
                warnings.Add(new ScanWarning(relativeDirectory, "directory_enumeration_failed"));
                continue;
            }

            // Push in reverse order so the stack processes directories in ascending order.
            for (var index = childDirectories.Length - 1; index >= 0; index--)
            {
                var childDirectory = childDirectories[index];
                var childName = Path.GetFileName(childDirectory) ?? string.Empty;
                var childRelative = MakeRelativePath(workspaceRoot, childDirectory);

                if (ExcludedDirectoryNames.Contains(childName))
                {
                    excluded.Add(new ExcludedPath(childRelative, "policy_excluded_directory"));
                    continue;
                }

                if (!WindowsFileGuard.IsVerifiedDirectory(childDirectory, workspaceRoot, out var reason))
                {
                    if (reason is "access_denied" or "directory_open_failed" or "directory_missing_or_unreadable")
                    {
                        warnings.Add(new ScanWarning(childRelative, reason));
                    }
                    else
                    {
                        excluded.Add(new ExcludedPath(childRelative, reason ?? "directory_rejected"));
                    }

                    continue;
                }

                pendingDirectories.Push(childDirectory);
            }

            string[] childFiles;
            try
            {
                childFiles = Directory
                    .EnumerateFiles(currentDirectory, "*", SearchOption.TopDirectoryOnly)
                    .OrderBy(path => Path.GetFileName(path), StringComparer.OrdinalIgnoreCase)
                    .ThenBy(path => Path.GetFileName(path), StringComparer.Ordinal)
                    .ToArray();
            }
            catch (UnauthorizedAccessException)
            {
                warnings.Add(new ScanWarning(relativeDirectory, "file_enumeration_access_denied"));
                continue;
            }
            catch (IOException)
            {
                warnings.Add(new ScanWarning(relativeDirectory, "file_enumeration_failed"));
                continue;
            }

            foreach (var filePath in childFiles)
            {
                var relativePath = MakeRelativePath(workspaceRoot, filePath);
                var fileName = Path.GetFileName(filePath) ?? string.Empty;

                if (IsSensitiveFile(fileName))
                {
                    excluded.Add(new ExcludedPath(relativePath, "policy_excluded_sensitive_file"));
                    continue;
                }

                var read = WindowsFileGuard.ReadRegularFile(filePath, workspaceRoot, maxFileBytes);
                if (read.IsHashed && read.Sha256 is not null)
                {
                    files.Add(new FileSnapshot(
                        relativePath,
                        DetectLanguage(fileName),
                        read.SizeBytes,
                        read.Sha256));
                }
                else if (read.IsWarning)
                {
                    warnings.Add(new ScanWarning(relativePath, read.Reason ?? "file_read_failed"));
                }
                else
                {
                    excluded.Add(new ExcludedPath(relativePath, read.Reason ?? "file_excluded"));
                }
            }
        }

        files = files
            .OrderBy(file => file.RelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(file => file.RelativePath, StringComparer.Ordinal)
            .ToList();

        excluded = excluded
            .Distinct()
            .OrderBy(path => path.RelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(path => path.RelativePath, StringComparer.Ordinal)
            .ToList();

        warnings = warnings
            .Distinct()
            .OrderBy(warning => warning.RelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(warning => warning.RelativePath, StringComparer.Ordinal)
            .ThenBy(warning => warning.Code, StringComparer.Ordinal)
            .ToList();

        var snapshotId = ComputeSnapshotId(workspaceId, files, excluded, warnings);
        var bytesHashed = files.Sum(file => file.SizeBytes);
        var coverageState = warnings.Count > 0
            ? "UNKNOWN"
            : excluded.Count > 0
                ? "PARTIAL"
                : "NO_GAPS_REPORTED";

        return new SnapshotManifest(
            SchemaVersion: 1,
            EngineVersion: typeof(WorkspaceScanner).Assembly.GetName().Version?.ToString() ?? "0.1.0",
            WorkspaceId: workspaceId,
            SnapshotId: snapshotId,
            CapturedAtUtc: DateTimeOffset.UtcNow,
            CoverageState: coverageState,
            FileCount: files.Count,
            BytesHashed: bytesHashed,
            Files: files,
            ExcludedPaths: excluded,
            Warnings: warnings);
    }

    public static string ComputeWorkspaceId(string workspacePath)
    {
        var workspaceRoot = WindowsFileGuard.ValidateWorkspaceRoot(workspacePath);
        return HashText(workspaceRoot.ToUpperInvariant());
    }

    public static string ComputeSnapshotId(
        string workspaceId,
        IReadOnlyList<FileSnapshot> files,
        IReadOnlyList<ExcludedPath> excludedPaths,
        IReadOnlyList<ScanWarning> warnings)
    {
        var snapshotPayload = new
        {
            schema_version = 1,
            workspace_id = workspaceId,
            files,
            excluded_paths = excludedPaths,
            warnings
        };

        var snapshotBytes = JsonSerializer.SerializeToUtf8Bytes(snapshotPayload);
        return Convert.ToHexString(SHA256.HashData(snapshotBytes)).ToLowerInvariant();
    }

    private static bool IsImmutableArchiveWorkspace(string workspaceRoot)
    {
        DirectoryInfo? current = new(workspaceRoot);
        while (current is not null)
        {
            if (string.Equals(current.Name, "marfagenez1", StringComparison.OrdinalIgnoreCase))
            {
                var parent = current.Parent;
                if (parent is not null)
                {
                    var gitEntry = Path.Combine(parent.FullName, ".git");
                    if (Directory.Exists(gitEntry) || File.Exists(gitEntry))
                    {
                        return true;
                    }
                }
            }

            current = current.Parent;
        }

        return false;
    }

    private static string MakeRelativePath(string workspaceRoot, string path)
    {
        var relative = Path.GetRelativePath(workspaceRoot, Path.GetFullPath(path));
        if (Path.IsPathRooted(relative) ||
            relative.Equals("..", StringComparison.Ordinal) ||
            relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal))
        {
            throw new InvalidOperationException("A discovered path escaped the assigned workspace.");
        }

        return relative.Replace(Path.DirectorySeparatorChar, '/');
    }

    private static bool IsSensitiveFile(string fileName)
    {
        if (SafeEnvironmentExamples.Contains(fileName))
        {
            return false;
        }

        if (SensitiveFileNames.Contains(fileName))
        {
            return true;
        }

        var lower = fileName.ToLowerInvariant();
        return lower.StartsWith(".env.", StringComparison.Ordinal) ||
               lower.EndsWith(".pem", StringComparison.Ordinal) ||
               lower.EndsWith(".pfx", StringComparison.Ordinal) ||
               lower.EndsWith(".p12", StringComparison.Ordinal) ||
               lower.EndsWith(".key", StringComparison.Ordinal) ||
               lower.EndsWith(".tfstate", StringComparison.Ordinal) ||
               lower.EndsWith(".tfstate.backup", StringComparison.Ordinal);
    }

    private static string DetectLanguage(string fileName)
    {
        var extension = Path.GetExtension(fileName).ToLowerInvariant();
        return extension switch
        {
            ".cs" => "csharp",
            ".ps1" or ".psm1" or ".psd1" => "powershell",
            ".py" or ".pyw" => "python",
            ".lean" => "lean",
            ".md" or ".mdx" => "markdown",
            ".rs" => "rust",
            ".c" or ".h" => "c",
            ".cc" or ".cpp" or ".cxx" or ".hpp" or ".hh" => "cpp",
            ".js" or ".jsx" or ".mjs" or ".cjs" => "javascript",
            ".ts" or ".tsx" or ".mts" or ".cts" => "typescript",
            ".json" => "json",
            ".toml" => "toml",
            ".yaml" or ".yml" => "yaml",
            ".xml" => "xml",
            ".html" or ".htm" => "html",
            ".css" => "css",
            ".sql" => "sql",
            ".go" => "go",
            ".java" => "java",
            ".sh" => "shell",
            ".bat" or ".cmd" => "batch",
            ".txt" => "text",
            _ => Path.GetFileName(fileName).Equals("Dockerfile", StringComparison.OrdinalIgnoreCase)
                ? "dockerfile"
                : Path.GetFileName(fileName).Equals("Makefile", StringComparison.OrdinalIgnoreCase)
                    ? "makefile"
                    : "unknown"
        };
    }

    private static string HashText(string value)
    {
        var bytes = Encoding.UTF8.GetBytes(value);
        return Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    }
}
