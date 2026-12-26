using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static Dictionary<string, object?> BuildV1ScientificStatus(SqliteConnection connection)
    {
        var now = DateTimeOffset.UtcNow;
        var assertionRows = QueryAll(connection, "SELECT a.assertion_id,a.current_revision,r.content_sha256 FROM math_assertion_v1 a LEFT JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision", null);
        var assertionCurrent = assertionRows.ToDictionary(r => Convert.ToString(r[0])!, r => (Revision: Convert.ToInt32(r[1]), Hash: r[2] is DBNull ? "" : Convert.ToString(r[2]) ?? ""), StringComparer.Ordinal);
        var acceptedCurrent = new HashSet<string>(StringComparer.Ordinal);
        var acceptedStale = new HashSet<string>(StringComparer.Ordinal);
        foreach (var acceptance in QueryAll(connection, "SELECT object_id,revision_no,content_sha256 FROM math_acceptance_v1 WHERE object_kind='assertion' AND revoked_at IS NULL", null))
        {
            var id = Convert.ToString(acceptance[0])!;
            if (!assertionCurrent.TryGetValue(id, out var current)) continue;
            if (acceptance[1] is not DBNull && Convert.ToInt32(acceptance[1]) == current.Revision && string.Equals(acceptance[2] as string, current.Hash, StringComparison.Ordinal)) acceptedCurrent.Add(id);
            else acceptedStale.Add(id);
        }
        var checkedCurrent = new HashSet<string>(StringComparer.Ordinal);
        var checkedStale = new HashSet<string>(StringComparer.Ordinal);
        foreach (var proof in QueryAll(connection, "SELECT proof_id,target_assertion_id,target_revision_no,target_content_sha256 FROM math_proof_v1 WHERE status='checked'", null))
        {
            var id = Convert.ToString(proof[1])!;
            if (assertionCurrent.TryGetValue(id, out var current) && proof[2] is not DBNull && Convert.ToInt32(proof[2]) == current.Revision && string.Equals(proof[3] as string, current.Hash, StringComparison.Ordinal))
                checkedCurrent.Add(Convert.ToString(proof[0])!);
            else checkedStale.Add(Convert.ToString(proof[0])!);
        }
        var revokedRights = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM sci_rights_record_v1 WHERE revoked_at IS NOT NULL"));
        var expiredRights = QueryAll(connection, "SELECT rights_id,expires_at FROM sci_rights_record_v1 WHERE revoked_at IS NULL AND expires_at IS NOT NULL", null)
            .Count(r => DateTimeOffset.TryParse(Convert.ToString(r[1]), out var expiry) && expiry <= now);
        var staleStances = new HashSet<string>(StringComparer.Ordinal);
        var verifiedCurrentStances = new HashSet<string>(StringComparer.Ordinal);
        var stanceSignals = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var stance in QueryAll(connection, "SELECT s.stance_id,s.target_id,s.rel,s.status,s.target_revision_no,s.target_content_sha256,COALESCE(pv.verification_id,''),r.revoked_at,r.expires_at,COALESCE(json_extract(v.payload_json,'$.source_independence'),'unknown') FROM sci_stance_edge_v1 s LEFT JOIN sci_evidence_passage_v1 p ON p.passage_id=s.passage_id LEFT JOIN sci_work_version_v1 v ON v.version_id=p.work_version_id LEFT JOIN sci_passage_verification_v1 pv ON pv.verification_id=s.passage_verification_id LEFT JOIN sci_rights_record_v1 r ON r.rights_id=pv.rights_id WHERE s.target_kind='assertion'", null))
        {
            var stanceId = Convert.ToString(stance[0])!;
            var targetId = Convert.ToString(stance[1])!;
            var status = Convert.ToString(stance[3]) ?? "";
            var targetRevisionOk = assertionCurrent.TryGetValue(targetId, out var current) && stance[4] is not DBNull && Convert.ToInt32(stance[4]) == current.Revision && string.Equals(stance[5] as string, current.Hash, StringComparison.Ordinal);
            var rightsOk = stance[7] is DBNull && !(stance[8] is not DBNull && DateTimeOffset.TryParse(Convert.ToString(stance[8]), out var expiry) && expiry <= now);
            var currentStance = status == "verified" && targetRevisionOk && rightsOk && !string.IsNullOrWhiteSpace(Convert.ToString(stance[6]));
            if (currentStance) verifiedCurrentStances.Add(stanceId);
            else if (status == "stale" || (status == "verified" && (!targetRevisionOk || !rightsOk))) staleStances.Add(stanceId);
            if (currentStance && Convert.ToString(stance[9]) == "independent" && Convert.ToString(stance[2]) is "supports" or "refutes")
            {
                if (!stanceSignals.TryGetValue(targetId, out var list)) stanceSignals[targetId] = list = new List<string>();
                list.Add(Convert.ToString(stance[2])!);
            }
        }
        var activeConflicts = stanceSignals.Where(pair => pair.Value.Contains("supports") && pair.Value.Contains("refutes"))
            .Select(pair => new Dictionary<string, object?> { ["target_assertion_id"] = pair.Key, ["relations"] = new[] { "supports", "refutes" } }).ToList();
        var notices = QueryAll(connection, "SELECT kind,COUNT(*) FROM sci_work_update_v1 GROUP BY kind", null).ToDictionary(r => Convert.ToString(r[0])!, r => Convert.ToInt64(r[1]));
        var knowledgeNotes = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM knowledge_note_v1"));
        var knowledgeLinks = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM knowledge_link_v1"));
        var knowledgePendingTasks = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM knowledge_task_v1 WHERE status IN ('pending','in_progress')"));
        var formulasWithoutNote = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM math_assertion_v1 a WHERE a.kind='formula' AND NOT EXISTS (SELECT 1 FROM knowledge_link_v1 l WHERE l.src_kind='note' AND l.dst_kind='math_assertion' AND l.dst_id=a.assertion_id AND l.rel='derived_from')"));
        var retractions = notices.GetValueOrDefault("retraction");
        var corrections = notices.GetValueOrDefault("erratum") + notices.GetValueOrDefault("correction");
        var withdrawals = notices.GetValueOrDefault("withdrawal");
        var needsReview = new List<Dictionary<string, object?>>();
        foreach (var id in acceptedStale) needsReview.Add(new Dictionary<string, object?> { ["object_kind"] = "assertion", ["object_id"] = id, ["reason"] = "acceptance_target_changed" });
        foreach (var id in checkedStale) needsReview.Add(new Dictionary<string, object?> { ["object_kind"] = "proof", ["object_id"] = id, ["reason"] = "checked_proof_target_changed" });
        foreach (var id in staleStances) needsReview.Add(new Dictionary<string, object?> { ["object_kind"] = "stance", ["object_id"] = id, ["reason"] = "stance_or_rights_not_current" });
        foreach (var conflict in activeConflicts) needsReview.Add(new Dictionary<string, object?> { ["object_kind"] = "assertion", ["object_id"] = conflict["target_assertion_id"], ["reason"] = "conflicting_verified_literature_stances" });
        return new Dictionary<string, object?>
        {
            ["truth_claimed"] = false,
            ["labels_note"] = "Admission is organizational only; formal proof, formalization review, literature support and empirical reproduction are separate axes. active/admitted is never truth.",
            ["assertions_total"] = assertionCurrent.Count,
            ["assertions_accepted_current"] = acceptedCurrent.Count,
            ["assertions_admitted_stale"] = acceptedStale.Count,
            ["assertions_candidate_or_unadmitted"] = Math.Max(0, assertionCurrent.Count - acceptedCurrent.Count - acceptedStale.Count),
            ["proofs_checked_current"] = checkedCurrent.Count,
            ["proofs_checked_stale"] = checkedStale.Count,
            ["stances_verified_current"] = verifiedCurrentStances.Count,
            ["stances_stale"] = staleStances.Count,
            ["rights_revoked"] = revokedRights,
            ["rights_expired"] = expiredRights,
            ["retractions"] = retractions,
            ["corrections"] = corrections,
            ["withdrawals"] = withdrawals,
            ["knowledge_notes"] = knowledgeNotes,
            ["knowledge_links"] = knowledgeLinks,
            ["knowledge_tasks_pending"] = knowledgePendingTasks,
            ["formulas_without_knowledge_note"] = formulasWithoutNote,
            ["active_conflicts"] = activeConflicts,
            ["objects_requiring_review"] = needsReview.Take(25).ToList(),
            ["objects_requiring_review_total"] = needsReview.Count,
            ["legacy_note"] = "Legacy conflicts/freshness sections (object_link/freshness_state) are V0 projections distinct from this V1 scientific status"
        };
    }
}
