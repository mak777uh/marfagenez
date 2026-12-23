using Microsoft.Data.Sqlite;
using System.Globalization;
using System.Text.Json;

namespace Marfagenez.CodeIntelligence;

internal static class Program
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true
    };

    private sealed record IndexCommandResult(
        string Operation,
        string WorkspaceId,
        string? SnapshotId,
        string CoverageState,
        string FreshnessState,
        CodeIndexStatus Status);

    private sealed record FileSearchCommandResult(
        string Operation,
        string WorkspaceId,
        string? SnapshotId,
        long? GenerationId,
        string? EngineVersion,
        string CoverageState,
        string FreshnessState,
        int Limit,
        IReadOnlyList<FileSnapshot> Files);

    private sealed record SymbolSearchCommandResult(
        string Operation,
        string WorkspaceId,
        string? SnapshotId,
        long? GenerationId,
        string? EngineVersion,
        string CoverageState,
        string FreshnessState,
        int Limit,
        IReadOnlyList<SymbolDefinition> Symbols);

    private sealed record RelationSearchCommandResult(
        string Operation,
        string WorkspaceId,
        string? SnapshotId,
        long? GenerationId,
        string? EngineVersion,
        string CoverageState,
        string FreshnessState,
        int Limit,
        IReadOnlyList<RelationQueryResult> Relations);

    private sealed record CoverageCommandResult(
        string Operation,
        string WorkspaceId,
        string? SnapshotId,
        long? GenerationId,
        string? EngineVersion,
        string CoverageState,
        string FreshnessState,
        IReadOnlyList<ParserCoverage> Parsers);

    public static int Main(string[] args)
    {
        if (args.Length == 0 || args[0] is "--help" or "-h" or "help")
        {
            PrintUsage(Console.Out);
            return 0;
        }

        var operation = args[0].ToLowerInvariant();
        if (operation is not ("inventory" or "index" or "status" or "files" or "symbols" or "calls" or "references" or "coverage" or "mcp"))
        {
            Console.Error.WriteLine($"Unknown command: {args[0]}");
            PrintUsage(Console.Error);
            return 2;
        }

        string? workspace = null;
        string? requestedIndexRoot = null;
        var maxFileBytes = WorkspaceScanner.DefaultMaxFileBytes;
        var sawWorkspace = false;
        var sawIndexRoot = false;
        var sawMaxFileBytes = false;
        string? contains = null;
        string? language = null;
        var limit = 50;
        var sawContains = false;
        var sawLanguage = false;
        var sawLimit = false;
        string? symbol = null;
        string? kind = null;
        var sawSymbol = false;
        var sawKind = false;

        for (var index = 1; index < args.Length; index++)
        {
            var argument = args[index];
            if (argument is "--workspace" or "-w")
            {
                if (sawWorkspace || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--workspace must be supplied exactly once with a path.");
                    return 2;
                }

                sawWorkspace = true;
                workspace = args[++index];
            }
            else if (argument == "--index-root")
            {
                if (sawIndexRoot || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--index-root must be supplied at most once with a path.");
                    return 2;
                }

                sawIndexRoot = true;
                requestedIndexRoot = args[++index];
            }
            else if (argument == "--max-file-bytes")
            {
                if (sawMaxFileBytes ||
                    index + 1 >= args.Length ||
                    !long.TryParse(args[++index], NumberStyles.None, CultureInfo.InvariantCulture, out maxFileBytes) ||
                    maxFileBytes <= 0)
                {
                    Console.Error.WriteLine("--max-file-bytes must be supplied once as a positive integer.");
                    return 2;
                }

                sawMaxFileBytes = true;
            }
            else if (argument == "--contains")
            {
                if (sawContains || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--contains must be supplied at most once with a value.");
                    return 2;
                }

                sawContains = true;
                contains = args[++index];
            }
            else if (argument == "--language")
            {
                if (sawLanguage || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--language must be supplied at most once with a value.");
                    return 2;
                }

                sawLanguage = true;
                language = args[++index];
            }
            else if (argument == "--limit")
            {
                if (sawLimit ||
                    index + 1 >= args.Length ||
                    !int.TryParse(args[++index], NumberStyles.None, CultureInfo.InvariantCulture, out limit) ||
                    limit is < 1 or > 200)
                {
                    Console.Error.WriteLine("--limit must be supplied once as an integer from 1 through 200.");
                    return 2;
                }

                sawLimit = true;
            }
            else if (argument == "--symbol")
            {
                if (sawSymbol || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--symbol must be supplied once with a value.");
                    return 2;
                }

                sawSymbol = true;
                symbol = args[++index];
            }
            else if (argument == "--kind")
            {
                if (sawKind || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--kind must be supplied at most once with a value.");
                    return 2;
                }

                sawKind = true;
                kind = args[++index];
            }
            else if (argument is "--help" or "-h")
            {
                PrintUsage(Console.Out);
                return 0;
            }
            else
            {
                Console.Error.WriteLine($"Unknown option: {argument}");
                PrintUsage(Console.Error);
                return 2;
            }
        }

        if (string.IsNullOrWhiteSpace(workspace) || !Path.IsPathFullyQualified(workspace))
        {
            Console.Error.WriteLine("The command requires --workspace with an absolute path.");
            PrintUsage(Console.Error);
            return 2;
        }

        if (operation == "inventory" && sawIndexRoot)
        {
            Console.Error.WriteLine("--index-root is not used by inventory.");
            return 2;
        }

        if (operation == "status" && (sawMaxFileBytes || sawContains || sawLanguage || sawLimit || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("status does not accept inventory or query filters.");
            return 2;
        }

        if (operation == "files" && (sawMaxFileBytes || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("files does not accept --max-file-bytes, --symbol or --kind.");
            return 2;
        }

        if (operation == "symbols" && (sawMaxFileBytes || sawLanguage || sawSymbol))
        {
            Console.Error.WriteLine("symbols accepts --contains, --kind and --limit only.");
            return 2;
        }

        if (operation is "calls" or "references")
        {
            if (!sawSymbol || sawMaxFileBytes || sawContains || sawLanguage || sawKind)
            {
                Console.Error.WriteLine("calls/references require --symbol and accept --limit only otherwise.");
                return 2;
            }
        }

        if (operation == "coverage" && (sawMaxFileBytes || sawContains || sawLanguage || sawLimit || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("coverage does not accept query filters.");
            return 2;
        }
        if (operation == "mcp" && (sawMaxFileBytes || sawContains || sawLanguage || sawLimit || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("mcp accepts only --workspace and optional --index-root.");
            return 2;
        }

        if (operation == "inventory" && (sawContains || sawLanguage || sawLimit || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("inventory does not accept search filters.");
            return 2;
        }

        if (operation == "index" && (sawContains || sawLanguage || sawLimit || sawSymbol || sawKind))
        {
            Console.Error.WriteLine("index does not accept search filters.");
            return 2;
        }

        try
        {
            if (operation == "inventory")
            {
                var manifest = WorkspaceScanner.Scan(workspace, maxFileBytes);
                Console.Out.WriteLine(JsonSerializer.Serialize(manifest, JsonOptions));
                return 0;
            }

            var workspaceId = WorkspaceScanner.ComputeWorkspaceId(workspace);
            var indexRoot = ResolveIndexRoot(requestedIndexRoot, workspaceId);

            if (operation == "mcp")
            {
                return new CodeIndexMcpServer(indexRoot, workspace).Run();
            }

            if (operation == "status")
            {
                var databasePath = Path.Combine(indexRoot, "code-index.sqlite3");
                if (!File.Exists(databasePath))
                {
                    var empty = new CodeIndexStatus(false, null, null, null, 0, 0, null, null);
                    WriteStatus("not_indexed", workspaceId, null, "NOT_INDEXED", empty);
                    return 0;
                }

                var existingStore = new CodeIndexStore(indexRoot, workspace, readOnly: true);
                var existingStatus = existingStore.GetStatus();
                var statusCoverage = existingStatus.CoverageState ?? "NOT_INDEXED";
                WriteStatus("status", workspaceId, existingStatus.SnapshotId, statusCoverage, existingStatus);
                return 0;
            }

            if (operation is "files" or "symbols" or "calls" or "references" or "coverage")
            {
                var databasePath = Path.Combine(indexRoot, "code-index.sqlite3");
                var existingStore = File.Exists(databasePath) ? new CodeIndexStore(indexRoot, workspace, readOnly: true) : null;
                var existingStatus = existingStore?.GetStatus()
                    ?? new CodeIndexStatus(false, null, null, null, 0, 0, null, null);

                if (operation == "files")
                {
                    var results = existingStore?.SearchFiles(contains, language, limit) ?? Array.Empty<FileSnapshot>();
                    WriteFileSearch(
                        existingStatus.HasActiveGeneration ? "files" : "not_indexed",
                        workspaceId,
                        existingStatus.SnapshotId,
                        existingStatus.GenerationId,
                        existingStatus.EngineVersion,
                        existingStatus.CoverageState ?? "NOT_INDEXED",
                        limit,
                        results);
                    return 0;
                }

                if (operation == "symbols")
                {
                    var results = existingStore?.SearchSymbols(contains, kind, limit) ?? Array.Empty<SymbolDefinition>();
                    WriteSymbolSearch(
                        existingStatus.HasActiveGeneration ? "symbols" : "not_indexed",
                        workspaceId,
                        existingStatus,
                        limit,
                        results);
                    return 0;
                }

                if (operation is "calls" or "references")
                {
                    var relationKind = operation == "calls" ? "CALLS" : "REFERENCES";
                    var results = existingStore?.SearchIncomingRelations(symbol!, relationKind, limit)
                        ?? Array.Empty<RelationQueryResult>();
                    WriteRelationSearch(
                        existingStatus.HasActiveGeneration ? operation : "not_indexed",
                        workspaceId,
                        existingStatus,
                        limit,
                        results);
                    return 0;
                }

                var coverage = existingStatus.GenerationId.HasValue
                    ? existingStore!.GetParserCoverage(existingStatus.GenerationId.Value)
                    : Array.Empty<ParserCoverage>();
                WriteCoverage(
                    existingStatus.HasActiveGeneration ? "coverage" : "not_indexed",
                    workspaceId,
                    existingStatus,
                    coverage);
                return 0;
            }

            var snapshot = WorkspaceScanner.Scan(workspace, maxFileBytes);
            var store = new CodeIndexStore(indexRoot, workspace);
            var current = store.GetStatus();

            if (current.HasActiveGeneration &&
                string.Equals(current.SnapshotId, snapshot.SnapshotId, StringComparison.Ordinal) &&
                string.Equals(current.EngineVersion, snapshot.EngineVersion, StringComparison.Ordinal) &&
                string.Equals(current.CoverageState, snapshot.CoverageState, StringComparison.Ordinal))
            {
                WriteStatus("unchanged", workspaceId, snapshot.SnapshotId, snapshot.CoverageState, current, "CHECKED_CURRENT");
                return 0;
            }

            var csharpIndex = new CSharpIndexer().Extract(workspace, snapshot);
            var published = store.PublishSnapshot(snapshot, csharpIndex);
            WriteStatus("indexed", workspaceId, snapshot.SnapshotId, snapshot.CoverageState, published, "CHECKED_CURRENT");
            return 0;
        }
        catch (Exception exception) when (
            exception is ArgumentException or
            IOException or
            UnauthorizedAccessException or
            PlatformNotSupportedException or
            System.ComponentModel.Win32Exception or
            InvalidOperationException or
            SqliteException)
        {
            Console.Error.WriteLine($"Code-intelligence operation failed: {exception.Message}");
            return 1;
        }
    }

    private static string ResolveIndexRoot(string? requestedIndexRoot, string workspaceId)
    {
        if (!string.IsNullOrWhiteSpace(requestedIndexRoot))
        {
            if (!Path.IsPathFullyQualified(requestedIndexRoot))
            {
                throw new ArgumentException("--index-root must be an absolute path.", nameof(requestedIndexRoot));
            }

            return Path.GetFullPath(requestedIndexRoot);
        }

        var configuredBase = Environment.GetEnvironmentVariable("MARFAGENEZ_CODE_INDEX_HOME");
        if (string.IsNullOrWhiteSpace(configuredBase))
        {
            var localApplicationData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (string.IsNullOrWhiteSpace(localApplicationData))
            {
                throw new InvalidOperationException("LocalApplicationData is unavailable; set MARFAGENEZ_CODE_INDEX_HOME.");
            }

            configuredBase = Path.Combine(localApplicationData, "Marfagenez", "CodeIndex");
        }

        if (!Path.IsPathFullyQualified(configuredBase))
        {
            throw new InvalidOperationException("MARFAGENEZ_CODE_INDEX_HOME must be an absolute local path.");
        }

        return Path.Combine(Path.GetFullPath(configuredBase), workspaceId);
    }

    private static void WriteStatus(
        string operation,
        string workspaceId,
        string? snapshotId,
        string coverageState,
        CodeIndexStatus status,
        string freshnessState = "NOT_RECHECKED")
    {
        var result = new IndexCommandResult(operation, workspaceId, snapshotId, coverageState, freshnessState, status);
        Console.Out.WriteLine(JsonSerializer.Serialize(result, JsonOptions));
    }

    private static void WriteFileSearch(
        string operation,
        string workspaceId,
        string? snapshotId,
        long? generationId,
        string? engineVersion,
        string coverageState,
        int limit,
        IReadOnlyList<FileSnapshot> files)
    {
        var result = new FileSearchCommandResult(operation, workspaceId, snapshotId, generationId, engineVersion, coverageState, "NOT_RECHECKED", limit, files);
        Console.Out.WriteLine(JsonSerializer.Serialize(result, JsonOptions));
    }

    private static void WriteSymbolSearch(
        string operation,
        string workspaceId,
        CodeIndexStatus status,
        int limit,
        IReadOnlyList<SymbolDefinition> symbols)
    {
        var result = new SymbolSearchCommandResult(
            operation, workspaceId, status.SnapshotId, status.GenerationId, status.EngineVersion,
            status.CoverageState ?? "NOT_INDEXED", "NOT_RECHECKED", limit, symbols);
        Console.Out.WriteLine(JsonSerializer.Serialize(result, JsonOptions));
    }

    private static void WriteRelationSearch(
        string operation,
        string workspaceId,
        CodeIndexStatus status,
        int limit,
        IReadOnlyList<RelationQueryResult> relations)
    {
        var result = new RelationSearchCommandResult(
            operation, workspaceId, status.SnapshotId, status.GenerationId, status.EngineVersion,
            status.CoverageState ?? "NOT_INDEXED", "NOT_RECHECKED", limit, relations);
        Console.Out.WriteLine(JsonSerializer.Serialize(result, JsonOptions));
    }

    private static void WriteCoverage(
        string operation,
        string workspaceId,
        CodeIndexStatus status,
        IReadOnlyList<ParserCoverage> coverage)
    {
        var result = new CoverageCommandResult(
            operation, workspaceId, status.SnapshotId, status.GenerationId, status.EngineVersion,
            status.CoverageState ?? "NOT_INDEXED", "NOT_RECHECKED", coverage);
        Console.Out.WriteLine(JsonSerializer.Serialize(result, JsonOptions));
    }

    private static void PrintUsage(TextWriter writer)
    {
        writer.WriteLine("Marfagenez Code Intelligence — Windows-native repository inventory and index");
        writer.WriteLine();
        writer.WriteLine("Usage:");
        writer.WriteLine("  pwsh ./run.ps1 code inventory --workspace <absolute-local-workspace>");
        writer.WriteLine("  pwsh ./run.ps1 code index --workspace <absolute-local-workspace> [--index-root <absolute-ntfs-path>]");
        writer.WriteLine("  pwsh ./run.ps1 code status --workspace <absolute-local-workspace> [--index-root <absolute-ntfs-path>]");
        writer.WriteLine("  pwsh ./run.ps1 code files --workspace <absolute-local-workspace> [--contains <path-text>] [--language <language-id>] [--limit 1..200]");
        writer.WriteLine("  pwsh ./run.ps1 code symbols --workspace <absolute-local-workspace> [--contains <name-text>] [--kind <SymbolKind>] [--limit 1..200]");
        writer.WriteLine("  pwsh ./run.ps1 code calls --workspace <absolute-local-workspace> --symbol <qualified-name> [--limit 1..200]");
        writer.WriteLine("  pwsh ./run.ps1 code references --workspace <absolute-local-workspace> --symbol <qualified-name> [--limit 1..200]");
        writer.WriteLine("  pwsh ./run.ps1 code coverage --workspace <absolute-local-workspace>");
        writer.WriteLine("  pwsh ./run.ps1 code mcp --workspace <absolute-local-workspace> [--index-root <absolute-ntfs-path>]");
        writer.WriteLine();
        writer.WriteLine("Options:");
        writer.WriteLine("  --workspace, -w       Assigned workspace root on a fixed local Windows drive");
        writer.WriteLine("  --index-root          Separate local NTFS root for the rebuildable SQLite code index");
        writer.WriteLine($"  --max-file-bytes       Maximum file size to hash (default: {WorkspaceScanner.DefaultMaxFileBytes})");
        writer.WriteLine("  --contains             Case-insensitive repository-relative path substring (files only)");
        writer.WriteLine("  --language             Language id from the current index (files only)");
        writer.WriteLine("  --limit                Maximum file/symbol/relation results, from 1 through 200");
        writer.WriteLine("  --symbol               Exact target qualified name (calls/references only)");
        writer.WriteLine("  --kind                 Roslyn symbol kind (symbols only)");
        writer.WriteLine("  --help, -h             Show this help");
        writer.WriteLine();
        writer.WriteLine("inventory is read-only. index writes only to the separate code-index root. status, files, symbols, calls, references and coverage read the active index and do not scan source files. index builds syntax and semantic C# data in memory without executing project build targets. mcp starts the read-only stdio server for the assigned workspace; it exposes no index/rebuild tool.");
    }
}
