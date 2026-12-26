using System.Diagnostics;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int ExperimentReconcile(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 0) throw new ArgumentException("usage: experiment reconcile [--run ID] [--grace-seconds N]");
        RequireExplicitActor(connection, options);
        RequireRoleActor(connection, options, "lab");
        var graceSeconds = 60;
        if (options.TryGetValue("grace-seconds", out var rawGrace) && (!int.TryParse(rawGrace, out graceSeconds) || graceSeconds < 0))
            throw new ArgumentException("--grace-seconds must be a non-negative integer");
        var onlyRun = options.GetValueOrDefault("run");
        var rows = QueryAll(connection,
            "SELECT id,plan_id,started_at,runner_pid,runner_process_start_utc FROM run_manifest WHERE exit_status='running' AND (@run IS NULL OR id=@run) ORDER BY started_at",
            cmd => cmd.Parameters.AddWithValue("@run", (object?)onlyRun ?? DBNull.Value));
        var reconciled = new List<string>();
        var skippedLive = new List<string>();
        var skippedRecent = new List<string>();
        var now = DateTimeOffset.UtcNow;
        foreach (var row in rows)
        {
            var id = Convert.ToString(row[0])!;
            var planId = Convert.ToString(row[1])!;
            var started = DateTimeOffset.TryParse(Convert.ToString(row[2]), out var parsedStarted) ? parsedStarted : DateTimeOffset.MinValue;
            if (started != DateTimeOffset.MinValue && now - started < TimeSpan.FromSeconds(graceSeconds))
            {
                skippedRecent.Add(id);
                continue;
            }
            var processAlive = false;
            if (row[3] is not DBNull)
            {
                var pid = Convert.ToInt32(row[3]);
                var expectedStart = Convert.ToString(row[4]);
                try
                {
                    using var process = Process.GetProcessById(pid);
                    if (!process.HasExited)
                    {
                        var actualStart = process.StartTime.ToUniversalTime().ToString("O");
                        processAlive = string.Equals(actualStart, expectedStart, StringComparison.OrdinalIgnoreCase);
                    }
                }
                catch (ArgumentException) { processAlive = false; }
                catch (InvalidOperationException) { processAlive = false; }
            }
            if (processAlive) { skippedLive.Add(id); continue; }
            using var transaction = BeginWrite(connection);
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "UPDATE run_manifest SET finished_at=@now, exit_status='interrupted', limitations=CASE WHEN limitations IS NULL OR limitations='' THEN 'runner_lost_or_host_restart' ELSE limitations || '; runner_lost_or_host_restart' END WHERE id=@id AND exit_status='running'";
                cmd.Parameters.AddWithValue("@now", now.ToString("O"));
                cmd.Parameters.AddWithValue("@id", id);
                if (cmd.ExecuteNonQuery() != 1) continue;
            }
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "UPDATE experiment_plan SET status='failed', updated_at=@now WHERE id=@plan";
                cmd.Parameters.AddWithValue("@now", now.ToString("O"));
                cmd.Parameters.AddWithValue("@plan", planId);
                cmd.ExecuteNonQuery();
            }
            LogEvent(connection, "experiment.reconciled", JsonSerializer.Serialize(new { run = id, plan = planId, status = "interrupted", reason = "runner_lost_or_host_restart" }), transaction);
            transaction.Commit();
            reconciled.Add(id);
        }
        WriteJson(new { ok = true, reconciled, skipped_live = skippedLive, skipped_recent = skippedRecent });
        return 0;
    }
}
