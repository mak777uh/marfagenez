using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static int MathWaiverCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 1 && args[0] == "list")
        {
            var rows = QueryAll(connection, "SELECT waiver_id,proof_id,requested_by,approver,axioms_json,scope,rationale,status,created_at,expires_at FROM math_waiver_v1 ORDER BY created_at", null);
            WriteJson(rows.Select(r => new { waiver_id = r[0], proof_id = r[1], requested_by = r[2], approver = r[3], axioms = r[4], scope = r[5], rationale = r[6], status = r[7], created_at = r[8], expires_at = r[9] }).ToList());
            return 0;
        }
        if (args.Count == 2 && args[0] == "show")
        {
            var row = QuerySingle(connection, "SELECT waiver_id,proof_id,requested_by,approver,axioms_json,scope,rationale,status,created_at,expires_at FROM math_waiver_v1 WHERE waiver_id=@id", cmd => cmd.Parameters.AddWithValue("@id", args[1]))
                ?? throw new ArgumentException("waiver not found: " + args[1]);
            WriteJson(new
            {
                waiver_id = row[0], proof_id = row[1], requested_by = row[2], approver = row[3],
                axioms = row[4], scope = row[5], rationale = row[6], status = row[7],
                created_at = row[8], expires_at = row[9]
            });
            return 0;
        }
        if (args.Count == 2 && args[0] == "revoke")
        {
            RequireMainCabinetForAcceptance(connection, options);
            var revokeId = args[1];
            var exists = QuerySingle(connection, "SELECT status FROM math_waiver_v1 WHERE waiver_id=@id", cmd => cmd.Parameters.AddWithValue("@id", revokeId))
                ?? throw new ArgumentException("waiver not found: " + revokeId);
            if (string.Equals(Convert.ToString(exists[0]), "revoked", StringComparison.OrdinalIgnoreCase))
            {
                WriteJson(new { ok = true, waiver_id = revokeId, status = "revoked", changed = false });
                return 0;
            }
            using var revokeTransaction = BeginWrite(connection);
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = revokeTransaction;
                cmd.CommandText = "UPDATE math_waiver_v1 SET status='revoked' WHERE waiver_id=@id";
                cmd.Parameters.AddWithValue("@id", revokeId);
                cmd.ExecuteNonQuery();
            }
            LogV1Row(connection, revokeTransaction, "math_waiver_v1", "waiver_id", revokeId);
            LogEvent(connection, "math.v1.waiver.revoked", JsonSerializer.Serialize(new { id = revokeId, rationale = options.GetValueOrDefault("rationale") ?? "" }), revokeTransaction);
            revokeTransaction.Commit();
            WriteJson(new { ok = true, waiver_id = revokeId, status = "revoked", changed = true });
            return 0;
        }
        if (args.Count != 2 || args[0] != "add")
            throw new ArgumentException("usage: math waiver add <waiver-id> --proof PROOF --axioms a,b --scope TEXT --rationale TEXT [--expires-at ISO] | math waiver revoke <waiver-id> | math waiver show <waiver-id> | math waiver list");
        RequireMainCabinetForAcceptance(connection, options);
        var id = args[1];
        var proofId = options.GetValueOrDefault("proof") ?? throw new ArgumentException("--proof is required");
        var proof = QuerySingle(connection, "SELECT created_by FROM math_proof_v1 WHERE proof_id=@id", cmd => cmd.Parameters.AddWithValue("@id", proofId))
            ?? throw new ArgumentException("proof not found: " + proofId);
        var requestedBy = proof[0] is DBNull ? null : Convert.ToString(proof[0]);
        var approver = CurrentActorId ?? CurrentActorKind ?? "unknown";
        if (!string.IsNullOrWhiteSpace(requestedBy) && string.Equals(requestedBy, approver, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("self-waiver is forbidden: proof submitter must not approve the same proof waiver");
        var axioms = (options.GetValueOrDefault("axioms") ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (axioms.Length == 0) throw new ArgumentException("--axioms is required");
        var scope = options.GetValueOrDefault("scope") ?? throw new ArgumentException("--scope is required");
        var rationale = options.GetValueOrDefault("rationale") ?? throw new ArgumentException("--rationale is required");
        var expiresAt = options.GetValueOrDefault("expires-at");
        if (!string.IsNullOrWhiteSpace(expiresAt) && !DateTimeOffset.TryParse(expiresAt, out _))
            throw new ArgumentException("--expires-at must be an ISO date/time");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_waiver_v1(waiver_id,proof_id,requested_by,approver,axioms_json,scope,rationale,status,created_at,expires_at) VALUES(@id,@proof,@requested,@approver,@axioms,@scope,@rationale,'approved',@now,@expires)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@proof", proofId);
            cmd.Parameters.AddWithValue("@requested", (object?)requestedBy ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@approver", approver);
            cmd.Parameters.AddWithValue("@axioms", JsonSerializer.Serialize(axioms));
            cmd.Parameters.AddWithValue("@scope", scope);
            cmd.Parameters.AddWithValue("@rationale", rationale);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@expires", (object?)expiresAt ?? DBNull.Value);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_waiver_v1", "waiver_id", id);
        LogEvent(connection, "math.v1.waiver.added", JsonSerializer.Serialize(new { id, proof_id = proofId, approver, axioms, scope, expires_at = expiresAt }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, waiver_id = id, proof_id = proofId, requested_by = requestedBy, approver, axioms, scope, expires_at = expiresAt });
        return 0;
    }
}
