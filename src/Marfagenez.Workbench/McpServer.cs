using System.Diagnostics;
using System.Text.Json;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int RunMcpServer(List<string> args, Dictionary<string, string> options)
    {
        var defaultCabinet = options.GetValueOrDefault("cabinet");
        var db = options.GetValueOrDefault("db");
        string? line;
        while ((line = Console.In.ReadLine()) is not null)
        {
            if (string.IsNullOrWhiteSpace(line)) continue;
            using var document = JsonDocument.Parse(line);
            var root = document.RootElement;
            var method = root.TryGetProperty("method", out var methodElement) ? methodElement.GetString() ?? "" : "";
            var hasId = root.TryGetProperty("id", out var idElement);
            if (!hasId || method.StartsWith("notifications/", StringComparison.Ordinal)) continue;
            var id = idElement.ValueKind == JsonValueKind.String ? idElement.GetString() : (object?)idElement.GetInt64();
            var parameters = root.TryGetProperty("params", out var paramsElement) ? paramsElement : default;
            object result;
            object? error = null;
            try
            {
                result = method switch
                {
                    "initialize" => new
                    {
                        protocolVersion = "2025-11-25",
                        capabilities = new { tools = new { listChanged = false } },
                        serverInfo = new { name = "Marfagenez.Workbench", version = "0.1.0" }
                    },
                    "ping" => new { },
                    "tools/list" => new { tools = McpToolDefinitions() },
                    "tools/call" => CallMcpTool(parameters, defaultCabinet, db),
                    _ => throw new InvalidOperationException("unknown method: " + method)
                };
            }
            catch (Exception exception)
            {
                result = new { };
                error = new { code = -32601, message = exception.Message };
            }
            var response = new Dictionary<string, object?> { ["jsonrpc"] = "2.0", ["id"] = id };
            if (error is null) response["result"] = result; else response["error"] = error;
            Console.Out.WriteLine(JsonSerializer.Serialize(response));
            Console.Out.Flush();
        }
        return 0;
    }

    private static object CallMcpTool(JsonElement parameters, string? defaultCabinet, string? db)
    {
        var name = parameters.TryGetProperty("name", out var nameElement) ? nameElement.GetString() ?? "" : "";
        var arguments = parameters.TryGetProperty("arguments", out var argumentElement) ? argumentElement : default;
        var cabinet = defaultCabinet;
        if (arguments.ValueKind == JsonValueKind.Object && arguments.TryGetProperty("cabinet", out var cabinetElement) && cabinetElement.ValueKind == JsonValueKind.String)
            cabinet = cabinetElement.GetString();
        var command = new List<string>();
        switch (name)
        {
            case "mzf_capabilities": command.Add("capabilities"); break;
            case "mzf_bootstrap":
                command.Add("bootstrap");
                if (!string.IsNullOrWhiteSpace(cabinet)) { command.Add("--cabinet"); command.Add(cabinet); }
                break;
            case "mzf_context_bundle":
                if (string.IsNullOrWhiteSpace(cabinet)) throw new InvalidOperationException("cabinet is required");
                command.Add("context-bundle"); command.Add("--cabinet"); command.Add(cabinet);
                break;
            case "mzf_goal_list": command.Add("goal"); command.Add("list"); break;
            case "mzf_work_list":
                command.Add("work"); command.Add("list");
                AddOptionalOption(command, arguments, "role", "--role");
                AddOptionalOption(command, arguments, "status", "--status");
                break;
            case "mzf_msg_inbox":
                if (string.IsNullOrWhiteSpace(cabinet)) throw new InvalidOperationException("cabinet is required");
                command.Add("msg"); command.Add("inbox"); command.Add(cabinet);
                break;
            case "mzf_artifact_list": command.Add("artifact"); command.Add("list"); break;
            case "mzf_event_verify": command.Add("event"); command.Add("verify"); break;
            default: throw new InvalidOperationException("unknown tool: " + name);
        }
        var result = InvokeWorkbenchChild(command.ToArray(), db);
        return new
        {
            content = new[] { new { type = "text", text = result.output } },
            isError = result.code != 0
        };
    }

    private static void AddOptionalOption(List<string> command, JsonElement arguments, string name, string option)
    {
        if (arguments.ValueKind == JsonValueKind.Object && arguments.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
        {
            command.Add(option);
            command.Add(value.GetString()!);
        }
    }

    private static object[] McpToolDefinitions()
    {
        object Tool(string name, string description, object properties, string[] required) => new
        {
            name,
            description,
            inputSchema = new { type = "object", properties, required }
        };
        return new[]
        {
            Tool("mzf_capabilities", "Return Workbench protocol, roles and commands.", new { }, Array.Empty<string>()),
            Tool("mzf_bootstrap", "Return project goal, open queue and inbox.", new { cabinet = new { type = "string", description = "Cabinet id; optional if server was started with --cabinet." } }, Array.Empty<string>()),
            Tool("mzf_context_bundle", "Return role ContextBundle v0.", new { cabinet = new { type = "string" } }, new[] { "cabinet" }),
            Tool("mzf_goal_list", "List goals.", new { }, Array.Empty<string>()),
            Tool("mzf_work_list", "List WorkItems.", new { role = new { type = "string" }, status = new { type = "string" } }, Array.Empty<string>()),
            Tool("mzf_msg_inbox", "List unacknowledged messages for a cabinet.", new { cabinet = new { type = "string" } }, new[] { "cabinet" }),
            Tool("mzf_artifact_list", "List CAS artifacts.", new { }, Array.Empty<string>()),
            Tool("mzf_event_verify", "Verify the event hash chain.", new { }, Array.Empty<string>())
        };
    }

    private static (int code, string output) InvokeWorkbenchChild(string[] command, string? db)
    {
        var executable = Environment.ProcessPath;
        if (string.IsNullOrWhiteSpace(executable) || !Path.GetFileNameWithoutExtension(executable).Contains("Marfagenez.Workbench", StringComparison.OrdinalIgnoreCase))
        {
            var candidate = Path.Combine(AppContext.BaseDirectory, "Marfagenez.Workbench.exe");
            if (!File.Exists(candidate)) throw new InvalidOperationException("Workbench executable not found for MCP child call");
            executable = candidate;
        }
        var psi = new ProcessStartInfo(executable)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        foreach (var arg in command) psi.ArgumentList.Add(arg);
        if (!string.IsNullOrWhiteSpace(db)) { psi.ArgumentList.Add("--db"); psi.ArgumentList.Add(db); }
        psi.Environment["MZF_ACTOR"] = "system";
        using var process = Process.Start(psi) ?? throw new InvalidOperationException("failed to start Workbench child");
        var stdout = process.StandardOutput.ReadToEnd();
        var stderr = process.StandardError.ReadToEnd();
        process.WaitForExit(30000);
        if (!process.HasExited) { process.Kill(true); throw new TimeoutException("Workbench child timed out"); }
        return (process.ExitCode, stdout + stderr);
    }
}
