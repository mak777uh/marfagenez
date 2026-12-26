using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int MathArtifactReplayCommand(SqliteConnection connection, string artifactSha, Dictionary<string, string> options)
    {
        if (!IsSha256Hex(artifactSha)) throw new ArgumentException("--artifact-sha must be 64-char SHA-256 hex");
        var project = Path.GetFullPath(options.GetValueOrDefault("project") ?? throw new ArgumentException("--project is required"));
        if (!Directory.Exists(project)) throw new DirectoryNotFoundException("Lean project directory not found: " + project);
        var casHome = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var artifactPath = Path.Combine(casHome, "cas", artifactSha.ToLowerInvariant());
        if (!File.Exists(artifactPath)) throw new FileNotFoundException("verification artifact not found in CAS", artifactPath);
        var artifactBytes = File.ReadAllBytes(artifactPath);
        var actualArtifactSha = Convert.ToHexString(SHA256.HashData(artifactBytes)).ToLowerInvariant();
        if (!string.Equals(actualArtifactSha, artifactSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("verification artifact CAS hash mismatch");
        using var document = JsonDocument.Parse(artifactBytes);
        var root = document.RootElement;
        string RequiredString(string name) =>
            root.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(value.GetString())
                ? value.GetString()!
                : throw new InvalidDataException("verification artifact missing string: " + name);
        var module = RequiredString("module");
        var declaration = RequiredString("declaration");
        var toolchain = RequiredString("toolchain");
        if (!System.Text.RegularExpressions.Regex.IsMatch(toolchain, @"^[0-9]+\.[0-9]+\.[0-9]+\z"))
            throw new InvalidDataException("artifact toolchain pin must be an exact X.Y.Z version: " + toolchain);
        if (!System.Text.RegularExpressions.Regex.IsMatch(module, @"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*\z"))
            throw new InvalidDataException("artifact module must be a dot-separated Lean module name");
        if (!System.Text.RegularExpressions.Regex.IsMatch(declaration, @"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*\z"))
            throw new InvalidDataException("artifact declaration must be a dot-separated Lean declaration name");
        var sourceRelative = RequiredString("source_file");
        var expectedSourceSha = RequiredString("source_sha256");
        var expectedManifestSha = RequiredString("manifest_sha256");
        if (!root.TryGetProperty("core_only", out var coreElement) || coreElement.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new InvalidDataException("verification artifact missing boolean core_only");
        var coreOnly = coreElement.GetBoolean();
        if (!root.TryGetProperty("axioms", out var axiomsElement) || axiomsElement.ValueKind != JsonValueKind.Array)
            throw new InvalidDataException("verification artifact missing axioms array");
        var expectedAxioms = axiomsElement.EnumerateArray().Select(x => x.GetString() ?? "").OrderBy(x => x, StringComparer.Ordinal).ToArray();

        var sourcePath = Path.GetFullPath(Path.Combine(project, sourceRelative));
        if (!sourcePath.StartsWith(project + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("artifact source_file must stay inside the project");
        if (!File.Exists(sourcePath)) throw new FileNotFoundException("replayed source not found", sourcePath);
        var actualSourceSha = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(sourcePath))).ToLowerInvariant();
        if (!string.Equals(actualSourceSha, expectedSourceSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("replayed source SHA-256 mismatch");
        var manifestPath = Path.Combine(project, "lake-manifest.json");
        if (!File.Exists(manifestPath)) throw new FileNotFoundException("lake-manifest.json not found", manifestPath);
        var manifestBytes = File.ReadAllBytes(manifestPath);
        var actualManifestSha = Convert.ToHexString(SHA256.HashData(manifestBytes)).ToLowerInvariant();
        if (!string.Equals(actualManifestSha, expectedManifestSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("replayed manifest SHA-256 mismatch");
        using (var manifest = JsonDocument.Parse(manifestBytes))
        {
            if (!manifest.RootElement.TryGetProperty("packages", out var packages) || packages.ValueKind != JsonValueKind.Array)
                throw new InvalidDataException("lake-manifest.json has no packages array");
            if ((packages.GetArrayLength() == 0) != coreOnly) throw new InvalidOperationException("replayed core-only declaration mismatch");
        }
        var toolchainFile = Path.Combine(project, "lean-toolchain");
        var expectedToolchainFile = "leanprover/lean4:v" + toolchain;
        if (!File.Exists(toolchainFile) || !string.Equals(File.ReadAllText(toolchainFile).Trim(), expectedToolchainFile, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("replayed lean-toolchain does not match artifact toolchain");
        var lake = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".elan", "bin", "lake.exe");
        if (!File.Exists(lake)) throw new InvalidOperationException("pinned elan lake.exe not found at " + lake);
        var checkFile = "MarfagenezReplay_" + Guid.NewGuid().ToString("N") + ".lean";
        var checkPath = Path.Combine(project, checkFile);
        try
        {
            var version = RunProofProcess(lake, new[] { "env", "lean", "--version" }, project);
            var versionOutput = (version.Stdout + "\n" + version.Stderr).Trim();
            var versionMatch = System.Text.RegularExpressions.Regex.Match(versionOutput, @"(?:^|\n)Lean \(version ([0-9]+\.[0-9]+\.[0-9]+),", System.Text.RegularExpressions.RegexOptions.CultureInvariant);
            if (version.ExitCode != 0 || !versionMatch.Success || !string.Equals(versionMatch.Groups[1].Value, toolchain, StringComparison.Ordinal))
                throw new InvalidOperationException("Lean version does not match artifact toolchain");
            var build = RunProofProcess(lake, new[] { "build" }, project);
            if (build.ExitCode != 0) throw new InvalidOperationException("lake build failed during replay: " + build.Stderr);
            File.WriteAllText(checkPath, $"import {module}\n#print axioms {declaration}\n", new UTF8Encoding(false));
            var axiomsRun = RunProofProcess(lake, new[] { "env", "lean", checkFile }, project);
            if (axiomsRun.ExitCode != 0) throw new InvalidOperationException("axiom check failed during replay: " + axiomsRun.Stderr);
            var actualAxioms = ParseLeanAxioms(axiomsRun.Stdout, declaration).OrderBy(x => x, StringComparer.Ordinal).ToArray();
            var recheck = RunProofProcess(lake, new[] { "env", "leanchecker", module }, project);
            if (recheck.ExitCode != 0) throw new InvalidOperationException("leanchecker failed during replay: " + recheck.Stderr);
            var matches = expectedAxioms.SequenceEqual(actualAxioms, StringComparer.Ordinal);
            WriteJson(new
            {
                ok = matches,
                artifact_sha256 = actualArtifactSha,
                module,
                declaration,
                source_sha256 = actualSourceSha,
                manifest_sha256 = actualManifestSha,
                toolchain,
                core_only = coreOnly,
                expected_axioms = expectedAxioms,
                replayed_axioms = actualAxioms,
                axioms_match = matches,
                build_exit_code = build.ExitCode,
                axioms_exit_code = axiomsRun.ExitCode,
                recheck_exit_code = recheck.ExitCode,
                replay_scope = "external CAS artifact reload; rebuild project and re-run pinned Lean axiom check + leanchecker; no graph database mutation"
            });
            return matches ? 0 : 1;
        }
        finally
        {
            if (File.Exists(checkPath)) { try { File.Delete(checkPath); } catch { } }
        }
    }
}
