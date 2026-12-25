using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int FreshnessCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("freshness");
        return args[0].ToLowerInvariant() switch
        {
            "set" => FreshnessSet(connection, args.Skip(1).ToList(), options),
            "check" => FreshnessCheck(connection, args.Skip(1).ToList(), options),
            "list" => FreshnessList(connection, options),
            _ => Unknown("freshness " + args[0])
        };
    }

    private static int FreshnessSet(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 3) throw new ArgumentException("usage: freshness set <kind> <id> CURRENT|STALE|UNKNOWN [--fingerprint TEXT] [--reason TEXT]");
        RequireExplicitActor(connection, options);
        var state = args[2].ToUpperInvariant();
        if (state is not ("CURRENT" or "STALE" or "UNKNOWN")) throw new ArgumentException("state must be CURRENT|STALE|UNKNOWN");
        var fingerprint = options.GetValueOrDefault("fingerprint");
        UpsertFreshness(connection, args[0], args[1], state, fingerprint, options.GetValueOrDefault("reason"));
        WriteJson(new { ok = true, subject_kind = args[0], subject_id = args[1], state, fingerprint });
        return 0;
    }

    private static int FreshnessCheck(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: freshness check <kind> <id> --fingerprint TEXT");
        RequireExplicitActor(connection, options);
        var fingerprint = options.GetValueOrDefault("fingerprint") ?? throw new ArgumentException("--fingerprint is required");
        var existing = QuerySingle(connection, "SELECT fingerprint,state FROM freshness_state WHERE subject_kind=@kind AND subject_id=@id", cmd =>
        {
            cmd.Parameters.AddWithValue("@kind", args[0]);
            cmd.Parameters.AddWithValue("@id", args[1]);
        });
        string state;
        string reason;
        if (existing is null || existing[0] is DBNull)
        {
            state = "UNKNOWN";
            reason = "no baseline fingerprint";
        }
        else if (string.Equals(Convert.ToString(existing[0]), fingerprint, StringComparison.Ordinal))
        {
            state = "CURRENT";
            reason = "fingerprint unchanged";
        }
        else
        {
            state = "STALE";
            reason = "fingerprint changed";
        }
        UpsertFreshness(connection, args[0], args[1], state, fingerprint, reason);
        WriteJson(new { ok = state == "CURRENT", subject_kind = args[0], subject_id = args[1], state, fingerprint, reason });
        return state == "CURRENT" ? 0 : 1;
    }

    private static int FreshnessList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var state = options.GetValueOrDefault("state");
        var rows = state is null
            ? QueryAll(connection, "SELECT subject_kind,subject_id,fingerprint,state,reason,event_seq,checked_at FROM freshness_state ORDER BY subject_kind,subject_id", null)
            : QueryAll(connection, "SELECT subject_kind,subject_id,fingerprint,state,reason,event_seq,checked_at FROM freshness_state WHERE state=@state ORDER BY subject_kind,subject_id", cmd => cmd.Parameters.AddWithValue("@state", state.ToUpperInvariant()));
        WriteJson(rows.Select(r => new { subject_kind = r[0], subject_id = r[1], fingerprint = r[2], state = r[3], reason = r[4], event_seq = r[5], checked_at = r[6] }).ToList());
        return 0;
    }

    private static void UpsertFreshness(SqliteConnection connection, string kind, string id, string state, string? fingerprint, string? reason)
    {
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO freshness_state(subject_kind,subject_id,fingerprint,state,reason,event_seq,checked_at) VALUES(@kind,@id,@fp,@state,@reason,@seq,@now) ON CONFLICT(subject_kind,subject_id) DO UPDATE SET fingerprint=excluded.fingerprint, state=excluded.state, reason=excluded.reason, event_seq=excluded.event_seq, checked_at=excluded.checked_at";
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@fp", (object?)fingerprint ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@state", state);
            cmd.Parameters.AddWithValue("@reason", (object?)reason ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@seq", Scalar(connection, "SELECT COALESCE(MAX(seq),0) FROM event"));
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogEvent(connection, "freshness." + state.ToLowerInvariant(), JsonSerializer.Serialize(new { subject_kind = kind, subject_id = id, fingerprint }), transaction);
        transaction.Commit();
    }
}
