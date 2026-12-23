using System.Text.Json;
using System.Security.Cryptography;
using System.Runtime.InteropServices;
using Microsoft.Data.Sqlite;
using System.Text;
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
            TestArchiveCannotBeWorkspace(tempRoot);
            TestSnapshotDeterminism(tempRoot);
            TestWorkspaceBoundSnapshotIdentity(outsideRoot);
            TestContentChangeCreatesNewSnapshot(tempRoot);
            TestSizeLimit(tempRoot);
            TestUntrustedPathRejection();
            TestReparsePointBoundary(tempRoot, outsideRoot);
            TestHardLinkBoundary(tempRoot, outsideRoot);
            TestCodeIndexStoreAtomicPublication(tempRoot, outsideRoot);
            TestRoslynSemanticIndexing(outsideRoot);
            TestRoslynProjectBoundary(outsideRoot);
            TestRoslynAmbiguousProjectDirectory(outsideRoot);
            TestSchemaV2Migration(outsideRoot);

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

    private static void TestArchiveCannotBeWorkspace(string workspaceRoot)
    {
        Write(workspaceRoot, ".git/config", "[core]\n");
        Write(workspaceRoot, "marfagenez1/GOAL.md", "immutable archive marker");
        var archiveRoot = Path.Combine(workspaceRoot, "marfagenez1");
        AssertThrows<ArgumentException>(() => WorkspaceScanner.Scan(archiveRoot),
            "The immutable archive cannot be selected as the workspace root.");

        var activeWorkspace = Path.Combine(workspaceRoot, "active-workspace");
        Directory.CreateDirectory(activeWorkspace);
        var archiveIndexRoot = Path.Combine(archiveRoot, "derived-index");
        AssertThrows<ArgumentException>(() => new CodeIndexStore(archiveIndexRoot, activeWorkspace),
            "A code-index root cannot be created inside the immutable archive.");
        Assert(!Directory.Exists(archiveIndexRoot),
            "Rejecting an archive index root does not create directories inside the archive.");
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

    private static void TestWorkspaceBoundSnapshotIdentity(string outsideRoot)
    {
        var firstRoot = Path.Combine(outsideRoot, "same-content-a");
        var secondRoot = Path.Combine(outsideRoot, "same-content-b");
        Write(firstRoot, "src/Sample.cs", "public sealed class Sample { }\n");
        Write(secondRoot, "src/Sample.cs", "public sealed class Sample { }\n");

        var first = WorkspaceScanner.Scan(firstRoot);
        var second = WorkspaceScanner.Scan(secondRoot);

        Assert(first.Files.Single().Sha256 == second.Files.Single().Sha256,
            "Identical file content has the same file hash across workspaces.");
        Assert(first.WorkspaceId != second.WorkspaceId,
            "Different local workspace roots have different workspace identities.");
        Assert(first.SnapshotId != second.SnapshotId,
            "Snapshot identity is bound to the workspace as well as file content.");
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

    private static void TestCodeIndexStoreAtomicPublication(string workspaceRoot, string outsideRoot)
    {
        var indexRoot = Path.Combine(outsideRoot, "marfagenez-code-index");
        var store = new CodeIndexStore(indexRoot, workspaceRoot);

        var indexRelativePath = Path.GetRelativePath(workspaceRoot, store.DatabasePath);
        Assert(indexRelativePath == ".." || indexRelativePath.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal),
            "Index database path is outside the source workspace.");
        Assert(!File.Exists(Path.Combine(workspaceRoot, "code-index.sqlite3")),
            "No code-index database is written into the source workspace.");
        Assert(store.GetJournalMode().Equals("wal", StringComparison.OrdinalIgnoreCase),
            "SQLite uses WAL journal mode.");
        var activeSchemaVersion = store.GetSchemaVersion();
        Console.WriteLine("SQLite active schema version=" + activeSchemaVersion);
        Assert(activeSchemaVersion == 3, "SQLite schema version is pinned.");

        var firstSnapshot = WorkspaceScanner.Scan(workspaceRoot);
        var firstStatus = store.PublishSnapshot(firstSnapshot);
        Assert(firstStatus.HasActiveGeneration && firstStatus.GenerationId.HasValue,
            "The first complete generation becomes active.");
        var firstGenerationId = firstStatus.GenerationId
            ?? throw new InvalidOperationException("The first generation id was not assigned.");
        Assert(firstStatus.SnapshotId == firstSnapshot.SnapshotId,
            "Active generation is bound to the exact snapshot id.");
        Assert(firstStatus.FileCount == firstSnapshot.FileCount,
            "Persisted generation file count matches the snapshot.");
        Assert(store.GetFiles(firstGenerationId).Count == firstSnapshot.Files.Count,
            "File rows round-trip through SQLite.");
        Assert(store.SearchFiles("hello", null, 20).Any(item => item.RelativePath == "src/Hello.cs"),
            "Bounded case-insensitive path search returns exact file locators.");
        var csharpLanguage = firstSnapshot.Files.Single(item => item.RelativePath == "src/Hello.cs").Language;
        Assert(store.SearchFiles(null, csharpLanguage, 20).Any(item => item.RelativePath == "src/Hello.cs"),
            "Language-filtered file search returns the matching language.");
        Assert(store.SearchFiles("not-a-real-file", null, 20).Count == 0,
            "A query with no matching path returns an empty result.");
        AssertThrows<ArgumentOutOfRangeException>(() => store.SearchFiles(null, null, 201),
            "File query result limits are bounded.");
        Assert(store.GetGenerationCount() == 1,
            "Read-only file queries do not create index generations.");
        Assert(store.GetExcludedPaths(firstGenerationId).Any(item => item.RelativePath == "marfagenez1"),
            "Archive exclusion is persisted with the generation.");

        Write(workspaceRoot, "src/Next.cs", "public sealed class Next { }\n");
        var secondSnapshot = WorkspaceScanner.Scan(workspaceRoot);
        var secondStatus = store.PublishSnapshot(secondSnapshot);
        var secondGenerationId = secondStatus.GenerationId
            ?? throw new InvalidOperationException("The second generation id was not assigned.");
        Assert(secondGenerationId > firstGenerationId,
            "Publishing a new snapshot creates a new generation.");
        Assert(store.GetStatus().GenerationId == secondGenerationId,
            "The active pointer moves to the newest complete generation.");
        Assert(store.GetFiles(firstGenerationId).Count == firstSnapshot.Files.Count,
            "Previous complete generations remain readable.");

        using (var connection = new SqliteConnection($"Data Source={store.DatabasePath};Mode=ReadWrite;Pooling=False"))
        {
            connection.Open();
            using var command = connection.CreateCommand();
            command.CommandText =
                """
                CREATE TRIGGER reject_planted_file
                BEFORE INSERT ON files
                WHEN NEW.relative_path = 'trigger-failure.txt'
                BEGIN
                    SELECT RAISE(ABORT, 'planted transaction failure');
                END;
                """;
            command.ExecuteNonQuery();
        }

        Write(workspaceRoot, "trigger-failure.txt", "abort publication");
        var failingSnapshot = WorkspaceScanner.Scan(workspaceRoot);
        var beforeFailedPublish = store.GetStatus();
        AssertThrows<SqliteException>(() => store.PublishSnapshot(failingSnapshot),
            "A planted SQLite constraint error aborts generation publication.");
        var afterFailedPublish = store.GetStatus();
        Assert(afterFailedPublish.GenerationId == beforeFailedPublish.GenerationId,
            "A failed transaction leaves the previous active generation unchanged.");
        Assert(store.GetGenerationCount() == 2,
            "A failed transaction leaves no partial generation row.");

        using (var connection = new SqliteConnection($"Data Source={store.DatabasePath};Mode=ReadWrite;Pooling=False"))
        {
            connection.Open();
            using var command = connection.CreateCommand();
            command.CommandText = "DROP TRIGGER reject_planted_file;";
            command.ExecuteNonQuery();
        }

        Assert(store.VerifyIntegrity().IsValid, "SQLite integrity and foreign-key checks pass.");
        AssertThrows<ArgumentException>(
            () => _ = new CodeIndexStore(Path.Combine(workspaceRoot, "embedded-index"), workspaceRoot),
            "An index root inside the source workspace is rejected.");
        Assert(!Directory.Exists(Path.Combine(workspaceRoot, "embedded-index")),
            "Rejected nested index root is not created inside the source workspace.");
        var archiveIndexRoot = Path.Combine(workspaceRoot, "marfagenez1", "index");
        AssertThrows<ArgumentException>(
            () => _ = new CodeIndexStore(archiveIndexRoot, workspaceRoot),
            "The immutable archive path inside the workspace cannot be used as an index root.");
        Assert(!Directory.Exists(archiveIndexRoot),
            "Rejected archive index path is not created.");
    }

    private static void TestRoslynSemanticIndexing(string outsideRoot)
    {
        var workspace = Path.Combine(outsideRoot, "roslyn-semantic-workspace");
        Write(workspace, "src/Alpha.cs",
            "namespace Sample;\n" +
            "public class Alpha\n" +
            "{\n" +
            "    public int Add(int left, int right) => left + right;\n" +
            "    public T Echo<T>(T value) => value;\n" +
            "}\n");

        Write(workspace, "src/Beta.cs",
            "using System;\n" +
            "namespace Sample;\n" +
            "public class Beta\n" +
            "{\n" +
            "    private readonly Alpha _alpha = new();\n" +
            "    public int Run() => _alpha.Add(2, 3);\n" +
            "    public int GenericRun() => _alpha.Echo<int>(7);\n" +
            "    public object DynamicRun(dynamic target) => target.Run();\n" +
            "    public void Output() => Console.WriteLine(\"ok\");\n" +
            "}\n");

        var longDisplayProperties = string.Join(", ", Enumerable.Range(0, 80).Select(index =>
            $"Property{index:D3}WithAnIntentionallyLongNameToExerciseBoundedRoslynDisplay = {index}"));
        var longDisplaySource = string.Join(Environment.NewLine, new[]
        {
            "using System.Text.Json;",
            "namespace Sample;",
            "public class LongDisplay",
            "{",
            $"    public string Serialize() => JsonSerializer.Serialize(new {{ {longDisplayProperties} }});",
            "}"
        });
        Write(workspace, "src/LongDisplay.cs", longDisplaySource);

        var bomPath = Path.Combine(workspace, "src/BomType.cs");
        Directory.CreateDirectory(Path.GetDirectoryName(bomPath)!);
        var bomBytes = new UTF8Encoding(encoderShouldEmitUTF8Identifier: true).GetPreamble()
            .Concat(Encoding.UTF8.GetBytes("public class BomType { }\n"))
            .ToArray();
        File.WriteAllBytes(bomPath, bomBytes);

        var snapshot = WorkspaceScanner.Scan(workspace);
        var extracted = new CSharpIndexer().Extract(workspace, snapshot);

        Assert(extracted.Symbols.Any(symbol => symbol.Name == "Alpha" && symbol.Kind == "NamedType"),
            "Roslyn extracts C# type declarations.");
        Assert(extracted.Symbols.Any(symbol => symbol.Name == "Add" && symbol.Kind == "Method"),
            "Roslyn extracts method declarations.");
        Assert(extracted.Symbols.Any(symbol => symbol.Name == "BomType" && symbol.ByteStart == 3),
            "Roslyn byte locators include the original UTF-8 BOM byte preamble.");
        Assert(extracted.Symbols.All(symbol =>
                symbol.ByteStart >= 0 &&
                symbol.ByteEnd >= symbol.ByteStart &&
                symbol.LineStart >= 1 &&
                symbol.LineEnd >= symbol.LineStart),
            "Roslyn symbol locators contain valid byte and line ranges.");
        Assert(extracted.Relations.Any(relation =>
                relation.RelationKind == "CALLS" &&
                relation.TargetDisplay.Contains("Add", StringComparison.Ordinal) &&
                relation.ResolutionState == "COMPILER_RESOLVED"),
            "Roslyn resolves an internal method call through its semantic model.");
        Assert(extracted.Relations.Any(relation =>
                relation.RelationKind == "CALLS" &&
                relation.TargetDisplay.Contains("Run", StringComparison.Ordinal) &&
                relation.ResolutionState == "UNRESOLVED"),
            "Dynamic invocation remains explicitly unresolved.");
        Assert(extracted.Relations.Any(relation =>
                relation.RelationKind == "CALLS" &&
                relation.TargetDisplay.Contains("WriteLine", StringComparison.Ordinal) &&
                relation.ResolutionState == "RESOLVED_EXTERNAL_NOT_INDEXED"),
            "External framework methods are not misrepresented as indexed source targets.");
        Assert(extracted.Relations.All(relation => relation.TargetDisplay.Length <= 1024),
            "Roslyn relation display metadata is bounded even for very large anonymous generic types.");
        Assert(extracted.Coverage.FilesSeen == 4 &&
               extracted.Coverage.FilesParsed == 4 &&
               extracted.Coverage.FilesFailed == 0 &&
               extracted.Coverage.SemanticContextState == "RUNTIME_REFERENCES_ONLY",
            "Roslyn parser coverage reports exact C# file counts.");
        Assert(extracted.Coverage.CallsResolved >= 2 &&
               extracted.Coverage.CallsUnresolved >= 2,
            "Roslyn reports resolved and unresolved call coverage separately.");

        var indexRoot = Path.Combine(outsideRoot, "roslyn-semantic-index");
        var store = new CodeIndexStore(indexRoot, workspace);
        var published = store.PublishSnapshot(snapshot, extracted);
        var generationId = published.GenerationId
            ?? throw new InvalidOperationException("Roslyn index generation id was not assigned.");

        var databaseHashBeforeReadOnly = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(store.DatabasePath)));
        var readOnlyStore = new CodeIndexStore(indexRoot, workspace, readOnly: true);
        Assert(readOnlyStore.GetStatus().GenerationId == generationId,
            "The read-only SQLite store sees the active generation.");
        Assert(readOnlyStore.SearchSymbols("Add", "Method", 20).Any(symbol => symbol.Name == "Add"),
            "The read-only store can query symbol definitions.");
        AssertThrows<InvalidOperationException>(() => readOnlyStore.PublishSnapshot(snapshot, extracted),
            "The read-only store refuses generation publication.");
        var databaseHashAfterReadOnly = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(store.DatabasePath)));
        Assert(databaseHashBeforeReadOnly == databaseHashAfterReadOnly,
            "Read-only store queries do not modify the SQLite database file.");

        Assert(store.SearchSymbols("Add", "Method", 20).Any(symbol => symbol.Name == "Add"),
            "C# symbols are persisted and searchable.");
        var incomingCalls = store.SearchIncomingRelations("Add", "CALLS", 20);
        Console.WriteLine("ROSlyn call query rows=" + incomingCalls.Count + "; " +
            string.Join(" | ", incomingCalls.Select(item =>
                $"{item.Relation.EvidenceRelativePath}:{item.Relation.ResolutionState}:{item.SourceQualifiedName ?? "<no-source>"}->{item.TargetQualifiedName ?? "<no-target>"}")));
        Assert(incomingCalls.Any(relation =>
                relation.Relation.EvidenceRelativePath == "src/Beta.cs" &&
                relation.Relation.ResolutionState == "COMPILER_RESOLVED"),
            "Incoming call queries return exact source locators and a compiler-resolved target.");
        Assert(store.SearchIncomingRelations("Echo", "CALLS", 20).Any(relation =>
                relation.Relation.EvidenceRelativePath == "src/Beta.cs" &&
                relation.Relation.ResolutionState == "COMPILER_RESOLVED"),
            "Roslyn resolves generic method invocations and preserves their source locator.");

        var parserCoverage = store.GetParserCoverage(generationId).Single();
        Assert(parserCoverage.ParserId == "roslyn-csharp-5.13.0" &&
               parserCoverage.FilesSeen == 4 &&
               parserCoverage.FilesParsed == 4 &&
               parserCoverage.SemanticContextState == "RUNTIME_REFERENCES_ONLY" &&
               parserCoverage.CallsResolved == extracted.Coverage.CallsResolved,
            "Roslyn parser provenance and coverage round-trip through SQLite.");

        TestReadOnlyMcpProtocol(workspace, indexRoot, snapshot);

        Write(workspace, "src/Broken.cs",
            "namespace Sample; public class Broken { public void Invalid( }\n");
        var malformedSnapshot = WorkspaceScanner.Scan(workspace);
        var malformedIndex = new CSharpIndexer().Extract(workspace, malformedSnapshot);
        Assert(malformedIndex.Coverage.SyntaxDiagnostics > 0 &&
               malformedIndex.Coverage.CoverageState == "PARTIAL",
            "Syntax errors reduce parser coverage instead of being silently accepted.");
    }

    private static void TestReadOnlyMcpProtocol(string workspace, string indexRoot, SnapshotManifest snapshot)
    {
        var beforeHash = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(Path.Combine(indexRoot, "code-index.sqlite3"))));
        var server = new CodeIndexMcpServer(indexRoot, workspace);

        var foreignWorkspace = Path.Combine(Path.GetDirectoryName(indexRoot)!, "foreign-workspace");
        Write(foreignWorkspace, "src/Foreign.cs", "public sealed class ForeignWorkspace { }\n");
        AssertThrows<InvalidOperationException>(
            () => new CodeIndexStore(indexRoot, foreignWorkspace, readOnly: true).GetStatus(),
            "A code-index database cannot be read through a different workspace identity.");

        using (var initialize = JsonDocument.Parse(server.HandleMessage(
            """{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"tests","version":"1"}}}""")!))
        {
            Assert(initialize.RootElement.GetProperty("result").GetProperty("protocolVersion").GetString() == "2025-11-25",
                "MCP initialize negotiates the supported protocol version.");
        }

        Assert(server.HandleMessage("""{"jsonrpc":"2.0","method":"notifications/initialized"}""") is null,
            "MCP initialized notification receives no JSON-RPC response.");

        using (var tools = JsonDocument.Parse(server.HandleMessage(
            """{"jsonrpc":"2.0","id":2,"method":"tools/list"}""")!))
        {
            var names = tools.RootElement.GetProperty("result").GetProperty("tools")
                .EnumerateArray()
                .Select(tool => tool.GetProperty("name").GetString())
                .ToArray();

            Assert(names.Contains("code.files") &&
                   names.Contains("code.symbols") &&
                   names.Contains("code.calls") &&
                   names.Contains("code.references") &&
                   names.Contains("code.coverage") &&
                   names.Contains("code.status"),
                "MCP exposes the six documented read-only code tools.");
            Assert(!names.Contains("code.index") && !names.Contains("code.rebuild"),
                "MCP does not expose indexing or rebuild administration.");
            Assert(tools.RootElement.GetProperty("result").GetProperty("tools").EnumerateArray().All(tool =>
                    tool.GetProperty("annotations").GetProperty("readOnlyHint").GetBoolean() &&
                    !tool.GetProperty("annotations").GetProperty("destructiveHint").GetBoolean()),
                "Every MCP tool declares its read-only, non-destructive intent.");
        }

        const string symbolRequest =
            """{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"code.symbols","arguments":{"contains":"Add","kind":"Method","limit":10}}}""";
        var symbolResponseText = server.HandleMessage(symbolRequest)!;
        using (var symbolResponse = JsonDocument.Parse(symbolResponseText))
        {
            var contentText = symbolResponse.RootElement.GetProperty("result")
                .GetProperty("content")[0]
                .GetProperty("text")
                .GetString()!;
            using var payload = JsonDocument.Parse(contentText);
            Assert(payload.RootElement.GetProperty("symbols").EnumerateArray()
                    .Any(symbol => symbol.GetProperty("name").GetString() == "Add"),
                "MCP code.symbols returns indexed symbol data.");
            Assert(payload.RootElement.GetProperty("freshnessState").GetString() == "NOT_RECHECKED",
                "MCP symbol results explicitly disclose unchecked freshness.");
            Assert(!contentText.Contains(workspace, StringComparison.OrdinalIgnoreCase) &&
                   !contentText.Contains(indexRoot, StringComparison.OrdinalIgnoreCase),
                "MCP query output does not disclose absolute filesystem roots.");
        }

        using (var unavailable = JsonDocument.Parse(server.HandleMessage(
            """{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"code.index","arguments":{}}}""")!))
        {
            Assert(unavailable.RootElement.GetProperty("result").GetProperty("isError").GetBoolean(),
                "MCP rejects attempts to invoke code.index.");
        }

        using (var badLimit = JsonDocument.Parse(server.HandleMessage(
            """{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"code.files","arguments":{"limit":999999}}}""")!))
        {
            Assert(badLimit.RootElement.GetProperty("result").GetProperty("isError").GetBoolean(),
                "MCP validates bounded query limits.");
        }

        var afterHash = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(Path.Combine(indexRoot, "code-index.sqlite3"))));
        Assert(beforeHash == afterHash,
            "The read-only MCP protocol does not modify the SQLite database.");
    }

    private static void TestRoslynProjectBoundary(string outsideRoot)
    {
        var workspace = Path.Combine(outsideRoot, "roslyn-project-boundary");
        Write(workspace, "ProjectA/ProjectA.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>");
        Write(workspace, "ProjectA/Shared.cs",
            "namespace SharedLib; public class Shared { public void Ping() { } }\n");
        Write(workspace, "ProjectB/ProjectB.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>");
        Write(workspace, "ProjectB/Consumer.cs",
            "namespace ConsumerLib; public class Consumer { public void Run() { var x = new SharedLib.Shared(); x.Ping(); } }\n");

        var snapshot = WorkspaceScanner.Scan(workspace);
        var extracted = new CSharpIndexer().Extract(workspace, snapshot);

        Assert(extracted.Coverage.SemanticContextState == "PROJECT_CONFIGURATION_NOT_EVALUATED",
            "A workspace with project files reports unevaluated project configuration.");
        Assert(extracted.Symbols.Any(symbol => symbol.ProjectRoot == "ProjectA" && symbol.Name == "Shared"),
            "Roslyn records the owning project root for source declarations.");
        Assert(extracted.Symbols.Any(symbol => symbol.ProjectRoot == "ProjectB" && symbol.Name == "Consumer"),
            "Roslyn indexes a second project in a separate compilation.");
        Assert(extracted.Relations.Any(relation =>
                relation.ProjectRoot == "ProjectB" &&
                relation.EvidenceRelativePath == "ProjectB/Consumer.cs" &&
                relation.TargetDisplay.Contains("Ping", StringComparison.Ordinal) &&
                relation.ResolutionState != "COMPILER_RESOLVED"),
            "Cross-project calls are not resolved without an evaluated project reference.");
        Assert(!extracted.Relations.Any(relation =>
                relation.ProjectRoot == "ProjectB" &&
                relation.EvidenceRelativePath == "ProjectB/Consumer.cs" &&
                relation.TargetSymbolId == extracted.Symbols.Single(symbol =>
                    symbol.ProjectRoot == "ProjectA" && symbol.Name == "Ping").SymbolId),
            "A method from another project is never linked through the synthetic compilation.");
    }

    private static void TestRoslynAmbiguousProjectDirectory(string outsideRoot)
    {
        var workspace = Path.Combine(outsideRoot, "ambiguous-project-directory");
        Write(workspace, "Alpha.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>");
        Write(workspace, "Beta.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>");
        Write(workspace, "Alpha.cs",
            "namespace Ambiguous; public class Alpha { public void Ping() { } }\n");
        Write(workspace, "Beta.cs",
            "namespace Ambiguous; public class Beta { public void Run() { new Alpha().Ping(); } }\n");

        var snapshot = WorkspaceScanner.Scan(workspace);
        var extracted = new CSharpIndexer().Extract(workspace, snapshot);

        Assert(extracted.Coverage.SemanticContextState == "PROJECT_BOUNDARY_AMBIGUOUS",
            "Multiple project files in one directory produce an explicit ambiguous project-boundary state.");
        Assert(extracted.Symbols.Any(symbol => symbol.Name == "Alpha" && symbol.ProjectRoot == "Alpha.cs") &&
               extracted.Symbols.Any(symbol => symbol.Name == "Beta" && symbol.ProjectRoot == "Beta.cs"),
            "Ambiguous project ownership isolates C# source files into separate compilation scopes.");
        Assert(extracted.Relations.Any(relation =>
                relation.EvidenceRelativePath == "Beta.cs" &&
                relation.TargetDisplay.Contains("Ping", StringComparison.Ordinal) &&
                relation.ResolutionState != "COMPILER_RESOLVED"),
            "A cross-project call in an ambiguous project directory is not falsely resolved.");
    }

    private static void TestSchemaV2Migration(string outsideRoot)
    {
        var workspace = Path.Combine(outsideRoot, "schema-migration-workspace");
        Write(workspace, "src/Marker.cs", "public sealed class Marker { }\n");
        var indexRoot = Path.Combine(outsideRoot, "schema-v2-index");
        Directory.CreateDirectory(indexRoot);
        var databasePath = Path.Combine(indexRoot, "code-index.sqlite3");

        using (var connection = new SqliteConnection($"Data Source={databasePath};Mode=ReadWriteCreate;Pooling=False"))
        {
            connection.Open();
            using var command = connection.CreateCommand();
            command.CommandText =
                """
                PRAGMA application_id = 1296126534;
                PRAGMA user_version = 2;
                CREATE TABLE repository_snapshots (
                    snapshot_id TEXT PRIMARY KEY NOT NULL,
                    workspace_id TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    coverage_state TEXT NOT NULL,
                    engine_version TEXT NOT NULL
                );
                CREATE TABLE index_generations (
                    generation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_id TEXT NOT NULL,
                    schema_version INTEGER NOT NULL,
                    engine_version TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    coverage_state TEXT NOT NULL,
                    file_count INTEGER NOT NULL,
                    bytes_hashed INTEGER NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE active_generation (
                    singleton INTEGER PRIMARY KEY,
                    generation_id INTEGER NOT NULL
                );
                CREATE TABLE files (
                    generation_id INTEGER NOT NULL,
                    relative_path TEXT NOT NULL,
                    language TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    PRIMARY KEY(generation_id, relative_path)
                );
                CREATE TABLE excluded_paths (
                    generation_id INTEGER NOT NULL,
                    relative_path TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    PRIMARY KEY(generation_id, relative_path)
                );
                CREATE TABLE scan_warnings (
                    generation_id INTEGER NOT NULL,
                    relative_path TEXT NOT NULL,
                    code TEXT NOT NULL,
                    PRIMARY KEY(generation_id, relative_path, code)
                );
                CREATE TABLE symbol_definitions (
                    generation_id INTEGER NOT NULL,
                    symbol_id TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    name TEXT NOT NULL,
                    qualified_name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    documentation_id TEXT,
                    byte_start INTEGER NOT NULL,
                    byte_end INTEGER NOT NULL,
                    line_start INTEGER NOT NULL,
                    line_end INTEGER NOT NULL,
                    language TEXT NOT NULL,
                    PRIMARY KEY(generation_id, symbol_id, relative_path, byte_start)
                );
                CREATE TABLE code_relations (
                    relation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    generation_id INTEGER NOT NULL,
                    source_symbol_id TEXT,
                    target_symbol_id TEXT,
                    relation_kind TEXT NOT NULL,
                    resolution_state TEXT NOT NULL,
                    resolver_id TEXT NOT NULL,
                    evidence_relative_path TEXT NOT NULL,
                    byte_start INTEGER NOT NULL,
                    byte_end INTEGER NOT NULL,
                    line_start INTEGER NOT NULL,
                    line_end INTEGER NOT NULL,
                    target_display TEXT NOT NULL
                );
                CREATE TABLE parser_coverage (
                    generation_id INTEGER NOT NULL,
                    language TEXT NOT NULL,
                    parser_id TEXT NOT NULL,
                    files_seen INTEGER NOT NULL,
                    files_parsed INTEGER NOT NULL,
                    files_failed INTEGER NOT NULL,
                    syntax_diagnostics INTEGER NOT NULL,
                    symbols_extracted INTEGER NOT NULL,
                    calls_resolved INTEGER NOT NULL,
                    calls_ambiguous INTEGER NOT NULL,
                    calls_unresolved INTEGER NOT NULL,
                    coverage_state TEXT NOT NULL,
                    diagnostics_digest TEXT NOT NULL,
                    PRIMARY KEY(generation_id, language, parser_id)
                );
                """;
            command.ExecuteNonQuery();
        }

        var migrated = new CodeIndexStore(indexRoot, workspace);
        Assert(migrated.GetSchemaVersion() == 3,
            "An existing schema v2 database upgrades to schema v3.");
        Assert(migrated.VerifyIntegrity().IsValid,
            "The migrated schema v3 database passes SQLite integrity checks.");
        Assert(!migrated.GetStatus().HasActiveGeneration,
            "Schema migration does not invent an active index generation.");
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
