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
                AddOptionalOption(command, arguments, "tier", "--tier");
                AddOptionalNumber(command, arguments, "token_budget", "--token-budget");
                break;
            case "mzf_health": command.Add("health"); break;
            case "mzf_system_brief": command.Add("system"); command.Add("brief"); break;
            case "mzf_graph_lineage":
                command.Add("graph"); command.Add("lineage"); command.Add(RequiredArg(arguments, "object_id"));
                break;
            case "mzf_graph_impact":
                command.Add("graph"); command.Add("impact"); command.Add(RequiredArg(arguments, "object_id"));
                break;
            case "mzf_graph_conflicts": command.Add("graph"); command.Add("conflicts"); break;
            case "mzf_audit_coverage":
                command.Add("audit"); command.Add("coverage"); command.Add(RequiredArg(arguments, "audit_id"));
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
            case "mzf_work_claim":
                command.Add("work"); command.Add("claim"); command.Add(RequiredArg(arguments, "id")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                break;
            case "mzf_work_heartbeat":
                command.Add("work"); command.Add("heartbeat"); command.Add(RequiredArg(arguments, "id")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                AddOptionalOption(command, arguments, "lease_seconds", "--lease-seconds");
                break;
            case "mzf_work_finish":
                var finishStatus = OptionalArg(arguments, "status") ?? "done";
                if (finishStatus is not ("done" or "failed" or "cancelled")) throw new InvalidOperationException("status must be done|failed|cancelled");
                command.Add("work"); command.Add(finishStatus is "done" ? "done" : finishStatus is "failed" ? "fail" : "cancel"); command.Add(RequiredArg(arguments, "id")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                AddOptionalOption(command, arguments, "result_ref", "--result-ref");
                break;
            case "mzf_work_accept":
                command.Add("work"); command.Add("accept"); command.Add(RequiredArg(arguments, "id")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                AddOptionalOption(command, arguments, "rationale", "--rationale");
                break;
            case "mzf_msg_send":
                command.Add("msg"); command.Add("send"); command.Add(RequiredArg(arguments, "to")); command.Add(RequiredArg(arguments, "body")); command.Add("--from"); command.Add(BoundCabinet(defaultCabinet));
                AddOptionalOption(command, arguments, "type", "--type");
                AddOptionalOption(command, arguments, "thread", "--thread");
                AddOptionalOption(command, arguments, "key", "--key");
                break;
            case "mzf_msg_ack":
                command.Add("msg"); command.Add("ack"); command.Add(RequiredArg(arguments, "id")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                break;
            case "mzf_artifact_put":
                command.Add("artifact"); command.Add("put"); command.Add(RequiredArg(arguments, "path")); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet));
                AddOptionalOption(command, arguments, "kind", "--kind");
                break;
            case "mzf_checkpoint_add":
                command.Add("checkpoint"); command.Add("add"); command.Add("--cabinet"); command.Add(BoundCabinet(defaultCabinet)); command.Add("--summary"); command.Add(RequiredArg(arguments, "summary"));
                AddOptionalOption(command, arguments, "work_item", "--work-item");
                AddOptionalOption(command, arguments, "cursor", "--cursor");
                break;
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

    private static void AddOptionalNumber(List<string> command, JsonElement arguments, string name, string option)
    {
        if (arguments.ValueKind == JsonValueKind.Object && arguments.TryGetProperty(name, out var value) &&
            (value.ValueKind == JsonValueKind.Number || value.ValueKind == JsonValueKind.String))
        {
            command.Add(option);
            command.Add(value.ValueKind == JsonValueKind.Number ? value.GetRawText() : value.GetString()!);
        }
    }

    private static string? OptionalArg(JsonElement arguments, string name)
        => arguments.ValueKind == JsonValueKind.Object && arguments.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;

    private static string RequiredArg(JsonElement arguments, string name)
        => OptionalArg(arguments, name) ?? throw new InvalidOperationException("tool argument is required: " + name);

    private static string BoundCabinet(string? cabinet)
        => string.IsNullOrWhiteSpace(cabinet) ? throw new InvalidOperationException("start mcp with --cabinet CABINET for mutating tools") : cabinet;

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
            Tool("mzf_context_bundle", "Return role ContextBundle v1 with explicit tier and token budget.", new { cabinet = new { type = "string" }, tier = new { type = "string", @enum = new[] { "t0", "t1", "full" } }, token_budget = new { type = "integer", minimum = 1 } }, new[] { "cabinet" }),
            Tool("mzf_health", "Return Workbench health summary derived from the DB.", new { }, Array.Empty<string>()),
            Tool("mzf_system_brief", "Return system brief derived from the DB.", new { }, Array.Empty<string>()),
            Tool("mzf_graph_lineage", "Return typed incoming/outgoing graph links for an object.", new { object_id = new { type = "string" } }, new[] { "object_id" }),
            Tool("mzf_graph_impact", "Return downstream typed graph impact for an object.", new { object_id = new { type = "string" } }, new[] { "object_id" }),
            Tool("mzf_graph_conflicts", "Return visible contradiction links.", new { }, Array.Empty<string>()),
            Tool("mzf_audit_coverage", "Return disposition and follow-up coverage for an audit.", new { audit_id = new { type = "string" } }, new[] { "audit_id" }),
            Tool("mzf_goal_list", "List goals.", new { }, Array.Empty<string>()),
            Tool("mzf_work_list", "List WorkItems.", new { role = new { type = "string" }, status = new { type = "string" } }, Array.Empty<string>()),
            Tool("mzf_msg_inbox", "List unacknowledged messages for a cabinet.", new { cabinet = new { type = "string" } }, new[] { "cabinet" }),
            Tool("mzf_artifact_list", "List CAS artifacts.", new { }, Array.Empty<string>()),
            Tool("mzf_event_verify", "Verify the event hash chain.", new { }, Array.Empty<string>()),
            Tool("mzf_work_claim", "Claim a WorkItem for the bound cabinet.", new { id = new { type = "string" } }, new[] { "id" }),
            Tool("mzf_work_heartbeat", "Renew the lease for a WorkItem owned by the bound cabinet.", new { id = new { type = "string" }, lease_seconds = new { type = "integer" } }, new[] { "id" }),
            Tool("mzf_work_finish", "Finish a WorkItem (done/failed/cancelled) as the bound cabinet.", new { id = new { type = "string" }, status = new { type = "string", @enum = new[] { "done", "failed", "cancelled" } }, result_ref = new { type = "string" } }, new[] { "id" }),
            Tool("mzf_work_accept", "Accept a submitted WorkItem as Main.", new { id = new { type = "string" }, rationale = new { type = "string" } }, new[] { "id" }),
            Tool("mzf_msg_send", "Send a message from the bound cabinet.", new { to = new { type = "string" }, body = new { type = "string" }, type = new { type = "string" }, thread = new { type = "string" }, key = new { type = "string" } }, new[] { "to", "body" }),
            Tool("mzf_msg_ack", "Acknowledge a message for the bound cabinet.", new { id = new { type = "string" } }, new[] { "id" }),
            Tool("mzf_artifact_put", "Store a local file as a CAS artifact (bound cabinet).", new { path = new { type = "string" }, kind = new { type = "string" } }, new[] { "path" }),
            Tool("mzf_checkpoint_add", "Add a structured checkpoint for the bound cabinet.", new { summary = new { type = "string" }, work_item = new { type = "string" }, cursor = new { type = "string" } }, new[] { "summary" })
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
        var stdoutTask = process.StandardOutput.ReadToEndAsync();
        var stderrTask = process.StandardError.ReadToEndAsync();
        if (!process.WaitForExit(30000))
        {
            try { process.Kill(true); } catch { }
            throw new TimeoutException("Workbench child timed out");
        }
        if (!stdoutTask.Wait(5000) || !stderrTask.Wait(5000)) throw new TimeoutException("Workbench child output drain timed out");
        var stdout = stdoutTask.Result;
        var stderr = stderrTask.Result;
        return (process.ExitCode, stdout + stderr);
    }
}
