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
            "SELECT id,title,role,status,owner_cabinet,attempt_no,goal_id,acceptance_criteria,result_ref FROM work_item WHERE status IN ('queued','running') AND (role=@role OR owner_cabinet=@cab) ORDER BY created_at",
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
        var cursor = Scalar(connection, "SELECT COALESCE(MAX(seq),0) FROM event");
        object? mapDigest = null;
        if (options.TryGetValue("workspace", out var workspace) && !string.IsNullOrWhiteSpace(workspace))
            mapDigest = BuildMapDigest(workspace, 10);
        var payload = new
        {
            ok = true,
            cabinet_id = cabinet,
            role,
            event_cursor = cursor,
            project_goal = ProjectGoal(connection),
            open_goals = openGoals,
            work_items = workItems,
            inbox_unacked = inbox,
            checkpoints,
            code_map_digest = mapDigest,
            limits = new { inbox_max = 10, checkpoints_max = 5, note = "derived bundle; code_map_digest is present only when --workspace was supplied; freshness is a git working-tree heuristic" }
        };
        WriteJson(payload);
        return 0;
    }
}
