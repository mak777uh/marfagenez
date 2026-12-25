using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int EventValidateCommand(SqliteConnection connection)
    {
        var rows = QueryAll(connection, "SELECT seq,type,payload FROM event ORDER BY seq", null);
        var errors = new List<object>();
        var graphRows = 0;
        var linkRows = 0;
        foreach (var row in rows)
        {
            var seq = row[0];
            var type = Convert.ToString(row[1]) ?? "";
            var payload = Convert.ToString(row[2]) ?? "";
            try
            {
                using var document = JsonDocument.Parse(payload);
                var root = document.RootElement;
                if (root.ValueKind != JsonValueKind.Object) throw new InvalidDataException("payload is not an object");
                if (type == "graph.v1.row")
                {
                    graphRows++;
                    var table = root.TryGetProperty("table", out var tableElement) && tableElement.ValueKind == JsonValueKind.String ? tableElement.GetString() : null;
                    var key = root.TryGetProperty("key", out var keyElement) && keyElement.ValueKind == JsonValueKind.String ? keyElement.GetString() : null;
                    if (string.IsNullOrWhiteSpace(table)) throw new InvalidDataException("graph.v1.row missing string table");
                    if (string.IsNullOrWhiteSpace(key)) throw new InvalidDataException("graph.v1.row missing string key");
                    if (!root.TryGetProperty("columns", out var columns) || columns.ValueKind != JsonValueKind.Array || columns.GetArrayLength() == 0)
                        throw new InvalidDataException("graph.v1.row missing non-empty columns array (legacy positional envelope)");
                    if (columns.EnumerateArray().Any(c => c.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(c.GetString())))
                        throw new InvalidDataException("graph.v1.row columns must be non-empty strings");
                    if (!root.TryGetProperty("row", out var values) || values.ValueKind != JsonValueKind.Array || values.GetArrayLength() != columns.GetArrayLength())
                        throw new InvalidDataException("graph.v1.row row array missing or arity mismatch");
                    if (!root.TryGetProperty("schema_version", out var schemaVersion) || schemaVersion.ValueKind != JsonValueKind.Number || !schemaVersion.TryGetInt32(out var version) || version < 1)
                        throw new InvalidDataException("graph.v1.row missing positive integer schema_version");
                    if (version > CurrentSchemaVersion)
                        throw new InvalidDataException("graph.v1.row has unknown future schema_version " + version);
                }
                else if (type == "object.link.added")
                {
                    linkRows++;
                    foreach (var field in new[] { "id", "src", "rel", "dst" })
                        if (!root.TryGetProperty(field, out var value) || value.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(value.GetString()))
                            throw new InvalidDataException("object.link.added missing string " + field);
                }
            }
            catch (Exception ex) when (ex is JsonException or InvalidDataException)
            {
                errors.Add(new { seq, type, error = ex.Message });
            }
        }
        var ok = errors.Count == 0;
        WriteJson(new { ok, events = rows.Count, graph_v1_rows = graphRows, object_links = linkRows, errors });
        return ok ? 0 : 1;
    }
}
