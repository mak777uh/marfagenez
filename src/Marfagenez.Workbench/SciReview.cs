using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static bool ExpiryCurrent(object? raw, DateTimeOffset now)
    {
        if (raw is null or DBNull) return true;
        var text = Convert.ToString(raw);
        if (string.IsNullOrWhiteSpace(text)) return true;
        return DateTimeOffset.TryParse(text, out var expires) && expires > now;
    }

    private static bool RightsCurrent(SqliteConnection connection, string rightsId, DateTimeOffset now)
    {
        var rights = QuerySingle(connection, "SELECT content_type,expires_at,revoked_at FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", rightsId));
        if (rights is null) return false;
        if (rights[2] is not DBNull && !string.IsNullOrWhiteSpace(Convert.ToString(rights[2]))) return false;
        var contentType = Convert.ToString(rights[0]);
        if (contentType is not ("full_text" or "pdf" or "abstract")) return false;
        return ExpiryCurrent(rights[1], now);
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
        var passage = QuerySingle(connection, "SELECT quote_sha256,work_version_id,created_by,review_status FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passageId))
            ?? throw new ArgumentException("passage not found: " + passageId);
        var currentStatus = Convert.ToString(passage[3]) ?? "candidate";
        if (currentStatus is "rejected" or "superseded")
            throw new InvalidOperationException("passage review is terminal for status " + currentStatus + "; create a new passage to re-propose");
        if (currentStatus == "verified")
            throw new InvalidOperationException("passage is already verified; use freshness refresh if evidence/rights changed");
        var reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown";
        var creator = passage[2] is DBNull ? null : Convert.ToString(passage[2]);
        if (!string.IsNullOrWhiteSpace(creator) && string.Equals(creator, reviewer, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("passage reviewer must differ from its creator (reviewer != created_by)");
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
                throw new InvalidOperationException("passage review rights record is not current full_text/pdf (expired, revoked, or malformed)");
        }
        var now = Now();
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE sci_evidence_passage_v1 SET review_status=@status, reviewed_by=@reviewer, reviewed_at=@now, review_rationale=@rationale WHERE passage_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@status", status); cmd.Parameters.AddWithValue("@reviewer", reviewer); cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@id", passageId); });
        LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", passageId);
        LogEvent(connection, "sci.passage.reviewed", JsonSerializer.Serialize(new { passage_id = passageId, status, verification_id = verificationId, reviewer, previous_status = currentStatus }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, passage_id = passageId, review_status = status, verification_id = verificationId, reviewed_by = reviewer });
        return 0;
    }

    private static int SciStanceReview(SqliteConnection connection, string stanceId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var status = options.GetValueOrDefault("status") ?? throw new ArgumentException("--status verified|rejected is required");
        if (status is not ("verified" or "rejected")) throw new ArgumentException("--status must be verified or rejected");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var stance = QuerySingle(connection, "SELECT passage_id,status,created_by,target_kind,target_id,target_revision_no,target_content_sha256 FROM sci_stance_edge_v1 WHERE stance_id=@id", cmd => cmd.Parameters.AddWithValue("@id", stanceId))
            ?? throw new ArgumentException("stance not found: " + stanceId);
        var passageId = Convert.ToString(stance[0])!;
        var currentStatus = Convert.ToString(stance[1]) ?? "candidate";
        if (currentStatus is not ("candidate" or "stale"))
            throw new InvalidOperationException("only a candidate or stale stance can be reviewed; current status is " + currentStatus);
        var reviewer = CurrentActorId ?? CurrentActorKind ?? "unknown";
        var creator = stance[2] is DBNull ? null : Convert.ToString(stance[2]);
        if (status == "verified" && !string.IsNullOrWhiteSpace(creator) && string.Equals(creator, reviewer, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("stance reviewer must differ from its creator (reviewer != created_by)");
        string? passageVerificationId = null;
        if (status == "verified")
        {
            var passage = QuerySingle(connection, "SELECT review_status,quote_sha256,work_version_id FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passageId));
            if (passage is null || !string.Equals(Convert.ToString(passage[0]), "verified", StringComparison.Ordinal))
                throw new InvalidOperationException("verified stance requires its passage to be verified first");
            var targetKind = stance[3] is DBNull ? null : Convert.ToString(stance[3]);
            var targetId = stance[4] is DBNull ? null : Convert.ToString(stance[4]);
            if (!string.Equals(targetKind, "assertion", StringComparison.Ordinal) || string.IsNullOrWhiteSpace(targetId))
                throw new InvalidOperationException("verified stance requires target_kind=assertion bound to a concrete V1 target revision");
            var target = QuerySingle(connection, "SELECT a.current_revision,r.content_sha256 FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", targetId));
            if (target is null) throw new InvalidOperationException("stance target assertion not found: " + targetId);
            if (stance[5] is DBNull || stance[6] is DBNull ||
                Convert.ToInt32(stance[5]) != Convert.ToInt32(target[0]) ||
                !string.Equals(Convert.ToString(stance[6]), Convert.ToString(target[1]), StringComparison.Ordinal))
                throw new InvalidOperationException("stance target revision/content hash is stale; re-propose against current assertion revision");
            var requestedVerification = options.GetValueOrDefault("verification");
            var verification = requestedVerification is null
                ? QuerySingle(connection, "SELECT verification_id FROM sci_passage_verification_v1 WHERE passage_id=@p AND quote_match=1 AND locator_verified=1 ORDER BY verified_at DESC LIMIT 1", cmd => cmd.Parameters.AddWithValue("@p", passageId))
                : QuerySingle(connection, "SELECT verification_id FROM sci_passage_verification_v1 WHERE verification_id=@v AND passage_id=@p AND quote_match=1 AND locator_verified=1", cmd => { cmd.Parameters.AddWithValue("@v", requestedVerification); cmd.Parameters.AddWithValue("@p", passageId); });
            passageVerificationId = verification is null ? null : Convert.ToString(verification[0]);
            if (string.IsNullOrWhiteSpace(passageVerificationId))
                throw new InvalidOperationException("verified stance requires a successful passage verification record");
            var verificationRow = QuerySingle(connection, "SELECT work_version_id,quote_sha256,rights_id FROM sci_passage_verification_v1 WHERE verification_id=@v", cmd => cmd.Parameters.AddWithValue("@v", passageVerificationId!))
                ?? throw new InvalidOperationException("passage verification row missing");
            if (!string.Equals(Convert.ToString(verificationRow[0]), Convert.ToString(passage[2]), StringComparison.Ordinal) ||
                !string.Equals(Convert.ToString(verificationRow[1]), Convert.ToString(passage[1]), StringComparison.Ordinal))
                throw new InvalidOperationException("stance passage verification does not match current passage version/quote hash");
            if (!RightsCurrent(connection, Convert.ToString(verificationRow[2])!, DateTimeOffset.UtcNow))
                throw new InvalidOperationException("verified stance requires current full_text/pdf rights for the passage verification");
        }
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status=@status, reviewed_by=@reviewer, reviewed_at=@now, review_rationale=@rationale, passage_verification_id=@pv WHERE stance_id=@id",
            cmd => { cmd.Parameters.AddWithValue("@status", status); cmd.Parameters.AddWithValue("@reviewer", reviewer); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@rationale", rationale); cmd.Parameters.AddWithValue("@pv", (object?)passageVerificationId ?? DBNull.Value); cmd.Parameters.AddWithValue("@id", stanceId); });
        LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", stanceId);
        LogEvent(connection, "sci.stance.reviewed", JsonSerializer.Serialize(new { stance_id = stanceId, status, passage_verification_id = passageVerificationId, reviewer, previous_status = currentStatus }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, stance_id = stanceId, status, passage_verification_id = passageVerificationId, reviewed_by = reviewer });
        return 0;
    }

    private static int SciFreshnessCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1 || args[0] != "refresh") throw new ArgumentException("usage: sci freshness refresh [--now ISO]");
        RequireV1Actor(connection, options, "main");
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
        var stances = QueryAll(connection, """
            SELECT s.stance_id,s.passage_id,s.passage_verification_id,p.review_status,p.quote_sha256,p.work_version_id,
                   v.rights_id,v.work_version_id,v.quote_sha256,s.target_kind,s.target_id,s.target_revision_no,s.target_content_sha256
            FROM sci_stance_edge_v1 s
            LEFT JOIN sci_evidence_passage_v1 p ON p.passage_id=s.passage_id
            LEFT JOIN sci_passage_verification_v1 v ON v.verification_id=s.passage_verification_id
            WHERE s.status='verified'
            """, null);
        foreach (var stance in stances)
        {
            var id = Convert.ToString(stance[0])!;
            var passageId = Convert.ToString(stance[1])!;
            var verificationId = stance[2] is DBNull ? null : Convert.ToString(stance[2]);
            var passageStatus = stance[3] is DBNull ? null : Convert.ToString(stance[3]);
            var rightsId = stance[6] is DBNull ? null : Convert.ToString(stance[6]);
            var current = string.Equals(passageStatus, "verified", StringComparison.Ordinal) &&
                !string.IsNullOrWhiteSpace(verificationId) &&
                !string.IsNullOrWhiteSpace(rightsId) &&
                stance[7] is not DBNull && stance[8] is not DBNull &&
                string.Equals(Convert.ToString(stance[7]), Convert.ToString(stance[5]), StringComparison.Ordinal) &&
                string.Equals(Convert.ToString(stance[8]), Convert.ToString(stance[4]), StringComparison.Ordinal) &&
                RightsCurrent(connection, rightsId!, now);
            if (current && string.Equals(stance[9] is DBNull ? null : Convert.ToString(stance[9]), "assertion", StringComparison.Ordinal))
            {
                var target = QuerySingle(connection, "SELECT a.current_revision,r.content_sha256 FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id",
                    cmd => cmd.Parameters.AddWithValue("@id", stance[10] is DBNull ? "" : Convert.ToString(stance[10])!));
                current = target is not null && stance[11] is not DBNull && stance[12] is not DBNull &&
                    Convert.ToInt32(stance[11]) == Convert.ToInt32(target[0]) &&
                    string.Equals(Convert.ToString(stance[12]), Convert.ToString(target[1]), StringComparison.Ordinal);
            }
            if (current) continue;
            V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status='stale', reviewed_at=@now, review_rationale='freshness_refresh: supporting_passage_or_target_not_current' WHERE stance_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now.ToString("O")); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", id);
            LogEvent(connection, "sci.stance.staled", JsonSerializer.Serialize(new { stance_id = id, passage_id = passageId, reason = "supporting_passage_or_target_not_current" }), transaction);
            staleStances.Add(id);
        }
        transaction.Commit();
        WriteJson(new { ok = true, now = now.ToString("O"), passages_staled = stalePassages, stances_staled = staleStances });
        return 0;
    }

    private static void MarkPassagesAndStancesStaleForRights(SqliteConnection connection, SqliteTransaction transaction, string rightsId, DateTimeOffset now)
    {
        var passageRows = QueryAll(connection, "SELECT DISTINCT p.passage_id FROM sci_evidence_passage_v1 p JOIN sci_passage_verification_v1 v ON v.passage_id=p.passage_id WHERE p.review_status='verified' AND v.rights_id=@rights",
            cmd => cmd.Parameters.AddWithValue("@rights", rightsId));
        var passageIds = passageRows.Select(r => Convert.ToString(r[0])!).ToList();
        foreach (var id in passageIds)
        {
            V1Exec(connection, transaction, "UPDATE sci_evidence_passage_v1 SET review_status='stale', reviewed_at=@now, review_rationale='rights_revoked_or_expired' WHERE passage_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now.ToString("O")); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", id);
            LogEvent(connection, "sci.passage.staled", JsonSerializer.Serialize(new { passage_id = id, reason = "rights_revoked_or_expired", rights_id = rightsId }), transaction);
        }
        var stanceIds = QueryAll(connection, """
            SELECT DISTINCT s.stance_id FROM sci_stance_edge_v1 s
            LEFT JOIN sci_passage_verification_v1 v ON v.verification_id=s.passage_verification_id
            WHERE s.status='verified' AND (v.rights_id=@rights OR s.passage_id IN (SELECT passage_id FROM sci_passage_verification_v1 WHERE rights_id=@rights))
            """, cmd => cmd.Parameters.AddWithValue("@rights", rightsId)).Select(r => Convert.ToString(r[0])!).ToList();
        foreach (var id in stanceIds)
        {
            V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status='stale', reviewed_at=@now, review_rationale='rights_revoked_or_expired' WHERE stance_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now.ToString("O")); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", id);
            LogEvent(connection, "sci.stance.staled", JsonSerializer.Serialize(new { stance_id = id, reason = "rights_revoked_or_expired", rights_id = rightsId }), transaction);
        }
    }

    private static void MarkStancesStaleForTargetRevision(SqliteConnection connection, SqliteTransaction transaction, string assertionId, string reason)
    {
        var now = Now();
        var stanceIds = QueryAll(connection, "SELECT stance_id FROM sci_stance_edge_v1 WHERE target_kind='assertion' AND target_id=@id AND status IN ('candidate','verified')",
            cmd => cmd.Parameters.AddWithValue("@id", assertionId)).Select(r => Convert.ToString(r[0])!).ToList();
        foreach (var id in stanceIds)
        {
            V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status='stale', reviewed_at=@now, review_rationale=@reason WHERE stance_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@reason", reason); cmd.Parameters.AddWithValue("@id", id); });
            LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", id);
            LogEvent(connection, "sci.stance.staled", JsonSerializer.Serialize(new { stance_id = id, target_id = assertionId, reason }), transaction);
        }
    }

    private static void MarkPassagesAndStancesStaleForWork(SqliteConnection connection, SqliteTransaction transaction, string workId, string? versionId, string noticeId, string reason)
    {
        var now = Now();
        var passages = QueryAll(connection, "SELECT passage_id FROM sci_evidence_passage_v1 WHERE work_id=@work AND (@ver IS NULL OR work_version_id=@ver) AND review_status IN ('verified','candidate')",
            cmd => { cmd.Parameters.AddWithValue("@work", workId); cmd.Parameters.AddWithValue("@ver", (object?)versionId ?? DBNull.Value); }).Select(r => Convert.ToString(r[0])!).ToList();
        foreach (var passageId in passages)
        {
            V1Exec(connection, transaction, "UPDATE sci_evidence_passage_v1 SET review_status='stale', reviewed_at=@now, review_rationale=@reason WHERE passage_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@reason", reason); cmd.Parameters.AddWithValue("@id", passageId); });
            LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", passageId);
            LogEvent(connection, "sci.passage.staled", JsonSerializer.Serialize(new { passage_id = passageId, notice_id = noticeId, reason }), transaction);
        }
        var stanceIds = QueryAll(connection, "SELECT stance_id FROM sci_stance_edge_v1 WHERE status IN ('verified','candidate') AND passage_id IN (SELECT passage_id FROM sci_evidence_passage_v1 WHERE work_id=@work AND (@ver IS NULL OR work_version_id=@ver))",
            cmd => { cmd.Parameters.AddWithValue("@work", workId); cmd.Parameters.AddWithValue("@ver", (object?)versionId ?? DBNull.Value); }).Select(r => Convert.ToString(r[0])!).ToList();
        foreach (var stanceId in stanceIds)
        {
            V1Exec(connection, transaction, "UPDATE sci_stance_edge_v1 SET status='stale', reviewed_at=@now, review_rationale=@reason WHERE stance_id=@id",
                cmd => { cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@reason", reason); cmd.Parameters.AddWithValue("@id", stanceId); });
            LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", stanceId);
            LogEvent(connection, "sci.stance.staled", JsonSerializer.Serialize(new { stance_id = stanceId, notice_id = noticeId, reason }), transaction);
        }
    }

    private static int SciWorkNoticeCommand(SqliteConnection connection, string noticeId, Dictionary<string, string> options)
    {
        RequireMainCabinetForAcceptance(connection, options);
        var work = options.GetValueOrDefault("work") ?? throw new ArgumentException("--work is required");
        var version = options.GetValueOrDefault("version");
        var kind = options.GetValueOrDefault("kind") ?? throw new ArgumentException("--kind retraction|erratum|correction|withdrawal is required");
        if (kind is not ("retraction" or "erratum" or "correction" or "withdrawal")) throw new ArgumentException("invalid notice kind");
        var sourceRef = RequireNonEmptyText(options.GetValueOrDefault("source-ref"), "--source-ref");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        if (Scalar(connection, "SELECT COUNT(*) FROM sci_work_v1 WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", work)) == 0)
            throw new ArgumentException("work not found: " + work);
        if (!string.IsNullOrWhiteSpace(version) && Scalar(connection, "SELECT COUNT(*) FROM sci_work_version_v1 WHERE version_id=@v AND work_id=@w", cmd => { cmd.Parameters.AddWithValue("@v", version); cmd.Parameters.AddWithValue("@w", work); }) == 0)
            throw new ArgumentException("work version not found for work: " + version);
        var recordedBy = CurrentActorId ?? CurrentActorKind ?? "unknown";
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_work_update_v1(notice_id,work_id,work_version_id,kind,source_ref,rationale,recorded_by,recorded_at) VALUES(@id,@work,@ver,@kind,@src,@rationale,@by,@now)";
            cmd.Parameters.AddWithValue("@id", noticeId);
            cmd.Parameters.AddWithValue("@work", work);
            cmd.Parameters.AddWithValue("@ver", (object?)version ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@src", sourceRef);
            cmd.Parameters.AddWithValue("@rationale", rationale);
            cmd.Parameters.AddWithValue("@by", recordedBy);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_work_update_v1", "notice_id", noticeId);
        LogEvent(connection, "sci.work.notice.added", JsonSerializer.Serialize(new { notice_id = noticeId, work, version, kind, source_ref = sourceRef, recorded_by = recordedBy }), transaction);
        MarkPassagesAndStancesStaleForWork(connection, transaction, work, string.IsNullOrWhiteSpace(version) ? null : version, noticeId, "work_notice:" + kind);
        transaction.Commit();
        WriteJson(new { ok = true, notice_id = noticeId, work_id = work, work_version_id = version, kind, recorded_by = recordedBy });
        return 0;
    }
}
