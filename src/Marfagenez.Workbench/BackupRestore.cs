using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static void EnsureLocalNtfs(string dbPath)
    {
        if (!OperatingSystem.IsWindows()) return;
        var full = Path.GetFullPath(dbPath);
        var root = Path.GetPathRoot(full);
        if (string.IsNullOrEmpty(root)) return;
        DriveInfo drive;
        try { drive = new DriveInfo(root); } catch { return; }
        if (drive.DriveType != DriveType.Fixed || !string.Equals(drive.DriveFormat, "NTFS", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("workbench database must live on a local fixed NTFS volume");
        foreach (var variable in new[] { "OneDrive", "OneDriveConsumer", "OneDriveCommercial" })
        {
            var synced = Environment.GetEnvironmentVariable(variable);
            if (!string.IsNullOrWhiteSpace(synced) && full.StartsWith(Path.GetFullPath(synced), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("workbench database must not be inside a OneDrive-synchronized root");
        }
    }

    private static void TestFailpoint(string name)
    {
        if (string.Equals(Environment.GetEnvironmentVariable("MZF_TEST_FAILPOINT"), name, StringComparison.Ordinal))
            System.Diagnostics.Process.GetCurrentProcess().Kill();
    }

    private static int ArtifactAudit(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var cas = Path.Combine(home, "cas");
        var rows = QueryAll(connection, "SELECT sha256,size FROM artifact", null);
        var known = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var missing = new List<string>();
        var mismatched = new List<string>();
        foreach (var row in rows)
        {
            var sha = (string)row[0]!;
            known.Add(sha);
            var file = Path.Combine(cas, sha);
            if (!File.Exists(file)) { missing.Add(sha); continue; }
            var actual = Sha256FileStreamed(file);
            if (!string.Equals(actual, sha, StringComparison.OrdinalIgnoreCase) || new FileInfo(file).Length != Convert.ToInt64(row[1]))
                mismatched.Add(sha);
        }
        var orphans = Directory.Exists(cas)
            ? Directory.GetFiles(cas).Select(Path.GetFileName).Where(name => name is not null && !name.Contains(".tmp-", StringComparison.Ordinal) && !known.Contains(name)).Cast<string>().OrderBy(name => name).ToList()
            : new List<string>();
        var ok = missing.Count == 0 && mismatched.Count == 0;
        WriteJson(new { ok, artifacts = rows.Count, missing_cas_files = missing, hash_or_size_mismatches = mismatched, orphan_cas_files = orphans });
        return ok ? 0 : 1;
    }

    private static int BackupCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: backup <out-dir>");
        var outputDir = Path.GetFullPath(args[0]);
        if (Directory.Exists(outputDir) && Directory.EnumerateFileSystemEntries(outputDir).Any())
            throw new InvalidOperationException("backup target must be absent or empty");
        Directory.CreateDirectory(outputDir);
        var backupDb = Path.Combine(outputDir, "workbench.db");
        using (var cmd = connection.CreateCommand())
        {
            cmd.CommandText = $"VACUUM INTO '{backupDb.Replace("'", "''")}'";
            cmd.ExecuteNonQuery();
        }
        var home = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
        var cas = Path.Combine(home, "cas");
        var dbHash = Sha256FileStreamed(backupDb);
        var createdAt = Now();
        int schemaVersion;
        int artifactCount;
        int casFileCount;
        using (var snapshot = OpenReadOnly(backupDb))
        {
            // Derive the manifest and CAS closure from the same read-only snapshot
            // as the database. Reading event rows from the live connection could
            // describe a later state than the database snapshot being backed up.
            schemaVersion = Convert.ToInt32(QuerySingle(snapshot, "PRAGMA user_version", null)![0]);
            var head = QuerySingle(snapshot, "SELECT seq,hash FROM event ORDER BY seq DESC LIMIT 1", null);
            var artifacts = QueryAll(snapshot, "SELECT sha256,size,kind FROM artifact ORDER BY created_at", null)
                .Select(row => new { sha256 = (string)row[0]!, size = Convert.ToInt64(row[1]), kind = row[2] as string })
                .ToList();
            var casEntries = new List<object>();
            var outCas = Path.Combine(outputDir, "cas");
            foreach (var artifact in artifacts)
            {
                RequireArtifactSha(artifact.sha256);
                var sourceFile = Path.Combine(cas, artifact.sha256);
                if (!File.Exists(sourceFile)) throw new InvalidDataException("artifact missing from live CAS during backup: " + artifact.sha256);
                var actual = Sha256FileStreamed(sourceFile);
                if (!string.Equals(actual, artifact.sha256, StringComparison.OrdinalIgnoreCase) || new FileInfo(sourceFile).Length != artifact.size)
                    throw new InvalidDataException("artifact CAS hash/size mismatch during backup: " + artifact.sha256);
                Directory.CreateDirectory(outCas);
                var backupCasFile = Path.Combine(outCas, artifact.sha256);
                if (File.Exists(backupCasFile)) File.Delete(backupCasFile);
                CopyFileStreamed(sourceFile, backupCasFile);
                casEntries.Add(new { file = artifact.sha256, sha256 = artifact.sha256, size = artifact.size });
            }
            artifactCount = artifacts.Count;
            casFileCount = casEntries.Count;
            var manifest = new
            {
                format = "mzf-backup-v1",
                created_at = createdAt,
                source_db = connection.DataSource,
                schema_version = schemaVersion,
                database_sha256 = dbHash,
                event_head = head is null ? null : new { seq = Convert.ToInt64(head[0]), hash = (string)head[1]! },
                artifacts,
                cas_files = casEntries
            };
            File.WriteAllText(Path.Combine(outputDir, "manifest.json"), JsonSerializer.Serialize(manifest, JsonOptions));
        }
        using (var transaction = BeginWrite(connection))
        {
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO backup_state(singleton,backup_dir,database_sha256,created_at) VALUES(1,@dir,@sha,@now) ON CONFLICT(singleton) DO UPDATE SET backup_dir=excluded.backup_dir, database_sha256=excluded.database_sha256, created_at=excluded.created_at";
                cmd.Parameters.AddWithValue("@dir", outputDir);
                cmd.Parameters.AddWithValue("@sha", dbHash);
                cmd.Parameters.AddWithValue("@now", createdAt);
                cmd.ExecuteNonQuery();
            }
            LogEvent(connection, "backup.created", JsonSerializer.Serialize(new { backup_dir = outputDir, database_sha256 = dbHash }), transaction);
            transaction.Commit();
        }
        WriteJson(new { ok = true, backup = outputDir, database = backupDb, database_sha256 = dbHash, artifacts = artifactCount, cas_files = casFileCount, schema_version = schemaVersion });
        return 0;
    }

    private static int RestoreCommand(List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: restore <backup-dir> --to <target-dir>");
        var source = Path.GetFullPath(args[0]);
        var target = Path.GetFullPath(options.GetValueOrDefault("to") ?? throw new ArgumentException("--to is required"));
        if (Directory.Exists(target) && Directory.EnumerateFileSystemEntries(target).Any())
            throw new InvalidOperationException("restore target must be absent or empty");
        var manifestPath = Path.Combine(source, "manifest.json");
        if (!File.Exists(manifestPath)) throw new FileNotFoundException("backup manifest missing", manifestPath);
        using var manifestDocument = JsonDocument.Parse(File.ReadAllText(manifestPath));
        var root = manifestDocument.RootElement;
        var expectedDbHash = root.GetProperty("database_sha256").GetString() ?? throw new InvalidDataException("manifest database_sha256 missing");
        var backupDb = Path.Combine(source, "workbench.db");
        if (!File.Exists(backupDb)) throw new FileNotFoundException("backup database missing", backupDb);
        var actualDbHash = Sha256FileStreamed(backupDb);
        if (!string.Equals(actualDbHash, expectedDbHash, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("backup database SHA-256 mismatch");
        EnsureLocalNtfs(Path.Combine(target, "workbench.db"));
        Directory.CreateDirectory(target);
        var targetDb = Path.Combine(target, "workbench.db");
        File.Copy(backupDb, targetDb, overwrite: false);
        var sourceCas = Path.Combine(source, "cas");
        var targetCas = Path.Combine(target, "cas");
        var closure = root.GetProperty("cas_files").EnumerateArray().Select(entry => entry.GetProperty("file").GetString() ?? throw new InvalidDataException("manifest cas file name missing")).ToHashSet(StringComparer.OrdinalIgnoreCase);
        Directory.CreateDirectory(targetCas);
        foreach (var name in closure)
        {
            RequireArtifactSha(name);
            var sourceFile = Path.Combine(sourceCas, name);
            if (!File.Exists(sourceFile)) throw new FileNotFoundException("backup CAS file missing: " + name, sourceFile);
            var actual = Sha256FileStreamed(sourceFile);
            if (!string.Equals(actual, name, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("backup CAS file hash mismatch: " + name);
            CopyFileStreamed(sourceFile, Path.Combine(targetCas, name));
        }
        using var connection = OpenReadOnly(targetDb);
        var integrity = QuerySingle(connection, "PRAGMA integrity_check", null);
        if (integrity is null || !string.Equals(Convert.ToString(integrity[0]), "ok", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("restored database failed integrity_check");
        if (QueryAll(connection, "PRAGMA foreign_key_check", null).Count != 0)
            throw new InvalidDataException("restored database failed foreign_key_check");
        if (VerifyEventChain(connection) is not null) throw new InvalidDataException("restored event hash-chain verification failed");
        if (root.TryGetProperty("event_head", out var eventHead) && eventHead.ValueKind == JsonValueKind.Object)
        {
            var expectedSeq = eventHead.GetProperty("seq").GetInt64();
            var expectedHash = eventHead.GetProperty("hash").GetString();
            var actualHead = QuerySingle(connection, "SELECT seq,hash FROM event ORDER BY seq DESC LIMIT 1", null);
            if (actualHead is null || Convert.ToInt64(actualHead[0]) != expectedSeq || !string.Equals((string)actualHead[1]!, expectedHash, StringComparison.Ordinal))
                throw new InvalidDataException("restored event head mismatch");
        }
        var casFiles = Directory.Exists(targetCas) ? Directory.GetFiles(targetCas) : Array.Empty<string>();
        foreach (var file in casFiles)
        {
            var name = Path.GetFileName(file);
            RequireArtifactSha(name);
            var actual = Sha256FileStreamed(file);
            if (!string.Equals(actual, name, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("restored CAS file hash mismatch: " + name);
        }
        var artifacts = QueryAll(connection, "SELECT sha256,size FROM artifact", null);
        foreach (var row in artifacts)
        {
            var sha = (string)row[0]!;
            RequireArtifactSha(sha);
            var file = Path.Combine(targetCas, sha);
            if (!File.Exists(file)) throw new InvalidDataException("restored artifact missing in CAS: " + sha);
            if (new FileInfo(file).Length != Convert.ToInt64(row[1])) throw new InvalidDataException("restored artifact size mismatch: " + sha);
            var actual = Sha256FileStreamed(file);
            if (!string.Equals(actual, sha, StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException("restored artifact hash mismatch: " + sha);
        }
        var schemaVersion = Convert.ToInt32(QuerySingle(connection, "PRAGMA user_version", null)![0]);
        var eventCount = Convert.ToInt32(Scalar(connection, "SELECT COUNT(*) FROM event"));
        WriteJson(new { ok = true, restored_to = target, database_sha256 = actualDbHash, schema_version = schemaVersion, events = eventCount, cas_files = casFiles.Length, artifacts = artifacts.Count });
        return 0;
    }

    private static SqliteConnection OpenReadOnly(string dbPath)
    {
        var builder = new SqliteConnectionStringBuilder { DataSource = dbPath, Mode = SqliteOpenMode.ReadOnly, Cache = SqliteCacheMode.Private };
        var connection = new SqliteConnection(builder.ToString());
        connection.Open();
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "PRAGMA busy_timeout=10000;";
        cmd.ExecuteNonQuery();
        return connection;
    }
}
