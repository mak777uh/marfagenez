using System.Security.Cryptography;
using Marfagenez.Harness.Acp;

namespace Marfagenez.Harness.Host;

public sealed record BrokerMcpGatewayStagingResult(
    string StagedDirectory,
    AcpMcpServerConfig ServerConfig,
    IReadOnlyDictionary<string, string> Sha256ByRelativePath);

/// <summary>
/// Copies a trusted, immutable host-published Gateway package into one agent's
/// private workspace and returns the explicit ACP v1 stdio registration. This
/// is packaging only; it does not create/authenticate the pipe or issue authority.
/// </summary>
public static class BrokerMcpGatewayStager
{
    public const int MaximumFiles = 512;
    public const long MaximumFileBytes = 64L * 1024 * 1024;
    public const long MaximumPackageBytes = 256L * 1024 * 1024;
    private const string ExecutableName = "Marfagenez.Harness.McpGateway.exe";

    public static async Task<BrokerMcpGatewayStagingResult> StageAsync(
        string packageDirectory,
        string workspaceDirectory,
        string pipeName,
        string nonce,
        CancellationToken cancellationToken = default)
    {
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("The MCP Gateway package is Windows-only.");
        ArgumentException.ThrowIfNullOrWhiteSpace(packageDirectory);
        ArgumentException.ThrowIfNullOrWhiteSpace(workspaceDirectory);
        ValidateBootstrap(pipeName, nonce);

        var sourceRoot = Path.GetFullPath(packageDirectory);
        var workspaceRoot = Path.GetFullPath(workspaceDirectory);
        if (!Directory.Exists(sourceRoot) || !Directory.Exists(workspaceRoot))
            throw new DirectoryNotFoundException("Gateway package and AppContainer workspace must exist.");
        RejectReparsePoint(sourceRoot);
        RejectReparsePoint(workspaceRoot);

        var files = EnumerateTrustedPackageFiles(sourceRoot);
        if (files.Count is < 1 or > MaximumFiles ||
            !files.Any(file => string.Equals(file.RelativePath, ExecutableName, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("Gateway package file set is incomplete or exceeds its file limit.");

        long declaredBytes = 0;
        foreach (var file in files)
        {
            var length = new FileInfo(file.FullPath).Length;
            if (length is < 1 or > MaximumFileBytes)
                throw new InvalidDataException("Gateway package contains an empty or oversized file.");
            declaredBytes = checked(declaredBytes + length);
        }
        if (declaredBytes > MaximumPackageBytes)
            throw new InvalidDataException("Gateway package exceeds the total byte limit.");

        var stagedDirectory = Path.GetFullPath(Path.Combine(workspaceRoot, "broker-gateway"));
        EnsureContained(workspaceRoot, stagedDirectory);
        if (Directory.Exists(stagedDirectory) || File.Exists(stagedDirectory))
            throw new IOException("Gateway staging directory already exists; refusing to overwrite it.");

        Directory.CreateDirectory(stagedDirectory);
        try
        {
            var digests = new Dictionary<string, string>(StringComparer.Ordinal);
            long copiedBytes = 0;
            foreach (var file in files.OrderBy(item => item.RelativePath, StringComparer.Ordinal))
            {
                cancellationToken.ThrowIfCancellationRequested();
                RejectReparsePoint(file.FullPath);
                var destination = Path.GetFullPath(Path.Combine(stagedDirectory, file.RelativePath));
                EnsureContained(stagedDirectory, destination);
                Directory.CreateDirectory(Path.GetDirectoryName(destination)!);

                string digest;
                long fileBytes = 0;
                using (var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256))
                {
                    await using (var source = new FileStream(file.FullPath, FileMode.Open, FileAccess.Read,
                        FileShare.Read, 81920, FileOptions.Asynchronous | FileOptions.SequentialScan))
                    {
                        await using (var target = new FileStream(destination, FileMode.CreateNew, FileAccess.Write,
                            FileShare.None, 81920, FileOptions.Asynchronous | FileOptions.SequentialScan))
                        {
                            var buffer = new byte[81920];
                            while (true)
                            {
                                var read = await source.ReadAsync(buffer, cancellationToken).ConfigureAwait(false);
                                if (read == 0)
                                    break;
                                fileBytes = checked(fileBytes + read);
                                copiedBytes = checked(copiedBytes + read);
                                if (fileBytes > MaximumFileBytes || copiedBytes > MaximumPackageBytes)
                                    throw new InvalidDataException("Gateway package changed or exceeded its byte limit while staging.");
                                hash.AppendData(buffer, 0, read);
                                await target.WriteAsync(buffer.AsMemory(0, read), cancellationToken).ConfigureAwait(false);
                            }
                            await target.FlushAsync(cancellationToken).ConfigureAwait(false);
                        }
                    }
                    digest = Convert.ToHexStringLower(hash.GetHashAndReset());
                }
                await using var stagedStream = new FileStream(destination, FileMode.Open, FileAccess.Read,
                    FileShare.Read, 81920, FileOptions.Asynchronous | FileOptions.SequentialScan);
                var stagedDigest = Convert.ToHexStringLower(
                    await SHA256.HashDataAsync(stagedStream, cancellationToken).ConfigureAwait(false));
                if (!string.Equals(digest, stagedDigest, StringComparison.Ordinal))
                    throw new InvalidDataException("Gateway package changed during staging.");
                digests.Add(file.RelativePath, digest);
            }

            var executablePath = Path.Combine(stagedDirectory, ExecutableName);
            var config = new AcpMcpServerConfig
            {
                Name = "broker-gateway",
                Command = executablePath,
                Arguments = Array.Empty<string>(),
                Environment = new Dictionary<string, string>(StringComparer.Ordinal)
                {
                    ["MFZ_BROKER_PIPE"] = pipeName,
                    ["MFZ_BROKER_NONCE"] = nonce,
                    ["MFZ_BROKER_DIAGNOSTIC_PATH"] = Path.Combine(stagedDirectory, "gateway.diagnostic.log")
                }
            };
            return new BrokerMcpGatewayStagingResult(stagedDirectory, config, digests);
        }
        catch (Exception failure)
        {
            try
            {
                if (Directory.Exists(stagedDirectory))
                    Directory.Delete(stagedDirectory, recursive: true);
            }
            catch (Exception cleanup)
            {
                throw new AggregateException("Gateway staging failed and partial package cleanup failed.",
                    failure, cleanup);
            }
            throw;
        }
    }

    private static List<(string FullPath, string RelativePath)> EnumerateTrustedPackageFiles(string sourceRoot)
    {
        var result = new List<(string FullPath, string RelativePath)>();
        var pending = new Stack<string>();
        pending.Push(sourceRoot);
        while (pending.TryPop(out var directory))
        {
            RejectReparsePoint(directory);
            foreach (var entry in Directory.EnumerateFileSystemEntries(directory))
            {
                RejectReparsePoint(entry);
                var attributes = File.GetAttributes(entry);
                if ((attributes & FileAttributes.Directory) != 0)
                {
                    pending.Push(entry);
                    continue;
                }

                var relative = Path.GetRelativePath(sourceRoot, entry);
                if (Path.IsPathRooted(relative) || relative.Split(
                        [Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar],
                        StringSplitOptions.RemoveEmptyEntries).Any(segment => segment is "." or ".."))
                    throw new InvalidDataException("Gateway package contains a path outside its root.");
                result.Add((entry, relative));
                if (result.Count > MaximumFiles)
                    throw new InvalidDataException("Gateway package contains too many files.");
            }
        }
        return result;
    }

    private static void RejectReparsePoint(string path)
    {
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("Gateway package and workspace paths must not contain reparse points.");
    }

    private static void EnsureContained(string root, string candidate)
    {
        var relative = Path.GetRelativePath(root, candidate);
        if (Path.IsPathRooted(relative) || relative == ".." ||
            relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal))
            throw new InvalidDataException("Gateway staging path escaped its workspace.");
    }

    private static void ValidateBootstrap(string pipeName, string nonce)
    {
        if (pipeName.Length != 48 || !pipeName.StartsWith(@"LOCAL\MfzBroker_", StringComparison.Ordinal) ||
            !pipeName.AsSpan(16).ToString().All(Uri.IsHexDigit) ||
            nonce.Length != 64 ||
            !nonce.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f'))
            throw new ArgumentException("Gateway pipe name or nonce is invalid.");
    }
}
