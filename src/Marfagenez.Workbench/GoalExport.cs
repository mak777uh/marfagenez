using System.Text;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int GoalExportCommand(SqliteConnection connection, Dictionary<string, string> options)
    {
        var output = options.GetValueOrDefault("out") ?? throw new ArgumentException("--out is required");
        var rows = QueryAll(connection, "SELECT id,title,type,priority,status,deps_json,source FROM goal ORDER BY priority, created_at", null);
        var builder = new StringBuilder();
        builder.AppendLine("# GOAL-QUEUE — проекция из Workbench DB");
        builder.AppendLine();
        builder.AppendLine("> Сгенерировано `mzf goal export-md`; канонический статус — в Workbench DB.");
        builder.AppendLine();
        builder.AppendLine("| ID | Цель | Тип | Приоритет | Статус | Зависимости | Источник |");
        builder.AppendLine("|---|---|---|---:|---|---|---|");
        foreach (var row in rows)
            builder.AppendLine($"| {Escape(Convert.ToString(row[0]))} | {Escape(Convert.ToString(row[1]))} | {Escape(Convert.ToString(row[2]))} | {row[3]} | {Escape(Convert.ToString(row[4]))} | {Escape(Convert.ToString(row[5]))} | {Escape(Convert.ToString(row[6]))} |");
        var path = Path.GetFullPath(output);
        var text = builder.ToString();
        if (options.ContainsKey("check"))
        {
            var actual = File.Exists(path) ? File.ReadAllText(path) : "";
            var matches = string.Equals(actual.Replace("\r\n", "\n"), text.Replace("\r\n", "\n"), StringComparison.Ordinal);
            WriteJson(new { ok = matches, check = true, out_path = path, goals = rows.Count });
            return matches ? 0 : 1;
        }
        File.WriteAllText(path, text, new UTF8Encoding(false));
        WriteJson(new { ok = true, out_path = path, goals = rows.Count });
        return 0;
    }

    private static string Escape(string? value) => (value ?? "").Replace("|", "\\|").Replace("\r", " ").Replace("\n", " ");
}
