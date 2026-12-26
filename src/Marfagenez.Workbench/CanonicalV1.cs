using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static string NormalizeTextV1(string text)
    {
        var normalized = text.Replace("\r\n", "\n").Replace("\r", "\n").Normalize(NormalizationForm.FormC);
        return normalized;
    }

    private static string Sha256CanonicalTextFile(string path)
        => Sha256(NormalizeTextV1(File.ReadAllText(path, Encoding.UTF8)));

    public static string CanonicalTextFileSha256(string path) => Sha256CanonicalTextFile(path);

    private static string CanonicalJsonV1(string json, bool omitLegacyProvenance = false)
    {
        using var document = JsonDocument.Parse(json);
        var builder = new StringBuilder();
        WriteCanonicalJson(document.RootElement, builder, omitLegacyProvenance);
        return builder.ToString();
    }

    private static void WriteCanonicalJson(JsonElement element, StringBuilder builder, bool omitLegacyProvenance)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                builder.Append('{');
                var first = true;
                foreach (var property in element.EnumerateObject().OrderBy(p => p.Name, StringComparer.Ordinal))
                {
                    if (omitLegacyProvenance && element.ValueKind == JsonValueKind.Object && string.Equals(property.Name, "legacy_provenance", StringComparison.Ordinal))
                        continue;
                    if (!first) builder.Append(',');
                    first = false;
                    builder.Append(JsonSerializer.Serialize(NormalizeTextV1(property.Name)));
                    builder.Append(':');
                    WriteCanonicalJson(property.Value, builder, omitLegacyProvenance);
                }
                builder.Append('}');
                break;
            case JsonValueKind.Array:
                builder.Append('[');
                var firstItem = true;
                foreach (var item in element.EnumerateArray())
                {
                    if (!firstItem) builder.Append(',');
                    firstItem = false;
                    WriteCanonicalJson(item, builder, omitLegacyProvenance);
                }
                builder.Append(']');
                break;
            case JsonValueKind.String:
                builder.Append(JsonSerializer.Serialize(NormalizeTextV1(element.GetString() ?? string.Empty)));
                break;
            case JsonValueKind.Number:
                builder.Append(element.GetRawText());
                break;
            case JsonValueKind.True:
                builder.Append("true");
                break;
            case JsonValueKind.False:
                builder.Append("false");
                break;
            case JsonValueKind.Null:
                builder.Append("null");
                break;
            default:
                throw new InvalidOperationException("unsupported JSON value in canonicalization");
        }
    }

    private static string ValidateAssertionContextV1(SqliteConnection connection, string kind, string? contextJson)
    {
        var raw = contextJson ?? "{}";
        JsonDocument document;
        try { document = JsonDocument.Parse(raw); }
        catch (JsonException) { throw new ArgumentException("--context must be valid JSON"); }
        using (document)
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                throw new ArgumentException("--context must be a JSON object");
            var root = document.RootElement;
            var allowedContextFields = new HashSet<string>(StringComparer.Ordinal) { "scope", "justification", "non_vacuity_witness", "assumptions", "extensions", "source", "source_sha256", "formula_lean" };
            foreach (var property in root.EnumerateObject())
                if (!allowedContextFields.Contains(property.Name))
                    throw new ArgumentException("--context has unknown top-level field: " + property.Name + " (use extensions for forward-compatible metadata)");
            string? RequiredString(string name)
            {
                if (!root.TryGetProperty(name, out var value) || value.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(value.GetString()))
                    throw new ArgumentException($"--context requires non-empty string '{name}' for kind {kind}");
                return value.GetString()!;
            }
            RequiredString("scope");
            if (kind == "formula")
                RequiredString("formula_lean");
            if (kind is "axiom" or "assumption")
            {
                RequiredString("justification");
                if (!root.TryGetProperty("non_vacuity_witness", out var witness) || witness.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined ||
                    (witness.ValueKind == JsonValueKind.String && string.IsNullOrWhiteSpace(witness.GetString())) ||
                    (witness.ValueKind == JsonValueKind.Object && !witness.EnumerateObject().Any()) ||
                    (witness.ValueKind is not (JsonValueKind.String or JsonValueKind.Object)))
                    throw new ArgumentException("--context requires non-empty non_vacuity_witness for axiom/assumption");
            }
            if (root.TryGetProperty("assumptions", out var assumptions))
            {
                if (assumptions.ValueKind != JsonValueKind.Array) throw new ArgumentException("--context assumptions must be an array of assertion ids");
                var seenAssumptions = new HashSet<string>(StringComparer.Ordinal);
                foreach (var assumption in assumptions.EnumerateArray())
                {
                    if (assumption.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(assumption.GetString()))
                        throw new ArgumentException("--context assumptions must contain assertion ids");
                    var assumptionId = assumption.GetString()!;
                    if (!seenAssumptions.Add(assumptionId)) throw new ArgumentException("--context assumptions must not contain duplicates: " + assumptionId);
                    var assumptionRow = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", assumptionId))
                        ?? throw new ArgumentException("--context assumption assertion not found: " + assumptionId);
                    if (Convert.ToString(assumptionRow[0]) is not ("assumption" or "axiom"))
                        throw new ArgumentException("--context assumptions must reference only assertions with kind assumption or axiom: " + assumptionId);
                }
            }
            return CanonicalJsonV1(raw);
        }
    }

    private static string AssertionSemanticHashV1(string kind, string statement, string canonicalContext)
    {
        using var contextDocument = JsonDocument.Parse(canonicalContext);
        var builder = new StringBuilder();
        builder.Append("{\"context\":");
        WriteCanonicalJson(contextDocument.RootElement, builder, omitLegacyProvenance: true);
        builder.Append(",\"kind\":").Append(JsonSerializer.Serialize(NormalizeTextV1(kind)));
        builder.Append(",\"schema\":\"math-assertion-v1\",\"statement\":").Append(JsonSerializer.Serialize(NormalizeTextV1(statement))).Append('}');
        return Sha256(builder.ToString());
    }

    private static bool IsTruthyOption(Dictionary<string, string> options, string key)
    {
        if (!options.TryGetValue(key, out var raw)) return false;
        if (string.IsNullOrWhiteSpace(raw)) return true;
        return raw.ToLowerInvariant() switch
        {
            "true" => true,
            "false" => false,
            _ => throw new ArgumentException($"--{key} accepts only true or false when a value is supplied")
        };
    }
}
