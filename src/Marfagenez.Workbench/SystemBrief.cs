using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int SystemCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0].Equals("brief", StringComparison.OrdinalIgnoreCase))
        {
            var health = BuildHealth(connection);
            if (options.TryGetValue("out", out var output) && !string.IsNullOrWhiteSpace(output))
            {
                var path = Path.GetFullPath(output);
                var rendered = BuildSystemBriefMarkdown(health);
                if (options.ContainsKey("check"))
                {
                    var matches = File.Exists(path) && string.Equals(File.ReadAllText(path), rendered, StringComparison.Ordinal);
                    health["brief_path"] = path;
                    health["brief_check"] = matches;
                    health["ok"] = matches && Equals(health["ok"], true);
                    WriteJson(health);
                    return matches ? 0 : 1;
                }
                File.WriteAllText(path, rendered, new UTF8Encoding(false));
                health["brief_path"] = path;
            }
            WriteJson(health);
            return 0;
        }
        return Unknown("system " + args[0]);
    }

    private static int HealthCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        WriteJson(BuildHealth(connection));
        return 0;
    }

    private static Dictionary<string, object?> BuildHealth(SqliteConnection connection)
    {
        var db = Path.GetFullPath(connection.DataSource ?? "");
        var eventValid = VerifyEventChain(connection) is null;
        var eventCount = Scalar(connection, "SELECT COUNT(*) FROM event");
        var eventSeq = Scalar(connection, "SELECT COALESCE(MAX(seq),0) FROM event");
        var goalsOpen = QueryAll(connection, "SELECT id,title,status,priority FROM goal WHERE status IN ('open','in_progress') ORDER BY priority, created_at", null)
            .Select(r => new Dictionary<string, object?> { ["id"] = r[0], ["title"] = r[1], ["status"] = r[2], ["priority"] = r[3] }).ToList();
        var workCounts = QueryAll(connection, "SELECT status,COUNT(*) FROM work_item GROUP BY status ORDER BY status", null)
            .ToDictionary(r => Convert.ToString(r[0])!, r => Convert.ToInt64(r[1]));
        var submitted = QueryAll(connection, "SELECT id,title,role,owner_cabinet,result_ref FROM work_item WHERE status='submitted' ORDER BY created_at", null)
            .Select(r => new Dictionary<string, object?> { ["id"] = r[0], ["title"] = r[1], ["role"] = r[2], ["owner_cabinet"] = r[3], ["result_ref"] = r[4] }).ToList();
        var unacked = Scalar(connection, "SELECT COUNT(*) FROM message WHERE acked_at IS NULL AND recipient <> 'cab-lab'");
        var externalHandoffMessages = Scalar(connection, "SELECT COUNT(*) FROM message WHERE acked_at IS NULL AND recipient = 'cab-lab'");
        var pendingAudit = Scalar(connection, "SELECT COUNT(*) FROM audit_block b LEFT JOIN disposition d ON d.block_id=b.id WHERE d.block_id IS NULL");
        var missingFollowup = QueryAll(connection, "SELECT d.block_id,d.verdict,d.followup_kind,d.followup_ref,d.followup_owner,d.revisit_condition FROM disposition d JOIN audit_block b ON b.id=d.block_id WHERE d.verdict IN ('accept','modify','defer')", null)
            .Count(r => Convert.ToString(r[1]) == "defer"
                ? string.IsNullOrWhiteSpace(Convert.ToString(r[4])) || string.IsNullOrWhiteSpace(Convert.ToString(r[5]))
                : string.IsNullOrWhiteSpace(Convert.ToString(r[2])) || string.IsNullOrWhiteSpace(Convert.ToString(r[3])));
        var linkCount = Scalar(connection, "SELECT COUNT(*) FROM object_link");
        var danglingLinks = Scalar(connection, "SELECT COUNT(*) FROM object_link l LEFT JOIN object_registry s ON s.object_id=l.src_object_id LEFT JOIN object_registry d ON d.object_id=l.dst_object_id WHERE s.object_id IS NULL OR d.object_id IS NULL");
        var artifactRows = Scalar(connection, "SELECT COUNT(*) FROM artifact");
        var casDir = Path.Combine(Path.GetDirectoryName(db) ?? "", "cas");
        var missingArtifacts = QueryAll(connection, "SELECT sha256 FROM artifact", null)
            .Count(r => !File.Exists(Path.Combine(casDir, Convert.ToString(r[0])!)));
        var artifactShas = QueryAll(connection, "SELECT sha256 FROM artifact", null).Select(r => Convert.ToString(r[0])!).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var orphanCasFiles = Directory.Exists(casDir)
            ? Directory.GetFiles(casDir).Count(file => !Path.GetFileName(file).Contains(".tmp-", StringComparison.Ordinal) && !artifactShas.Contains(Path.GetFileName(file)))
            : 0;
        var backupRow = QuerySingle(connection, "SELECT backup_dir,created_at FROM backup_state WHERE singleton=1", null);
        double? backupAgeHours = null;
        string? lastBackupAt = null;
        string? lastBackupDir = null;
        if (backupRow is not null)
        {
            lastBackupDir = DbString(backupRow[0]);
            lastBackupAt = DbString(backupRow[1]);
            if (DateTimeOffset.TryParse(lastBackupAt, out var backupAt))
                backupAgeHours = Math.Round((DateTimeOffset.UtcNow - backupAt).TotalHours, 2);
        }
        var oldestOpenGoalAt = QuerySingle(connection, "SELECT MIN(created_at) FROM goal WHERE status IN ('open','in_progress')", null)?[0] as string;
        double? oldestOpenGoalAgeHours = null;
        if (DateTimeOffset.TryParse(oldestOpenGoalAt, out var goalAt))
            oldestOpenGoalAgeHours = Math.Round((DateTimeOffset.UtcNow - goalAt).TotalHours, 2);
        var freshnessCounts = QueryAll(connection, "SELECT state,COUNT(*) FROM freshness_state GROUP BY state", null)
            .ToDictionary(r => Convert.ToString(r[0])!, r => Convert.ToInt64(r[1]));
        var nonCurrentFreshness = QueryAll(connection, "SELECT subject_kind,subject_id,state,reason FROM freshness_state WHERE state<>'CURRENT' ORDER BY state,subject_kind,subject_id", null)
            .Select(r => new Dictionary<string, object?> { ["subject_kind"] = r[0], ["subject_id"] = r[1], ["state"] = r[2], ["reason"] = r[3] }).ToList();
        var warnings = new List<string>();
        if (!eventValid) warnings.Add("event hash-chain invalid");
        if (danglingLinks != 0) warnings.Add($"{danglingLinks} dangling object links");
        if (missingArtifacts != 0) warnings.Add($"{missingArtifacts} artifacts missing from CAS");
        if (orphanCasFiles != 0) warnings.Add($"{orphanCasFiles} orphan CAS files");
        if (backupAgeHours is null) warnings.Add("no backup recorded");
        else if (backupAgeHours > 24) warnings.Add($"last backup is {backupAgeHours} hours old");
        if (missingFollowup != 0) warnings.Add($"{missingFollowup} audit dispositions missing follow-up");
        if (unacked != 0) warnings.Add($"{unacked} unacknowledged messages");
        var goalStates = QueryAll(connection, "SELECT id,status,deps_json FROM goal", null).ToDictionary(r => Convert.ToString(r[0])!, r => Convert.ToString(r[1])!, StringComparer.Ordinal);
        var unmetGoalDependencies = new List<Dictionary<string, object?>>();
        foreach (var goal in goalsOpen)
        {
            var goalId = Convert.ToString(goal["id"])!;
            var depsRaw = QuerySingle(connection, "SELECT deps_json FROM goal WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", goalId))?[0] as string;
            var deps = string.IsNullOrWhiteSpace(depsRaw) ? Array.Empty<string>() : (JsonSerializer.Deserialize<string[]>(depsRaw) ?? Array.Empty<string>());
            var blocked = deps.Where(dep => !goalStates.TryGetValue(dep, out var dependencyStatus) || !string.Equals(dependencyStatus, "done", StringComparison.Ordinal))
                .Select(dep => new Dictionary<string, object?> { ["id"] = dep, ["status"] = goalStates.TryGetValue(dep, out var dependencyStatus) ? dependencyStatus : "missing" }).ToList();
            if (blocked.Count > 0)
                unmetGoalDependencies.Add(new Dictionary<string, object?> { ["goal_id"] = goalId, ["blocked_by"] = blocked });
        }
        if (unmetGoalDependencies.Count != 0) warnings.Add($"{unmetGoalDependencies.Count} open goals have unmet dependencies");
        var staleCount = freshnessCounts.GetValueOrDefault("STALE");
        var unknownCount = freshnessCounts.GetValueOrDefault("UNKNOWN");
        var v1ScientificStatus = BuildV1ScientificStatus(connection);
        if (staleCount != 0) warnings.Add($"{staleCount} stale subjects");
        if (unknownCount != 0) warnings.Add($"{unknownCount} unknown-freshness subjects");
        var v1ReviewTotal = Convert.ToInt32(v1ScientificStatus["objects_requiring_review_total"]);
        if (v1ReviewTotal != 0) warnings.Add($"{v1ReviewTotal} V1 scientific objects require review");
        var critical = !eventValid || danglingLinks != 0 || missingArtifacts != 0;
        return new Dictionary<string, object?>
        {
            ["ok"] = !critical,
            ["status"] = critical ? "critical" : warnings.Count > 0 ? "warn" : "ok",
            ["db"] = db,
            ["schema_version"] = Convert.ToInt32(Scalar(connection, "PRAGMA user_version")),
            ["event_count"] = eventCount,
            ["event_seq"] = eventSeq,
            ["event_hash_chain_valid"] = eventValid,
            ["open_goals"] = goalsOpen,
            ["work_counts"] = workCounts,
            ["submitted_work"] = submitted,
            ["unacked_messages"] = unacked,
            ["external_handoff_messages"] = externalHandoffMessages,
            ["pending_audit_blocks"] = pendingAudit,
            ["audit_followup_missing"] = missingFollowup,
            ["object_links"] = linkCount,
            ["dangling_object_links"] = danglingLinks,
            ["artifacts"] = artifactRows,
            ["missing_artifacts"] = missingArtifacts,
            ["orphan_cas_files"] = orphanCasFiles,
            ["last_backup_at"] = lastBackupAt,
            ["backup_dir"] = lastBackupDir,
            ["backup_age_hours"] = backupAgeHours,
            ["oldest_open_goal_age_hours"] = oldestOpenGoalAgeHours,
            ["freshness_counts"] = freshnessCounts,
            ["non_current_freshness"] = nonCurrentFreshness,
            ["v1_scientific_status"] = v1ScientificStatus,
            ["unmet_goal_dependencies"] = unmetGoalDependencies,
            ["warnings"] = warnings,
            ["notes"] = new[]
            {
                "backup_state records the last backup command; health derives backup age from it",
                "freshness_state is a manual check/list contract; automatic proof/provider invalidation is deferred and not implemented",
                "system brief is derived from the current SQLite DB"
            }
        };
    }

    private static string BuildSystemBriefMarkdown(Dictionary<string, object?> health)
    {
        var builder = new StringBuilder();
        builder.AppendLine("# SYSTEM-BRIEF — состояние контура");
        builder.AppendLine();
        builder.AppendLine("- **Статус:** динамический; см. `mzf health` (JSON; не входит в drift-проекцию)");
        builder.AppendLine($"- **База:** `{health["db"]}` (schema v{health["schema_version"]})");
        builder.AppendLine($"- **События:** {health["event_count"]}, seq={health["event_seq"]}, chain valid={health["event_hash_chain_valid"]}");
        builder.AppendLine($"- **Work:** `{System.Text.Json.JsonSerializer.Serialize(health["work_counts"])}`");
        builder.AppendLine($"- **Сообщения без ack:** {health["unacked_messages"]}");
        builder.AppendLine($"- **Внешние lab handoff-сообщения (cab-lab):** {health["external_handoff_messages"]}");
        builder.AppendLine($"- **Audit blocks без disposition:** {health["pending_audit_blocks"]}; follow-up missing: {health["audit_followup_missing"]}");
        builder.AppendLine($"- **Object links:** {health["object_links"]}; dangling: {health["dangling_object_links"]}");
        builder.AppendLine($"- **Artifacts:** {health["artifacts"]}; missing in CAS: {health["missing_artifacts"]}");
        builder.AppendLine($"- **CAS orphan files:** {health["orphan_cas_files"]}; **last backup at:** {health["last_backup_at"] ?? "none"}");
        builder.AppendLine($"- **Freshness:** `{System.Text.Json.JsonSerializer.Serialize(health["freshness_counts"])}`");
        if (health["v1_scientific_status"] is Dictionary<string, object?> v1)
            builder.AppendLine($"- **V1 наука:** admitted current={v1["assertions_accepted_current"]}, candidate/unadmitted={v1["assertions_candidate_or_unadmitted"]}, stale proofs={v1["proofs_checked_stale"]}, stale stances={v1["stances_stale"]}, revoked rights={v1["rights_revoked"]}, active conflicts={(v1["active_conflicts"] as System.Collections.ICollection)?.Count ?? 0}, objects needing review={v1["objects_requiring_review_total"]} (admission is organizational; truth_claimed=false)");
        builder.AppendLine();
        builder.AppendLine("## Открытые цели");
        if (health["open_goals"] is List<Dictionary<string, object?>> goals)
            foreach (var goal in goals) builder.AppendLine($"- `{goal["id"]}` — {goal["title"]} ({goal["status"]}, priority {goal["priority"]})");
        builder.AppendLine();
        builder.AppendLine("## Work, ожидающий принятия");
        if (health["submitted_work"] is List<Dictionary<string, object?>> submitted && submitted.Count > 0)
            foreach (var work in submitted) builder.AppendLine($"- `{work["id"]}` — {work["title"]} (role {work["role"]}, result `{work["result_ref"]}`)");
        else builder.AppendLine("- нет");
        builder.AppendLine();
        builder.AppendLine("## Warnings");
        var stableWarnings = (health["warnings"] as List<string> ?? new List<string>())
            .Where(warning => !warning.StartsWith("last backup is ", StringComparison.Ordinal)).ToList();
        if (stableWarnings.Count > 0)
            foreach (var warning in stableWarnings) builder.AppendLine($"- {warning}");
        else builder.AppendLine("- нет");
        builder.AppendLine();
        builder.AppendLine("## Ограничения");
        if (health["notes"] is string[] notes)
            foreach (var note in notes) builder.AppendLine($"- {note}");
        return builder.ToString();
    }
}
