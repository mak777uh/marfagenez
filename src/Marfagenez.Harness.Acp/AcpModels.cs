using System.Text.Json;

namespace Marfagenez.Harness.Acp;

public sealed record AcpMcpServerConfig
{
    public required string Name { get; init; }
    public required string Command { get; init; }
    public IReadOnlyList<string> Arguments { get; init; } = Array.Empty<string>();
    public IReadOnlyDictionary<string, string> Environment { get; init; } =
        new Dictionary<string, string>(StringComparer.Ordinal);
}

public sealed record AcpLaunchSpec
{
    public required string ExecutablePath { get; init; }
    public required string WorkingDirectory { get; init; }
    public IReadOnlyList<string> Arguments { get; init; } = Array.Empty<string>();
    public IReadOnlyDictionary<string, string> EnvironmentOverrides { get; init; } =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
    /// <summary>Explicit, per-session MCP servers. Empty by default; no implicit tools are granted.</summary>
    public IReadOnlyList<AcpMcpServerConfig> McpServers { get; init; } = Array.Empty<AcpMcpServerConfig>();

    /// <summary>
    /// Optional per-run AppContainer profile/workspace. After launch validation, StartAsync
    /// consumes the context: it is disposed on launch failure or with the returned session.
    /// Without this property the process runs as the current Windows identity and is not sandboxed.
    /// </summary>
    public WindowsAppContainerRunContext? AppContainerContext { get; init; }
    public TimeSpan InitializeTimeout { get; init; } = TimeSpan.FromSeconds(20);
    public TimeSpan RequestTimeout { get; init; } = TimeSpan.FromMinutes(30);
    public TimeSpan PermissionPolicyTimeout { get; init; } = TimeSpan.FromSeconds(30);
    public TimeSpan CancellationGracePeriod { get; init; } = TimeSpan.FromSeconds(10);
    public int MaximumMessageBytes { get; init; } = 1_048_576;
    /// <summary>Maximum number of processes allowed in this harness job tree.</summary>
    public int MaximumActiveProcesses { get; init; } = 64;
    /// <summary>Hard commit limit for total private memory charged to this harness job tree.</summary>
    public long MaximumJobMemoryBytes { get; init; } = 4L * 1024 * 1024 * 1024;
}

public enum AcpPermissionDecisionKind
{
    RejectOnce,
    Cancelled
}

public sealed record AcpPermissionDecision(AcpPermissionDecisionKind Kind, string? OptionId = null)
{
    public static AcpPermissionDecision RejectOnce(string optionId) =>
        new(AcpPermissionDecisionKind.RejectOnce, optionId);

    public static AcpPermissionDecision Cancelled() =>
        new(AcpPermissionDecisionKind.Cancelled);
}

public sealed record AcpAgentCapabilities(
    int ProtocolVersion,
    bool LoadSession,
    bool CanResume,
    bool CanClose,
    string? AgentName,
    string? AgentVersion);

public sealed record AcpSessionEvent(
    string Kind,
    string? SessionId,
    JsonElement Payload,
    bool Redacted = false);

public sealed class AcpProtocolException : Exception
{
    public AcpProtocolException(string message) : base(message) { }
    public AcpProtocolException(string message, Exception innerException) : base(message, innerException) { }
}
