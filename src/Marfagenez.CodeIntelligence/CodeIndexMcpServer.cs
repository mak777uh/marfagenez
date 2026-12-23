using System.Text.Json;

namespace Marfagenez.CodeIntelligence;

/// <summary>
/// Minimal MCP stdio server with a fixed workspace and a read-only SQLite store.
/// No index/rebuild/SQL/filesystem-write tools are exposed.
/// </summary>
public sealed class CodeIndexMcpServer
{
    private const string ProtocolVersion = "2025-11-25";
    private const string ServerVersion = "0.2.0";

    private readonly CodeIndexStore _store;
    private readonly string _workspaceId;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public CodeIndexMcpServer(string indexRoot, string workspaceRoot)
    {
        _workspaceId = WorkspaceScanner.ComputeWorkspaceId(workspaceRoot);
        _store = new CodeIndexStore(indexRoot, workspaceRoot, readOnly: true);
        var activeStatus = _store.GetStatus();
        if (!activeStatus.HasActiveGeneration)
        {
            throw new InvalidOperationException("The read-only MCP server requires an active index generation for its assigned workspace.");
        }
    }

    public int Run()
    {
        string? line;
        while ((line = Console.In.ReadLine()) is not null)
        {
            var response = HandleMessage(line);
            if (response is null)
            {
                continue;
            }

            Console.Out.WriteLine(response);
            Console.Out.Flush();
        }

        return 0;
    }

    /// <summary>
    /// Handles one newline-delimited JSON-RPC message. Public to allow deterministic
    /// protocol tests without spawning an interactive stdio process.
    /// </summary>
    public string? HandleMessage(string message)
    {
        JsonElement id = default;
        var hasId = false;

        try
        {
            using var document = JsonDocument.Parse(message);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("method", out var methodElement) ||
                methodElement.ValueKind != JsonValueKind.String)
            {
                return WriteError(hasId: false, id, -32600, "Invalid JSON-RPC request.");
            }

            if (root.TryGetProperty("id", out var idElement))
            {
                hasId = true;
                id = idElement.Clone();
            }

            var method = methodElement.GetString()!;
            if (method.StartsWith("notifications/", StringComparison.Ordinal))
            {
                return null;
            }

            if (!hasId)
            {
                return null;
            }

            object result = method switch
            {
                "initialize" => HandleInitialize(root),
                "ping" => new Dictionary<string, object?>(),
                "tools/list" => new { tools = GetTools() },
                "tools/call" => HandleToolCall(root),
                _ => throw new UnknownMethodException(method)
            };

            return WriteResult(id, result);
        }
        catch (UnknownMethodException exception)
        {
            return WriteError(hasId, id, -32601, exception.Message);
        }
        catch (JsonException exception)
        {
            return WriteError(hasId, id, -32700, "Invalid JSON: " + exception.Message);
        }
        catch (Exception exception)
        {
            return WriteError(hasId, id, -32603, "MCP request failed: " + exception.Message);
        }
    }

    private static object HandleInitialize(JsonElement root)
    {
        var requestedVersion = ProtocolVersion;
        if (root.TryGetProperty("params", out var parameters) &&
            parameters.ValueKind == JsonValueKind.Object &&
            parameters.TryGetProperty("protocolVersion", out var requested) &&
            requested.ValueKind == JsonValueKind.String)
        {
            var candidate = requested.GetString();
            if (candidate is "2025-11-25" or "2024-11-05")
            {
                requestedVersion = candidate;
            }
        }

        return new
        {
            protocolVersion = requestedVersion,
            capabilities = new
            {
                tools = new
                {
                    listChanged = false
                }
            },
            serverInfo = new
            {
                name = "marfagenez-code-intelligence",
                version = ServerVersion
            },
            instructions = "Read-only source-index queries for one fixed workspace. Results are derived from a rebuildable index and report freshnessState=NOT_RECHECKED. No indexing, arbitrary paths, SQL or write tools are available."
        };
    }

    private object HandleToolCall(JsonElement root)
    {
        if (!root.TryGetProperty("params", out var parameters) ||
            parameters.ValueKind != JsonValueKind.Object ||
            !parameters.TryGetProperty("name", out var nameElement) ||
            nameElement.ValueKind != JsonValueKind.String)
        {
            return ToolError("tools/call requires params.name.");
        }

        var name = nameElement.GetString()!;
        var arguments = parameters.TryGetProperty("arguments", out var args)
            ? args
            : EmptyObject();

        try
        {
            object payload = name switch
            {
                "code.status" => QueryStatus(arguments),
                "code.coverage" => QueryCoverage(arguments),
                "code.files" => QueryFiles(arguments),
                "code.symbols" => QuerySymbols(arguments),
                "code.calls" => QueryRelations(arguments, "CALLS"),
                "code.references" => QueryRelations(arguments, "REFERENCES"),
                _ => throw new ArgumentException("Unknown or unavailable tool: " + name)
            };

            return ToolSuccess(payload);
        }
        catch (Exception exception) when (
            exception is ArgumentException or
            InvalidOperationException or
            IOException or
            UnauthorizedAccessException or
            System.ComponentModel.Win32Exception or
            Microsoft.Data.Sqlite.SqliteException)
        {
            return ToolError(exception.Message);
        }
    }

    private object QueryStatus(JsonElement arguments)
    {
        EnsureOnlyProperties(arguments);
        var status = _store.GetStatus();
        return new
        {
            workspaceId = _workspaceId,
            snapshotId = status.SnapshotId,
            generationId = status.GenerationId,
            engineVersion = status.EngineVersion,
            coverageState = status.CoverageState ?? "NOT_INDEXED",
            freshnessState = "NOT_RECHECKED",
            status
        };
    }

    private object QueryCoverage(JsonElement arguments)
    {
        EnsureOnlyProperties(arguments);
        var status = _store.GetStatus();
        var parsers = status.GenerationId.HasValue
            ? _store.GetParserCoverage(status.GenerationId.Value)
            : Array.Empty<ParserCoverage>();

        return new
        {
            workspaceId = _workspaceId,
            snapshotId = status.SnapshotId,
            generationId = status.GenerationId,
            engineVersion = status.EngineVersion,
            coverageState = status.CoverageState ?? "NOT_INDEXED",
            freshnessState = "NOT_RECHECKED",
            parsers
        };
    }

    private object QueryFiles(JsonElement arguments)
    {
        EnsureOnlyProperties(arguments, "contains", "language", "limit");
        var contains = GetOptionalString(arguments, "contains", 256);
        var language = GetOptionalString(arguments, "language", 64);
        var limit = GetLimit(arguments);

        var status = _store.GetStatus();
        var files = _store.SearchFiles(contains, language, limit);
        return new
        {
            workspaceId = _workspaceId,
            snapshotId = status.SnapshotId,
            generationId = status.GenerationId,
            engineVersion = status.EngineVersion,
            coverageState = status.CoverageState ?? "NOT_INDEXED",
            freshnessState = "NOT_RECHECKED",
            limit,
            files
        };
    }

    private object QuerySymbols(JsonElement arguments)
    {
        EnsureOnlyProperties(arguments, "contains", "kind", "limit");
        var contains = GetOptionalString(arguments, "contains", 512);
        var kind = GetOptionalString(arguments, "kind", 64);
        var limit = GetLimit(arguments);

        var status = _store.GetStatus();
        var symbols = _store.SearchSymbols(contains, kind, limit);
        return new
        {
            workspaceId = _workspaceId,
            snapshotId = status.SnapshotId,
            generationId = status.GenerationId,
            engineVersion = status.EngineVersion,
            coverageState = status.CoverageState ?? "NOT_INDEXED",
            freshnessState = "NOT_RECHECKED",
            limit,
            symbols
        };
    }

    private object QueryRelations(JsonElement arguments, string relationKind)
    {
        EnsureOnlyProperties(arguments, "symbol", "limit");
        var symbol = GetRequiredString(arguments, "symbol", 512);
        var limit = GetLimit(arguments);

        var status = _store.GetStatus();
        var relations = _store.SearchIncomingRelations(symbol, relationKind, limit);
        return new
        {
            workspaceId = _workspaceId,
            snapshotId = status.SnapshotId,
            generationId = status.GenerationId,
            engineVersion = status.EngineVersion,
            coverageState = status.CoverageState ?? "NOT_INDEXED",
            freshnessState = "NOT_RECHECKED",
            limit,
            relations
        };
    }

    private static object[] GetTools() =>
    [
        new
        {
            name = "code.status",
            description = "Read the active index generation, source snapshot and coverage summary. Does not rescan source files.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchema()
        },
        new
        {
            name = "code.coverage",
            description = "Read language/parser coverage and explicit semantic-context limits for the active generation.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchema()
        },
        new
        {
            name = "code.files",
            description = "Search indexed repository-relative file paths. Returns bounded paths, language ids, sizes and SHA-256 values.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchema(
                ("contains", StringSchema(256)),
                ("language", StringSchema(64)),
                ("limit", IntegerSchema(1, 200)))
        },
        new
        {
            name = "code.symbols",
            description = "Search indexed source symbol definitions by name or qualified-name substring and optional symbol kind.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchema(
                ("contains", StringSchema(512)),
                ("kind", StringSchema(64)),
                ("limit", IntegerSchema(1, 200)))
        },
        new
        {
            name = "code.calls",
            description = "Find incoming call sites for an exact indexed symbol name or qualified name.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchemaWithRequired(
                ["symbol"],
                ("symbol", StringSchema(512)),
                ("limit", IntegerSchema(1, 200)))
        },
        new
        {
            name = "code.references",
            description = "Find incoming compiler-resolved source references for an exact indexed symbol name or qualified name.",
            annotations = ReadOnlyAnnotations(),
            inputSchema = ObjectSchemaWithRequired(
                ["symbol"],
                ("symbol", StringSchema(512)),
                ("limit", IntegerSchema(1, 200)))
        }
    ];

    private static object ObjectSchema(
        params (string Name, object Schema)[] properties) =>
        ObjectSchema(properties, required: []);

    private static object ObjectSchema(
        (string Name, object Schema)[] properties,
        string[] required)
    {
        var propertyMap = properties.ToDictionary(item => item.Name, item => item.Schema);
        return new
        {
            type = "object",
            properties = propertyMap,
            required,
            additionalProperties = false
        };
    }

    private static object ObjectSchemaWithRequired(
        string[] required,
        params (string Name, object Schema)[] properties) =>
        ObjectSchema(properties, required);

    private static object ReadOnlyAnnotations() =>
        new
        {
            readOnlyHint = true,
            destructiveHint = false,
            idempotentHint = true,
            openWorldHint = false
        };

    private static object StringSchema(int maxLength) =>
        new { type = "string", maxLength };

    private static object IntegerSchema(int minimum, int maximum) =>
        new { type = "integer", minimum, maximum };

    private static JsonElement EmptyObject()
    {
        using var document = JsonDocument.Parse("{}");
        return document.RootElement.Clone();
    }

    private static void EnsureOnlyProperties(JsonElement arguments, params string[] allowed)
    {
        if (arguments.ValueKind != JsonValueKind.Object)
        {
            throw new ArgumentException("Tool arguments must be a JSON object.");
        }

        var allowedSet = new HashSet<string>(allowed, StringComparer.Ordinal);
        foreach (var property in arguments.EnumerateObject())
        {
            if (!allowedSet.Contains(property.Name))
            {
                throw new ArgumentException("Unsupported tool argument: " + property.Name);
            }
        }
    }

    private static string? GetOptionalString(JsonElement arguments, string name, int maximumLength)
    {
        if (!arguments.TryGetProperty(name, out var value))
        {
            return null;
        }

        if (value.ValueKind != JsonValueKind.String)
        {
            throw new ArgumentException(name + " must be a string.");
        }

        var result = value.GetString()!;
        if (result.Length > maximumLength)
        {
            throw new ArgumentException(name + " exceeds its maximum length.");
        }

        return result;
    }

    private static string GetRequiredString(JsonElement arguments, string name, int maximumLength)
    {
        var result = GetOptionalString(arguments, name, maximumLength);
        if (string.IsNullOrWhiteSpace(result))
        {
            throw new ArgumentException(name + " is required.");
        }

        return result;
    }

    private static int GetLimit(JsonElement arguments)
    {
        if (!arguments.TryGetProperty("limit", out var value))
        {
            return 50;
        }

        if (value.ValueKind != JsonValueKind.Number ||
            !value.TryGetInt32(out var limit) ||
            limit is < 1 or > 200)
        {
            throw new ArgumentException("limit must be an integer from 1 through 200.");
        }

        return limit;
    }

    private static object ToolSuccess(object payload) =>
        new
        {
            content = new[]
            {
                new
                {
                    type = "text",
                    text = JsonSerializer.Serialize(payload, JsonOptions)
                }
            },
            isError = false
        };

    private static object ToolError(string message) =>
        new
        {
            content = new[]
            {
                new
                {
                    type = "text",
                    text = message
                }
            },
            isError = true
        };

    private static string WriteResult(JsonElement id, object result) =>
        JsonSerializer.Serialize(new
        {
            jsonrpc = "2.0",
            id,
            result
        }, JsonOptions);

    private static string WriteError(bool hasId, JsonElement id, int code, string message)
    {
        if (!hasId)
        {
            return JsonSerializer.Serialize(new
            {
                jsonrpc = "2.0",
                id = (object?)null,
                error = new { code, message }
            }, JsonOptions);
        }

        return JsonSerializer.Serialize(new
        {
            jsonrpc = "2.0",
            id,
            error = new { code, message }
        }, JsonOptions);
    }

    private sealed class UnknownMethodException : Exception
    {
        public UnknownMethodException(string method)
            : base("Method not found: " + method)
        {
        }
    }
}
