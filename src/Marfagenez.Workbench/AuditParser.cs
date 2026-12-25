using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int AuditHistory(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: audit history <block-id>");
        var rows = QueryAll(connection, "SELECT id,block_id,verdict,rationale,created_at,followup_kind,followup_ref,followup_owner,revisit_condition FROM disposition_history WHERE block_id=@id ORDER BY id", cmd => cmd.Parameters.AddWithValue("@id", args[0]));
        WriteJson(rows.Select(row => new { id = row[0], block_id = row[1], verdict = row[2], rationale = row[3], created_at = row[4], followup_kind = row[5], followup_ref = row[6], followup_owner = row[7], revisit_condition = row[8] }).ToList());
        return 0;
    }

    private static List<(int LineStart, int LineEnd, string Text)> ParseAuditBlocks(string text)
    {
        var lines = text.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n');
        var blocks = new List<(int LineStart, int LineEnd, string Text)>();
        var paragraph = new List<string>();
        var paragraphStart = 0;
        var paragraphEnd = 0;
        var inFence = false;

        void Flush()
        {
            if (paragraph.Count == 0) return;
            var value = string.Join("\n", paragraph).Trim();
            if (value.Length > 0) blocks.Add((paragraphStart, paragraphEnd, value));
            paragraph.Clear();
        }

        for (var index = 0; index < lines.Length; index++)
        {
            var line = lines[index];
            var trimmed = line.Trim();
            if (trimmed.StartsWith("```", StringComparison.Ordinal) || trimmed.StartsWith("~~~", StringComparison.Ordinal))
            {
                Flush();
                inFence = !inFence;
                continue;
            }
            if (inFence) continue;
            if (trimmed.Length == 0)
            {
                Flush();
                continue;
            }
            if (trimmed.StartsWith("#", StringComparison.Ordinal))
            {
                Flush();
                continue;
            }
            var listItem = trimmed.StartsWith("- ", StringComparison.Ordinal) || trimmed.StartsWith("* ", StringComparison.Ordinal) || Regex.IsMatch(trimmed, @"^\d+\.\s");
            var tableRow = trimmed.StartsWith("|", StringComparison.Ordinal);
            if (listItem || tableRow)
            {
                Flush();
                if (tableRow && Regex.IsMatch(trimmed, @"^\|[\s:\-|]+\|$")) continue;
                blocks.Add((index + 1, index + 1, trimmed));
                continue;
            }
            if (paragraph.Count == 0) paragraphStart = index + 1;
            paragraph.Add(line);
            paragraphEnd = index + 1;
        }
        Flush();
        return blocks;
    }
}
