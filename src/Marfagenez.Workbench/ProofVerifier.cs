using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int MathProofVerifyCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "verify")
            throw new ArgumentException("usage: math proof verify <proof-id> --project DIR --source FILE --module MODULE --declaration NAME");
        RequireV1Actor(connection, options, "mathematician", "main");
        var proofId = args[1];
        var project = Path.GetFullPath(options.GetValueOrDefault("project") ?? throw new ArgumentException("--project is required"));
        if (!Directory.Exists(project)) throw new DirectoryNotFoundException("Lean project directory not found: " + project);
        var sourceRelative = options.GetValueOrDefault("source") ?? throw new ArgumentException("--source is required");
        var sourcePath = Path.GetFullPath(Path.Combine(project, sourceRelative));
        if (!sourcePath.StartsWith(project + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase) && !string.Equals(sourcePath, project, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("--source must stay inside the Lean project directory");
        if (!File.Exists(sourcePath)) throw new FileNotFoundException("Lean source not found", sourcePath);
        var module = options.GetValueOrDefault("module") ?? throw new ArgumentException("--module is required");
        var declaration = options.GetValueOrDefault("declaration") ?? throw new ArgumentException("--declaration is required");
        if (string.IsNullOrWhiteSpace(module) || string.IsNullOrWhiteSpace(declaration))
            throw new ArgumentException("--module and --declaration must be non-empty");
        if (!Regex.IsMatch(module, @"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*\z"))
            throw new ArgumentException("--module must be a dot-separated Lean module name");
        if (!Regex.IsMatch(declaration, @"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*\z"))
            throw new ArgumentException("--declaration must be a dot-separated Lean declaration name");
        var expectedModuleSource = module.Replace('.', Path.DirectorySeparatorChar) + ".lean";
        if (!string.Equals(Path.GetFullPath(sourcePath), Path.GetFullPath(Path.Combine(project, expectedModuleSource)), StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException($"--source must be the Lean module source for --module {module} ({expectedModuleSource})");
        var declarationShortName = declaration[(declaration.LastIndexOf('.') + 1)..];
        if (!File.ReadAllText(sourcePath).Contains(declarationShortName, StringComparison.Ordinal))
            throw new InvalidOperationException("--declaration short name was not found in --source: " + declarationShortName);

        var proof = QuerySingle(connection,
            "SELECT target_assertion_id,proof_link,evidence_kind,status,toolchain,source_sha256,command,mathlib_rev,toolchain_manifest_sha256,axioms_json,axiom_waiver_json,non_vacuity_json,core_only,target_revision_no,target_content_sha256 FROM math_proof_v1 WHERE proof_id=@id",
            cmd => cmd.Parameters.AddWithValue("@id", proofId)) ?? throw new ArgumentException("proof not found: " + proofId);
        if (!string.Equals(Convert.ToString(proof[2]), "lean", StringComparison.Ordinal))
            throw new InvalidOperationException("only evidence_kind=lean proofs can be executed by the Lean checker");
        var toolchain = Convert.ToString(proof[4]) ?? "";
        var expectedSourceSha = Convert.ToString(proof[5]) ?? "";
        var expectedCommand = Convert.ToString(proof[6]) ?? "";
        var mathlibRev = proof[7] is DBNull ? null : Convert.ToString(proof[7]);
        var expectedManifestSha = proof[8] is DBNull ? null : Convert.ToString(proof[8]);
        var expectedAxiomsJson = Convert.ToString(proof[9]) ?? "[]";
        var waiverJson = proof[10] is DBNull ? null : Convert.ToString(proof[10]);
        var nonVacuityJson = proof[11] is DBNull ? null : Convert.ToString(proof[11]);
        var declaredCoreOnly = proof[12] is not DBNull && Convert.ToInt32(proof[12]) != 0;
        var targetRevision = proof[13] is DBNull ? (int?)null : Convert.ToInt32(proof[13]);
        var targetContentHash = proof[14] is DBNull ? null : Convert.ToString(proof[14]);
        if (string.IsNullOrWhiteSpace(toolchain) || string.IsNullOrWhiteSpace(expectedCommand))
            throw new InvalidOperationException("proof record is missing toolchain/command metadata");
        if (!Regex.IsMatch(toolchain, @"^[0-9]+\.[0-9]+\.[0-9]+\z"))
            throw new InvalidOperationException("proof toolchain pin must be an exact X.Y.Z version: " + toolchain);
        if (!IsSha256Hex(expectedSourceSha)) throw new InvalidOperationException("proof source_sha256 is not valid SHA-256 hex");
        if (!IsNonVacuousJson(nonVacuityJson)) throw new InvalidOperationException("proof record has no acceptable non-vacuity witness/example");
        if (!WaiverAcceptable(waiverJson)) throw new InvalidOperationException("proof record has an invalid axiom waiver");

        var actualSourceSha = Sha256CanonicalTextFile(sourcePath);
        if (!string.Equals(actualSourceSha, expectedSourceSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"source SHA-256 mismatch: expected {expectedSourceSha}, got {actualSourceSha}");

        var toolchainFile = Path.Combine(project, "lean-toolchain");
        if (!File.Exists(toolchainFile)) throw new FileNotFoundException("lean-toolchain not found in project", toolchainFile);
        var toolchainFileText = File.ReadAllText(toolchainFile).Trim();
        var expectedToolchainFile = "leanprover/lean4:v" + toolchain;
        if (!string.Equals(toolchainFileText, expectedToolchainFile, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"lean-toolchain does not match proof toolchain {toolchain}: {toolchainFileText}");

        var manifestPath = Path.Combine(project, "lake-manifest.json");
        if (!File.Exists(manifestPath)) throw new FileNotFoundException("lake-manifest.json not found in project", manifestPath);
        var actualManifestSha = Sha256FileStreamed(manifestPath);
        var computedCoreOnly = false;
        using (var manifestStream = File.OpenRead(manifestPath))
        using (var manifestDocument = JsonDocument.Parse(manifestStream))
        {
            if (!manifestDocument.RootElement.TryGetProperty("packages", out var packages) || packages.ValueKind != JsonValueKind.Array)
                throw new InvalidDataException("lake-manifest.json has no packages array");
            computedCoreOnly = packages.GetArrayLength() == 0;
        }
        if (computedCoreOnly != declaredCoreOnly)
            throw new InvalidOperationException($"core-only declaration mismatch: proof says {declaredCoreOnly}, manifest packages indicate {computedCoreOnly}");
        if (!string.IsNullOrWhiteSpace(expectedManifestSha) && !string.Equals(actualManifestSha, expectedManifestSha, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"manifest SHA-256 mismatch: expected {expectedManifestSha}, got {actualManifestSha}");
        if (!computedCoreOnly && string.IsNullOrWhiteSpace(mathlibRev))
            throw new InvalidOperationException("non-core proof requires mathlib_rev");
        var manifestCanonicalJsonSha = Sha256(CanonicalJsonV1(File.ReadAllText(manifestPath)));

        var lake = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".elan", "bin", "lake.exe");
        if (!File.Exists(lake))
            throw new InvalidOperationException("pinned elan lake.exe not found at " + lake + "; install the pinned Lean 4.35.0 toolchain with elan instead of relying on PATH");
        var projectName = Path.GetFileName(project.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar));
        var checkFile = "MarfagenezCheckAxioms_" + Guid.NewGuid().ToString("N") + ".lean";
        var checkPath = Path.Combine(project, checkFile);
        try
        {
            var versionRun = RunProofProcess(lake, new[] { "env", "lean", "--version" }, project);
            if (versionRun.ExitCode != 0) throw new InvalidOperationException("Lean version check failed: " + versionRun.Stderr);
            var leanVersion = (versionRun.Stdout + "\n" + versionRun.Stderr).Trim();
            var versionMatch = Regex.Match(leanVersion, @"(?:^|\n)Lean \(version ([0-9]+\.[0-9]+\.[0-9]+),", RegexOptions.CultureInvariant);
            if (!versionMatch.Success || !string.Equals(versionMatch.Groups[1].Value, toolchain, StringComparison.Ordinal))
                throw new InvalidOperationException($"Lean executable version does not match pinned toolchain {toolchain}: {leanVersion}");

            var buildRun = RunProofProcess(lake, new[] { "build" }, project);
            if (buildRun.ExitCode != 0) throw new InvalidOperationException("lake build failed: " + buildRun.Stderr);

            File.WriteAllText(checkPath, $"import {module}\n#print axioms {declaration}\n", new UTF8Encoding(false));
            var axiomsRun = RunProofProcess(lake, new[] { "env", "lean", checkFile }, project);
            if (axiomsRun.ExitCode != 0) throw new InvalidOperationException("Lean axiom check failed: " + axiomsRun.Stderr);
            var actualAxioms = ParseLeanAxioms(axiomsRun.Stdout, declaration);
            var expectedAxioms = JsonSerializer.Deserialize<string[]>(expectedAxiomsJson) ?? Array.Empty<string>();
            if (!actualAxioms.OrderBy(a => a, StringComparer.Ordinal).SequenceEqual(expectedAxioms.OrderBy(a => a, StringComparer.Ordinal), StringComparer.Ordinal))
                throw new InvalidOperationException($"axiom set mismatch: expected [{string.Join(", ", expectedAxioms)}], got [{string.Join(", ", actualAxioms)}]");
            if (actualAxioms.Any(a => a is "sorryAx" or "Lean.ofReduceBool" or "Lean.ofReduceNat"))
                throw new InvalidOperationException("forbidden axiom found in Lean output");
            var unknownAxioms = actualAxioms.Where(a => !new[] { "propext", "Classical.choice", "Quot.sound" }.Contains(a, StringComparer.Ordinal)).ToArray();
            if (unknownAxioms.Length > 0)
            {
                if (!WaiverCoversUnknown(waiverJson, unknownAxioms))
                    throw new InvalidOperationException("unknown axioms are not covered by an authorized waiver");
                var waiverId = WaiverIdFromJson(waiverJson) ?? throw new InvalidOperationException("unknown axioms require a registered waiver_id");
                var waiver = QuerySingle(connection, "SELECT axioms_json,status,expires_at FROM math_waiver_v1 WHERE waiver_id=@id AND proof_id=@proof", cmd =>
                {
                    cmd.Parameters.AddWithValue("@id", waiverId);
                    cmd.Parameters.AddWithValue("@proof", proofId);
                }) ?? throw new InvalidOperationException("unknown axioms require an approved math_waiver_v1 record: " + waiverId);
                if (!string.Equals(Convert.ToString(waiver[1]), "approved", StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("waiver is not approved: " + waiverId);
                if (!ExpiryCurrent(waiver[2], DateTimeOffset.UtcNow))
                    throw new InvalidOperationException("waiver has expired: " + waiverId);
                var waiverAxioms = JsonSerializer.Deserialize<string[]>(Convert.ToString(waiver[0]) ?? "[]") ?? Array.Empty<string>();
                if (!unknownAxioms.All(a => waiverAxioms.Contains(a, StringComparer.Ordinal)))
                    throw new InvalidOperationException("waiver record does not cover all unknown axioms: " + waiverId);
            }

            // leanchecker replays the .olean through an independent kernel pass.
            // The upstream `--fresh` flag is not supported by the pinned Lean 4.35
            // build in this project; plain `leanchecker <module>` works here.
            var recheckRun = RunProofProcess(lake, new[] { "env", "leanchecker", module }, project);
            if (recheckRun.ExitCode != 0) throw new InvalidOperationException("independent leanchecker replay failed: " + recheckRun.Stderr);

            var verifiedAt = Now();
            var outputText = string.Join("\n", new[] { "version:\n" + leanVersion, "build stdout:\n" + buildRun.Stdout, "build stderr:\n" + buildRun.Stderr, "axioms stdout:\n" + axiomsRun.Stdout, "axioms stderr:\n" + axiomsRun.Stderr, "recheck stdout:\n" + recheckRun.Stdout, "recheck stderr:\n" + recheckRun.Stderr });
            var stdoutSha = Sha256(axiomsRun.Stdout);
            var stderrSha = Sha256(axiomsRun.Stderr);
            var artifact = new
            {
                proof_id = proofId,
                target_assertion_id = Convert.ToString(proof[0]),
                proof_link = Convert.ToString(proof[1]),
                target_revision_no = targetRevision,
                target_content_sha256 = targetContentHash,
                project = projectName,
                module,
                declaration,
                source_file = sourceRelative.Replace('\\', '/'),
                source_sha256 = actualSourceSha,
                manifest_sha256 = actualManifestSha,
                manifest_canonical_json_sha256 = manifestCanonicalJsonSha,
                toolchain_file = toolchainFileText,
                toolchain = toolchain,
                mathlib_rev = mathlibRev,
                core_only = computedCoreOnly,
                command = expectedCommand,
                checker_kind = "lean",
                checker_path = lake,
                checker_version = leanVersion,
                exit_code = axiomsRun.ExitCode,
                build_exit_code = buildRun.ExitCode,
                recheck_kind = "leanchecker",
                recheck_exit_code = recheckRun.ExitCode,
                axioms = actualAxioms,
                stdout_sha256 = stdoutSha,
                stderr_sha256 = stderrSha,
                output_sha256 = Sha256(outputText),
                verified_at = verifiedAt
            };
            var artifactBytes = JsonSerializer.SerializeToUtf8Bytes(artifact, JsonOptions);
            var casHome = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
            var artifactSha = Convert.ToHexString(SHA256.HashData(artifactBytes)).ToLowerInvariant();
            using var transaction = BeginWrite(connection);
            StoreCasBytes(casHome, artifactBytes);
            InsertArtifactRow(connection, transaction, artifactSha, artifactBytes.LongLength, "proof-verification", "proof:" + proofId);
            V1Exec(connection, transaction, "UPDATE math_proof_v1 SET status='checked', checker_kind='lean', checker_version=@ver, result_json=@result WHERE proof_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@id", proofId); cmd.Parameters.AddWithValue("@ver", leanVersion); cmd.Parameters.AddWithValue("@result", JsonSerializer.Serialize(new { verification_artifact_sha256 = artifactSha })); });
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO math_verification_v1(artifact_sha256,proof_id,target_assertion_id,target_revision_no,target_content_sha256,module,declaration,source_sha256,manifest_sha256,toolchain,mathlib_rev,core_only,command,exit_code,recheck_kind,recheck_exit_code,axioms_json,stdout_sha256,stderr_sha256,verified_at,checker_kind) VALUES(@sha,@proof,@target,@rev,@hash,@module,@decl,@source,@manifest,@toolchain,@mathlib,@core,@command,@exit,@recheck,@recheckExit,@axioms,@stdout,@stderr,@now,'lean')";
                cmd.Parameters.AddWithValue("@sha", artifactSha);
                cmd.Parameters.AddWithValue("@proof", proofId);
                cmd.Parameters.AddWithValue("@target", Convert.ToString(proof[0])!);
                cmd.Parameters.AddWithValue("@rev", (object?)targetRevision ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@hash", (object?)targetContentHash ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@module", module);
                cmd.Parameters.AddWithValue("@decl", declaration);
                cmd.Parameters.AddWithValue("@source", actualSourceSha);
                cmd.Parameters.AddWithValue("@manifest", actualManifestSha);
                cmd.Parameters.AddWithValue("@toolchain", toolchain);
                cmd.Parameters.AddWithValue("@mathlib", (object?)mathlibRev ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@core", computedCoreOnly ? 1 : 0);
                cmd.Parameters.AddWithValue("@command", expectedCommand);
                cmd.Parameters.AddWithValue("@exit", axiomsRun.ExitCode);
                cmd.Parameters.AddWithValue("@recheck", "leanchecker");
                cmd.Parameters.AddWithValue("@recheckExit", recheckRun.ExitCode);
                cmd.Parameters.AddWithValue("@axioms", JsonSerializer.Serialize(actualAxioms));
                cmd.Parameters.AddWithValue("@stdout", stdoutSha);
                cmd.Parameters.AddWithValue("@stderr", stderrSha);
                cmd.Parameters.AddWithValue("@now", verifiedAt);
                cmd.ExecuteNonQuery();
            }
            LogV1Row(connection, transaction, "math_proof_v1", "proof_id", proofId);
            LogV1Row(connection, transaction, "math_verification_v1", "artifact_sha256", artifactSha);
            LogEvent(connection, "math.v1.proof.verified", JsonSerializer.Serialize(new { proof_id = proofId, artifact_sha256 = artifactSha, declaration, module, axioms = actualAxioms, exit_code = axiomsRun.ExitCode, recheck_exit_code = recheckRun.ExitCode }), transaction);
            transaction.Commit();
            WriteJson(new { ok = true, proof_id = proofId, artifact_sha256 = artifactSha, declaration, module, axioms = actualAxioms, exit_code = axiomsRun.ExitCode, recheck_exit_code = recheckRun.ExitCode, source_sha256 = actualSourceSha, manifest_sha256 = actualManifestSha, toolchain });
            return 0;
        }
        finally
        {
            if (File.Exists(checkPath)) { try { File.Delete(checkPath); } catch { } }
        }
    }

    private static (int ExitCode, string Stdout, string Stderr) RunProofProcess(string lake, IReadOnlyList<string> arguments, string workDir)
    {
        if (!lake.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Lean checker must be a direct .exe with ArgumentList, not a shell wrapper: " + lake);
        var psi = new ProcessStartInfo(lake);
        psi.WorkingDirectory = workDir;
        psi.UseShellExecute = false;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        psi.CreateNoWindow = true;
        foreach (var argument in arguments) psi.ArgumentList.Add(argument);
        using var process = Process.Start(psi) ?? throw new InvalidOperationException("failed to start Lean checker: " + lake);
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        var timeoutSeconds = 600;
        if (int.TryParse(Environment.GetEnvironmentVariable("MZF_PROOF_TIMEOUT_SECONDS"), out var configuredTimeout) && configuredTimeout > 0)
            timeoutSeconds = configuredTimeout;
        if (!process.WaitForExit(timeoutSeconds * 1000))
        {
            try { process.Kill(true); } catch { }
            throw new TimeoutException("Lean checker timed out: " + lake + " " + string.Join(" ", arguments));
        }
        if (!stdout.Wait(5000) || !stderr.Wait(5000)) throw new TimeoutException("Lean checker output drain timed out");
        return (process.ExitCode, stdout.Result, stderr.Result);
    }

    private static string[] ParseLeanAxioms(string stdout, string declaration)
    {
        var normalized = (stdout ?? string.Empty).Replace("\r\n", "\n").Replace('\r', '\n');
        if (!normalized.Contains(declaration, StringComparison.Ordinal))
            throw new InvalidDataException("Lean #print axioms output did not contain declaration axioms: " + declaration);
        if (Regex.IsMatch(normalized, Regex.Escape(declaration) + @"[^\n]*does not depend on any axioms", RegexOptions.CultureInvariant))
            return Array.Empty<string>();
        var match = Regex.Match(normalized, @"depends on axioms:\s*\[([^\]]*)\]", RegexOptions.Singleline | RegexOptions.CultureInvariant);
        if (match.Success)
        {
            return match.Groups[1].Value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Select(a => a.Trim('\'', '"')).Where(a => !string.IsNullOrWhiteSpace(a)).ToArray();
        }
        throw new InvalidDataException("Lean #print axioms output did not contain declaration axioms: " + declaration);
    }

    private static string? FindVerificationArtifact(SqliteConnection connection, string proofId, int? revision, string? contentHash)
    {
        var row = QuerySingle(connection,
            "SELECT artifact_sha256 FROM math_verification_v1 WHERE proof_id=@id AND exit_code=0 AND (@rev IS NULL OR target_revision_no=@rev) AND (@hash IS NULL OR target_content_sha256=@hash) ORDER BY verified_at DESC LIMIT 1",
            cmd =>
            {
                cmd.Parameters.AddWithValue("@id", proofId);
                cmd.Parameters.AddWithValue("@rev", (object?)revision ?? DBNull.Value);
                cmd.Parameters.AddWithValue("@hash", (object?)contentHash ?? DBNull.Value);
            });
        if (row is null) return null;
        var sha = Convert.ToString(row[0]) ?? "";
        if (!IsSha256Hex(sha)) return null;
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var file = Path.Combine(home, "cas", sha);
        if (!File.Exists(file)) return null;
        var actual = Sha256FileStreamed(file);
        return string.Equals(actual, sha, StringComparison.OrdinalIgnoreCase) ? sha : null;
    }

    private static string? WaiverIdFromJson(string? waiverJson)
    {
        if (string.IsNullOrWhiteSpace(waiverJson) || waiverJson == "null") return null;
        try
        {
            using var document = JsonDocument.Parse(waiverJson);
            return document.RootElement.ValueKind == JsonValueKind.Object && document.RootElement.TryGetProperty("waiver_id", out var id) && id.ValueKind == JsonValueKind.String
                ? id.GetString()
                : null;
        }
        catch (JsonException) { return null; }
    }
}
