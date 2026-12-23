namespace Marfagenez.CodeIntelligence;

public sealed record FileSnapshot(
    string RelativePath,
    string Language,
    long SizeBytes,
    string Sha256);

public sealed record ExcludedPath(
    string RelativePath,
    string Reason);

public sealed record ScanWarning(
    string RelativePath,
    string Code);

public sealed record SnapshotManifest(
    int SchemaVersion,
    string EngineVersion,
    string WorkspaceId,
    string SnapshotId,
    DateTimeOffset CapturedAtUtc,
    string CoverageState,
    long FileCount,
    long BytesHashed,
    IReadOnlyList<FileSnapshot> Files,
    IReadOnlyList<ExcludedPath> ExcludedPaths,
    IReadOnlyList<ScanWarning> Warnings);

public sealed record SymbolDefinition(
    string SymbolId,
    string ProjectRoot,
    string RelativePath,
    string Name,
    string QualifiedName,
    string Kind,
    string Signature,
    string? DocumentationId,
    int ByteStart,
    int ByteEnd,
    int LineStart,
    int LineEnd,
    string Language);

public sealed record CodeRelation(
    string? SourceSymbolId,
    string? TargetSymbolId,
    string RelationKind,
    string ResolutionState,
    string ResolverId,
    string ProjectRoot,
    string EvidenceRelativePath,
    int ByteStart,
    int ByteEnd,
    int LineStart,
    int LineEnd,
    string TargetDisplay);

public sealed record ParserCoverage(
    string Language,
    string ParserId,
    string SemanticContextState,
    long FilesSeen,
    long FilesParsed,
    long FilesFailed,
    long SyntaxDiagnostics,
    long SymbolsExtracted,
    long CallsResolved,
    long CallsAmbiguous,
    long CallsUnresolved,
    string CoverageState,
    string DiagnosticsDigest);

public sealed record CSharpIndexResult(
    IReadOnlyList<SymbolDefinition> Symbols,
    IReadOnlyList<CodeRelation> Relations,
    ParserCoverage Coverage);

public sealed record RelationQueryResult(
    CodeRelation Relation,
    string? SourceProjectRoot,
    string? SourceQualifiedName,
    string? TargetProjectRoot,
    string? TargetQualifiedName);
