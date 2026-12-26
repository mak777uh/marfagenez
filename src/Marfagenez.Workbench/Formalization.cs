using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] MappingKindsV1 = { "proves", "proves_under_assumptions", "weaker_case", "adjacent_model" };

    private static int MathFormalizationCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: math formalization add|review <formalization-id> ...");
        if (args[0] == "add") return MathFormalizationAdd(connection, args, options);
        if (args[0] == "review") return MathFormalizationReview(connection, args, options);
        throw new ArgumentException("usage: math formalization add|review <formalization-id> ...");
    }

    private static int MathFormalizationAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        var id = args[1];
        RequireV1Actor(connection, options, "mathematician");
        var assertionId = options.GetValueOrDefault("assertion") ?? throw new ArgumentException("--assertion is required");
        var assertion = QuerySingle(connection, "SELECT current_revision FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", assertionId))
            ?? throw new ArgumentException("assertion not found: " + assertionId);
        var revision = int.TryParse(options.GetValueOrDefault("revision"), out var requestedRevision) ? requestedRevision : Convert.ToInt32(assertion[0]);
        var revisionRow = QuerySingle(connection, "SELECT statement,content_sha256 FROM math_assertion_revision_v1 WHERE assertion_id=@id AND revision_no=@rev", cmd =>
        {
            cmd.Parameters.AddWithValue("@id", assertionId);
            cmd.Parameters.AddWithValue("@rev", revision);
        }) ?? throw new ArgumentException("assertion revision not found");
        var contentHash = Convert.ToString(revisionRow[1]) ?? "";
        var suppliedHash = options.GetValueOrDefault("content-sha");
        if (!string.IsNullOrWhiteSpace(suppliedHash) && !string.Equals(suppliedHash, contentHash, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("--content-sha does not match assertion revision content hash");
        var mappingKind = options.GetValueOrDefault("mapping-kind") ?? "proves";
        if (!MappingKindsV1.Contains(mappingKind)) throw new ArgumentException("invalid mapping-kind");
        var formalStatement = options.GetValueOrDefault("formal-statement") ?? throw new ArgumentException("--formal-statement is required");
        var module = options.GetValueOrDefault("module") ?? throw new ArgumentException("--module is required");
        var declaration = options.GetValueOrDefault("declaration") ?? throw new ArgumentException("--declaration is required");
        var assumptions = options.GetValueOrDefault("assumptions") ?? "{}";
        EnsureJson(assumptions, "--assumptions");
        if (mappingKind == "proves_under_assumptions") ValidateFormalizationAssumptions(connection, assumptions);
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_formalization_v1(formalization_id,assertion_id,assertion_revision,assertion_content_sha256,formal_statement,module,declaration,mapping_kind,assumptions_json,review_status,created_at,created_by) VALUES(@id,@a,@rev,@hash,@stmt,@module,@decl,@mapping,@assumptions,'candidate',@now,@created_by)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@a", assertionId);
            cmd.Parameters.AddWithValue("@rev", revision);
            cmd.Parameters.AddWithValue("@hash", contentHash);
            cmd.Parameters.AddWithValue("@stmt", formalStatement);
            cmd.Parameters.AddWithValue("@module", module);
            cmd.Parameters.AddWithValue("@decl", declaration);
            cmd.Parameters.AddWithValue("@mapping", mappingKind);
            cmd.Parameters.AddWithValue("@assumptions", assumptions);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@created_by", CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_formalization_v1", "formalization_id", id);
        LogEvent(connection, "math.v1.formalization.added", JsonSerializer.Serialize(new { id, assertion_id = assertionId, revision_no = revision, mapping_kind = mappingKind, module, declaration }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, formalization_id = id, assertion_id = assertionId, revision_no = revision, content_sha256 = contentHash, mapping_kind = mappingKind, review_status = "candidate" });
        return 0;
    }

    private static int MathFormalizationReview(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        var id = args[1];
        RequireMainCabinetForAcceptance(connection, options);
        var status = options.GetValueOrDefault("status") ?? throw new ArgumentException("--status approved|rejected is required");
        if (status is not ("approved" or "rejected")) throw new ArgumentException("--status must be approved or rejected");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var existing = QuerySingle(connection, "SELECT created_by,review_status FROM math_formalization_v1 WHERE formalization_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id))
            ?? throw new ArgumentException("formalization not found: " + id);
        if (Convert.ToString(existing[1]) != "candidate")
            throw new InvalidOperationException("formalization was already reviewed; create a new formalization revision instead of overwriting history");
        var reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown";
        var creator = existing[0] is DBNull ? "" : Convert.ToString(existing[0]) ?? "";
        if (string.IsNullOrWhiteSpace(creator))
            throw new InvalidOperationException("formalization creator provenance is missing; review is refused");
        if (string.Equals(creator, reviewer, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("formalization reviewer must differ from its creator; use a different cabinet/actor");
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE math_formalization_v1 SET review_status=@status, reviewer_cabinet=@cab, reviewed_by=@cab, rationale=@rationale, reviewed_at=@now WHERE formalization_id=@id", cmd =>
        {
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@status", status);
            cmd.Parameters.AddWithValue("@cab", reviewer);
            cmd.Parameters.AddWithValue("@rationale", rationale);
            cmd.Parameters.AddWithValue("@now", Now());
        });
        LogV1Row(connection, transaction, "math_formalization_v1", "formalization_id", id);
        LogEvent(connection, "math.v1.formalization.reviewed", JsonSerializer.Serialize(new { id, status, actor = CurrentActorId ?? CurrentActorKind }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, formalization_id = id, review_status = status });
        return 0;
    }

    private static void ValidateFormalizationAssumptions(SqliteConnection connection, string assumptionsJson)
    {
        using var document = JsonDocument.Parse(assumptionsJson);
        if (document.RootElement.ValueKind != JsonValueKind.Array || document.RootElement.GetArrayLength() == 0)
            throw new ArgumentException("proves_under_assumptions requires a non-empty JSON array in --assumptions");
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var element in document.RootElement.EnumerateArray())
        {
            if (element.ValueKind != JsonValueKind.Object) throw new ArgumentException("each formalization assumption must be an object");
            foreach (var property in element.EnumerateObject())
                if (property.Name is not ("assertion_id" or "rationale"))
                    throw new ArgumentException("formalization assumption has unknown field: " + property.Name);
            if (!element.TryGetProperty("assertion_id", out var idElement) || idElement.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(idElement.GetString()))
                throw new ArgumentException("formalization assumption requires string assertion_id");
            var id = idElement.GetString()!;
            if (!seen.Add(id)) throw new ArgumentException("formalization assumptions must not contain duplicates: " + id);
            var row = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id))
                ?? throw new ArgumentException("formalization assumption assertion not found: " + id);
            if (Convert.ToString(row[0]) is not ("assumption" or "axiom"))
                throw new ArgumentException("formalization assumptions must reference kind assumption or axiom: " + id);
        }
    }
}
