using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int ContextBundleCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        var cabinet = options.GetValueOrDefault("cabinet") ?? throw new ArgumentException("--cabinet is required");
        var cabinetRow = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
        if (cabinetRow is null) throw new ArgumentException("cabinet not found");
        var role = (string)cabinetRow[0]!;
        var openGoals = QueryAll(connection, "SELECT id,title,type,priority,status,deps_json,source,created_at,updated_at FROM goal WHERE status='open' ORDER BY priority, created_at", null)
            .Select(GoalFromRow).ToList();
        var workItems = QueryAll(connection,
            "SELECT id,title,role,status,owner_cabinet,attempt_no,goal_id,acceptance_criteria,result_ref FROM work_item WHERE status IN ('queued','running','submitted') AND (role=@role OR owner_cabinet=@cab) ORDER BY created_at",
            cmd => { cmd.Parameters.AddWithValue("@role", role); cmd.Parameters.AddWithValue("@cab", cabinet); })
            .Select(row => new { id = row[0], title = row[1], role = row[2], status = row[3], owner_cabinet = row[4], attempt_no = row[5], goal_id = row[6], acceptance_criteria = row[7], result_ref = row[8] }).ToList();
        var inbox = QueryAll(connection,
            "SELECT id,thread,type,sender,recipient,body,created_at FROM message WHERE recipient=@cab AND acked_at IS NULL ORDER BY created_at LIMIT 10",
            cmd => cmd.Parameters.AddWithValue("@cab", cabinet))
            .Select(row => new { id = row[0], thread = row[1], type = row[2], sender = row[3], recipient = row[4], body = row[5], created_at = row[6] }).ToList();
        var checkpoints = QueryAll(connection,
            "SELECT id,work_item_id,summary,cursor,created_at FROM checkpoint WHERE cabinet_id=@cab ORDER BY created_at DESC LIMIT 5",
            cmd => cmd.Parameters.AddWithValue("@cab", cabinet))
            .Select(row => new { id = row[0], work_item_id = row[1], summary = row[2], cursor = row[3], created_at = row[4] }).ToList();
        var decisions = QueryAll(connection,
            "SELECT id,context,decision,rationale,links,created_at FROM decision ORDER BY created_at DESC LIMIT 10", null)
            .Select(row => new { id = row[0], context = row[1], decision = row[2], rationale = row[3], links = row[4], created_at = row[5] }).ToList();
        var acceptedResults = QueryAll(connection,
            "SELECT id,title,role,goal_id,result_ref,accepted_at FROM work_item WHERE status='done' AND accepted_at IS NOT NULL ORDER BY accepted_at DESC LIMIT 10", null)
            .Select(row => new { id = row[0], title = row[1], role = row[2], goal_id = row[3], result_ref = row[4], accepted_at = row[5] }).ToList();
        var inboxTotal = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM message WHERE recipient=@cab AND acked_at IS NULL", cmd => cmd.Parameters.AddWithValue("@cab", cabinet)));
        var checkpointsTotal = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM checkpoint WHERE cabinet_id=@cab", cmd => cmd.Parameters.AddWithValue("@cab", cabinet)));
        var decisionsTotal = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM decision"));
        var acceptedTotal = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM work_item WHERE status='done' AND accepted_at IS NOT NULL"));
        var cursor = Scalar(connection, "SELECT COALESCE(MAX(seq),0) FROM event");
        long? afterCursor = options.TryGetValue("after", out var rawAfter) && long.TryParse(rawAfter, out var parsedAfter) ? parsedAfter : null;
        var eventsTotal = afterCursor is null ? 0L : Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM event WHERE seq>@after", cmd => cmd.Parameters.AddWithValue("@after", afterCursor.Value)));
        object? mapDigest = null;
        if (options.TryGetValue("workspace", out var workspace) && !string.IsNullOrWhiteSpace(workspace))
            mapDigest = BuildMapDigest(workspace, 10);
        var tier = (options.GetValueOrDefault("tier") ?? "full").ToLowerInvariant();
        if (tier is not ("t0" or "t1" or "full")) throw new ArgumentException("--tier must be t0|t1|full");
        var budget = 4000;
        if (options.TryGetValue("token-budget", out var rawBudget) && (!int.TryParse(rawBudget, out budget) || budget < 1))
            throw new ArgumentException("--token-budget must be a positive integer");
        var projectGoal = ProjectGoal(connection);
        var graphV1 = new
        {
            math_concepts = Scalar(connection, "SELECT COUNT(*) FROM math_concept_v1"),
            math_assertions = Scalar(connection, "SELECT COUNT(*) FROM math_assertion_v1"),
            math_proofs = Scalar(connection, "SELECT COUNT(*) FROM math_proof_v1"),
            math_acceptances = Scalar(connection, "SELECT COUNT(*) FROM math_acceptance_v1"),
            math_verifications = Scalar(connection, "SELECT COUNT(*) FROM math_verification_v1"),
            sci_works = Scalar(connection, "SELECT COUNT(*) FROM sci_work_v1"),
            sci_passages = Scalar(connection, "SELECT COUNT(*) FROM sci_evidence_passage_v1"),
            sci_stances = Scalar(connection, "SELECT COUNT(*) FROM sci_stance_edge_v1")
        };
        var v1ScientificStatus = BuildV1ScientificStatus(connection);
        var conflicts = QueryAll(connection, "SELECT id,src_object_id,rel,dst_object_id,status,rationale FROM object_link WHERE rel='contradicts' ORDER BY created_at", null)
            .Select(r => new { link_id = r[0], src = r[1], rel = r[2], dst = r[3], status = r[4], rationale = r[5] }).ToList();
        var nonCurrentFreshness = QueryAll(connection, "SELECT subject_kind,subject_id,state,reason,checked_at FROM freshness_state WHERE state<>'CURRENT' ORDER BY state,subject_kind,subject_id", null)
            .Select(r => new { subject_kind = r[0], subject_id = r[1], state = r[2], reason = r[3], checked_at = r[4] }).ToList();
        var auditPending = QueryAll(connection, "SELECT b.audit_id,COUNT(*) FROM audit_block b LEFT JOIN disposition d ON d.block_id=b.id WHERE d.block_id IS NULL GROUP BY b.audit_id ORDER BY b.audit_id", null)
            .Select(r => new { audit_id = r[0], pending_blocks = r[1] }).ToList();
        var eventsSince = afterCursor is null ? null : QueryAll(connection, "SELECT seq,type,payload,created_at FROM event WHERE seq>@after ORDER BY seq LIMIT 50", cmd => cmd.Parameters.AddWithValue("@after", afterCursor.Value))
            .Select(r => new { seq = r[0], type = r[1], payload = r[2], created_at = r[3] }).ToList();
        var sections = new List<(string Name, string Tier, object? Content)>
        {
            ("identity", "T0", new { bundle_version = 1, cabinet_id = cabinet, role, event_cursor = cursor }),
            ("project_goal", "T0", projectGoal),
            ("open_goals", "T1", openGoals),
            ("work_items", "T1", workItems),
            ("inbox_unacked", "T1", inbox),
            ("checkpoints", "T1", checkpoints),
            ("decisions", "T1", decisions),
            ("accepted_results", "T1", acceptedResults),
            ("graph_v1", "T1", graphV1),
            ("v1_scientific_status", "T1", v1ScientificStatus),
            ("conflicts", "T1", conflicts),
            ("freshness_noncurrent", "T1", nonCurrentFreshness),
            ("audit_pending", "T1", auditPending),
            ("code_map_digest", "T2", mapDigest)
        };
        if (afterCursor is not null) sections.Add(("events_since", "T1", eventsSince));
        var enabled = tier == "t0" ? new HashSet<string> { "T0" } : tier == "t1" ? new HashSet<string> { "T0", "T1" } : new HashSet<string> { "T0", "T1", "T2" };
        var selected = new Dictionary<string, object?>();
        var omitted = new List<string>();
        var used = 0;
        var requestedSection = options.GetValueOrDefault("section");
        if (!string.IsNullOrWhiteSpace(requestedSection) && !sections.Any(s => string.Equals(s.Name, requestedSection, StringComparison.Ordinal)))
            throw new ArgumentException("unknown section: " + requestedSection);
        foreach (var section in sections)
        {
            if (!string.IsNullOrWhiteSpace(requestedSection) && !string.Equals(section.Name, requestedSection, StringComparison.Ordinal))
            {
                omitted.Add(section.Name);
                continue;
            }
            if (!enabled.Contains(section.Tier)) { omitted.Add(section.Name); continue; }
            if (section.Content is null && section.Name == "code_map_digest") continue;
            var tokens = (JsonSerializer.Serialize(section.Content).Length + 3) / 4;
            if (used + tokens > budget) { omitted.Add(section.Name); continue; }
            selected[section.Name] = section.Content;
            used += tokens;
        }
        var eventCount = eventsSince?.Count ?? 0;
        var nextEventCursor = !selected.ContainsKey("events_since") ? null : eventCount > 0 ? Convert.ToInt64(eventsSince![^1].seq) : afterCursor;
        var inboxReturned = selected.ContainsKey("inbox_unacked") ? inbox.Count : 0;
        var checkpointsReturned = selected.ContainsKey("checkpoints") ? checkpoints.Count : 0;
        var decisionsReturned = selected.ContainsKey("decisions") ? decisions.Count : 0;
        var acceptedReturned = selected.ContainsKey("accepted_results") ? acceptedResults.Count : 0;
        var eventsReturned = selected.ContainsKey("events_since") ? eventCount : 0;
        var sectionMeta = new Dictionary<string, object?>
        {
            ["inbox_unacked"] = new { returned_count = inboxReturned, total_count = inboxTotal, has_more = inboxTotal > inboxReturned },
            ["checkpoints"] = new { returned_count = checkpointsReturned, total_count = checkpointsTotal, has_more = checkpointsTotal > checkpointsReturned },
            ["decisions"] = new { returned_count = decisionsReturned, total_count = decisionsTotal, has_more = decisionsTotal > decisionsReturned },
            ["accepted_results"] = new { returned_count = acceptedReturned, total_count = acceptedTotal, has_more = acceptedTotal > acceptedReturned }
        };
        if (afterCursor is not null)
            sectionMeta["events_since"] = new { returned_count = eventsReturned, total_count = eventsTotal, has_more = eventsTotal > eventsReturned, next_cursor = nextEventCursor };
        var truncatedSections = new List<string>();
        if (selected.ContainsKey("inbox_unacked") && inboxTotal > inboxReturned) truncatedSections.Add("inbox_unacked");
        if (selected.ContainsKey("checkpoints") && checkpointsTotal > checkpointsReturned) truncatedSections.Add("checkpoints");
        if (selected.ContainsKey("decisions") && decisionsTotal > decisionsReturned) truncatedSections.Add("decisions");
        if (selected.ContainsKey("accepted_results") && acceptedTotal > acceptedReturned) truncatedSections.Add("accepted_results");
        if (selected.ContainsKey("events_since") && eventsTotal > eventsReturned) truncatedSections.Add("events_since");
        var payload = new Dictionary<string, object?>
        {
            ["ok"] = true,
            ["bundle_version"] = 1,
            ["tier"] = tier,
            ["cabinet_id"] = cabinet,
            ["role"] = role,
            ["event_cursor"] = cursor,
            ["project_goal"] = selected.GetValueOrDefault("project_goal"),
            ["open_goals"] = selected.GetValueOrDefault("open_goals"),
            ["work_items"] = selected.GetValueOrDefault("work_items"),
            ["inbox_unacked"] = selected.GetValueOrDefault("inbox_unacked"),
            ["checkpoints"] = selected.GetValueOrDefault("checkpoints"),
            ["decisions"] = selected.GetValueOrDefault("decisions"),
            ["accepted_results"] = selected.GetValueOrDefault("accepted_results"),
            ["graph_v1"] = selected.GetValueOrDefault("graph_v1"),
            ["v1_scientific_status"] = selected.GetValueOrDefault("v1_scientific_status"),
            ["conflicts"] = selected.GetValueOrDefault("conflicts"),
            ["freshness_noncurrent"] = selected.GetValueOrDefault("freshness_noncurrent"),
            ["audit_pending"] = selected.GetValueOrDefault("audit_pending"),
            ["events_since"] = selected.GetValueOrDefault("events_since"),
            ["code_map_digest"] = selected.GetValueOrDefault("code_map_digest"),
            ["sections"] = selected,
            ["omitted_sections"] = omitted,
            ["section_meta"] = sectionMeta,
            ["truncated_sections"] = truncatedSections,
            ["next_event_cursor"] = nextEventCursor,
            ["has_more"] = omitted.Count > 0 || truncatedSections.Count > 0,
            ["complete"] = omitted.Count == 0 && truncatedSections.Count == 0,
            ["token_budget"] = budget,
            ["requested_section"] = requestedSection,
            ["estimated_tokens"] = used,
            ["limits"] = new { inbox_max = 10, checkpoints_max = 5, token_estimate = "UTF-8 JSON chars / 4; budget is an approximation, not a model tokenizer" }
        };
        WriteJson(payload);
        return 0;
    }
}
