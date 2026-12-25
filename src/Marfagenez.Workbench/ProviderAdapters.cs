using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Xml.Linq;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] ProviderOrderV1 = { "openalex", "crossref", "arxiv", "datacite" };

    private static int SciProviderCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "fetch") throw new ArgumentException("usage: sci provider fetch <snapshot-id> --provider openalex|crossref|arxiv|datacite --id ID [--file JSON_OR_XML] [--endpoint URL]");
        RequireRoleActor(connection, options, "literature");
        var snapshotId = args[1];
        var provider = (options.GetValueOrDefault("provider") ?? throw new ArgumentException("--provider is required")).ToLowerInvariant();
        if (!ProviderOrderV1.Contains(provider)) throw new ArgumentException("provider must be openalex|crossref|arxiv|datacite");
        var providerId = options.GetValueOrDefault("id") ?? throw new ArgumentException("--id is required");
        var endpoint = options.GetValueOrDefault("endpoint") ?? DefaultProviderEndpoint(provider, providerId);
        byte[] bytes;
        int? httpStatus = null;
        var isFixture = options.TryGetValue("file", out var file);
        if (isFixture)
        {
            if (!File.Exists(file)) throw new FileNotFoundException("provider fixture file not found", file);
            if (new FileInfo(file).Length > 4 * 1024 * 1024) throw new InvalidDataException("provider response exceeds 4 MiB metadata budget");
            bytes = File.ReadAllBytes(file);
        }
        else
        {
            using var client = new HttpClient
            {
                Timeout = TimeSpan.FromSeconds(options.TryGetValue("timeout-seconds", out var rawTimeout) && int.TryParse(rawTimeout, out var timeout) && timeout > 0 ? timeout : 20),
                MaxResponseContentBufferSize = 4 * 1024 * 1024
            };
            client.DefaultRequestHeaders.UserAgent.ParseAdd("Marfagenez-Workbench/0.1 (scientific metadata adapter)");
            using var response = client.GetAsync(endpoint).GetAwaiter().GetResult();
            httpStatus = (int)response.StatusCode;
            bytes = response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult();
            if (!response.IsSuccessStatusCode) throw new InvalidOperationException($"provider {provider} returned HTTP {httpStatus}");
        }
        if (bytes.Length > 4 * 1024 * 1024) throw new InvalidDataException("provider response exceeds 4 MiB metadata budget");
        var body = Encoding.UTF8.GetString(bytes);
        var extracted = ExtractProviderMetadata(provider, body);
        if (extracted.TryGetValue("parse_error", out var parseError) && parseError is not null)
            throw new InvalidDataException("provider response parse failed: " + parseError);
        if (string.IsNullOrWhiteSpace(Convert.ToString(extracted.GetValueOrDefault("title"))))
            throw new InvalidDataException("provider response has no title");
        var rawSha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var sourceMode = isFixture ? "fixture" : "live";
        var storeRaw = options.ContainsKey("store-raw");
        var rightsBasis = options.GetValueOrDefault("rights-basis");
        if (storeRaw && string.IsNullOrWhiteSpace(rightsBasis))
            throw new ArgumentException("--store-raw requires --rights-basis TEXT (explicit license/rights confirmation)");
        var storedSha = storeRaw ? StoreCasBytes(Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing"), bytes) : null;
        var payload = JsonSerializer.Serialize(new { provider, provider_id = providerId, extracted, raw_sha256 = rawSha, artifact_ref = storedSha, endpoint, source_mode = sourceMode, fixture_sha256 = isFixture ? rawSha : null, raw_stored_in_cas = storeRaw, access_level = storeRaw ? "raw_response_explicitly_stored" : "metadata_only", rights_basis = storeRaw ? rightsBasis : null, adapter_version = "v1" });
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_provider_snapshot_v1(snapshot_id,provider,endpoint,query,retrieved_at,http_status,raw_sha256,artifact_ref,payload_json) VALUES(@id,@provider,@endpoint,@query,@now,@status,@sha,@artifact,@payload)";
            cmd.Parameters.AddWithValue("@id", snapshotId);
            cmd.Parameters.AddWithValue("@provider", provider);
            cmd.Parameters.AddWithValue("@endpoint", endpoint);
            cmd.Parameters.AddWithValue("@query", providerId);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@status", (object?)httpStatus ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@sha", rawSha);
            cmd.Parameters.AddWithValue("@artifact", (object?)storedSha ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@payload", payload);
            cmd.ExecuteNonQuery();
        }
        if (storeRaw && storedSha is not null) InsertArtifactRow(connection, transaction, storedSha, bytes.LongLength, "provider-raw:" + provider, endpoint);
        LogV1Row(connection, transaction, "sci_provider_snapshot_v1", "snapshot_id", snapshotId);
        LogEvent(connection, "sci.provider.snapshot.added", JsonSerializer.Serialize(new { id = snapshotId, provider, provider_id = providerId, raw_sha256 = rawSha, source_mode = sourceMode, http_status = httpStatus }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, snapshot_id = snapshotId, provider, provider_id = providerId, source_mode = sourceMode, http_status = httpStatus, raw_sha256 = rawSha, raw_stored_in_cas = storeRaw, extracted });
        return 0;
    }

    private static string DefaultProviderEndpoint(string provider, string id) => provider switch
    {
        "crossref" => "https://api.crossref.org/works/" + Uri.EscapeDataString(id),
        "openalex" => DefaultOpenAlexEndpoint(id),
        "arxiv" => "https://export.arxiv.org/api/query?id_list=" + Uri.EscapeDataString(id),
        "datacite" => "https://api.datacite.org/dois/" + Uri.EscapeDataString(id),
        _ => throw new ArgumentException("unknown provider")
    };

    private static Dictionary<string, object?> ExtractProviderMetadata(string provider, string body)
    {
        var result = new Dictionary<string, object?> { ["provider"] = provider };
        try
        {
            if (provider == "arxiv")
            {
                var document = XDocument.Parse(body);
                XNamespace atom = "http://www.w3.org/2005/Atom";
                var entry = document.Root?.Element(atom + "entry");
                var title = entry?.Element(atom + "title")?.Value.Trim();
                if (entry is null || string.IsNullOrWhiteSpace(title) || string.Equals(title, "Error", StringComparison.OrdinalIgnoreCase))
                {
                    result["parse_error"] = "arXiv entry missing or error feed";
                    return result;
                }
                result["title"] = title;
                var published = entry?.Element(atom + "published")?.Value;
                result["year"] = published is not null && published.Length >= 4 && int.TryParse(published[..4], out var year) ? year : null;
                XNamespace arxiv = "http://arxiv.org/schemas/atom";
                result["doi"] = entry?.Element(arxiv + "doi")?.Value;
                result["url"] = entry?.Element(atom + "id")?.Value;
                return result;
            }
            using var json = JsonDocument.Parse(body);
            var root = json.RootElement;
            if (provider == "crossref")
            {
                var message = root.TryGetProperty("message", out var m) ? m : root;
                result["title"] = FirstTitle(message, "title");
                result["doi"] = StringAt(message, "DOI");
                result["url"] = StringAt(message, "URL");
                result["container"] = FirstTitle(message, "container-title");
                if (message.TryGetProperty("issued", out var issued) && issued.TryGetProperty("date-parts", out var parts) && parts.ValueKind == JsonValueKind.Array && parts.GetArrayLength() > 0 && parts[0].ValueKind == JsonValueKind.Array && parts[0].GetArrayLength() > 0)
                    result["year"] = parts[0][0].TryGetInt32(out var y) ? y : null;
            }
            else if (provider == "openalex")
            {
                result["title"] = StringAt(root, "title");
                result["doi"] = StringAt(root, "doi");
                result["url"] = StringAt(root, "id");
                result["year"] = root.TryGetProperty("publication_year", out var py) && py.TryGetInt32(out var y) ? y : null;
                if (root.TryGetProperty("primary_location", out var location) && location.TryGetProperty("source", out var source))
                    result["container"] = StringAt(source, "display_name");
            }
            else if (provider == "datacite")
            {
                var data = root.TryGetProperty("data", out var d) ? d : root;
                var attributes = data.TryGetProperty("attributes", out var a) ? a : data;
                result["title"] = FirstTitle(attributes, "titles");
                result["doi"] = StringAt(attributes, "doi");
                result["url"] = StringAt(attributes, "url");
                result["year"] = attributes.TryGetProperty("publicationYear", out var py) && py.TryGetInt32(out var y) ? y : null;
                result["publisher"] = StringAt(attributes, "publisher");
            }
        }
        catch (Exception exception) when (exception is JsonException or System.Xml.XmlException)
        {
            result["parse_error"] = exception.Message;
        }
        return result;
    }

    private static string DefaultOpenAlexEndpoint(string id)
    {
        if (id.StartsWith("https://openalex.org/", StringComparison.OrdinalIgnoreCase))
            return "https://api.openalex.org/works/" + Uri.EscapeDataString(id[(id.LastIndexOf('/') + 1)..]);
        if (id.StartsWith("https://doi.org/", StringComparison.OrdinalIgnoreCase))
            return "https://api.openalex.org/works/doi:" + Uri.EscapeDataString(id["https://doi.org/".Length..]);
        if (id.StartsWith("http://doi.org/", StringComparison.OrdinalIgnoreCase))
            return "https://api.openalex.org/works/doi:" + Uri.EscapeDataString(id["http://doi.org/".Length..]);
        if (id.StartsWith("doi:", StringComparison.OrdinalIgnoreCase))
            return "https://api.openalex.org/works/doi:" + Uri.EscapeDataString(id["doi:".Length..]);
        if (id.StartsWith("10.", StringComparison.Ordinal))
            return "https://api.openalex.org/works/doi:" + Uri.EscapeDataString(id);
        return "https://api.openalex.org/works/" + Uri.EscapeDataString(id);
    }

    private static string? StringAt(JsonElement element, string name)
        => element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String ? value.GetString() : null;

    private static string? FirstTitle(JsonElement element, string name)
    {
        if (!element.TryGetProperty(name, out var property)) return null;
        if (property.ValueKind == JsonValueKind.String) return property.GetString();
        if (property.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in property.EnumerateArray())
            {
                if (item.ValueKind == JsonValueKind.String) return item.GetString();
                if (item.ValueKind == JsonValueKind.Object && item.TryGetProperty("title", out var title) && title.ValueKind == JsonValueKind.String) return title.GetString();
            }
        }
        return null;
    }
}
