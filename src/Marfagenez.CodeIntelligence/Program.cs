using System.Globalization;
using System.Text.Json;

namespace Marfagenez.CodeIntelligence;

internal static class Program
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true
    };

    public static int Main(string[] args)
    {
        if (args.Length == 0 || args[0] is "--help" or "-h" or "help")
        {
            PrintUsage(Console.Out);
            return 0;
        }

        if (!string.Equals(args[0], "inventory", StringComparison.OrdinalIgnoreCase))
        {
            Console.Error.WriteLine($"Unknown command: {args[0]}");
            PrintUsage(Console.Error);
            return 2;
        }

        string? workspace = null;
        var maxFileBytes = WorkspaceScanner.DefaultMaxFileBytes;

        for (var index = 1; index < args.Length; index++)
        {
            var argument = args[index];
            if (argument is "--workspace" or "-w")
            {
                if (workspace is not null || index + 1 >= args.Length)
                {
                    Console.Error.WriteLine("--workspace must be supplied exactly once with a path.");
                    return 2;
                }

                workspace = args[++index];
            }
            else if (argument == "--max-file-bytes")
            {
                if (index + 1 >= args.Length ||
                    !long.TryParse(args[++index], NumberStyles.None, CultureInfo.InvariantCulture, out maxFileBytes) ||
                    maxFileBytes <= 0)
                {
                    Console.Error.WriteLine("--max-file-bytes must be a positive integer.");
                    return 2;
                }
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

        if (string.IsNullOrWhiteSpace(workspace))
        {
            Console.Error.WriteLine("The inventory command requires --workspace.");
            PrintUsage(Console.Error);
            return 2;
        }

        try
        {
            var manifest = WorkspaceScanner.Scan(workspace, maxFileBytes);
            Console.Out.WriteLine(JsonSerializer.Serialize(manifest, JsonOptions));
            return 0;
        }
        catch (Exception exception) when (
            exception is ArgumentException or
            IOException or
            UnauthorizedAccessException or
            PlatformNotSupportedException or
            System.ComponentModel.Win32Exception)
        {
            Console.Error.WriteLine($"Inventory failed: {exception.Message}");
            return 1;
        }
    }

    private static void PrintUsage(TextWriter writer)
    {
        writer.WriteLine("Marfagenez Code Intelligence — read-only snapshot inventory");
        writer.WriteLine();
        writer.WriteLine("Usage:");
        writer.WriteLine("  pwsh ./run.ps1 code inventory --workspace <absolute-local-workspace>");
        writer.WriteLine();
        writer.WriteLine("Options:");
        writer.WriteLine("  --workspace, -w     Workspace root on a fixed local Windows drive");
        writer.WriteLine($"  --max-file-bytes     Maximum file size to hash (default: {WorkspaceScanner.DefaultMaxFileBytes})");
        writer.WriteLine("  --help, -h           Show this help");
        writer.WriteLine();
        writer.WriteLine("Output is JSON on stdout. This command is read-only and does not create or update the SQLite index.");
    }
}
