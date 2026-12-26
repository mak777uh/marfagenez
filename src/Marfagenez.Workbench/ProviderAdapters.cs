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
        var extracted = ExtractProviderMetadata(provider, body, providerId);
        if (extracted.TryGetValue("parse_error", out var parseError) && parseError is not null)
            throw new InvalidDataException("provider response parse failed: " + parseError);
        if (string.IsNullOrWhiteSpace(Convert.ToString(extracted.GetValueOrDefault("title"))))
            throw new InvalidDataException("provider response has no title");
        var rawSha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var sourceMode = isFixture ? "fixture" : "live";
        var storeRaw = IsTruthyOption(options, "store-raw");
        var rightsRecordId = options.GetValueOrDefault("rights-record");
        var rightsBasis = options.GetValueOrDefault("rights-basis");
        string? rightsBasisResolved = null;
        if (storeRaw)
        {
            if (string.IsNullOrWhiteSpace(rightsRecordId))
                throw new ArgumentException("--store-raw requires --rights-record ID (a registered sci_rights_record_v1 row)");
            var rights = QuerySingle(connection, "SELECT source,content_type,licence_uri,permission_reference,ownership_basis,scope,approved_by,approved_at,expires_at,revoked_at FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", rightsRecordId))
                ?? throw new ArgumentException("rights record not found: " + rightsRecordId);
            if (rights[9] is not DBNull && !string.IsNullOrWhiteSpace(Convert.ToString(rights[9])))
                throw new InvalidOperationException("rights record was revoked: " + rightsRecordId);
            if (!ExpiryCurrent(rights[8], DateTimeOffset.UtcNow))
                throw new InvalidOperationException("rights record expired or has malformed expiry: " + rightsRecordId);
            if (Convert.ToString(rights[1]) is not ("metadata" or "full_text" or "pdf"))
                throw new InvalidOperationException("--store-raw is not permitted by rights content_type: " + Convert.ToString(rights[1]));
            rightsBasisResolved = $"{Convert.ToString(rights[1])}:{Convert.ToString(rights[5])}";
        }
        var storedSha = storeRaw ? StoreCasBytes(Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing"), bytes) : null;
        var payload = JsonSerializer.Serialize(new { provider, provider_id = providerId, extracted, raw_sha256 = rawSha, artifact_ref = storedSha, endpoint, source_mode = sourceMode, fixture_sha256 = isFixture ? rawSha : null, raw_stored_in_cas = storeRaw, access_level = storeRaw ? "raw_response_explicitly_stored" : "metadata_only", rights_record_id = storeRaw ? rightsRecordId : null, rights_basis = rightsBasisResolved, rights_note = storeRaw ? rightsBasis : null, adapter_version = "v1" });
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

    private static Dictionary<string, object?> ExtractProviderMetadata(string provider, string body, string requestedId)
    {
        var result = new Dictionary<string, object?> { ["provider"] = provider };
        try
        {
            if (provider == "arxiv")
            {
                var document = XDocument.Parse(body);
                XNamespace atom = "http://www.w3.org/2005/Atom";
                var entries = document.Root?.Elements(atom + "entry").ToList() ?? new List<XElement>();
                var expectedArxiv = NormalizeArxivId(requestedId);
                var entry = entries.FirstOrDefault(candidate =>
                    string.Equals(NormalizeArxivId(candidate.Element(atom + "id")?.Value), expectedArxiv, StringComparison.OrdinalIgnoreCase));
                var title = entry?.Element(atom + "title")?.Value.Trim();
                if (entry is null || string.IsNullOrWhiteSpace(title) || string.Equals(title, "Error", StringComparison.OrdinalIgnoreCase))
                {
                    result["parse_error"] = "arXiv entry missing, error feed, or id does not match requested id";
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
            var identityError = ProviderIdentityError(provider, requestedId, result);
            if (identityError is not null) result["parse_error"] = identityError;
        }
        catch (Exception exception) when (exception is JsonException or System.Xml.XmlException)
        {
            result["parse_error"] = exception.Message;
        }
        return result;
    }

    private static string? NormalizeDoi(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var text = value.Trim();
        if (text.StartsWith("doi:", StringComparison.OrdinalIgnoreCase)) text = text[4..].Trim();
        if (Uri.TryCreate(text, UriKind.Absolute, out var uri) && uri.Host.EndsWith("doi.org", StringComparison.OrdinalIgnoreCase))
            text = uri.AbsolutePath.TrimStart('/');
        return text.ToLowerInvariant();
    }

    private static string NormalizeArxivId(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return "";
        var text = value.Trim();
        if (text.StartsWith("arXiv:", StringComparison.OrdinalIgnoreCase)) text = text[6..];
        var marker = text.IndexOf("/abs/", StringComparison.OrdinalIgnoreCase);
        if (marker < 0) marker = text.IndexOf("/pdf/", StringComparison.OrdinalIgnoreCase);
        if (marker >= 0) text = text[(marker + 5)..];
        if (text.EndsWith(".pdf", StringComparison.OrdinalIgnoreCase)) text = text[..^4];
        return System.Text.RegularExpressions.Regex.Replace(text, @"v\d+$", "", System.Text.RegularExpressions.RegexOptions.IgnoreCase).Trim('/').ToLowerInvariant();
    }

    private static string? NormalizeOpenAlexWorkId(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var text = value.Trim().TrimEnd('/');
        var slash = text.LastIndexOf('/');
        if (slash >= 0) text = text[(slash + 1)..];
        return text.StartsWith("W", StringComparison.OrdinalIgnoreCase) ? text.ToUpperInvariant() : null;
    }

    private static string? ProviderIdentityError(string provider, string requestedId, Dictionary<string, object?> extracted)
    {
        switch (provider)
        {
            case "crossref":
            case "datacite":
            {
                var expected = NormalizeDoi(requestedId);
                if (expected is null || !expected.StartsWith("10.", StringComparison.Ordinal)) return null;
                var actual = NormalizeDoi(Convert.ToString(extracted.GetValueOrDefault("doi")));
                return string.Equals(expected, actual, StringComparison.Ordinal) ? null : $"provider response DOI does not match requested id: expected {expected}, got {actual ?? "missing"}";
            }
            case "openalex":
            {
                var requested = requestedId.Trim();
                if (requested.StartsWith("doi:", StringComparison.OrdinalIgnoreCase) || requested.StartsWith("10.", StringComparison.Ordinal) ||
                    requested.Contains("doi.org/", StringComparison.OrdinalIgnoreCase))
                {
                    var expectedDoi = NormalizeDoi(requested);
                    var actualDoi = NormalizeDoi(Convert.ToString(extracted.GetValueOrDefault("doi")));
                    return string.Equals(expectedDoi, actualDoi, StringComparison.Ordinal) ? null : $"OpenAlex response DOI does not match requested id: expected {expectedDoi}, got {actualDoi ?? "missing"}";
                }
                var expectedWork = NormalizeOpenAlexWorkId(requested);
                if (expectedWork is null) return null;
                var actualWork = NormalizeOpenAlexWorkId(Convert.ToString(extracted.GetValueOrDefault("url")));
                return string.Equals(expectedWork, actualWork, StringComparison.Ordinal) ? null : $"OpenAlex response id does not match requested id: expected {expectedWork}, got {actualWork ?? "missing"}";
            }
            case "arxiv":
            {
                var expected = NormalizeArxivId(requestedId);
                var actual = NormalizeArxivId(Convert.ToString(extracted.GetValueOrDefault("url")));
                return string.Equals(expected, actual, StringComparison.Ordinal) ? null : "arXiv entry id does not match requested id";
            }
            default:
                return null;
        }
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
