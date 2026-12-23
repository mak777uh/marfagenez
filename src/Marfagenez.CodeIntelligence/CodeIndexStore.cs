using Microsoft.Data.Sqlite;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Marfagenez.CodeIntelligence;

public sealed record CodeIndexStatus(
    bool HasActiveGeneration,
    long? GenerationId,
    string? SnapshotId,
    string? CoverageState,
    long FileCount,
    long BytesHashed,
    string? EngineVersion,
    DateTimeOffset? CreatedAtUtc);

public sealed record CodeIndexIntegrityReport(
    string IntegrityCheck,
    int ForeignKeyViolations)
{
    public bool IsValid =>
        string.Equals(IntegrityCheck, "ok", StringComparison.OrdinalIgnoreCase) &&
        ForeignKeyViolations == 0;
}

/// <summary>
/// Owns the rebuildable SQLite code-index projection.
/// This database is intentionally separate from authoritative research SQLite/CAS.
/// </summary>
public sealed class CodeIndexStore
{
    private const int ApplicationId = 1296126534; // ASCII "MARF"
    private const int CurrentSchemaVersion = 3;
    private const string DatabaseFileName = "code-index.sqlite3";

    private readonly string _workspaceRoot;
    private readonly string _workspaceId;
    private readonly string _indexRoot;
    private readonly string _connectionString;
    private readonly bool _readOnly;

    public string DatabasePath { get; }

    public CodeIndexStore(string indexRoot, string workspaceRoot, bool readOnly = false)
    {
        _readOnly = readOnly;
        if (string.IsNullOrWhiteSpace(indexRoot) || !Path.IsPathFullyQualified(indexRoot))
        {
            throw new ArgumentException("An absolute local index-root path is required.", nameof(indexRoot));
        }

        _workspaceRoot = WindowsFileGuard.ValidateWorkspaceRoot(workspaceRoot);
        _workspaceId = WorkspaceScanner.ComputeWorkspaceId(_workspaceRoot);

        var fullIndexRoot = Path.GetFullPath(indexRoot);
        if (IsInsideImmutableArchive(fullIndexRoot))
        {
            throw new ArgumentException("The code-index root cannot be placed inside the immutable marfagenez1 archive.", nameof(indexRoot));
        }

        if (fullIndexRoot.StartsWith("\\\\", StringComparison.Ordinal) ||
            fullIndexRoot.StartsWith("\\\\.\\", StringComparison.Ordinal))
        {
            throw new ArgumentException("UNC and Windows device paths are not accepted as index roots.", nameof(indexRoot));
        }

        if (IsWithin(_workspaceRoot, fullIndexRoot) || IsWithin(fullIndexRoot, _workspaceRoot))
        {
            throw new ArgumentException("The code-index root must be separate from the source workspace.", nameof(indexRoot));
        }

        var driveRoot = Path.GetPathRoot(fullIndexRoot)
            ?? throw new ArgumentException("Index root must be on a local drive.", nameof(indexRoot));
        var drive = new DriveInfo(driveRoot);
        if (drive.DriveType != DriveType.Fixed ||
            !string.Equals(drive.DriveFormat, "NTFS", StringComparison.OrdinalIgnoreCase))
        {
            throw new ArgumentException("The code-index root must be on a fixed local NTFS volume.", nameof(indexRoot));
        }

        if (_readOnly)
        {
            if (!Directory.Exists(fullIndexRoot))
            {
                throw new DirectoryNotFoundException("The read-only code-index root does not exist.");
            }
        }
        else
        {
            Directory.CreateDirectory(fullIndexRoot);
        }

        _indexRoot = WindowsFileGuard.ValidateWorkspaceRoot(fullIndexRoot);

        DatabasePath = Path.Combine(_indexRoot, DatabaseFileName);
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = DatabasePath,
            Mode = _readOnly ? SqliteOpenMode.ReadOnly : SqliteOpenMode.ReadWriteCreate,
            Cache = SqliteCacheMode.Private,
            Pooling = false,
            DefaultTimeout = 5
        }.ToString();

        EnsureDatabaseArtifactsSafe();
        if (_readOnly && !File.Exists(DatabasePath))
        {
            throw new FileNotFoundException("The read-only code-index database does not exist.", DatabasePath);
        }

        InitializeDatabase();
    }

    /// <summary>
    /// Atomically publishes a complete snapshot generation and changes the active pointer.
    /// A failed transaction leaves the previous active generation unchanged.
    /// </summary>
    public CodeIndexStatus PublishSnapshot(SnapshotManifest snapshot, CSharpIndexResult? csharpIndex = null)
    {
        if (_readOnly)
        {
            throw new InvalidOperationException("The read-only code-index store cannot publish generations.");
        }

        ValidateSnapshot(snapshot);
        if (csharpIndex is not null)
        {
            ValidateCSharpIndex(snapshot, csharpIndex);
        }
        EnsureDatabaseArtifactsSafe();

        using var connection = OpenConnection();
        using var transaction = connection.BeginTransaction(deferred: false);

        Execute(
            connection,
            transaction,
            """
            INSERT OR IGNORE INTO repository_snapshots
                (snapshot_id, workspace_id, created_at_utc, coverage_state, engine_version)
            VALUES
                ($snapshot_id, $workspace_id, $created_at_utc, $coverage_state, $engine_version);
            """,
            ("$snapshot_id", snapshot.SnapshotId),
            ("$workspace_id", snapshot.WorkspaceId),
            ("$created_at_utc", FormatTimestamp(snapshot.CapturedAtUtc)),
            ("$coverage_state", snapshot.CoverageState),
            ("$engine_version", snapshot.EngineVersion));

        var storedWorkspaceId = ExecuteScalarString(
            connection,
            transaction,
            "SELECT workspace_id FROM repository_snapshots WHERE snapshot_id = $snapshot_id;",
            ("$snapshot_id", snapshot.SnapshotId));

        if (!string.Equals(storedWorkspaceId, snapshot.WorkspaceId, StringComparison.Ordinal))
        {
            throw new InvalidOperationException("Snapshot id is already bound to another workspace identity.");
        }

        Execute(
            connection,
            transaction,
            """
            INSERT INTO index_generations
                (snapshot_id, schema_version, engine_version, created_at_utc,
                 coverage_state, file_count, bytes_hashed, status)
            VALUES
                ($snapshot_id, $schema_version, $engine_version, $created_at_utc,
                 $coverage_state, $file_count, $bytes_hashed, 'complete');
            """,
            ("$snapshot_id", snapshot.SnapshotId),
            ("$schema_version", snapshot.SchemaVersion),
            ("$engine_version", snapshot.EngineVersion),
            ("$created_at_utc", FormatTimestamp(DateTimeOffset.UtcNow)),
            ("$coverage_state", snapshot.CoverageState),
            ("$file_count", snapshot.FileCount),
            ("$bytes_hashed", snapshot.BytesHashed));

        var generationId = ExecuteScalarInt64(
            connection,
            transaction,
            "SELECT last_insert_rowid();");

        InsertFiles(connection, transaction, generationId, snapshot.Files);
        InsertExclusions(connection, transaction, generationId, snapshot.ExcludedPaths);
        InsertWarnings(connection, transaction, generationId, snapshot.Warnings);
        if (csharpIndex is not null)
        {
            InsertCSharpIndex(connection, transaction, generationId, csharpIndex);
        }

        Execute(
            connection,
            transaction,
            """
            INSERT INTO active_generation (singleton, generation_id)
            VALUES (1, $generation_id)
            ON CONFLICT(singleton) DO UPDATE SET generation_id = excluded.generation_id;
            """,
            ("$generation_id", generationId));

        transaction.Commit();
        return GetStatus();
    }

    public CodeIndexStatus GetStatus()
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT g.generation_id, g.snapshot_id, g.coverage_state, g.file_count,
                   g.bytes_hashed, g.engine_version, g.created_at_utc
            FROM active_generation AS a
            JOIN index_generations AS g ON g.generation_id = a.generation_id
            WHERE a.singleton = 1 AND g.status = 'complete';
            """;

        using var reader = command.ExecuteReader();
        if (!reader.Read())
        {
            return new CodeIndexStatus(false, null, null, null, 0, 0, null, null);
        }

        return new CodeIndexStatus(
            true,
            reader.GetInt64(0),
            reader.GetString(1),
            reader.GetString(2),
            reader.GetInt64(3),
            reader.GetInt64(4),
            reader.GetString(5),
            DateTimeOffset.ParseExact(reader.GetString(6), "O", CultureInfo.InvariantCulture, DateTimeStyles.None));
    }

    public IReadOnlyList<FileSnapshot> SearchFiles(string? contains, string? language, int limit = 50)
    {
        if (limit is < 1 or > 200)
        {
            throw new ArgumentOutOfRangeException(nameof(limit), "File query limit must be between 1 and 200.");
        }

        if (contains is { Length: > 256 } || language is { Length: > 64 })
        {
            throw new ArgumentException("File query filters exceed their bounded length.");
        }

        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT f.relative_path, f.language, f.size_bytes, f.sha256
            FROM files AS f
            JOIN active_generation AS a ON a.generation_id = f.generation_id
            WHERE a.singleton = 1
              AND ($contains IS NULL OR instr(lower(f.relative_path), lower($contains)) > 0)
              AND ($language IS NULL OR lower(f.language) = lower($language))
            ORDER BY f.relative_path COLLATE NOCASE, f.relative_path
            LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$contains", (object?)contains ?? DBNull.Value);
        command.Parameters.AddWithValue("$language", (object?)language ?? DBNull.Value);
        command.Parameters.AddWithValue("$limit", limit);

        using var reader = command.ExecuteReader();
        var result = new List<FileSnapshot>();
        while (reader.Read())
        {
            result.Add(new FileSnapshot(
                reader.GetString(0),
                reader.GetString(1),
                reader.GetInt64(2),
                reader.GetString(3)));
        }

        return result;
    }

    public IReadOnlyList<SymbolDefinition> SearchSymbols(string? contains, string? kind, int limit = 50)
    {
        if (limit is < 1 or > 200)
        {
            throw new ArgumentOutOfRangeException(nameof(limit), "Symbol query limit must be between 1 and 200.");
        }

        if (contains is { Length: > 512 } || kind is { Length: > 64 })
        {
            throw new ArgumentException("Symbol query filters exceed their bounded length.");
        }

        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT s.symbol_id, s.project_root, s.relative_path, s.name, s.qualified_name, s.kind,
                   s.signature, s.documentation_id, s.byte_start, s.byte_end,
                   s.line_start, s.line_end, s.language
            FROM symbol_definitions AS s
            JOIN active_generation AS a ON a.generation_id = s.generation_id
            WHERE a.singleton = 1
              AND ($contains IS NULL OR
                   instr(lower(s.name), lower($contains)) > 0 OR
                   instr(lower(s.qualified_name), lower($contains)) > 0)
              AND ($kind IS NULL OR lower(s.kind) = lower($kind))
            ORDER BY s.qualified_name COLLATE NOCASE, s.relative_path COLLATE NOCASE, s.byte_start
            LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$contains", (object?)contains ?? DBNull.Value);
        command.Parameters.AddWithValue("$kind", (object?)kind ?? DBNull.Value);
        command.Parameters.AddWithValue("$limit", limit);

        using var reader = command.ExecuteReader();
        var result = new List<SymbolDefinition>();
        while (reader.Read())
        {
            result.Add(new SymbolDefinition(
                reader.GetString(0),
                reader.GetString(1),
                reader.GetString(2),
                reader.GetString(3),
                reader.GetString(4),
                reader.GetString(5),
                reader.GetString(6),
                reader.IsDBNull(7) ? null : reader.GetString(7),
                reader.GetInt32(8),
                reader.GetInt32(9),
                reader.GetInt32(10),
                reader.GetInt32(11),
                reader.GetString(12)));
        }

        return result;
    }

    public IReadOnlyList<RelationQueryResult> SearchIncomingRelations(
        string qualifiedName,
        string relationKind,
        int limit = 100)
    {
        if (string.IsNullOrWhiteSpace(qualifiedName) || qualifiedName.Length > 512)
        {
            throw new ArgumentException("A bounded symbol name is required.", nameof(qualifiedName));
        }

        if (relationKind is not ("CALLS" or "REFERENCES"))
        {
            throw new ArgumentException("Unsupported relation kind.", nameof(relationKind));
        }

        if (limit is < 1 or > 200)
        {
            throw new ArgumentOutOfRangeException(nameof(limit), "Relation query limit must be between 1 and 200.");
        }

        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT DISTINCT r.source_symbol_id, r.target_symbol_id, r.relation_kind,
                   r.resolution_state, r.resolver_id, r.project_root, r.evidence_relative_path,
                   r.byte_start, r.byte_end, r.line_start, r.line_end, r.target_display,
                   source.project_root, source.qualified_name, target.project_root, target.qualified_name
            FROM code_relations AS r
            JOIN active_generation AS a ON a.generation_id = r.generation_id
            LEFT JOIN symbol_definitions AS source
              ON source.generation_id = r.generation_id
             AND source.symbol_id = r.source_symbol_id
            LEFT JOIN symbol_definitions AS target
              ON target.generation_id = r.generation_id
             AND target.symbol_id = r.target_symbol_id
            WHERE a.singleton = 1
              AND r.relation_kind = $relation_kind
              AND (lower(target.qualified_name) = lower($qualified_name)
                   OR lower(target.name) = lower($qualified_name))
            ORDER BY r.evidence_relative_path COLLATE NOCASE, r.byte_start
            LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$relation_kind", relationKind);
        command.Parameters.AddWithValue("$qualified_name", qualifiedName);
        command.Parameters.AddWithValue("$limit", limit);

        using var reader = command.ExecuteReader();
        var result = new List<RelationQueryResult>();
        while (reader.Read())
        {
            var relation = new CodeRelation(
                reader.IsDBNull(0) ? null : reader.GetString(0),
                reader.IsDBNull(1) ? null : reader.GetString(1),
                reader.GetString(2),
                reader.GetString(3),
                reader.GetString(4),
                reader.GetString(5),
                reader.GetString(6),
                reader.GetInt32(7),
                reader.GetInt32(8),
                reader.GetInt32(9),
                reader.GetInt32(10),
                reader.GetString(11));

            result.Add(new RelationQueryResult(
                relation,
                reader.IsDBNull(12) ? null : reader.GetString(12),
                reader.IsDBNull(13) ? null : reader.GetString(13),
                reader.IsDBNull(14) ? null : reader.GetString(14),
                reader.IsDBNull(15) ? null : reader.GetString(15)));
        }

        return result;
    }

    public IReadOnlyList<ParserCoverage> GetParserCoverage(long generationId)
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT language, parser_id, semantic_context_state, files_seen, files_parsed, files_failed,
                   syntax_diagnostics, symbols_extracted, calls_resolved,
                   calls_ambiguous, calls_unresolved, coverage_state, diagnostics_digest
            FROM parser_coverage
            WHERE generation_id = $generation_id
            ORDER BY language, parser_id;
            """;
        command.Parameters.AddWithValue("$generation_id", generationId);

        using var reader = command.ExecuteReader();
        var result = new List<ParserCoverage>();
        while (reader.Read())
        {
            result.Add(new ParserCoverage(
                reader.GetString(0),
                reader.GetString(1),
                reader.GetString(2),
                reader.GetInt64(3),
                reader.GetInt64(4),
                reader.GetInt64(5),
                reader.GetInt64(6),
                reader.GetInt64(7),
                reader.GetInt64(8),
                reader.GetInt64(9),
                reader.GetInt64(10),
                reader.GetString(11),
                reader.GetString(12)));
        }

        return result;
    }

    public IReadOnlyList<FileSnapshot> GetFiles(long generationId)
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT relative_path, language, size_bytes, sha256
            FROM files
            WHERE generation_id = $generation_id
            ORDER BY relative_path COLLATE NOCASE, relative_path;
            """;
        command.Parameters.AddWithValue("$generation_id", generationId);

        using var reader = command.ExecuteReader();
        var result = new List<FileSnapshot>();
        while (reader.Read())
        {
            result.Add(new FileSnapshot(
                reader.GetString(0),
                reader.GetString(1),
                reader.GetInt64(2),
                reader.GetString(3)));
        }

        return result;
    }

    public IReadOnlyList<ExcludedPath> GetExcludedPaths(long generationId)
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT relative_path, reason
            FROM excluded_paths
            WHERE generation_id = $generation_id
            ORDER BY relative_path COLLATE NOCASE, relative_path;
            """;
        command.Parameters.AddWithValue("$generation_id", generationId);

        using var reader = command.ExecuteReader();
        var result = new List<ExcludedPath>();
        while (reader.Read())
        {
            result.Add(new ExcludedPath(reader.GetString(0), reader.GetString(1)));
        }

        return result;
    }

    public IReadOnlyList<ScanWarning> GetWarnings(long generationId)
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT relative_path, code
            FROM scan_warnings
            WHERE generation_id = $generation_id
            ORDER BY relative_path COLLATE NOCASE, relative_path, code;
            """;
        command.Parameters.AddWithValue("$generation_id", generationId);

        using var reader = command.ExecuteReader();
        var result = new List<ScanWarning>();
        while (reader.Read())
        {
            result.Add(new ScanWarning(reader.GetString(0), reader.GetString(1)));
        }

        return result;
    }

    public long GetGenerationCount()
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT COUNT(*) FROM index_generations;";
        return Convert.ToInt64(command.ExecuteScalar(), CultureInfo.InvariantCulture);
    }

    public string GetJournalMode()
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "PRAGMA journal_mode;";
        return Convert.ToString(command.ExecuteScalar(), CultureInfo.InvariantCulture) ?? string.Empty;
    }

    public int GetSchemaVersion()
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();
        using var command = connection.CreateCommand();
        command.CommandText = "PRAGMA user_version;";
        return Convert.ToInt32(command.ExecuteScalar(), CultureInfo.InvariantCulture);
    }

    public CodeIndexIntegrityReport VerifyIntegrity()
    {
        EnsureDatabaseArtifactsSafe();
        using var connection = OpenConnection();

        string integrity;
        using (var command = connection.CreateCommand())
        {
            command.CommandText = "PRAGMA integrity_check;";
            integrity = Convert.ToString(command.ExecuteScalar(), CultureInfo.InvariantCulture) ?? "no_result";
        }

        var foreignKeyViolations = 0;
        using (var command = connection.CreateCommand())
        {
            command.CommandText = "PRAGMA foreign_key_check;";
            using var reader = command.ExecuteReader();
            while (reader.Read())
            {
                foreignKeyViolations++;
            }
        }

        return new CodeIndexIntegrityReport(integrity, foreignKeyViolations);
    }

    private void InitializeDatabase()
    {
        using var connection = CreateConnection();
        connection.Open();

        var applicationId = ExecuteScalarInt64(connection, null, "PRAGMA application_id;");
        var schemaVersion = ExecuteScalarInt64(connection, null, "PRAGMA user_version;");

        if (applicationId != 0 && applicationId != ApplicationId)
        {
            throw new InvalidOperationException("The SQLite file belongs to another application.");
        }

        if (schemaVersion > 0 && applicationId != ApplicationId)
        {
            throw new InvalidOperationException("A versioned code-index database has an unexpected application id.");
        }

        if (schemaVersion > CurrentSchemaVersion)
        {
            throw new InvalidOperationException("The code-index schema is newer than this engine supports.");
        }

        if (schemaVersion == 0 && HasUserTables(connection))
        {
            throw new InvalidOperationException("Refusing to initialize an unversioned SQLite database that already contains user tables.");
        }

        if (_readOnly)
        {
            if (applicationId != ApplicationId || schemaVersion != CurrentSchemaVersion || !HasRequiredSchema(connection))
            {
                throw new InvalidOperationException("Read-only MCP requires a complete current code-index schema.");
            }

            ConfigureReadOnlyConnection(connection);
            return;
        }

        ConfigureConnection(connection);

        if (schemaVersion == CurrentSchemaVersion && applicationId == ApplicationId)
        {
            if (!HasRequiredSchema(connection))
            {
                throw new InvalidOperationException("The code-index database is missing required schema tables.");
            }

            return;
        }

        if (schemaVersion is not (0 or 1 or 2))
        {
            throw new InvalidOperationException("No migration path exists for this code-index schema version.");
        }

        using var transaction = connection.BeginTransaction(deferred: false);
        if (schemaVersion == 0)
        {
            var schemaStatements = new[]
        {
            """
            CREATE TABLE IF NOT EXISTS repository_snapshots (
                snapshot_id TEXT PRIMARY KEY NOT NULL CHECK(length(snapshot_id) = 64),
                workspace_id TEXT NOT NULL CHECK(length(workspace_id) = 64),
                created_at_utc TEXT NOT NULL,
                coverage_state TEXT NOT NULL CHECK(coverage_state IN ('NO_GAPS_REPORTED', 'PARTIAL', 'UNKNOWN')),
                engine_version TEXT NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS index_generations (
                generation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id TEXT NOT NULL REFERENCES repository_snapshots(snapshot_id),
                schema_version INTEGER NOT NULL,
                engine_version TEXT NOT NULL,
                created_at_utc TEXT NOT NULL,
                coverage_state TEXT NOT NULL CHECK(coverage_state IN ('NO_GAPS_REPORTED', 'PARTIAL', 'UNKNOWN')),
                file_count INTEGER NOT NULL CHECK(file_count >= 0),
                bytes_hashed INTEGER NOT NULL CHECK(bytes_hashed >= 0),
                status TEXT NOT NULL CHECK(status = 'complete')
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS active_generation (
                singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS files (
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                relative_path TEXT NOT NULL,
                language TEXT NOT NULL,
                size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0),
                sha256 TEXT NOT NULL CHECK(length(sha256) = 64),
                PRIMARY KEY(generation_id, relative_path)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS excluded_paths (
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                relative_path TEXT NOT NULL,
                reason TEXT NOT NULL,
                PRIMARY KEY(generation_id, relative_path)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS scan_warnings (
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                relative_path TEXT NOT NULL,
                code TEXT NOT NULL,
                PRIMARY KEY(generation_id, relative_path, code)
            );
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_files_language
                ON files(generation_id, language);
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_files_sha256
                ON files(generation_id, sha256);
            """
        };

            foreach (var statement in schemaStatements)
            {
                Execute(connection, transaction, statement);
            }
        }

        var semanticSchemaStatements = new[]
        {
            """
            CREATE TABLE IF NOT EXISTS symbol_definitions (
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                symbol_id TEXT NOT NULL CHECK(length(symbol_id) = 64),
                project_root TEXT NOT NULL DEFAULT '.',
                relative_path TEXT NOT NULL,
                name TEXT NOT NULL,
                qualified_name TEXT NOT NULL,
                kind TEXT NOT NULL,
                signature TEXT NOT NULL,
                documentation_id TEXT,
                byte_start INTEGER NOT NULL CHECK(byte_start >= 0),
                byte_end INTEGER NOT NULL CHECK(byte_end >= byte_start),
                line_start INTEGER NOT NULL CHECK(line_start >= 1),
                line_end INTEGER NOT NULL CHECK(line_end >= line_start),
                language TEXT NOT NULL,
                PRIMARY KEY(generation_id, symbol_id, relative_path, byte_start)
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS code_relations (
                relation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                source_symbol_id TEXT,
                target_symbol_id TEXT,
                relation_kind TEXT NOT NULL CHECK(relation_kind IN ('CALLS', 'REFERENCES')),
                resolution_state TEXT NOT NULL,
                resolver_id TEXT NOT NULL,
                project_root TEXT NOT NULL DEFAULT '.',
                evidence_relative_path TEXT NOT NULL,
                byte_start INTEGER NOT NULL CHECK(byte_start >= 0),
                byte_end INTEGER NOT NULL CHECK(byte_end >= byte_start),
                line_start INTEGER NOT NULL CHECK(line_start >= 1),
                line_end INTEGER NOT NULL CHECK(line_end >= line_start),
                target_display TEXT NOT NULL
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS parser_coverage (
                generation_id INTEGER NOT NULL REFERENCES index_generations(generation_id) ON DELETE CASCADE,
                language TEXT NOT NULL,
                parser_id TEXT NOT NULL,
                semantic_context_state TEXT NOT NULL DEFAULT 'PROJECT_CONFIGURATION_NOT_EVALUATED',
                files_seen INTEGER NOT NULL CHECK(files_seen >= 0),
                files_parsed INTEGER NOT NULL CHECK(files_parsed >= 0),
                files_failed INTEGER NOT NULL CHECK(files_failed >= 0),
                syntax_diagnostics INTEGER NOT NULL CHECK(syntax_diagnostics >= 0),
                symbols_extracted INTEGER NOT NULL CHECK(symbols_extracted >= 0),
                calls_resolved INTEGER NOT NULL CHECK(calls_resolved >= 0),
                calls_ambiguous INTEGER NOT NULL CHECK(calls_ambiguous >= 0),
                calls_unresolved INTEGER NOT NULL CHECK(calls_unresolved >= 0),
                coverage_state TEXT NOT NULL CHECK(coverage_state IN ('NO_GAPS_REPORTED', 'PARTIAL', 'UNKNOWN')),
                diagnostics_digest TEXT NOT NULL CHECK(length(diagnostics_digest) = 64),
                PRIMARY KEY(generation_id, language, parser_id)
            );
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_symbols_name
                ON symbol_definitions(generation_id, name COLLATE NOCASE);
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_symbols_qualified_name
                ON symbol_definitions(generation_id, qualified_name COLLATE NOCASE);
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_relations_target
                ON code_relations(generation_id, target_symbol_id, relation_kind);
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_relations_source
                ON code_relations(generation_id, source_symbol_id, relation_kind);
            """
        };

        foreach (var statement in semanticSchemaStatements)
        {
            Execute(connection, transaction, statement);
        }

        if (schemaVersion == 2)
        {
            Execute(connection, transaction,
                "ALTER TABLE symbol_definitions ADD COLUMN project_root TEXT NOT NULL DEFAULT '.';");
            Execute(connection, transaction,
                "ALTER TABLE code_relations ADD COLUMN project_root TEXT NOT NULL DEFAULT '.';");
            Execute(connection, transaction,
                "ALTER TABLE parser_coverage ADD COLUMN semantic_context_state TEXT NOT NULL DEFAULT 'PROJECT_CONFIGURATION_NOT_EVALUATED';");
        }

        Execute(connection, transaction, $"PRAGMA application_id = {ApplicationId};");
        Execute(connection, transaction, $"PRAGMA user_version = {CurrentSchemaVersion};");
        transaction.Commit();
    }

    private SqliteConnection OpenConnection()
    {
        EnsureDatabaseArtifactsSafe();
        var connection = CreateConnection();
        connection.Open();

        try
        {
            if (_readOnly)
            {
                ConfigureReadOnlyConnection(connection);
            }
            else
            {
                ConfigureConnection(connection);
            }

            ValidateWorkspaceBinding(connection);
            return connection;
        }
        catch
        {
            connection.Dispose();
            throw;
        }
    }

    private SqliteConnection CreateConnection() => new(_connectionString);

    private static void ConfigureConnection(SqliteConnection connection)
    {
        Execute(connection, null, "PRAGMA foreign_keys = ON;");
        Execute(connection, null, "PRAGMA trusted_schema = OFF;");
        Execute(connection, null, "PRAGMA recursive_triggers = OFF;");
        Execute(connection, null, "PRAGMA busy_timeout = 5000;");
        Execute(connection, null, "PRAGMA synchronous = FULL;");

        var journalMode = ExecuteScalarString(connection, null, "PRAGMA journal_mode = WAL;");
        if (!string.Equals(journalMode, "wal", StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException($"SQLite WAL mode could not be enabled (reported: {journalMode}).");
        }
    }

    private static void ConfigureReadOnlyConnection(SqliteConnection connection)
    {
        Execute(connection, null, "PRAGMA foreign_keys = ON;");
        Execute(connection, null, "PRAGMA trusted_schema = OFF;");
        Execute(connection, null, "PRAGMA recursive_triggers = OFF;");
        Execute(connection, null, "PRAGMA busy_timeout = 5000;");
        Execute(connection, null, "PRAGMA query_only = ON;");
    }

    private void ValidateWorkspaceBinding(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT COUNT(*)
            FROM repository_snapshots
            WHERE workspace_id <> $workspace_id;
            """;
        command.Parameters.AddWithValue("$workspace_id", _workspaceId);
        var foreignWorkspaceSnapshots = Convert.ToInt64(command.ExecuteScalar(), CultureInfo.InvariantCulture);
        if (foreignWorkspaceSnapshots != 0)
        {
            throw new InvalidOperationException("The selected code-index database contains snapshots from another workspace.");
        }
    }

    private void EnsureDatabaseArtifactsSafe()
    {
        foreach (var path in new[] { DatabasePath, DatabasePath + "-wal", DatabasePath + "-shm", DatabasePath + "-journal" })
        {
            if (!WindowsFileGuard.IsRegularFileOrAbsent(path, _indexRoot, out _, out var reason))
            {
                throw new IOException($"SQLite index artifact is outside the safe index root ({reason}).");
            }
        }
    }

    private void ValidateSnapshot(SnapshotManifest snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        if (snapshot.SchemaVersion != 1)
        {
            throw new ArgumentException("Unsupported snapshot manifest schema.", nameof(snapshot));
        }

        var expectedWorkspaceId = WorkspaceScanner.ComputeWorkspaceId(_workspaceRoot);
        if (!string.Equals(snapshot.WorkspaceId, expectedWorkspaceId, StringComparison.Ordinal))
        {
            throw new ArgumentException("Snapshot workspace identity does not match the assigned workspace.", nameof(snapshot));
        }

        if (!IsSha256(snapshot.SnapshotId) || !IsSha256(snapshot.WorkspaceId))
        {
            throw new ArgumentException("Snapshot and workspace identities must be lowercase SHA-256 values.", nameof(snapshot));
        }

        if (string.IsNullOrWhiteSpace(snapshot.EngineVersion))
        {
            throw new ArgumentException("Snapshot engine version is missing.", nameof(snapshot));
        }

        if (snapshot.Files is null || snapshot.ExcludedPaths is null || snapshot.Warnings is null)
        {
            throw new ArgumentException("Snapshot collections cannot be null.", nameof(snapshot));
        }

        long bytesHashed = 0;
        var filePaths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var file in snapshot.Files)
        {
            ValidateRelativePath(file.RelativePath, allowWorkspaceRoot: false);
            if (!filePaths.Add(file.RelativePath))
            {
                throw new ArgumentException($"Duplicate file path in snapshot: {file.RelativePath}", nameof(snapshot));
            }

            if (file.SizeBytes < 0 || !IsSha256(file.Sha256) || string.IsNullOrWhiteSpace(file.Language))
            {
                throw new ArgumentException($"Invalid file record: {file.RelativePath}", nameof(snapshot));
            }

            bytesHashed = checked(bytesHashed + file.SizeBytes);
        }

        var excludedPaths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var excluded in snapshot.ExcludedPaths)
        {
            ValidateRelativePath(excluded.RelativePath, allowWorkspaceRoot: false);
            if (!excludedPaths.Add(excluded.RelativePath) || string.IsNullOrWhiteSpace(excluded.Reason))
            {
                throw new ArgumentException($"Invalid or duplicate exclusion: {excluded.RelativePath}", nameof(snapshot));
            }
        }

        foreach (var warning in snapshot.Warnings)
        {
            ValidateRelativePath(warning.RelativePath, allowWorkspaceRoot: true);
            if (string.IsNullOrWhiteSpace(warning.Code))
            {
                throw new ArgumentException("Scan warning code cannot be empty.", nameof(snapshot));
            }
        }

        foreach (var file in snapshot.Files)
        {
            if (snapshot.ExcludedPaths.Any(excluded =>
                    string.Equals(file.RelativePath, excluded.RelativePath, StringComparison.OrdinalIgnoreCase) ||
                    file.RelativePath.StartsWith(excluded.RelativePath + "/", StringComparison.OrdinalIgnoreCase)))
            {
                throw new ArgumentException($"File is covered by an excluded path: {file.RelativePath}", nameof(snapshot));
            }
        }

        var expectedCoverage = snapshot.Warnings.Count > 0
            ? "UNKNOWN"
            : snapshot.ExcludedPaths.Count > 0
                ? "PARTIAL"
                : "NO_GAPS_REPORTED";

        if (snapshot.FileCount != snapshot.Files.Count ||
            snapshot.BytesHashed != bytesHashed ||
            !string.Equals(snapshot.CoverageState, expectedCoverage, StringComparison.Ordinal))
        {
            throw new ArgumentException("Snapshot summary fields do not match its file and coverage records.", nameof(snapshot));
        }

        var expectedSnapshotId = WorkspaceScanner.ComputeSnapshotId(
            snapshot.WorkspaceId,
            snapshot.Files,
            snapshot.ExcludedPaths,
            snapshot.Warnings);

        if (!string.Equals(snapshot.SnapshotId, expectedSnapshotId, StringComparison.Ordinal))
        {
            throw new ArgumentException("Snapshot content digest does not match the supplied records.", nameof(snapshot));
        }
    }

    private static void ValidateRelativePath(string path, bool allowWorkspaceRoot)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            throw new ArgumentException("Relative path is empty.");
        }

        if (allowWorkspaceRoot && path == ".")
        {
            return;
        }

        if (path == "." ||
            path.StartsWith("/", StringComparison.Ordinal) ||
            path.Contains('\\') ||
            path.Contains(':') ||
            path.Contains('\0') ||
            Path.IsPathRooted(path) ||
            path.Split('/').Any(segment => segment is "" or "." or ".."))
        {
            throw new ArgumentException($"Unsafe repository-relative path: {path}");
        }
    }

    private static bool IsSha256(string? value) =>
        value is not null &&
        Regex.IsMatch(value, "^[0-9a-f]{64}$", RegexOptions.CultureInvariant);

    private static bool IsWithinProjectRoot(string relativePath, string projectRoot) =>
        projectRoot == "." ||
        string.Equals(relativePath, projectRoot, StringComparison.OrdinalIgnoreCase) ||
        relativePath.StartsWith(projectRoot + "/", StringComparison.OrdinalIgnoreCase);

    private static string FormatTimestamp(DateTimeOffset value) =>
        value.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture);

    private static bool IsWithin(string root, string candidate)
    {
        var relative = Path.GetRelativePath(root, candidate);
        return !Path.IsPathRooted(relative) &&
               (relative == "." ||
                (relative != ".." &&
                 !relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal)));
    }

    private static bool IsInsideImmutableArchive(string path)
    {
        DirectoryInfo? current = new(Path.GetFullPath(path));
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

    private static bool HasUserTables(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText =
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%';";
        return Convert.ToInt64(command.ExecuteScalar(), CultureInfo.InvariantCulture) > 0;
    }

    private static bool HasRequiredSchema(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText =
            """
            SELECT COUNT(*)
            FROM sqlite_master
            WHERE type = 'table'
              AND name IN (
                  'repository_snapshots',
                  'index_generations',
                  'active_generation',
                  'files',
                  'excluded_paths',
                  'scan_warnings',
                  'symbol_definitions',
                  'code_relations',
                  'parser_coverage'
              );
            """;
        return Convert.ToInt64(command.ExecuteScalar(), CultureInfo.InvariantCulture) == 9 &&
               HasColumn(connection, "symbol_definitions", "project_root") &&
               HasColumn(connection, "code_relations", "project_root") &&
               HasColumn(connection, "parser_coverage", "semantic_context_state");
    }

    private static bool HasColumn(SqliteConnection connection, string tableName, string columnName)
    {
        using var command = connection.CreateCommand();
        command.CommandText = $"PRAGMA table_info({tableName});";
        using var reader = command.ExecuteReader();
        while (reader.Read())
        {
            if (string.Equals(reader.GetString(1), columnName, StringComparison.Ordinal))
            {
                return true;
            }
        }

        return false;
    }

    private static void InsertFiles(
        SqliteConnection connection,
        SqliteTransaction transaction,
        long generationId,
        IReadOnlyList<FileSnapshot> files)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText =
            """
            INSERT INTO files (generation_id, relative_path, language, size_bytes, sha256)
            VALUES ($generation_id, $relative_path, $language, $size_bytes, $sha256);
            """;

        var generationParameter = command.Parameters.Add("$generation_id", SqliteType.Integer);
        var pathParameter = command.Parameters.Add("$relative_path", SqliteType.Text);
        var languageParameter = command.Parameters.Add("$language", SqliteType.Text);
        var sizeParameter = command.Parameters.Add("$size_bytes", SqliteType.Integer);
        var hashParameter = command.Parameters.Add("$sha256", SqliteType.Text);

        foreach (var file in files)
        {
            generationParameter.Value = generationId;
            pathParameter.Value = file.RelativePath;
            languageParameter.Value = file.Language;
            sizeParameter.Value = file.SizeBytes;
            hashParameter.Value = file.Sha256;
            command.ExecuteNonQuery();
        }
    }

    private static void InsertExclusions(
        SqliteConnection connection,
        SqliteTransaction transaction,
        long generationId,
        IReadOnlyList<ExcludedPath> exclusions)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText =
            """
            INSERT INTO excluded_paths (generation_id, relative_path, reason)
            VALUES ($generation_id, $relative_path, $reason);
            """;

        var generationParameter = command.Parameters.Add("$generation_id", SqliteType.Integer);
        var pathParameter = command.Parameters.Add("$relative_path", SqliteType.Text);
        var reasonParameter = command.Parameters.Add("$reason", SqliteType.Text);

        foreach (var exclusion in exclusions)
        {
            generationParameter.Value = generationId;
            pathParameter.Value = exclusion.RelativePath;
            reasonParameter.Value = exclusion.Reason;
            command.ExecuteNonQuery();
        }
    }

    private static void InsertWarnings(
        SqliteConnection connection,
        SqliteTransaction transaction,
        long generationId,
        IReadOnlyList<ScanWarning> warnings)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText =
            """
            INSERT INTO scan_warnings (generation_id, relative_path, code)
            VALUES ($generation_id, $relative_path, $code);
            """;

        var generationParameter = command.Parameters.Add("$generation_id", SqliteType.Integer);
        var pathParameter = command.Parameters.Add("$relative_path", SqliteType.Text);
        var codeParameter = command.Parameters.Add("$code", SqliteType.Text);

        foreach (var warning in warnings)
        {
            generationParameter.Value = generationId;
            pathParameter.Value = warning.RelativePath;
            codeParameter.Value = warning.Code;
            command.ExecuteNonQuery();
        }
    }

    private void ValidateCSharpIndex(SnapshotManifest snapshot, CSharpIndexResult index)
    {
        var coverage = index.Coverage;
        if (coverage.Language != "csharp" ||
            coverage.ParserId != "roslyn-csharp-5.13.0" ||
            coverage.SemanticContextState is not ("PROJECT_CONFIGURATION_NOT_EVALUATED" or "PROJECT_BOUNDARY_AMBIGUOUS" or "RUNTIME_REFERENCES_ONLY") ||
            !IsSha256(coverage.DiagnosticsDigest))
        {
            throw new ArgumentException("C# parser coverage metadata is invalid.", nameof(index));
        }

        var sourceFiles = snapshot.Files
            .Where(file => file.Language == "csharp")
            .ToDictionary(file => file.RelativePath, StringComparer.OrdinalIgnoreCase);

        if (coverage.FilesSeen != sourceFiles.Count ||
            coverage.FilesParsed + coverage.FilesFailed != coverage.FilesSeen ||
            coverage.SymbolsExtracted != index.Symbols.Count ||
            index.Symbols.Any(symbol => symbol.Language != "csharp"))
        {
            throw new ArgumentException("C# parser coverage does not match the source snapshot.", nameof(index));
        }

        var expectedCoverage = coverage.FilesFailed > 0
            ? "UNKNOWN"
            : coverage.SyntaxDiagnostics > 0
                ? "PARTIAL"
                : "NO_GAPS_REPORTED";
        if (coverage.CoverageState != expectedCoverage)
        {
            throw new ArgumentException("C# parser coverage state contradicts its diagnostics.", nameof(index));
        }

        var symbolProjectRoots = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var symbol in index.Symbols)
        {
            ValidateRelativePath(symbol.ProjectRoot, allowWorkspaceRoot: true);
            ValidateRelativePath(symbol.RelativePath, allowWorkspaceRoot: false);
            if (!IsWithinProjectRoot(symbol.RelativePath, symbol.ProjectRoot) ||
                !sourceFiles.TryGetValue(symbol.RelativePath, out var file) ||
                !IsSha256(symbol.SymbolId) ||
                string.IsNullOrWhiteSpace(symbol.Name) ||
                string.IsNullOrWhiteSpace(symbol.QualifiedName) ||
                string.IsNullOrWhiteSpace(symbol.Kind) ||
                string.IsNullOrWhiteSpace(symbol.Signature) ||
                symbol.ByteStart < 0 ||
                symbol.ByteEnd < symbol.ByteStart ||
                symbol.ByteEnd > file.SizeBytes ||
                symbol.LineStart < 1 ||
                symbol.LineEnd < symbol.LineStart)
            {
                throw new ArgumentException($"Invalid C# symbol definition: {symbol.RelativePath}", nameof(index));
            }

            if (symbolProjectRoots.TryGetValue(symbol.SymbolId, out var existingProjectRoot) &&
                !string.Equals(existingProjectRoot, symbol.ProjectRoot, StringComparison.OrdinalIgnoreCase))
            {
                throw new ArgumentException("A symbol id is reused across project boundaries.", nameof(index));
            }

            symbolProjectRoots[symbol.SymbolId] = symbol.ProjectRoot;
        }

        foreach (var relation in index.Relations)
        {
            ValidateRelativePath(relation.ProjectRoot, allowWorkspaceRoot: true);
            ValidateRelativePath(relation.EvidenceRelativePath, allowWorkspaceRoot: false);
            var evidenceFileFound = sourceFiles.TryGetValue(relation.EvidenceRelativePath, out var file);
            var sourceSymbolKnown = relation.SourceSymbolId is null ||
                (symbolProjectRoots.TryGetValue(relation.SourceSymbolId, out var sourceRoot) &&
                 string.Equals(sourceRoot, relation.ProjectRoot, StringComparison.OrdinalIgnoreCase));
            var targetSymbolKnown = relation.TargetSymbolId is null ||
                (symbolProjectRoots.TryGetValue(relation.TargetSymbolId, out var targetRoot) &&
                 string.Equals(targetRoot, relation.ProjectRoot, StringComparison.OrdinalIgnoreCase));
            var evidenceFileBytes = evidenceFileFound ? file!.SizeBytes : -1;
            if (!IsWithinProjectRoot(relation.EvidenceRelativePath, relation.ProjectRoot) ||
                !evidenceFileFound ||
                relation.RelationKind is not ("CALLS" or "REFERENCES") ||
                relation.ResolutionState is not (
                    "COMPILER_RESOLVED" or
                    "AMBIGUOUS" or
                    "UNRESOLVED" or
                    "UNINDEXED_SOURCE_TARGET" or
                    "RESOLVED_EXTERNAL_NOT_INDEXED") ||
                string.IsNullOrWhiteSpace(relation.ResolverId) ||
                string.IsNullOrWhiteSpace(relation.TargetDisplay) ||
                relation.TargetDisplay.Length > 1024 ||
                relation.ByteStart < 0 ||
                relation.ByteEnd < relation.ByteStart ||
                relation.ByteEnd > evidenceFileBytes ||
                relation.LineStart < 1 ||
                relation.LineEnd < relation.LineStart ||
                !sourceSymbolKnown ||
                !targetSymbolKnown ||
                (relation.ResolutionState == "COMPILER_RESOLVED" && relation.TargetSymbolId is null))
            {
                throw new ArgumentException(
                    $"Invalid C# relation: {relation.EvidenceRelativePath}; project={relation.ProjectRoot}; " +
                    $"range={relation.ByteStart}..{relation.ByteEnd}; fileBytes={evidenceFileBytes}; " +
                    $"sourceKnown={sourceSymbolKnown}; targetKnown={targetSymbolKnown}; " +
                    $"kind={relation.RelationKind}; state={relation.ResolutionState}; target={relation.TargetDisplay}",
                    nameof(index));
            }
        }

        var calls = index.Relations.Where(relation => relation.RelationKind == "CALLS").ToArray();
        if (coverage.CallsResolved != calls.LongCount(relation => relation.ResolutionState == "COMPILER_RESOLVED") ||
            coverage.CallsAmbiguous != calls.LongCount(relation => relation.ResolutionState == "AMBIGUOUS") ||
            coverage.CallsUnresolved != calls.LongCount(relation =>
                relation.ResolutionState is "UNRESOLVED" or "UNINDEXED_SOURCE_TARGET" or "RESOLVED_EXTERNAL_NOT_INDEXED"))
        {
            throw new ArgumentException("C# call coverage counters do not match call-site records.", nameof(index));
        }
    }

    private static void InsertCSharpIndex(
        SqliteConnection connection,
        SqliteTransaction transaction,
        long generationId,
        CSharpIndexResult index)
    {
        using (var command = connection.CreateCommand())
        {
            command.Transaction = transaction;
            command.CommandText =
                """
                INSERT INTO symbol_definitions
                    (generation_id, symbol_id, project_root, relative_path, name, qualified_name, kind,
                     signature, documentation_id, byte_start, byte_end, line_start, line_end, language)
                VALUES
                    ($generation_id, $symbol_id, $project_root, $relative_path, $name, $qualified_name, $kind,
                     $signature, $documentation_id, $byte_start, $byte_end, $line_start, $line_end, $language);
                """;

            foreach (var symbol in index.Symbols)
            {
                command.Parameters.Clear();
                command.Parameters.AddWithValue("$generation_id", generationId);
                command.Parameters.AddWithValue("$symbol_id", symbol.SymbolId);
                command.Parameters.AddWithValue("$project_root", symbol.ProjectRoot);
                command.Parameters.AddWithValue("$relative_path", symbol.RelativePath);
                command.Parameters.AddWithValue("$name", symbol.Name);
                command.Parameters.AddWithValue("$qualified_name", symbol.QualifiedName);
                command.Parameters.AddWithValue("$kind", symbol.Kind);
                command.Parameters.AddWithValue("$signature", symbol.Signature);
                command.Parameters.AddWithValue("$documentation_id", (object?)symbol.DocumentationId ?? DBNull.Value);
                command.Parameters.AddWithValue("$byte_start", symbol.ByteStart);
                command.Parameters.AddWithValue("$byte_end", symbol.ByteEnd);
                command.Parameters.AddWithValue("$line_start", symbol.LineStart);
                command.Parameters.AddWithValue("$line_end", symbol.LineEnd);
                command.Parameters.AddWithValue("$language", symbol.Language);
                command.ExecuteNonQuery();
            }
        }

        using (var command = connection.CreateCommand())
        {
            command.Transaction = transaction;
            command.CommandText =
                """
                INSERT INTO code_relations
                    (generation_id, source_symbol_id, target_symbol_id, relation_kind, resolution_state,
                     resolver_id, project_root, evidence_relative_path, byte_start, byte_end, line_start, line_end, target_display)
                VALUES
                    ($generation_id, $source_symbol_id, $target_symbol_id, $relation_kind, $resolution_state,
                     $resolver_id, $project_root, $evidence_relative_path, $byte_start, $byte_end, $line_start, $line_end, $target_display);
                """;

            foreach (var relation in index.Relations)
            {
                command.Parameters.Clear();
                command.Parameters.AddWithValue("$generation_id", generationId);
                command.Parameters.AddWithValue("$source_symbol_id", (object?)relation.SourceSymbolId ?? DBNull.Value);
                command.Parameters.AddWithValue("$target_symbol_id", (object?)relation.TargetSymbolId ?? DBNull.Value);
                command.Parameters.AddWithValue("$relation_kind", relation.RelationKind);
                command.Parameters.AddWithValue("$resolution_state", relation.ResolutionState);
                command.Parameters.AddWithValue("$resolver_id", relation.ResolverId);
                command.Parameters.AddWithValue("$project_root", relation.ProjectRoot);
                command.Parameters.AddWithValue("$evidence_relative_path", relation.EvidenceRelativePath);
                command.Parameters.AddWithValue("$byte_start", relation.ByteStart);
                command.Parameters.AddWithValue("$byte_end", relation.ByteEnd);
                command.Parameters.AddWithValue("$line_start", relation.LineStart);
                command.Parameters.AddWithValue("$line_end", relation.LineEnd);
                command.Parameters.AddWithValue("$target_display", relation.TargetDisplay);
                command.ExecuteNonQuery();
            }
        }

        var coverage = index.Coverage;
        Execute(
            connection,
            transaction,
            """
            INSERT INTO parser_coverage
                (generation_id, language, parser_id, semantic_context_state, files_seen, files_parsed, files_failed,
                 syntax_diagnostics, symbols_extracted, calls_resolved, calls_ambiguous,
                 calls_unresolved, coverage_state, diagnostics_digest)
            VALUES
                ($generation_id, $language, $parser_id, $semantic_context_state, $files_seen, $files_parsed, $files_failed,
                 $syntax_diagnostics, $symbols_extracted, $calls_resolved, $calls_ambiguous,
                 $calls_unresolved, $coverage_state, $diagnostics_digest);
            """,
            ("$generation_id", generationId),
            ("$language", coverage.Language),
            ("$parser_id", coverage.ParserId),
            ("$semantic_context_state", coverage.SemanticContextState),
            ("$files_seen", coverage.FilesSeen),
            ("$files_parsed", coverage.FilesParsed),
            ("$files_failed", coverage.FilesFailed),
            ("$syntax_diagnostics", coverage.SyntaxDiagnostics),
            ("$symbols_extracted", coverage.SymbolsExtracted),
            ("$calls_resolved", coverage.CallsResolved),
            ("$calls_ambiguous", coverage.CallsAmbiguous),
            ("$calls_unresolved", coverage.CallsUnresolved),
            ("$coverage_state", coverage.CoverageState),
            ("$diagnostics_digest", coverage.DiagnosticsDigest));
    }

    private static void Execute(
        SqliteConnection connection,
        SqliteTransaction? transaction,
        string sql,
        params (string Name, object Value)[] parameters)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        foreach (var (name, value) in parameters)
        {
            command.Parameters.AddWithValue(name, value);
        }

        command.ExecuteNonQuery();
    }

    private static string? ExecuteScalarString(
        SqliteConnection connection,
        SqliteTransaction? transaction,
        string sql,
        params (string Name, object Value)[] parameters)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        foreach (var (name, value) in parameters)
        {
            command.Parameters.AddWithValue(name, value);
        }

        return Convert.ToString(command.ExecuteScalar(), CultureInfo.InvariantCulture);
    }

    private static long ExecuteScalarInt64(
        SqliteConnection connection,
        SqliteTransaction? transaction,
        string sql,
        params (string Name, object Value)[] parameters)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        foreach (var (name, value) in parameters)
        {
            command.Parameters.AddWithValue(name, value);
        }

        return Convert.ToInt64(command.ExecuteScalar(), CultureInfo.InvariantCulture);
    }
}
