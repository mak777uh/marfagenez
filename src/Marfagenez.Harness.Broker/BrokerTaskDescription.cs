using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Marfagenez.Harness.Broker;

/// <summary>
/// Immutable, user/kernel-supplied task intent. It is descriptive data only and
/// grants no capabilities or authority to the harness.
/// </summary>
public sealed record BrokerTaskDescription(
    string Objective,
    IReadOnlyList<string> Scope,
    IReadOnlyList<string> AcceptanceCriteria,
    IReadOnlyList<string> NonGoals);

internal static class BrokerTaskDescriptionCodec
{
    public const int MaximumDescriptionBytes = 32 * 1024;
    private const int MaximumItemsPerList = 64;
    private const int MaximumItemLength = 2048;
    private const int MaximumObjectiveLength = 4096;

    private static readonly JsonSerializerOptions SerializerOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 8
    };

    private static readonly JsonDocumentOptions DocumentOptions = new()
    {
        AllowTrailingCommas = false,
        CommentHandling = JsonCommentHandling.Disallow,
        MaxDepth = 8
    };

    public static (string Json, string Digest) Serialize(BrokerTaskDescription description)
    {
        ArgumentNullException.ThrowIfNull(description);
        ValidateText(description.Objective, MaximumObjectiveLength, "objective");
        ValidateList(description.Scope, "scope");
        ValidateList(description.AcceptanceCriteria, "acceptanceCriteria");
        ValidateList(description.NonGoals, "nonGoals");

        var document = new BrokerTaskDescriptionDocument(
            1, description.Objective, description.Scope,
            description.AcceptanceCriteria, description.NonGoals);
        var bytes = JsonSerializer.SerializeToUtf8Bytes(document, SerializerOptions);
        if (bytes.Length > MaximumDescriptionBytes)
            throw new ArgumentException("Task description exceeds the byte limit.", nameof(description));
        return (Encoding.UTF8.GetString(bytes), Convert.ToHexStringLower(SHA256.HashData(bytes)));
    }

    public static BrokerTaskDescription Deserialize(string json, string digest)
    {
        if (string.IsNullOrWhiteSpace(json) || Encoding.UTF8.GetByteCount(json) > MaximumDescriptionBytes ||
            string.IsNullOrWhiteSpace(digest) || digest.Length != 64 || !digest.All(Uri.IsHexDigit))
            throw new InvalidDataException("Stored task description envelope is invalid.");

        var bytes = Encoding.UTF8.GetBytes(json);
        using var document = JsonDocument.Parse(bytes, DocumentOptions);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object || !HasUniqueProperties(root) ||
            !HasOnlyProperties(root, "schemaVersion", "objective", "scope", "acceptanceCriteria", "nonGoals"))
            throw new InvalidDataException("Stored task description JSON is not a closed object.");

        var parsed = JsonSerializer.Deserialize<BrokerTaskDescriptionDocument>(bytes, SerializerOptions)
            ?? throw new InvalidDataException("Stored task description is empty.");
        if (parsed.SchemaVersion != 1)
            throw new InvalidDataException("Stored task description schema version is unsupported.");

        var description = new BrokerTaskDescription(
            parsed.Objective, parsed.Scope, parsed.AcceptanceCriteria, parsed.NonGoals);
        (string Json, string Digest) canonical;
        try
        {
            canonical = Serialize(description);
        }
        catch (ArgumentException exception)
        {
            throw new InvalidDataException("Stored task description violates the bounded description contract.", exception);
        }
        if (!string.Equals(canonical.Json, json, StringComparison.Ordinal) ||
            !string.Equals(canonical.Digest, digest, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Stored task description digest or canonical form does not match.");
        return description;
    }

    private static void ValidateList(IReadOnlyList<string> values, string name)
    {
        if (values is null || values.Count > MaximumItemsPerList)
            throw new ArgumentException($"Task description {name} list is invalid.", name);
        var unique = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var value in values)
        {
            ValidateText(value, MaximumItemLength, name);
            if (!unique.Add(value))
                throw new ArgumentException($"Task description {name} contains a duplicate item.", name);
        }
    }

    private static void ValidateText(string value, int maximumLength, string name)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > maximumLength ||
            value.Any(character => char.IsControl(character) && character is not ('\t' or '\r' or '\n')))
            throw new ArgumentException($"Task description {name} text is invalid.", name);
    }

    private static bool HasOnlyProperties(JsonElement element, params string[] allowed)
    {
        var names = new HashSet<string>(allowed, StringComparer.Ordinal);
        return element.EnumerateObject().All(property => names.Contains(property.Name));
    }

    private static bool HasUniqueProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
                if (!names.Add(property.Name) || !HasUniqueProperties(property.Value))
                    return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                if (!HasUniqueProperties(item))
                    return false;
        }
        return true;
    }

    private sealed record BrokerTaskDescriptionDocument(
        int SchemaVersion,
        string Objective,
        IReadOnlyList<string> Scope,
        IReadOnlyList<string> AcceptanceCriteria,
        IReadOnlyList<string> NonGoals);
}
