using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] RightsContentTypes = { "metadata", "abstract", "excerpt", "full_text", "pdf" };

    private static int SciRightsCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 1 && args[0] == "list")
        {
            var rows = QueryAll(connection, "SELECT rights_id,source,content_type,licence_uri,permission_reference,ownership_basis,scope,approved_by,approved_at,expires_at,work_version_id,document_sha256,revoked_at,revoke_rationale FROM sci_rights_record_v1 ORDER BY approved_at", null);
            WriteJson(rows.Select(r => new
            {
                rights_id = r[0], source = r[1], content_type = r[2], licence_uri = r[3],
                permission_reference = r[4], ownership_basis = r[5], scope = r[6],
                approved_by = r[7], approved_at = r[8], expires_at = r[9], work_version_id = r[10], document_sha256 = r[11], revoked_at = r[12], revoke_rationale = r[13]
            }).ToList());
            return 0;
        }
        if (args.Count == 2 && args[0] == "show")
        {
            var shown = QuerySingle(connection, "SELECT rights_id,source,content_type,licence_uri,permission_reference,ownership_basis,scope,approved_by,approved_at,expires_at,work_version_id,document_sha256,revoked_at,revoke_rationale FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[1]))
                ?? throw new ArgumentException("rights record not found: " + args[1]);
            WriteJson(new
            {
                rights_id = shown[0], source = shown[1], content_type = shown[2], licence_uri = shown[3],
                permission_reference = shown[4], ownership_basis = shown[5], scope = shown[6],
                approved_by = shown[7], approved_at = shown[8], expires_at = shown[9], work_version_id = shown[10], document_sha256 = shown[11], revoked_at = shown[12], revoke_rationale = shown[13]
            });
            return 0;
        }
        if (args.Count == 2 && args[0] == "revoke")
        {
            RequireMainCabinetForAcceptance(connection, options);
            var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
            var exists = Scalar(connection, "SELECT COUNT(*) FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[1]));
            if (exists == 0) throw new ArgumentException("rights record not found: " + args[1]);
            var revoked = QuerySingle(connection, "SELECT revoked_at FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[1]));
            if (revoked is not null && revoked[0] is not DBNull) throw new InvalidOperationException("rights record is already revoked: " + args[1]);
            var revokedAt = Now();
            using var tx = BeginWrite(connection);
            V1Exec(connection, tx, "UPDATE sci_rights_record_v1 SET revoked_at=@now, revoke_rationale=@rationale WHERE rights_id=@id AND revoked_at IS NULL", cmd => { cmd.Parameters.AddWithValue("@now", revokedAt); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@id", args[1]); });
            MarkPassagesAndStancesStaleForRights(connection, tx, args[1], DateTimeOffset.UtcNow);
            LogV1Row(connection, tx, "sci_rights_record_v1", "rights_id", args[1]);
            LogEvent(connection, "sci.rights.revoked", JsonSerializer.Serialize(new { id = args[1], rationale, revoked_at = revokedAt }), tx);
            tx.Commit();
            WriteJson(new { ok = true, rights_id = args[1], revoked_at = revokedAt });
            return 0;
        }
        if (args.Count != 2 || args[0] != "add")
            throw new ArgumentException("usage: sci rights add <rights-id> --source SRC --content-type metadata|abstract|excerpt|full_text|pdf --scope TEXT [--licence-uri URI] [--permission-reference TEXT] [--ownership-basis TEXT] [--expires-at ISO] [--work-version ID] [--document-sha SHA] | sci rights revoke <id> --rationale TEXT | sci rights show <id> | sci rights list");
        RequireMainCabinetForAcceptance(connection, options);
        var id = args[1];
        var source = options.GetValueOrDefault("source") ?? throw new ArgumentException("--source is required");
        var contentType = options.GetValueOrDefault("content-type") ?? throw new ArgumentException("--content-type is required");
        if (!RightsContentTypes.Contains(contentType)) throw new ArgumentException("invalid content-type");
        var licenceUri = options.GetValueOrDefault("licence-uri");
        var permissionReference = options.GetValueOrDefault("permission-reference");
        var ownershipBasis = options.GetValueOrDefault("ownership-basis");
        if (string.IsNullOrWhiteSpace(licenceUri) && string.IsNullOrWhiteSpace(permissionReference) && string.IsNullOrWhiteSpace(ownershipBasis))
            throw new ArgumentException("rights record needs --licence-uri, --permission-reference, or --ownership-basis");
        var scope = options.GetValueOrDefault("scope") ?? throw new ArgumentException("--scope is required");
        var expiresAt = options.GetValueOrDefault("expires-at");
        if (!string.IsNullOrWhiteSpace(expiresAt))
        {
            if (!DateTimeOffset.TryParse(expiresAt, out var expiresValue))
                throw new ArgumentException("--expires-at must be an ISO date/time");
            if (expiresValue <= DateTimeOffset.UtcNow)
                throw new ArgumentException("--expires-at must be in the future; expired rights cannot be added retroactively");
        }
        string? workVersion = null;
        if (options.TryGetValue("work-version", out var rawWorkVersion))
        {
            if (string.IsNullOrWhiteSpace(rawWorkVersion)) throw new ArgumentException("--work-version must not be empty or whitespace");
            workVersion = rawWorkVersion.Trim();
            if (Scalar(connection, "SELECT COUNT(*) FROM sci_work_version_v1 WHERE version_id=@id", cmd => cmd.Parameters.AddWithValue("@id", workVersion)) == 0)
                throw new ArgumentException("work version not found: " + workVersion);
        }
        var documentSha = options.GetValueOrDefault("document-sha");
        if (!string.IsNullOrWhiteSpace(documentSha) && !IsSha256Hex(documentSha)) throw new ArgumentException("--document-sha must be 64-hex SHA-256");
        if (documentSha is not null) documentSha = documentSha.ToLowerInvariant();
        var approvedBy = CurrentActorId ?? CurrentActorKind ?? "unknown";
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_rights_record_v1(rights_id,source,content_type,licence_uri,permission_reference,ownership_basis,scope,approved_by,approved_at,expires_at,work_version_id,document_sha256) VALUES(@id,@source,@type,@licence,@permission,@ownership,@scope,@approved,@now,@expires,@workver,@docsha)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@source", source);
            cmd.Parameters.AddWithValue("@type", contentType);
            cmd.Parameters.AddWithValue("@licence", (object?)licenceUri ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@permission", (object?)permissionReference ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@ownership", (object?)ownershipBasis ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@scope", scope);
            cmd.Parameters.AddWithValue("@approved", approvedBy);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@expires", (object?)expiresAt ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@workver", (object?)workVersion ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@docsha", (object?)documentSha ?? DBNull.Value);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_rights_record_v1", "rights_id", id);
        LogEvent(connection, "sci.rights.added", JsonSerializer.Serialize(new { id, source, content_type = contentType, scope, approved_by = approvedBy }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, rights_id = id, source, content_type = contentType, scope, approved_by = approvedBy, expires_at = expiresAt, work_version_id = workVersion, document_sha256 = documentSha });
        return 0;
    }
}
