using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;
using System.Security.Cryptography;
using System.Text;

namespace Marfagenez.CodeIntelligence;

/// <summary>
/// Read-only C# syntax and semantic extraction using trusted .NET reference assemblies.
/// It does not evaluate source code, invoke MSBuild, load project assemblies or run generators.
/// </summary>
public sealed class CSharpIndexer
{
    private const int MaximumSourceFiles = 5000;
    private const long MaximumTotalSourceBytes = 128L * 1024 * 1024;
    private const long MaximumSourceFileBytes = 4L * 1024 * 1024;

    private const string ParserId = "roslyn-csharp-5.13.0";
    private const string ResolverId = "roslyn-semantic-model-runtime-references-v1";

    private static readonly Lazy<IReadOnlyList<MetadataReference>> RuntimeReferences =
        new(CreateRuntimeReferences, LazyThreadSafetyMode.ExecutionAndPublication);

    private sealed record ParsedSource(
        FileSnapshot File,
        string ProjectRoot,
        string Text,
        SyntaxTree Tree,
        SemanticModel SemanticModel,
        int BytePreambleLength);

    public CSharpIndexResult Extract(string workspaceRoot, SnapshotManifest snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        var csharpFiles = snapshot.Files
            .Where(file => string.Equals(file.Language, "csharp", StringComparison.Ordinal))
            .OrderBy(file => file.RelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(file => file.RelativePath, StringComparer.Ordinal)
            .ToArray();

        // Each nearest .csproj directory gets a separate in-memory compilation.
        // Project files are never evaluated; build properties and project references remain unknown.
        var projectGroups = snapshot.Files
            .Where(file => file.RelativePath.EndsWith(".csproj", StringComparison.OrdinalIgnoreCase))
            .GroupBy(file => GetDirectoryName(file.RelativePath), StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var projectRoots = projectGroups
            .Where(group => group.Count() == 1)
            .Select(group => group.Key)
            .OrderBy(root => root, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var ambiguousProjectRoots = projectGroups
            .Where(group => group.Count() > 1)
            .Select(group => group.Key)
            .OrderBy(root => root, StringComparer.OrdinalIgnoreCase)
            .ToArray();

        var parsed = new List<(FileSnapshot File, string ProjectRoot, string Text, SyntaxTree Tree, int BytePreambleLength)>();
        var diagnostics = new List<string>();
        long totalSourceBytes = 0;
        long filesFailed = 0;

        foreach (var file in csharpFiles)
        {
            if (parsed.Count >= MaximumSourceFiles)
            {
                filesFailed++;
                diagnostics.Add("file_limit:" + file.RelativePath);
                continue;
            }

            if (file.SizeBytes > MaximumSourceFileBytes ||
                totalSourceBytes > MaximumTotalSourceBytes - file.SizeBytes)
            {
                filesFailed++;
                diagnostics.Add("source_budget:" + file.RelativePath);
                continue;
            }

            var absolutePath = Path.Combine(
                workspaceRoot,
                file.RelativePath.Replace('/', Path.DirectorySeparatorChar));

            var read = WindowsFileGuard.ReadVerifiedUtf8File(
                absolutePath,
                workspaceRoot,
                MaximumSourceFileBytes,
                file.Sha256);

            if (!read.IsRead || read.Text is null)
            {
                filesFailed++;
                diagnostics.Add("read:" + file.RelativePath + ":" + (read.Reason ?? "unknown"));
                continue;
            }

            var parseOptions = CSharpParseOptions.Default
                .WithLanguageVersion(LanguageVersion.Latest)
                .WithDocumentationMode(DocumentationMode.Parse);

            var tree = CSharpSyntaxTree.ParseText(
                SourceText.From(read.Text, Encoding.UTF8),
                parseOptions,
                file.RelativePath);

            parsed.Add((file, GetProjectRoot(file.RelativePath, projectRoots, ambiguousProjectRoots), read.Text, tree, read.BytePreambleLength));
            totalSourceBytes += file.SizeBytes;
        }

        var parsedSources = new List<ParsedSource>();
        foreach (var projectGroup in parsed.GroupBy(item => item.ProjectRoot, StringComparer.OrdinalIgnoreCase))
        {
            var compilation = CSharpCompilation.Create(
                assemblyName: "Marfagenez_" + HashText(snapshot.SnapshotId + "\n" + projectGroup.Key)[..16],
                syntaxTrees: projectGroup.Select(item => item.Tree),
                references: RuntimeReferences.Value,
                options: new CSharpCompilationOptions(
                    OutputKind.DynamicallyLinkedLibrary,
                    nullableContextOptions: NullableContextOptions.Enable,
                    allowUnsafe: true,
                    deterministic: true,
                    concurrentBuild: false));

            parsedSources.AddRange(projectGroup.Select(item => new ParsedSource(
                item.File,
                item.ProjectRoot,
                item.Text,
                item.Tree,
                compilation.GetSemanticModel(item.Tree, ignoreAccessibility: true),
                item.BytePreambleLength)));
        }

        var symbols = new List<SymbolDefinition>();
        var relations = new List<CodeRelation>();
        var symbolIds = new Dictionary<ISymbol, string>(SymbolEqualityComparer.Default);
        var symbolIdsByDocumentationId = new Dictionary<string, string>(StringComparer.Ordinal);

        foreach (var source in parsedSources)
        {
            foreach (var node in source.Tree.GetRoot().DescendantNodesAndSelf())
            {
                if (!TryGetDeclarationSymbol(node, source.SemanticModel, out var symbol))
                {
                    continue;
                }

                var documentationId = symbol.GetDocumentationCommentId();
                var qualifiedName = symbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat);
                var identity = !string.IsNullOrWhiteSpace(documentationId)
                    ? documentationId!
                    : symbol.Kind + "|" + qualifiedName + "|" + source.File.RelativePath;
                var symbolId = HashText(snapshot.WorkspaceId + "\n" + source.ProjectRoot + "\n" + identity);

                symbolIds[symbol] = symbolId;
                if (!string.IsNullOrWhiteSpace(documentationId))
                {
                    symbolIdsByDocumentationId[source.ProjectRoot + "\n" + documentationId!] = symbolId;
                }

                var lineSpan = source.Tree.GetLineSpan(node.Span);
                symbols.Add(new SymbolDefinition(
                    symbolId,
                    source.ProjectRoot,
                    source.File.RelativePath,
                    symbol.Name,
                    qualifiedName,
                    symbol.Kind.ToString(),
                    symbol.ToDisplayString(SymbolDisplayFormat.CSharpErrorMessageFormat),
                    documentationId,
                    GetUtf8ByteOffset(source.Text, node.SpanStart) + source.BytePreambleLength,
                    GetUtf8ByteOffset(source.Text, node.Span.End) + source.BytePreambleLength,
                    lineSpan.StartLinePosition.Line + 1,
                    lineSpan.EndLinePosition.Line + 1,
                    "csharp"));
            }
        }

        // Roslyn may give constructed generic symbols at use sites. Normalize them to the
        // original source definition before looking up the stable declaration identity.
        string? FindSymbolId(ISymbol? symbol, string projectRoot)
        {
            if (symbol is null)
            {
                return null;
            }

            if (symbolIds.TryGetValue(symbol, out var direct))
            {
                return direct;
            }

            var original = symbol.OriginalDefinition;
            if (symbolIds.TryGetValue(original, out var originalId))
            {
                return originalId;
            }

            var documentationId = original.GetDocumentationCommentId();
            if (documentationId is not null &&
                symbolIdsByDocumentationId.TryGetValue(projectRoot + "\n" + documentationId, out var documentationSymbolId))
            {
                return documentationSymbolId;
            }

            return null;
        }

        long callsResolved = 0;
        long callsAmbiguous = 0;
        long callsUnresolved = 0;
        long syntaxDiagnostics = 0;

        foreach (var source in parsedSources)
        {
            foreach (var diagnostic in source.Tree.GetDiagnostics().Where(item => item.Severity == DiagnosticSeverity.Error))
            {
                syntaxDiagnostics++;
                diagnostics.Add(
                    "syntax:" + source.File.RelativePath + ":" +
                    diagnostic.Id + ":" +
                    diagnostic.Location.GetLineSpan().StartLinePosition.Line.ToString(System.Globalization.CultureInfo.InvariantCulture));
            }

            var root = source.Tree.GetRoot();
            foreach (var invocation in root.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                var info = source.SemanticModel.GetSymbolInfo(invocation);
                var target = info.Symbol;
                var candidates = info.CandidateSymbols;
                var targetId = FindSymbolId(target, source.ProjectRoot);
                var sourceSymbol = source.SemanticModel.GetEnclosingSymbol(invocation.SpanStart);
                var sourceId = FindSymbolId(sourceSymbol, source.ProjectRoot);
                var lineSpan = source.Tree.GetLineSpan(invocation.Span);
                var state = "UNRESOLVED";

                if (target is not null)
                {
                    if (targetId is not null)
                    {
                        state = "COMPILER_RESOLVED";
                        callsResolved++;
                    }
                    else if (target.Locations.Any(location => location.IsInSource))
                    {
                        state = "UNINDEXED_SOURCE_TARGET";
                        callsUnresolved++;
                    }
                    else
                    {
                        state = "RESOLVED_EXTERNAL_NOT_INDEXED";
                        callsUnresolved++;
                    }
                }
                else if (candidates.Length > 0)
                {
                    state = "AMBIGUOUS";
                    callsAmbiguous++;
                }
                else
                {
                    callsUnresolved++;
                }

                relations.Add(new CodeRelation(
                    sourceId,
                    targetId,
                    "CALLS",
                    state,
                    ResolverId,
                    source.ProjectRoot,
                    source.File.RelativePath,
                    GetUtf8ByteOffset(source.Text, invocation.SpanStart) + source.BytePreambleLength,
                    GetUtf8ByteOffset(source.Text, invocation.Span.End) + source.BytePreambleLength,
                    lineSpan.StartLinePosition.Line + 1,
                    lineSpan.EndLinePosition.Line + 1,
                    BoundTargetDisplay(target?.ToDisplayString(SymbolDisplayFormat.CSharpErrorMessageFormat)
                        ?? invocation.Expression.ToString())));
            }

            foreach (var identifier in root.DescendantNodes().OfType<IdentifierNameSyntax>())
            {
                if (IsInvocationTarget(identifier))
                {
                    continue;
                }

                var info = source.SemanticModel.GetSymbolInfo(identifier);
                var target = info.Symbol;
                if (target is null || !target.Locations.Any(location => location.IsInSource))
                {
                    continue;
                }

                var targetId = FindSymbolId(target, source.ProjectRoot);
                if (targetId is null)
                {
                    continue;
                }

                var sourceSymbol = source.SemanticModel.GetEnclosingSymbol(identifier.SpanStart);
                var sourceId = FindSymbolId(sourceSymbol, source.ProjectRoot);
                var lineSpan = source.Tree.GetLineSpan(identifier.Span);

                relations.Add(new CodeRelation(
                    sourceId,
                    targetId,
                    "REFERENCES",
                    "COMPILER_RESOLVED",
                    ResolverId,
                    source.ProjectRoot,
                    source.File.RelativePath,
                    GetUtf8ByteOffset(source.Text, identifier.SpanStart) + source.BytePreambleLength,
                    GetUtf8ByteOffset(source.Text, identifier.Span.End) + source.BytePreambleLength,
                    lineSpan.StartLinePosition.Line + 1,
                    lineSpan.EndLinePosition.Line + 1,
                    BoundTargetDisplay(target.ToDisplayString(SymbolDisplayFormat.CSharpErrorMessageFormat))));
            }
        }

        symbols = symbols
            .DistinctBy(item => (item.SymbolId, item.RelativePath, item.ByteStart, item.ByteEnd))
            .OrderBy(item => item.ProjectRoot, StringComparer.OrdinalIgnoreCase)
            .ThenBy(item => item.RelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(item => item.ByteStart)
            .ThenBy(item => item.SymbolId, StringComparer.Ordinal)
            .ToList();

        relations = relations
            .DistinctBy(item => (
                item.RelationKind,
                item.EvidenceRelativePath,
                item.ByteStart,
                item.ByteEnd,
                item.TargetSymbolId,
                item.ResolutionState))
            .OrderBy(item => item.ProjectRoot, StringComparer.OrdinalIgnoreCase)
            .ThenBy(item => item.EvidenceRelativePath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(item => item.ByteStart)
            .ThenBy(item => item.RelationKind, StringComparer.Ordinal)
            .ToList();

        var coverageState = filesFailed > 0
            ? "UNKNOWN"
            : syntaxDiagnostics > 0
                ? "PARTIAL"
                : "NO_GAPS_REPORTED";

        var diagnosticsDigest = HashText(string.Join("\n", diagnostics.OrderBy(item => item, StringComparer.Ordinal)));
        var semanticContextState = ambiguousProjectRoots.Length > 0
            ? "PROJECT_BOUNDARY_AMBIGUOUS"
            : projectRoots.Length > 0
                ? "PROJECT_CONFIGURATION_NOT_EVALUATED"
                : "RUNTIME_REFERENCES_ONLY";

        var coverage = new ParserCoverage(
            "csharp",
            ParserId,
            semanticContextState,
            csharpFiles.LongLength,
            parsed.Count,
            filesFailed,
            syntaxDiagnostics,
            symbols.Count,
            callsResolved,
            callsAmbiguous,
            callsUnresolved,
            coverageState,
            diagnosticsDigest);

        return new CSharpIndexResult(symbols, relations, coverage);
    }

    private static string BoundTargetDisplay(string value)
    {
        const int maximumLength = 1024;
        if (value.Length <= maximumLength)
        {
            return value;
        }

        // Roslyn can render very large constructed generic/anonymous types.
        // Keep persisted diagnostic metadata bounded without changing relation identity.
        return value[..(maximumLength - 3)] + "...";
    }

    private static string GetDirectoryName(string relativePath)
    {
        var separator = relativePath.LastIndexOf('/');
        return separator < 0 ? "." : relativePath[..separator];
    }

    private static string GetProjectRoot(
        string relativePath,
        IReadOnlyList<string> projectRoots,
        IReadOnlyList<string> ambiguousProjectRoots)
    {
        var directory = GetDirectoryName(relativePath);
        var nearestProjectRoot = projectRoots
            .Where(root => root == "." ||
                string.Equals(directory, root, StringComparison.OrdinalIgnoreCase) ||
                directory.StartsWith(root + "/", StringComparison.OrdinalIgnoreCase))
            .OrderByDescending(root => root.Length)
            .FirstOrDefault();

        if (nearestProjectRoot is not null)
        {
            return nearestProjectRoot;
        }

        if (ambiguousProjectRoots.Any(root => root == "." ||
            string.Equals(directory, root, StringComparison.OrdinalIgnoreCase) ||
            directory.StartsWith(root + "/", StringComparison.OrdinalIgnoreCase)))
        {
            // With multiple project files in the same directory, the owning project
            // cannot be inferred safely. Compile each source file in isolation.
            return relativePath;
        }

        return ".";
    }

    private static bool TryGetDeclarationSymbol(
        SyntaxNode node,
        SemanticModel semanticModel,
        out ISymbol symbol)
    {
        ISymbol? candidate = node switch
        {
            BaseTypeDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            DelegateDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            MethodDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            ConstructorDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            DestructorDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            PropertyDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            IndexerDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            EventDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            LocalFunctionStatementSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            EnumMemberDeclarationSyntax declaration => semanticModel.GetDeclaredSymbol(declaration),
            VariableDeclaratorSyntax declaration when
                declaration.Parent?.Parent is FieldDeclarationSyntax or EventFieldDeclarationSyntax
                => semanticModel.GetDeclaredSymbol(declaration),
            _ => null
        };

        if (candidate is null)
        {
            symbol = null!;
            return false;
        }

        symbol = candidate;
        return true;
    }

    private static bool IsInvocationTarget(SimpleNameSyntax identifier)
    {
        if (identifier.Parent is InvocationExpressionSyntax invocation &&
            invocation.Expression == identifier)
        {
            return true;
        }

        return identifier.Parent is MemberAccessExpressionSyntax memberAccess &&
               memberAccess.Parent is InvocationExpressionSyntax parentInvocation &&
               parentInvocation.Expression == memberAccess;
    }

    private static IReadOnlyList<MetadataReference> CreateRuntimeReferences()
    {
        var trustedAssemblies = AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") as string;
        if (string.IsNullOrWhiteSpace(trustedAssemblies))
        {
            throw new InvalidOperationException("The .NET runtime did not expose trusted platform assemblies.");
        }

        var references = new List<MetadataReference>();
        foreach (var path in trustedAssemblies.Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        {
            if (File.Exists(path))
            {
                references.Add(MetadataReference.CreateFromFile(path));
            }
        }

        if (references.Count == 0)
        {
            throw new InvalidOperationException("No trusted .NET reference assemblies were available for Roslyn.");
        }

        return references;
    }

    private static int GetUtf8ByteOffset(string text, int characterOffset) =>
        Encoding.UTF8.GetByteCount(text.AsSpan(0, characterOffset));

    private static string HashText(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();
}
