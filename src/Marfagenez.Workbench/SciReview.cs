using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static bool RightsCurrent(SqliteConnection connection, string rightsId, DateTimeOffset now)
    {
        var rights = QuerySingle(connection, "SELECT content_type,expires_at FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", rightsId));
        if (rights is null) return false;
        var contentType = Convert.ToString(rights[0]);
        if (contentType is not ("full_text" or "pdf")) return false;
        if (rights[1] is DBNull) return true;
        return DateTimeOffset.TryParse(Convert.ToString(rights[1]), out var expires) && expires > now;
    }

    private static bool PassageHasCurrentVerification(SqliteConnection connection, string passageId, string quoteSha, string workVersion, DateTimeOffset now)
    {
        var rows = QueryAll(connection, "SELECT v.rights_id FROM sci_passage_verification_v1 v WHERE v.passage_id=@p AND v.quote_sha256=@q AND v.work_version_id=@ver AND v.quote_match=1 AND v.locator_verified=1 ORDER BY v.verified_at DESC",
            cmd => { cmd.Parameters.AddWithValue("@p", passageId); cmd.Parameters.AddWithValue("@q", quoteSha); cmd.Parameters.AddWithValue("@ver", workVersion); });
        return rows.Any(row => RightsCurrent(connection, Convert.ToString(row[0])!, now));
    }

    private static int SciPassageReview(SqliteConnection connection, string passageId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var status = options.GetValueOrDefault("status") ?? throw new ArgumentException("--status verified|rejected is required");
        if (status is not ("verified" or "rejected")) throw new ArgumentException("--status must be verified or rejected");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var passage = QuerySingle(connection, "SELECT quote_sha256,work_version_id FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passageId))
            ?? throw new ArgumentException("passage not found: " + passageId);
        string? verificationId = null;
        if (status == "verified")
        {
            verificationId = options.GetValueOrDefault("verification") ?? throw new ArgumentException("verified passage review requires --verification ID");
            var verification = QuerySingle(connection, "SELECT work_version_id,quote_sha256,rights_id FROM sci_passage_verification_v1 WHERE verification_id=@id AND passage_id=@passage AND quote_match=1 AND locator_verified=1",
                cmd => { cmd.Parameters.AddWithValue("@id", verificationId); cmd.Parameters.AddWithValue("@passage", passageId); })
                ?? throw new InvalidOperationException("passage review requires an existing successful verification for this passage");
            if (!string.Equals(Convert.ToString(verification[0]), Convert.ToString(passage[1]), StringComparison.Ordinal) ||
                !string.Equals(Convert.ToString(verification[1]), Convert.ToString(passage[0]), StringComparison.Ordinal))
                throw new InvalidOperationException("passage verification does not match current passage version/quote hash");
            if (!RightsCurrent(connection, Convert.ToString(verification[2])!, DateTimeOffset.UtcNow))
                throw new InvalidOperationException("passage review rights record is not current full_text/pdf");
        }
        var now = Now();
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE sci_evidence_passage_v1 SET review_status=@status, reviewed_by=@reviewer, reviewed_at=@now, review_rationale=@rationale WHERE passage_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@status", status); cmd.Parameters.AddWithValue("@reviewer", CurrentActorId ?? CurrentActorKind ?? "unknown"); cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@id", passageId); });
        LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", passageId);
        LogEvent(connection, "sci.passage.reviewed", JsonSerializer.Serialize(new { passage_id = passageId, status, verification_id = verificationId, reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown" }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, passage_id = passageId, review_status = status, verification_id = verificationId, reviewed_by = CurrentActorId ?? CurrentActorKind ?? "unknown" });
        return 0;
    }

    private static int SciStanceReview(SqliteConnection connection, string stanceId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var status = options.GetValueOrDefault("status") ?? throw new ArgumentException("--status verified|rejected is required");
        if (status is not ("verified" or "rejected")) throw new ArgumentException("--status must be verified or rejected");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var stance = QuerySingle(connection, "SELECT passage_id,status FROM sci_stance_edge_v1 WHERE stance_id=@id", cmd => cmd.Parameters.AddWithValue("@id", stanceId))
            ?? throw new ArgumentException("stance not found: " + stanceId);
        if (!string.Equals(Convert.ToString(stance[1]), "candidate", StringComparison.Ordinal))
            throw new InvalidOperationException("only a candidate stance can be reviewed");
        string? passageVerificationId = null;
        if (status == "verified")
        {
            var passage = QuerySingle(connection, "SELECT review_status FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", Convert.ToString(stance[0])!));
            if (passage is null || !string.Equals(Convert.ToString(passage[0]), "verified", StringComparison.Ordinal))
                throw new InvalidOperationException("verified stance requires its passage to be verified first");
            var requestedVerification = options.GetValueOrDefault("verification");
            var verification = requestedVerification is null
                ? QuerySingle(connection, "SELECT verification_id FROM sci_passage_verification_v1 WHERE passage_id=@p AND quote_match=1 AND locator_verified=1 ORDER BY verified_at DESC LIMIT 1", cmd => cmd.Parameters.AddWithValue("@p", Convert.ToString(stance[0])!))
                : QuerySingle(connection, "SELECT verification_id FROM sci_passage_verification_v1 WHERE verification_id=@v AND passage_id=@p AND quote_match=1 AND locator_verified=1", cmd => { cmd.Parameters.AddWithValue("@v", requestedVerification); cmd.Parameters.AddWithValue("@p", Convert.ToString(stance[0])!); });
            passageVerificationId = verification is null ? null : Convert.ToString(verification[0]);
            if (string.IsNullOrWhiteSpace(passageVerificationId))
                throw new InvalidOperationException("verified stance requires a successful passage verification record");
            var verificationRights = QuerySingle(connection, "SELECT rights_id FROM sci_passage_verification_v1 WHERE verification_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passageVerificationId))?[0] as string;
            if (string.IsNullOrWhiteSpace(verificationRights) || !RightsCurrent(connection, verificationRights, DateTimeOffset.UtcNow))
                throw new InvalidOperationException("verified stance requires current full_text/pdf rights for the passage verification");
        }
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status=@status, reviewed_by=@reviewer, reviewed_at=@now, review_rationale=@rationale, passage_verification_id=@pv WHERE stance_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@status", status); cmd.Parameters.AddWithValue("@reviewer", CurrentActorId ?? CurrentActorKind ?? "unknown"); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@pv", (object?)passageVerificationId ?? DBNull.Value); cmd.Parameters.AddWithValue("@id", stanceId); });
        LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", stanceId);
        LogEvent(connection, "sci.stance.reviewed", JsonSerializer.Serialize(new { stance_id = stanceId, status, passage_verification_id = passageVerificationId, reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown" }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, stance_id = stanceId, status, passage_verification_id = passageVerificationId, reviewed_by = CurrentActorId ?? CurrentActorKind ?? "unknown" });
        return 0;
    }

    private static int SciFreshnessCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1 || args[0] != "refresh") throw new ArgumentException("usage: sci freshness refresh [--now ISO]");
        RequireExplicitActor(connection, options);
        var now = DateTimeOffset.UtcNow;
        if (options.TryGetValue("now", out var rawNow) && !DateTimeOffset.TryParse(rawNow, out now))
            throw new ArgumentException("--now must be an ISO date/time");
        var stalePassages = new List<string>();
        var staleStances = new List<string>();
        using var transaction = BeginWrite(connection);
        var passages = QueryAll(connection, "SELECT passage_id,quote_sha256,work_version_id FROM sci_evidence_passage_v1 WHERE review_status='verified'", null);
        foreach (var passage in passages)
        {
            var id = Convert.ToString(passage[0])!;
            if (PassageHasCurrentVerification(connection, id, Convert.ToString(passage[1])!, Convert.ToString(passage[2])!, now)) continue;
            V1Exec(connection, transaction, "UPDATE sci_evidence_passage_v1 SET review_status='stale', reviewed_at=@now, review_rationale='freshness_refresh: verification_or_rights_not_current' WHERE passage_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now.ToString("O")); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", id);
            LogEvent(connection, "sci.passage.staled", JsonSerializer.Serialize(new { passage_id = id, reason = "verification_or_rights_not_current" }), transaction);
            stalePassages.Add(id);
        }
        var stances = QueryAll(connection, "SELECT s.stance_id,s.passage_id,s.passage_verification_id,p.review_status,p.quote_sha256,p.work_version_id FROM sci_stance_edge_v1 s LEFT JOIN sci_evidence_passage_v1 p ON p.passage_id=s.passage_id WHERE s.status='verified'", null);
        foreach (var stance in stances)
        {
            var id = Convert.ToString(stance[0])!;
            var passageId = Convert.ToString(stance[1])!;
            var verificationId = stance[2] is DBNull ? null : Convert.ToString(stance[2]);
            var passageStatus = stance[3] is DBNull ? null : Convert.ToString(stance[3]);
            var current = string.Equals(passageStatus, "verified", StringComparison.Ordinal) &&
                !string.IsNullOrWhiteSpace(verificationId) &&
                Scalar(connection, "SELECT COUNT(*) FROM sci_passage_verification_v1 WHERE verification_id=@v AND passage_id=@p AND quote_sha256=@q AND work_version_id=@ver AND quote_match=1 AND locator_verified=1",
                    cmd => { cmd.Parameters.AddWithValue("@v", verificationId!); cmd.Parameters.AddWithValue("@p", passageId); cmd.Parameters.AddWithValue("@q", Convert.ToString(stance[4])!); cmd.Parameters.AddWithValue("@ver", Convert.ToString(stance[5])!); }) is var count && Convert.ToInt64(count) > 0;
            if (current) continue;
            V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status='stale', reviewed_at=@now, review_rationale='freshness_refresh: supporting_passage_not_current' WHERE stance_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now.ToString("O")); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", id);
            LogEvent(connection, "sci.stance.staled", JsonSerializer.Serialize(new { stance_id = id, passage_id = passageId, reason = "supporting_passage_not_current" }), transaction);
            staleStances.Add(id);
        }
        transaction.Commit();
        WriteJson(new { ok = true, now = now.ToString("O"), passages_staled = stalePassages, stances_staled = staleStances });
        return 0;
    }
}
