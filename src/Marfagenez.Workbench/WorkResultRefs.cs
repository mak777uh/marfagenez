using System.Security.Cryptography;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static (string Kind, string Id) ResolveWorkResultRef(SqliteConnection connection, string resultRef)
    {
        if (string.IsNullOrWhiteSpace(resultRef))
            throw new InvalidOperationException("work item has no result_ref");
        var separator = resultRef.IndexOf(':');
        if (separator <= 0 || separator == resultRef.Length - 1)
            throw new InvalidOperationException("result_ref must be typed as <kind>:<id> (artifact|proof|verification|assertion|passage|sci_work|lit_work|run|decision|formalization|stance|edge)");
        var kind = resultRef[..separator].ToLowerInvariant();
        var id = resultRef[(separator + 1)..];
        if (string.IsNullOrWhiteSpace(id) || id.Contains('\0'))
            throw new InvalidOperationException("result_ref has an empty or invalid id");
        switch (kind)
        {
            case "artifact":
                if (!IsSha256Hex(id))
                    throw new InvalidOperationException("artifact result_ref requires a 64-hex SHA-256 id");
                if (Scalar(connection, "SELECT COUNT(*) FROM artifact WHERE sha256=@id", cmd => cmd.Parameters.AddWithValue("@id", id)) == 0)
                    throw new InvalidOperationException("artifact result_ref not found: " + id);
                var casHome = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
                var casFile = Path.Combine(casHome, "cas", id.ToLowerInvariant());
                if (!File.Exists(casFile))
                    throw new InvalidOperationException("artifact CAS file missing for result_ref: " + id);
                using (var stream = File.OpenRead(casFile))
                {
                    var actual = Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();
                    if (!string.Equals(actual, id, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidOperationException("artifact CAS digest mismatch for result_ref: " + id);
                }
                return (kind, id.ToLowerInvariant());
            case "proof":
                EnsureResultExists(connection, "math_proof_v1", "proof_id", kind, id);
                return (kind, id);
            case "verification":
                EnsureResultExists(connection, "math_verification_v1", "artifact_sha256", kind, id);
                if (!IsSha256Hex(id)) throw new InvalidOperationException("verification result_ref requires a 64-hex SHA-256 artifact id");
                var verificationHome = Path.GetDirectoryName(connection.DataSource) ?? throw new InvalidOperationException("database directory missing");
                var verificationFile = Path.Combine(verificationHome, "cas", id.ToLowerInvariant());
                if (!File.Exists(verificationFile)) throw new InvalidOperationException("verification CAS artifact missing for result_ref: " + id);
                using (var verificationStream = File.OpenRead(verificationFile))
                {
                    var actualVerification = Convert.ToHexString(SHA256.HashData(verificationStream)).ToLowerInvariant();
                    if (!string.Equals(actualVerification, id, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidOperationException("verification CAS digest mismatch for result_ref: " + id);
                }
                return (kind, id);
            case "assertion":
                EnsureResultExists(connection, "math_assertion_v1", "assertion_id", kind, id);
                return (kind, id);
            case "passage":
                EnsureResultExists(connection, "sci_evidence_passage_v1", "passage_id", kind, id);
                return (kind, id);
            case "sci_work":
                EnsureResultExists(connection, "sci_work_v1", "work_id", kind, id);
                return (kind, id);
            case "lit_work":
                EnsureResultExists(connection, "publication_work", "work_id", kind, id);
                return (kind, id);
            case "run":
                EnsureResultExists(connection, "run_manifest", "id", kind, id);
                return (kind, id);
            case "decision":
                EnsureResultExists(connection, "decision", "id", kind, id);
                return (kind, id);
            case "formalization":
                EnsureResultExists(connection, "math_formalization_v1", "formalization_id", kind, id);
                return (kind, id);
            case "stance":
                EnsureResultExists(connection, "sci_stance_edge_v1", "stance_id", kind, id);
                return (kind, id);
            case "edge":
                EnsureResultExists(connection, "math_edge_v1", "edge_id", kind, id);
                return (kind, id);
            default:
                throw new InvalidOperationException("unsupported result_ref kind: " + kind);
        }
    }

    private static void EnsureResultExists(SqliteConnection connection, string table, string column, string kind, string id)
    {
        var exists = Scalar(connection, $"SELECT COUNT(*) FROM {table} WHERE {column}=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (Convert.ToInt64(exists) == 0)
            throw new InvalidOperationException(kind + " result_ref not found: " + id);
    }
}
