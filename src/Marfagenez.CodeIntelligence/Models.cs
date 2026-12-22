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
