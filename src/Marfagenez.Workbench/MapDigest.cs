using System.Text;
using System.Text.Json;
using System.Diagnostics;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int MapDigestCommand(List<string> args, Dictionary<string, string> options)
    {
        var workspace = options.GetValueOrDefault("workspace") ?? throw new ArgumentException("--workspace is required");
        var maxItems = int.TryParse(options.GetValueOrDefault("max-items"), out var parsed) && parsed > 0 ? parsed : 15;
        WriteJson(BuildMapDigest(workspace, maxItems));
        return 0;
    }

    private static object BuildMapDigest(string workspace, int maxItems = 15)
    {
        var oldOut = Console.Out;
        var oldError = Console.Error;
        using var output = new StringWriter();
        using var error = new StringWriter();
        int code;
        Console.SetOut(output);
        Console.SetError(error);
        try
        {
            code = Marfagenez.CodeIntelligence.Program.Main(new[] { "inventory", "--workspace", workspace });
        }
        finally
        {
            Console.SetOut(oldOut);
            Console.SetError(oldError);
        }
        if (code != 0) throw new InvalidOperationException("code inventory failed: " + error.ToString().Trim());
        using var document = JsonDocument.Parse(output.ToString());
        var root = document.RootElement;
        var files = new List<string>();
        if (root.TryGetProperty("Files", out var filesElement) && filesElement.ValueKind == JsonValueKind.Array)
        {
            foreach (var file in filesElement.EnumerateArray())
                if (file.TryGetProperty("RelativePath", out var path) && path.ValueKind == JsonValueKind.String)
                    files.Add(path.GetString()!);
        }
        var topLevel = files.GroupBy(path => path.Split(new[] { '/', '\\' }, 2)[0])
            .OrderByDescending(group => group.Count()).Take(maxItems)
            .Select(group => new { path = group.Key, files = group.Count() }).ToList();
        var extensions = files.GroupBy(path => Path.GetExtension(path).ToLowerInvariant())
            .OrderByDescending(group => group.Count()).Take(maxItems)
            .Select(group => new { extension = string.IsNullOrEmpty(group.Key) ? "(none)" : group.Key, files = group.Count() }).ToList();
        var anchors = files.Where(path => path is "README.md" or "AGENTS.md" or "run.ps1" || path.EndsWith("/Program.cs", StringComparison.OrdinalIgnoreCase) || path.EndsWith(".sln", StringComparison.OrdinalIgnoreCase) || path.EndsWith(".csproj", StringComparison.OrdinalIgnoreCase))
            .Take(maxItems).ToList();
        var gitCheck = RunGit(workspace, "rev-parse", "--is-inside-work-tree");
        string freshness = "UNKNOWN";
        string? gitHead = null;
        if (gitCheck.code == 0 && string.Equals(gitCheck.output.Trim(), "true", StringComparison.OrdinalIgnoreCase))
        {
            var status = RunGit(workspace, "status", "--porcelain");
            freshness = status.code == 0 ? (string.IsNullOrWhiteSpace(status.output) ? "CURRENT" : "STALE_DIRTY") : "UNKNOWN";
            var head = RunGit(workspace, "rev-parse", "HEAD");
            if (head.code == 0) gitHead = head.output.Trim();
        }
        var summary = new
        {
            ok = true,
            operation = "map-digest",
            workspace = Path.GetFullPath(workspace),
            snapshot_id = root.TryGetProperty("SnapshotId", out var snapshot) ? snapshot.GetString() : null,
            engine_version = root.TryGetProperty("EngineVersion", out var engine) ? engine.GetString() : null,
            coverage_state = root.TryGetProperty("CoverageState", out var coverage) ? coverage.GetString() : "UNKNOWN",
            freshness_state = freshness,
            git_head = gitHead,
            file_count = root.TryGetProperty("FileCount", out var count) && count.TryGetInt32(out var fileCount) ? fileCount : files.Count,
            bytes_hashed = root.TryGetProperty("BytesHashed", out var bytes) && bytes.TryGetInt64(out var byteCount) ? byteCount : 0,
            top_level = topLevel,
            extensions,
            anchors,
            limitations = "inventory-derived digest; no symbol ranking, no multi-language semantics; freshness is git working-tree heuristic"
        };
        return summary;
    }

    private static (int code, string output) RunGit(string workspace, params string[] arguments)
    {
        try
        {
            var psi = new ProcessStartInfo("git") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false, CreateNoWindow = true };
            psi.ArgumentList.Add("-C");
            psi.ArgumentList.Add(workspace);
            foreach (var argument in arguments) psi.ArgumentList.Add(argument);
            using var process = Process.Start(psi);
            if (process is null) return (-1, "");
            var output = process.StandardOutput.ReadToEnd();
            process.WaitForExit(5000);
            return process.HasExited ? (process.ExitCode, output) : (-1, "");
        }
        catch
        {
            return (-1, "");
        }
    }
}
