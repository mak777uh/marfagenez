using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] AssertionKindsV1 =
        { "definition", "theorem", "lemma", "proposition", "corollary", "conjecture", "hypothesis", "assumption", "observation", "bound", "axiom", "counterexample" };
    private static readonly string[] ProofLinksV1 =
        { "proves", "proves_under_assumptions", "formalizes", "weaker_case", "adjacent_model" };
    private static readonly string[] EvidenceKindsV1 = { "informal", "lean", "computational", "literature", "axiom" };
    private static readonly string[] ProofStatusesV1 = { "checked", "failed", "incomplete", "blocked", "unknown" };
    private static readonly string[] QuoteKindsV1 = { "verbatim", "ocr", "translation" };
    private static readonly string[] AccessLevelsV1 = { "metadata_only", "abstract_read", "fragment_read", "full_text_examined", "secondary_only" };
    private static readonly string[] StanceRelsV1 = { "supports", "refutes", "uses", "defines", "mentions" };

    private static int MathConceptCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: math concept add <concept-id> --label TEXT [--summary TEXT]");
        RequireRoleActor(connection, options, "mathematician");
        var id = args[1];
        var label = RequireNonEmptyText(options.GetValueOrDefault("label"), "--label");
        var summary = options.GetValueOrDefault("summary");
        using var transaction = BeginWrite(connection);
        var now = Now();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_concept_v1(concept_id,label,summary,lifecycle,created_at,updated_at) VALUES(@id,@label,@summary,'candidate',@now,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@label", label);
            cmd.Parameters.AddWithValue("@summary", (object?)summary ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_concept_v1", "concept_id", id);
        LogEvent(connection, "math.v1.concept.added", JsonSerializer.Serialize(new { id, label }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, concept_id = id, label });
        return 0;
    }

    private static int MathAssertionCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count > 0 && args[0] == "revise") return MathAssertionRevise(connection, args.Skip(1).ToList(), options);
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: math assertion add <assertion-id> --kind KIND --statement TEXT [--context JSON] [--concept CONCEPT] | math assertion revise <assertion-id> --statement TEXT [--context JSON]");
        RequireRoleActor(connection, options, "mathematician");
        var id = args[1];
        var kind = options.GetValueOrDefault("kind") ?? throw new ArgumentException("--kind is required");
        if (!AssertionKindsV1.Contains(kind)) throw new ArgumentException("invalid assertion kind");
        var statement = RequireNonEmptyText(options.GetValueOrDefault("statement"), "--statement");
        var contextJson = ValidateAssertionContextV1(connection, kind, options.GetValueOrDefault("context"));
        var concept = options.GetValueOrDefault("concept");
        if (concept is not null)
        {
            if (kind != "definition") throw new ArgumentException("--concept is only allowed with kind=definition");
            if (Scalar(connection, "SELECT COUNT(*) FROM math_concept_v1 WHERE concept_id=@id", cmd => cmd.Parameters.AddWithValue("@id", concept)) == 0)
                throw new ArgumentException("concept not found: " + concept);
        }
        using var transaction = BeginWrite(connection);
        var now = Now();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_assertion_v1(assertion_id,kind,statement,context_json,lifecycle,current_revision,created_at,updated_at) VALUES(@id,@kind,@statement,@context,'candidate',1,@now,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@statement", statement);
            cmd.Parameters.AddWithValue("@context", contextJson);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        var revisionId = id + "-r1";
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_assertion_revision_v1(revision_id,assertion_id,revision_no,statement,content_sha256,created_at) VALUES(@rid,@id,1,@statement,@sha,@now)";
            cmd.Parameters.AddWithValue("@rid", revisionId);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@statement", statement);
            cmd.Parameters.AddWithValue("@sha", AssertionSemanticHashV1(kind, statement, contextJson));
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        if (concept is not null)
        {
            using var def = connection.CreateCommand();
            def.Transaction = transaction;
            def.CommandText = "INSERT INTO math_definition_v1(assertion_id,concept_id) VALUES(@a,@c)";
            def.Parameters.AddWithValue("@a", id);
            def.Parameters.AddWithValue("@c", concept);
            def.ExecuteNonQuery();
            LogV1Row(connection, transaction, "math_definition_v1", "assertion_id", id, "concept_id", concept);
        }
        LogV1Row(connection, transaction, "math_assertion_v1", "assertion_id", id);
        LogV1Row(connection, transaction, "math_assertion_revision_v1", "revision_id", revisionId);
        LogEvent(connection, "math.v1.assertion.added", JsonSerializer.Serialize(new { id, kind, concept }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, assertion_id = id, kind, revision_id = revisionId, lifecycle = "candidate" });
        return 0;
    }

    private static int MathAssertionRevise(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: math assertion revise <assertion-id> --statement TEXT [--context JSON]");
        RequireRoleActor(connection, options, "mathematician");
        var id = args[0];
        var current = QuerySingle(connection, "SELECT kind,statement,context_json,current_revision FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (current is null) throw new ArgumentException("assertion not found: " + id);
        var kind = Convert.ToString(current[0])!;
        var statement = RequireNonEmptyText(options.GetValueOrDefault("statement"), "--statement");
        var contextJson = ValidateAssertionContextV1(connection, kind, options.GetValueOrDefault("context") ?? Convert.ToString(current[2]));
        var nextRevision = Convert.ToInt32(current[3]) + 1;
        var revisionId = id + "-r" + nextRevision;
        using var transaction = BeginWrite(connection);
        var now = Now();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "UPDATE math_assertion_v1 SET statement=@statement, context_json=@context, lifecycle='candidate', current_revision=@rev, updated_at=@now WHERE assertion_id=@id";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@statement", statement);
            cmd.Parameters.AddWithValue("@context", contextJson);
            cmd.Parameters.AddWithValue("@rev", nextRevision);
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_assertion_revision_v1(revision_id,assertion_id,revision_no,statement,content_sha256,created_at) VALUES(@rid,@id,@rev,@statement,@sha,@now)";
            cmd.Parameters.AddWithValue("@rid", revisionId);
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@rev", nextRevision);
            cmd.Parameters.AddWithValue("@statement", statement);
            cmd.Parameters.AddWithValue("@sha", AssertionSemanticHashV1(kind, statement, contextJson));
            cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_assertion_v1", "assertion_id", id);
        LogV1Row(connection, transaction, "math_assertion_revision_v1", "revision_id", revisionId);
        var activeAcceptances = QueryAll(connection, "SELECT acceptance_id FROM math_acceptance_v1 WHERE revoked_at IS NULL AND ((object_kind='assertion' AND object_id=@id) OR (object_kind='proof' AND object_id IN (SELECT proof_id FROM math_proof_v1 WHERE target_assertion_id=@id))) ORDER BY accepted_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (activeAcceptances.Count > 0)
        {
            using (var revoke = connection.CreateCommand())
            {
                revoke.Transaction = transaction;
                revoke.CommandText = "UPDATE math_acceptance_v1 SET revoked_at=@now WHERE revoked_at IS NULL AND ((object_kind='assertion' AND object_id=@id) OR (object_kind='proof' AND object_id IN (SELECT proof_id FROM math_proof_v1 WHERE target_assertion_id=@id)))";
                revoke.Parameters.AddWithValue("@id", id);
                revoke.Parameters.AddWithValue("@now", now);
                revoke.ExecuteNonQuery();
            }
            foreach (var acceptance in activeAcceptances)
                LogV1Row(connection, transaction, "math_acceptance_v1", "acceptance_id", Convert.ToString(acceptance[0])!);
            LogEvent(connection, "math.v1.acceptance.revoked", JsonSerializer.Serialize(new { object_kind = "assertion", object_id = id, revision_no = nextRevision, acceptance_ids = activeAcceptances.Select(a => Convert.ToString(a[0])).ToList() }), transaction);
        }
        MarkStancesStaleForTargetRevision(connection, transaction, id, "target_assertion_revised");
        LogEvent(connection, "math.v1.assertion.revised", JsonSerializer.Serialize(new { id, revision_id = revisionId, revision_no = nextRevision }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, assertion_id = id, revision_id = revisionId, revision_no = nextRevision, lifecycle = "candidate" });
        return 0;
    }

    private static int MathDefinitionCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 3 || args[0] is not ("add" or "link"))
            throw new ArgumentException("usage: math definition add <assertion-id> <concept-id>");
        RequireRoleActor(connection, options, "mathematician");
        var assertionId = args[1];
        var conceptId = args[2];
        var kind = QuerySingle(connection, "SELECT kind FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", assertionId));
        if (kind is null) throw new ArgumentException("assertion not found: " + assertionId);
        if (Convert.ToString(kind[0]) != "definition") throw new ArgumentException("definition link requires kind=definition");
        if (Scalar(connection, "SELECT COUNT(*) FROM math_concept_v1 WHERE concept_id=@id", cmd => cmd.Parameters.AddWithValue("@id", conceptId)) == 0)
            throw new ArgumentException("concept not found: " + conceptId);
        using var transaction = BeginWrite(connection);
        int inserted;
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT OR IGNORE INTO math_definition_v1(assertion_id,concept_id) VALUES(@a,@c)";
            cmd.Parameters.AddWithValue("@a", assertionId);
            cmd.Parameters.AddWithValue("@c", conceptId);
            inserted = cmd.ExecuteNonQuery();
        }
        if (inserted != 0)
        {
            LogV1Row(connection, transaction, "math_definition_v1", "assertion_id", assertionId, "concept_id", conceptId);
            LogEvent(connection, "math.v1.definition.linked", JsonSerializer.Serialize(new { assertion_id = assertionId, concept_id = conceptId }), transaction);
        }
        transaction.Commit();
        WriteJson(new { ok = true, assertion_id = assertionId, concept_id = conceptId, existing = inserted == 0 });
        return 0;
    }

    private static int MathProofCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 2 && args[0] == "verify") return MathProofVerifyCommand(connection, args, options);
        if (args.Count == 2 && args[0] == "replay-artifact") return MathArtifactReplayCommand(connection, args[1], options);
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: math proof add <proof-id> --target ASSERTION --kind lean --status checked --toolchain TEXT --source-sha SHA --command TEXT --axioms a,b [--proof-link proves] [--result-json JSON]");
        RequireRoleActor(connection, options, "mathematician");
        var id = args[1];
        var target = options.GetValueOrDefault("target") ?? throw new ArgumentException("--target is required");
        var targetRow = QuerySingle(connection, "SELECT a.current_revision,r.content_sha256 FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", target));
        if (targetRow is null) throw new ArgumentException("target assertion not found: " + target);
        var targetRevision = Convert.ToInt32(targetRow[0]);
        var targetContentHash = Convert.ToString(targetRow[1]) ?? throw new InvalidOperationException("target assertion has no current revision hash");
        var link = options.GetValueOrDefault("proof-link") ?? "proves";
        if (!ProofLinksV1.Contains(link)) throw new ArgumentException("invalid proof-link");
        var kind = options.GetValueOrDefault("kind") ?? "lean";
        if (!EvidenceKindsV1.Contains(kind)) throw new ArgumentException("invalid proof kind");
        var status = options.GetValueOrDefault("status") ?? "unknown";
        if (!ProofStatusesV1.Contains(status)) throw new ArgumentException("invalid proof status");
        if (status == "checked") throw new ArgumentException("--status checked is not allowed at add time; only `math proof verify` may set checked after real Lean verification");
        var toolchain = options.GetValueOrDefault("toolchain");
        var sourceSha = options.GetValueOrDefault("source-sha");
        var command = options.GetValueOrDefault("command");
        var axiomsRaw = options.GetValueOrDefault("axioms") ?? "";
        var axioms = axiomsRaw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var mathlibRev = options.GetValueOrDefault("mathlib-rev");
        var manifestSha = options.GetValueOrDefault("manifest-sha");
        var checkerKind = options.GetValueOrDefault("checker-kind");
        var checkerVersion = options.GetValueOrDefault("checker-version");
        var waiverJson = options.GetValueOrDefault("axiom-waiver") ?? "null";
        var nonVacuityJson = options.GetValueOrDefault("non-vacuity") ?? "null";
        var coreOnly = IsTruthyOption(options, "core-only");
        if (kind == "lean")
        {
            if (string.IsNullOrWhiteSpace(toolchain) || string.IsNullOrWhiteSpace(sourceSha) || string.IsNullOrWhiteSpace(command))
                throw new ArgumentException("lean proof requires --toolchain, --source-sha and --command");
            if (axiomsRaw.Length > 0 && axioms.Any(string.IsNullOrWhiteSpace))
                throw new ArgumentException("--axioms must not contain empty entries");
            if (string.IsNullOrWhiteSpace(mathlibRev) && !coreOnly)
                throw new ArgumentException("lean proof requires --mathlib-rev (or explicit --core-only for a core Lean project)");
            if (!string.IsNullOrWhiteSpace(mathlibRev) && coreOnly)
                throw new ArgumentException("--core-only cannot be combined with --mathlib-rev");
            if (!IsSha256Hex(sourceSha)) throw new ArgumentException("--source-sha must be a 64-character SHA-256 hex digest");
            if (!string.IsNullOrWhiteSpace(mathlibRev) && !IsSha256Hex(manifestSha))
                throw new ArgumentException("--manifest-sha must be a 64-character SHA-256 hex digest when using Mathlib");
            if (!IsNonVacuousJson(nonVacuityJson)) throw new ArgumentException("--non-vacuity must be a JSON object with a non-empty witness or example field");
            if (!WaiverAcceptable(waiverJson)) throw new ArgumentException("--axiom-waiver must be null or an object with non-empty actor, rationale and scope");
        }
        var resultJson = options.GetValueOrDefault("result-json") ?? "{}";
        EnsureJson(resultJson, "--result-json");
        EnsureJson(waiverJson, "--axiom-waiver");
        EnsureJson(nonVacuityJson, "--non-vacuity");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_proof_v1(proof_id,target_assertion_id,proof_link,evidence_kind,status,toolchain,source_sha256,command,axioms_json,result_json,created_at,mathlib_rev,toolchain_manifest_sha256,checker_kind,checker_version,axiom_waiver_json,non_vacuity_json,target_revision_no,target_content_sha256,core_only,created_by) VALUES(@id,@target,@link,@kind,@status,@tool,@sha,@cmd,@ax,@result,@now,@mathlib,@manifest,@ckind,@cver,@waiver,@nonvac,@trev,@thash,@core,@created_by)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@target", target);
            cmd.Parameters.AddWithValue("@link", link);
            cmd.Parameters.AddWithValue("@kind", kind);
            cmd.Parameters.AddWithValue("@status", status);
            cmd.Parameters.AddWithValue("@tool", (object?)toolchain ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@sha", (object?)sourceSha ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@cmd", (object?)command ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@ax", JsonSerializer.Serialize(axioms));
            cmd.Parameters.AddWithValue("@result", resultJson);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@mathlib", (object?)mathlibRev ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@manifest", (object?)manifestSha ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@ckind", (object?)checkerKind ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@cver", (object?)checkerVersion ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@waiver", waiverJson);
            cmd.Parameters.AddWithValue("@nonvac", nonVacuityJson);
            cmd.Parameters.AddWithValue("@trev", targetRevision);
            cmd.Parameters.AddWithValue("@thash", targetContentHash);
            cmd.Parameters.AddWithValue("@core", coreOnly ? 1 : 0);
            cmd.Parameters.AddWithValue("@created_by", (object?)CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "math_proof_v1", "proof_id", id);
        LogEvent(connection, "math.v1.proof.added", JsonSerializer.Serialize(new { id, target, kind, status, toolchain }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, proof_id = id, target_assertion_id = target, status, evidence_kind = kind, toolchain });
        return 0;
    }

    private static void RequireMainCabinetForAcceptance(SqliteConnection connection, Dictionary<string, string> options)
    {
        if (!options.TryGetValue("cabinet", out var cabinet) || string.IsNullOrWhiteSpace(cabinet))
            throw new InvalidOperationException("math acceptance requires an explicit --cabinet with role main; --system/MZF_ACTOR bypass is not allowed");
        var row = QuerySingle(connection, "SELECT role_profile FROM cabinet WHERE id=@id", cmd => cmd.Parameters.AddWithValue("@id", cabinet));
        if (row is null) throw new ArgumentException("actor cabinet not found: " + cabinet);
        if (!string.Equals(Convert.ToString(row[0]), "main", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("math acceptance requires a main-role cabinet");
    }

    private static int MathV1Accept(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2) throw new ArgumentException("usage: math accept <concept|assertion|proof> <object-id> --rationale TEXT [--evidence-refs a,b]");
        RequireMainCabinetForAcceptance(connection, options);
        var objectKind = args[0].ToLowerInvariant();
        var objectId = args[1];
        if (objectKind is not ("concept" or "assertion" or "proof")) throw new ArgumentException("object kind must be concept|assertion|proof");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var exists = objectKind switch
        {
            "concept" => Scalar(connection, "SELECT COUNT(*) FROM math_concept_v1 WHERE concept_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId)),
            "assertion" => Scalar(connection, "SELECT COUNT(*) FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId)),
            _ => Scalar(connection, "SELECT COUNT(*) FROM math_proof_v1 WHERE proof_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId))
        };
        if (exists == 0) throw new ArgumentException(objectKind + " not found: " + objectId);
        var activeDuplicate = Scalar(connection, "SELECT COUNT(*) FROM math_acceptance_v1 WHERE object_kind=@kind AND object_id=@id AND revoked_at IS NULL",
            cmd => { cmd.Parameters.AddWithValue("@kind", objectKind); cmd.Parameters.AddWithValue("@id", objectId); });
        if (Convert.ToInt64(activeDuplicate) != 0)
            throw new InvalidOperationException("object already has an active acceptance; revoke it before re-accepting: " + objectKind + ":" + objectId);
        int? acceptedRevision = null;
        string? acceptedContentHash = null;
        string? acceptanceVerificationSha = null;
        if (objectKind == "assertion")
        {
            var assertionCurrent = QuerySingle(connection, "SELECT a.kind,a.current_revision,r.content_sha256,a.context_json FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId)) ?? throw new InvalidOperationException("assertion has no current revision");
            var kind = Convert.ToString(assertionCurrent[0]);
            acceptedRevision = Convert.ToInt32(assertionCurrent[1]);
            acceptedContentHash = Convert.ToString(assertionCurrent[2]);
            if (kind is "conjecture" or "hypothesis" or "observation")
                throw new InvalidOperationException(kind + " cannot be admitted as proved scientific truth; keep it as a candidate/open record");
            if (kind == "definition")
            {
                ValidateAssertionContextV1(connection, kind!, Convert.ToString(assertionCurrent[3]));
                if (Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM math_definition_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId))) == 0)
                    throw new InvalidOperationException("definition acceptance requires a linked Concept in math_definition_v1");
            }
            else if (kind is "axiom" or "assumption")
            {
                ValidateAssertionContextV1(connection, kind!, Convert.ToString(assertionCurrent[3]));
            }
            else
            {
                var proofRows = QueryAll(connection, "SELECT proof_link,evidence_kind,status,toolchain,source_sha256,command,mathlib_rev,toolchain_manifest_sha256,axioms_json,axiom_waiver_json,non_vacuity_json,core_only,target_revision_no,target_content_sha256,proof_id FROM math_proof_v1 WHERE target_assertion_id=@id AND status='checked' AND proof_link IN ('proves','proves_under_assumptions')", cmd => cmd.Parameters.AddWithValue("@id", objectId));
                var verifiedProof = proofRows.FirstOrDefault(row =>
                {
                    if (!IsStrictCheckedProof(connection, Convert.ToString(row[14])!, row)) return false;
                    if (row[12] is DBNull || Convert.ToInt32(row[12]) != acceptedRevision) return false;
                    if (!string.Equals(row[13] is DBNull ? null : Convert.ToString(row[13]), acceptedContentHash, StringComparison.Ordinal)) return false;
                    var verificationSha = FindVerificationArtifact(connection, Convert.ToString(row[14])!, acceptedRevision, acceptedContentHash);
                    if (verificationSha is null) return false;
                    var verifiedMeta = QuerySingle(connection, "SELECT module,declaration FROM math_verification_v1 WHERE artifact_sha256=@sha", cmd => cmd.Parameters.AddWithValue("@sha", verificationSha));
                    if (verifiedMeta is null) return false;
                    var proofLink = Convert.ToString(row[0]);
                    var mappingKind = proofLink == "proves" ? "proves" : "proves_under_assumptions";
                    var formalizationCount = Scalar(connection, "SELECT COUNT(*) FROM math_formalization_v1 WHERE assertion_id=@id AND assertion_revision=@rev AND assertion_content_sha256=@hash AND module=@module AND declaration=@decl AND mapping_kind=@mapping AND review_status='approved'", cmd =>
                    {
                        cmd.Parameters.AddWithValue("@id", objectId);
                        cmd.Parameters.AddWithValue("@rev", acceptedRevision!);
                        cmd.Parameters.AddWithValue("@hash", acceptedContentHash!);
                        cmd.Parameters.AddWithValue("@module", Convert.ToString(verifiedMeta[0])!);
                        cmd.Parameters.AddWithValue("@decl", Convert.ToString(verifiedMeta[1])!);
                        cmd.Parameters.AddWithValue("@mapping", mappingKind);
                    });
                    if (Convert.ToInt64(formalizationCount) == 0) return false;
                    acceptanceVerificationSha = verificationSha;
                    return true;
                });
                if (verifiedProof is null)
                    throw new InvalidOperationException("assertion acceptance requires a kernel-verified ProofRecord + approved compatible FormalizationRecord for this exact revision");
                if (kind == "counterexample" &&
                    Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM math_edge_v1 WHERE src_id=@id AND rel='refutes' AND status='accepted'", cmd => cmd.Parameters.AddWithValue("@id", objectId))) == 0)
                    throw new InvalidOperationException("counterexample acceptance requires an accepted math_edge_v1 refutes edge");
            }
        }
        if (objectKind == "proof")
        {
            var proofRow = QuerySingle(connection, "SELECT proof_link,evidence_kind,status,toolchain,source_sha256,command,mathlib_rev,toolchain_manifest_sha256,axioms_json,axiom_waiver_json,non_vacuity_json,core_only,target_revision_no,target_content_sha256 FROM math_proof_v1 WHERE proof_id=@id", cmd => cmd.Parameters.AddWithValue("@id", objectId)) ?? throw new ArgumentException("proof not found: " + objectId);
            if (!string.Equals(Convert.ToString(proofRow[2]), "checked", StringComparison.Ordinal) || !IsStrictCheckedProof(connection, objectId, proofRow))
                throw new InvalidOperationException("only strict version-aware checked Lean proof records can be accepted");
            acceptedRevision = proofRow[12] is DBNull ? null : Convert.ToInt32(proofRow[12]);
            acceptedContentHash = proofRow[13] is DBNull ? null : Convert.ToString(proofRow[13]);
            acceptanceVerificationSha = FindVerificationArtifact(connection, objectId, acceptedRevision, acceptedContentHash)
                ?? throw new InvalidOperationException("proof acceptance requires a kernel-verified VerificationArtifact for this proof (run: math proof verify)");
        }
        var evidence = (options.GetValueOrDefault("evidence-refs") ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var scopeJson = options.GetValueOrDefault("scope") ?? "{}";
        EnsureJson(scopeJson, "--scope");
        var id = "acc-" + Guid.NewGuid().ToString("N")[..12];
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO math_acceptance_v1(acceptance_id,object_kind,object_id,actor,rationale,evidence_refs_json,scope_json,accepted_at,revision_no,content_sha256,verification_sha256) VALUES(@id,@kind,@obj,@actor,@rationale,@ev,@scope,@now,@rev,@hash,@verification)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@kind", objectKind);
            cmd.Parameters.AddWithValue("@obj", objectId);
            cmd.Parameters.AddWithValue("@actor", CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.Parameters.AddWithValue("@rationale", rationale);
            cmd.Parameters.AddWithValue("@ev", JsonSerializer.Serialize(evidence));
            cmd.Parameters.AddWithValue("@scope", scopeJson);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@rev", (object?)acceptedRevision ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@hash", (object?)acceptedContentHash ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@verification", (object?)acceptanceVerificationSha ?? DBNull.Value);
            cmd.ExecuteNonQuery();
        }
        if (objectKind == "concept")
        {
            V1Exec(connection, transaction, "UPDATE math_concept_v1 SET lifecycle='active', updated_at=@now WHERE concept_id=@id", cmd => { cmd.Parameters.AddWithValue("@id", objectId); cmd.Parameters.AddWithValue("@now", Now()); });
            LogV1Row(connection, transaction, "math_concept_v1", "concept_id", objectId);
        }
        else if (objectKind == "assertion")
        {
            V1Exec(connection, transaction, "UPDATE math_assertion_v1 SET lifecycle='active', updated_at=@now WHERE assertion_id=@id", cmd => { cmd.Parameters.AddWithValue("@id", objectId); cmd.Parameters.AddWithValue("@now", Now()); });
            LogV1Row(connection, transaction, "math_assertion_v1", "assertion_id", objectId);
        }
        LogV1Row(connection, transaction, "math_acceptance_v1", "acceptance_id", id);
        LogEvent(connection, "math.v1.acceptance.added", JsonSerializer.Serialize(new { id, object_kind = objectKind, object_id = objectId, actor = CurrentActorId ?? CurrentActorKind }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, acceptance_id = id, object_kind = objectKind, object_id = objectId, actor = CurrentActorId ?? CurrentActorKind });
        return 0;
    }

    private static int MathV1Query(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0 || args[0] == "list")
        {
            var concepts = QueryAll(connection, "SELECT concept_id,label,summary,lifecycle FROM math_concept_v1 ORDER BY created_at", null);
            var assertions = QueryAll(connection, "SELECT assertion_id,kind,statement,lifecycle FROM math_assertion_v1 ORDER BY created_at", null);
            var proofs = QueryAll(connection, "SELECT proof_id,target_assertion_id,proof_link,evidence_kind,status,toolchain FROM math_proof_v1 ORDER BY created_at", null);
            var acceptances = QueryAll(connection, "SELECT acceptance_id,object_kind,object_id,actor FROM math_acceptance_v1 ORDER BY accepted_at", null);
            WriteJson(new { concepts = concepts.Select(r => new { concept_id = r[0], label = r[1], summary = r[2], lifecycle = r[3] }).ToList(), assertions = assertions.Select(r => new { assertion_id = r[0], kind = r[1], statement = r[2], lifecycle = r[3] }).ToList(), proofs = proofs.Select(r => new { proof_id = r[0], target_assertion_id = r[1], proof_link = r[2], evidence_kind = r[3], status = r[4], toolchain = r[5] }).ToList(), acceptances = acceptances.Select(r => new { acceptance_id = r[0], object_kind = r[1], object_id = r[2], actor = r[3] }).ToList() });
            return 0;
        }
        if (args[0] == "show" && args.Count == 2)
        {
            var id = args[1];
            var concept = QuerySingle(connection, "SELECT concept_id,label,summary,lifecycle FROM math_concept_v1 WHERE concept_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
            var assertion = QuerySingle(connection, "SELECT assertion_id,kind,statement,context_json,lifecycle,current_revision FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
            var revisions = QueryAll(connection, "SELECT revision_id,revision_no,statement,content_sha256,created_at FROM math_assertion_revision_v1 WHERE assertion_id=@id ORDER BY revision_no", cmd => cmd.Parameters.AddWithValue("@id", id));
            var definitions = QueryAll(connection, "SELECT concept_id FROM math_definition_v1 WHERE assertion_id=@id ORDER BY concept_id", cmd => cmd.Parameters.AddWithValue("@id", id));
            var proofs = QueryAll(connection, "SELECT proof_id,target_assertion_id,proof_link,evidence_kind,status,toolchain,axioms_json,mathlib_rev,checker_kind,axiom_waiver_json,target_revision_no,target_content_sha256,core_only FROM math_proof_v1 WHERE target_assertion_id=@id OR proof_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
            var verifications = QueryAll(connection, "SELECT artifact_sha256,proof_id,target_revision_no,target_content_sha256,module,declaration,source_sha256,manifest_sha256,toolchain,core_only,axioms_json,exit_code,recheck_exit_code,verified_at FROM math_verification_v1 WHERE proof_id IN (SELECT proof_id FROM math_proof_v1 WHERE target_assertion_id=@id) OR proof_id=@id ORDER BY verified_at", cmd => cmd.Parameters.AddWithValue("@id", id));
            var acceptances = QueryAll(connection, "SELECT acceptance_id,object_kind,object_id,actor,rationale,accepted_at,revision_no,content_sha256,revoked_at,verification_sha256 FROM math_acceptance_v1 WHERE object_id=@id ORDER BY accepted_at", cmd => cmd.Parameters.AddWithValue("@id", id));
            WriteJson(new { concept = concept is null ? null : new { concept_id = concept[0], label = concept[1], summary = concept[2], lifecycle = concept[3] }, assertion = assertion is null ? null : new { assertion_id = assertion[0], kind = assertion[1], statement = assertion[2], context_json = assertion[3], lifecycle = assertion[4], current_revision = assertion[5] }, definitions = definitions.Select(r => new { concept_id = r[0] }).ToList(), revisions = revisions.Select(r => new { revision_id = r[0], revision_no = r[1], statement = r[2], content_sha256 = r[3], created_at = r[4] }).ToList(), proofs = proofs.Select(r => new { proof_id = r[0], target_assertion_id = r[1], proof_link = r[2], evidence_kind = r[3], status = r[4], toolchain = r[5], axioms_json = r[6], mathlib_rev = r[7], checker_kind = r[8], axiom_waiver_json = r[9], target_revision_no = r[10], target_content_sha256 = r[11], core_only = r[12] }).ToList(), verifications = verifications.Select(r => new { artifact_sha256 = r[0], proof_id = r[1], target_revision_no = r[2], target_content_sha256 = r[3], module = r[4], declaration = r[5], source_sha256 = r[6], manifest_sha256 = r[7], toolchain = r[8], core_only = r[9], axioms_json = r[10], exit_code = r[11], recheck_exit_code = r[12], verified_at = r[13] }).ToList(), acceptances = acceptances.Select(r => new { acceptance_id = r[0], object_kind = r[1], object_id = r[2], actor = r[3], rationale = r[4], accepted_at = r[5], revision_no = r[6], content_sha256 = r[7], revoked_at = r[8], verification_sha256 = r[9] }).ToList() });
            return 0;
        }
        return Unknown("math v1");
    }

    private static int SciCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) return Unknown("sci");
        return args[0].ToLowerInvariant() switch
        {
            "work" => SciWorkCommand(connection, args.Skip(1).ToList(), options),
            "version" => SciVersionCommand(connection, args.Skip(1).ToList(), options),
            "snapshot" => SciSnapshotCommand(connection, args.Skip(1).ToList(), options),
            "passage" => SciPassageCommand(connection, args.Skip(1).ToList(), options),
            "rights" => SciRightsCommand(connection, args.Skip(1).ToList(), options),
            "stance" => SciStanceCommand(connection, args.Skip(1).ToList(), options),
            "citation" => SciCitationCommand(connection, args.Skip(1).ToList(), options),
            "provider" => SciProviderCommand(connection, args.Skip(1).ToList(), options),
            "freshness" => SciFreshnessCommand(connection, args.Skip(1).ToList(), options),
            "list" => SciList(connection, options),
            "show" => SciShow(connection, args.Skip(1).ToList()),
            _ => Unknown("sci " + args[0])
        };
    }

    private static int SciWorkCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count > 0 && args[0] == "notice")
        {
            if (args.Count != 3 || args[1] != "add")
                throw new ArgumentException("usage: sci work notice add <notice-id> --work WORK [--version VER] --kind retraction|erratum|correction|withdrawal --source-ref REF --rationale TEXT");
            return SciWorkNoticeCommand(connection, args[2], options);
        }
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci work add <work-id> --title TEXT [--type paper] [--year N] [--locator TEXT] [--duplicate-of WORK] [--payload JSON]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var title = RequireNonEmptyText(options.GetValueOrDefault("title"), "--title");
        var type = options.GetValueOrDefault("type");
        int? year = options.TryGetValue("year", out var y) && int.TryParse(y, out var n) ? n : null;
        var payload = options.GetValueOrDefault("payload") ?? "{}";
        EnsureJson(payload, "--payload");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_work_v1(work_id,title,type,year,canonical_locator,duplicate_of,lifecycle,payload_json,created_at,updated_at) VALUES(@id,@title,@type,@year,@loc,@dup,'candidate',@payload,@now,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@title", title);
            cmd.Parameters.AddWithValue("@type", (object?)type ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@year", (object?)year ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@loc", (object?)options.GetValueOrDefault("locator") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@dup", (object?)options.GetValueOrDefault("duplicate-of") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@payload", payload);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_work_v1", "work_id", id);
        LogEvent(connection, "sci.work.added", JsonSerializer.Serialize(new { id, title }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, work_id = id, title, lifecycle = "candidate" });
        return 0;
    }

    private static int SciVersionCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci version add <version-id> --work WORK [--doi DOI] [--arxiv ID] [--openalex W...] [--license TEXT] [--url URL] [--payload JSON]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var work = options.GetValueOrDefault("work") ?? throw new ArgumentException("--work is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM sci_work_v1 WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", work)) == 0)
            throw new ArgumentException("work not found: " + work);
        var payload = options.GetValueOrDefault("payload") ?? "{}";
        EnsureJson(payload, "--payload");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_work_version_v1(version_id,work_id,doi,arxiv,arxiv_version,pmid,pmcid,openalex_work_id,date,version_label,license,url,content_sha256,payload_json,created_at) VALUES(@id,@work,@doi,@arxiv,@arv,@pmid,@pmcid,@oa,@date,@label,@lic,@url,@sha,@payload,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@work", work);
            cmd.Parameters.AddWithValue("@doi", (object?)options.GetValueOrDefault("doi") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@arxiv", (object?)options.GetValueOrDefault("arxiv") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@arv", (object?)options.GetValueOrDefault("arxiv-version") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@pmid", (object?)options.GetValueOrDefault("pmid") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@pmcid", (object?)options.GetValueOrDefault("pmcid") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@oa", (object?)options.GetValueOrDefault("openalex") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@date", (object?)options.GetValueOrDefault("date") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@label", (object?)options.GetValueOrDefault("label") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@lic", (object?)options.GetValueOrDefault("license") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@url", (object?)options.GetValueOrDefault("url") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@sha", (object?)options.GetValueOrDefault("content-sha") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@payload", payload);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_work_version_v1", "version_id", id);
        LogEvent(connection, "sci.version.added", JsonSerializer.Serialize(new { id, work, openalex = options.GetValueOrDefault("openalex") }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, version_id = id, work_id = work, openalex_work_id = options.GetValueOrDefault("openalex") });
        return 0;
    }

    private static int SciSnapshotCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci snapshot add <snapshot-id> --provider PROVIDER --retrieved-at ISO [--http-status N] [--endpoint URL] [--query TEXT] [--raw-sha SHA] [--artifact-ref REF] [--payload JSON]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var provider = options.GetValueOrDefault("provider") ?? throw new ArgumentException("--provider is required");
        var retrieved = options.GetValueOrDefault("retrieved-at") ?? throw new ArgumentException("--retrieved-at is required");
        int? status = options.TryGetValue("http-status", out var s) && int.TryParse(s, out var n) ? n : null;
        var payload = options.GetValueOrDefault("payload") ?? "{}";
        EnsureJson(payload, "--payload");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_provider_snapshot_v1(snapshot_id,provider,endpoint,query,retrieved_at,http_status,raw_sha256,artifact_ref,payload_json) VALUES(@id,@provider,@endpoint,@query,@retrieved,@status,@raw,@artifact,@payload)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@provider", provider);
            cmd.Parameters.AddWithValue("@endpoint", (object?)options.GetValueOrDefault("endpoint") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@query", (object?)options.GetValueOrDefault("query") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@retrieved", retrieved);
            cmd.Parameters.AddWithValue("@status", (object?)status ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@raw", (object?)options.GetValueOrDefault("raw-sha") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@artifact", (object?)options.GetValueOrDefault("artifact-ref") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@payload", payload);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_provider_snapshot_v1", "snapshot_id", id);
        LogEvent(connection, "sci.snapshot.added", JsonSerializer.Serialize(new { id, provider, retrieved_at = retrieved }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, snapshot_id = id, provider, http_status = status });
        return 0;
    }

    private static int SciPassageCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 2 && args[0] == "verify") return SciPassageVerify(connection, args[1], options);
        if (args.Count == 2 && args[0] == "review") return SciPassageReview(connection, args[1], options);
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci passage add <passage-id> --work WORK --version VERSION --snapshot SNAP --locator-json JSON --quote-original TEXT [--quote-norm TEXT] [--quote-kind verbatim] [--access-level fragment_read] [--source-sha SHA]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var work = options.GetValueOrDefault("work") ?? throw new ArgumentException("--work is required");
        var version = options.GetValueOrDefault("version") ?? throw new ArgumentException("--version is required");
        var versionWork = QuerySingle(connection, "SELECT work_id FROM sci_work_version_v1 WHERE version_id=@id", cmd => cmd.Parameters.AddWithValue("@id", version));
        if (versionWork is null) throw new ArgumentException("version not found: " + version);
        if (!string.Equals(Convert.ToString(versionWork[0]), work, StringComparison.Ordinal)) throw new ArgumentException("version does not belong to work");
        var snapshot = options.GetValueOrDefault("snapshot") ?? throw new ArgumentException("--snapshot is required for V1 evidence passages");
        if (Scalar(connection, "SELECT COUNT(*) FROM sci_provider_snapshot_v1 WHERE snapshot_id=@id", cmd => cmd.Parameters.AddWithValue("@id", snapshot)) == 0)
            throw new ArgumentException("snapshot not found: " + snapshot);
        var locator = options.GetValueOrDefault("locator-json") ?? throw new ArgumentException("--locator-json is required");
        EnsureNonEmptyJsonContainer(locator, "--locator-json");
        var quoteOriginal = RequireNonEmptyText(options.GetValueOrDefault("quote-original"), "--quote-original");
        var quoteNorm = RequireNonEmptyText(options.GetValueOrDefault("quote-norm") ?? quoteOriginal, "--quote-norm");
        var quoteKind = options.GetValueOrDefault("quote-kind") ?? "verbatim";
        if (!QuoteKindsV1.Contains(quoteKind)) throw new ArgumentException("invalid quote-kind");
        var sourceSha = options.GetValueOrDefault("source-sha");
        if (!string.IsNullOrWhiteSpace(sourceSha) && !IsSha256Hex(sourceSha)) throw new ArgumentException("--source-sha must be a 64-hex SHA-256 digest");
        var access = options.GetValueOrDefault("access-level") ?? "fragment_read";
        if (!AccessLevelsV1.Contains(access)) throw new ArgumentException("invalid access-level");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_evidence_passage_v1(passage_id,work_id,work_version_id,snapshot_id,locator_json,quote_original,quote_norm,quote_sha256,source_sha256,quote_kind,access_level,review_status,created_at,created_by) VALUES(@id,@work,@version,@snap,@locator,@orig,@norm,@qsha,@ssha,@qkind,@access,'candidate',@now,@by)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@work", work);
            cmd.Parameters.AddWithValue("@version", version);
            cmd.Parameters.AddWithValue("@snap", (object?)snapshot ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@locator", locator);
            cmd.Parameters.AddWithValue("@orig", quoteOriginal);
            cmd.Parameters.AddWithValue("@norm", quoteNorm);
            cmd.Parameters.AddWithValue("@qsha", Sha256(quoteNorm));
            cmd.Parameters.AddWithValue("@ssha", (object?)sourceSha ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@qkind", quoteKind);
            cmd.Parameters.AddWithValue("@access", access);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@by", CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_evidence_passage_v1", "passage_id", id);
        LogEvent(connection, "sci.passage.added", JsonSerializer.Serialize(new { id, work, version }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, passage_id = id, work_id = work, work_version_id = version, review_status = "candidate" });
        return 0;
    }

    private static int SciPassageVerify(SqliteConnection connection, string passageId, Dictionary<string, string> options)
    {
        RequireRoleActor(connection, options, "literature");
        var recordRequested = IsTruthyOption(options, "record");
        var row = QuerySingle(connection, "SELECT quote_norm,quote_original,quote_sha256,locator_json,quote_kind,access_level,review_status,work_version_id FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passageId));
        if (row is null) throw new ArgumentException("passage not found: " + passageId);
        var quoteNorm = Convert.ToString(row[0]) ?? "";
        var quoteOriginal = Convert.ToString(row[1]) ?? "";
        var storedHash = Convert.ToString(row[2]);
        var locator = Convert.ToString(row[3]) ?? "";
        var hashOk = string.Equals(storedHash, Sha256(quoteNorm), StringComparison.Ordinal);
        var locatorOk = false;
        try
        {
            using var doc = JsonDocument.Parse(locator);
            var root = doc.RootElement;
            locatorOk = root.ValueKind == JsonValueKind.Object && root.EnumerateObject().Any() ||
                root.ValueKind == JsonValueKind.Array && root.GetArrayLength() > 0;
        }
        catch (JsonException) { }
        var quotePresent = !string.IsNullOrWhiteSpace(quoteNorm) || !string.IsNullOrWhiteSpace(quoteOriginal);
        bool? sourceTextMatch = null;
        var locatorVerified = false;
        string? rightsId = null;
        string? actualSourceSha = null;
        string? recordedVerificationId = null;
        if (options.TryGetValue("source-file", out var sourceFile))
        {
            rightsId = options.GetValueOrDefault("rights-record") ?? throw new ArgumentException("--source-file requires --rights-record ID");
            var rights = QuerySingle(connection, "SELECT content_type,expires_at,work_version_id,document_sha256 FROM sci_rights_record_v1 WHERE rights_id=@id", cmd => cmd.Parameters.AddWithValue("@id", rightsId))
                ?? throw new ArgumentException("rights record not found: " + rightsId);
            var contentType = Convert.ToString(rights[0]);
            if (contentType is not ("full_text" or "pdf")) throw new InvalidOperationException("source-file verification requires a full_text or pdf rights record");
            if (!RightsCurrent(connection, rightsId, DateTimeOffset.UtcNow))
                throw new InvalidOperationException("rights record is expired, revoked, or malformed: " + rightsId);
            var path = Path.GetFullPath(sourceFile);
            if (!File.Exists(path)) throw new FileNotFoundException("source text file not found", path);
            actualSourceSha = Sha256FileStreamed(path);
            var text = File.ReadAllText(path);
            var quoteKind = Convert.ToString(row[4]) ?? "verbatim";
            var comparison = quoteKind == "verbatim" ? StringComparison.Ordinal : StringComparison.OrdinalIgnoreCase;
            sourceTextMatch = text.Contains(quoteNorm, comparison) || text.Contains(quoteOriginal, comparison);
            EvaluatePassageLocator(text, quoteOriginal, quoteNorm, locator, quoteKind, out locatorVerified);
            if (recordRequested)
            {
                if (quoteKind == "translation") throw new InvalidOperationException("translation quote_kind cannot be recorded as verbatim locator-verified");
                var rightsVersion = rights[2] is DBNull ? null : Convert.ToString(rights[2]);
                var rightsDocumentSha = rights[3] is DBNull ? null : Convert.ToString(rights[3]);
                if (!string.Equals(rightsVersion, Convert.ToString(row[7]), StringComparison.Ordinal))
                    throw new InvalidOperationException("recorded verification requires rights record bound to the passage work_version_id");
                if (string.IsNullOrWhiteSpace(rightsDocumentSha) || !string.Equals(rightsDocumentSha, actualSourceSha, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("recorded verification requires rights record document_sha256 equal to the source file SHA-256");
                if (!hashOk || !locatorOk || !quotePresent || sourceTextMatch != true || !locatorVerified)
                    throw new InvalidOperationException("recorded verification requires quote hash, non-empty locator, source quote match and semantic locator match (line or char_start/char_end)");
            }
        }
        else if (recordRequested)
        {
            throw new ArgumentException("--record requires --source-file and --rights-record");
        }
        var verified = hashOk && locatorOk && quotePresent && (sourceTextMatch is null || sourceTextMatch.Value);
        if (recordRequested)
        {
            recordedVerificationId = "pv-" + Guid.NewGuid().ToString("N")[..12];
            using var recordTx = BeginWrite(connection);
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = recordTx;
                cmd.CommandText = "INSERT INTO sci_passage_verification_v1(verification_id,passage_id,work_version_id,quote_sha256,source_sha256,rights_id,locator_json,quote_match,locator_verified,verified_at,verifier,details_json) VALUES(@id,@passage,@version,@quote,@source,@rights,@locator,1,1,@now,@verifier,@details)";
                cmd.Parameters.AddWithValue("@id", recordedVerificationId);
                cmd.Parameters.AddWithValue("@passage", passageId);
                cmd.Parameters.AddWithValue("@version", Convert.ToString(row[7])!);
                cmd.Parameters.AddWithValue("@quote", Convert.ToString(row[2])!);
                cmd.Parameters.AddWithValue("@source", actualSourceSha!);
                cmd.Parameters.AddWithValue("@rights", rightsId!);
                cmd.Parameters.AddWithValue("@locator", locator);
                cmd.Parameters.AddWithValue("@now", Now());
                cmd.Parameters.AddWithValue("@verifier", CurrentActorId ?? CurrentActorKind ?? "unknown");
                cmd.Parameters.AddWithValue("@details", JsonSerializer.Serialize(new { locator_verified = true, quote_match = true, source_text_match = true, quote_kind = Convert.ToString(row[4]) ?? "verbatim", normalization = "lf-nfc" }));
                cmd.ExecuteNonQuery();
            }
            LogV1Row(connection, recordTx, "sci_passage_verification_v1", "verification_id", recordedVerificationId);
            LogEvent(connection, "sci.passage.verified", JsonSerializer.Serialize(new { verification_id = recordedVerificationId, passage_id = passageId, work_version_id = Convert.ToString(row[7]), source_sha256 = actualSourceSha, rights_id = rightsId }), recordTx);
            recordTx.Commit();
        }
        WriteJson(new
        {
            ok = verified,
            passage_id = passageId,
            quote_hash_ok = hashOk,
            locator_present = locatorOk,
            quote_present = quotePresent,
            quote_kind = row[4],
            access_level = row[5],
            review_status = row[6],
            source_text_match = sourceTextMatch,
            locator_verified = locatorVerified,
            verification_id = recordedVerificationId,
            note = sourceTextMatch is null
                ? "structural_check only (quote hash + locator JSON container); source locator is NOT verified until --source-file and --rights-record are supplied"
                : locatorVerified
                    ? "source locator verified against local file; --record additionally requires rights binding, matching work version/document SHA, and non-translation quote"
                    : "structural_check only; locator was not verified against the local source (page-only/unsupported locator)"
        });
        return verified ? 0 : 1;
    }

    private static void EvaluatePassageLocator(string text, string quoteOriginal, string quoteNorm, string locatorJson, string quoteKind, out bool locatorVerified)
    {
        locatorVerified = false;
        try
        {
            using var document = JsonDocument.Parse(locatorJson);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) return;
            var comparison = quoteKind == "verbatim" ? StringComparison.Ordinal : StringComparison.OrdinalIgnoreCase;
            bool ContainsQuote(string region) => region.Contains(quoteNorm, comparison) || region.Contains(quoteOriginal, comparison);
            var normalizedText = NormalizeTextV1(text);
            var lines = normalizedText.Split('\n');
            var didCheck = false;
            var allChecksPass = true;
            if (root.TryGetProperty("line", out var lineElement))
            {
                if (!lineElement.TryGetInt32(out var line) || line < 1 || line > lines.Length) return;
                didCheck = true;
                allChecksPass &= ContainsQuote(lines[line - 1]);
            }
            if (root.TryGetProperty("line_start", out var lineStartElement) || root.TryGetProperty("line_end", out var lineEndElement))
            {
                if (!root.TryGetProperty("line_start", out lineStartElement) || !root.TryGetProperty("line_end", out lineEndElement) ||
                    !lineStartElement.TryGetInt32(out var lineStart) || !lineEndElement.TryGetInt32(out var lineEnd) ||
                    lineStart < 1 || lineEnd < lineStart || lineEnd > lines.Length) return;
                didCheck = true;
                allChecksPass &= ContainsQuote(string.Join("\n", lines[(lineStart - 1)..lineEnd]));
            }
            if (root.TryGetProperty("char_start", out var startElement) || root.TryGetProperty("char_end", out var endElement))
            {
                if (!root.TryGetProperty("char_start", out startElement) || !root.TryGetProperty("char_end", out endElement) ||
                    !startElement.TryGetInt32(out var start) || !endElement.TryGetInt32(out var end) ||
                    start < 0 || end <= start || end > normalizedText.Length) return;
                didCheck = true;
                allChecksPass &= ContainsQuote(normalizedText[start..end]);
            }
            locatorVerified = didCheck && allChecksPass;
        }
        catch (JsonException) { locatorVerified = false; }
    }

    private static int SciStanceCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 2 && args[0] == "review") return SciStanceReview(connection, args[1], options);
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci stance add <stance-id> --passage PASSAGE --target-kind assertion --target-id ID --rel supports|refutes|uses|defines|mentions [--decision-delta JSON] [--rationale TEXT]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var passage = options.GetValueOrDefault("passage") ?? throw new ArgumentException("--passage is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM sci_evidence_passage_v1 WHERE passage_id=@id", cmd => cmd.Parameters.AddWithValue("@id", passage)) == 0)
            throw new ArgumentException("passage not found: " + passage);
        var targetKind = options.GetValueOrDefault("target-kind") ?? "assertion";
        if (targetKind is "math" or "math_assertion" or "claim" or "hypothesis" or "question")
            throw new ArgumentException("V1 stance target-kind must be 'assertion' (legacy claim/math targets are forbidden)");
        if (targetKind != "assertion") throw new ArgumentException("invalid target-kind; only assertion is allowed in V1");
        var target = options.GetValueOrDefault("target-id") ?? throw new ArgumentException("--target-id is required");
        var targetRow = QuerySingle(connection, "SELECT a.kind,a.current_revision,r.content_sha256 FROM math_assertion_v1 a JOIN math_assertion_revision_v1 r ON r.assertion_id=a.assertion_id AND r.revision_no=a.current_revision WHERE a.assertion_id=@id",
            cmd => cmd.Parameters.AddWithValue("@id", target)) ?? throw new ArgumentException("stance target assertion not found: " + target);
        if (Convert.ToString(targetRow[0]) is "definition" or "axiom")
            throw new ArgumentException("stance target must be a scientific/empirical claim, not a definition or axiom: " + target);
        var rel = options.GetValueOrDefault("rel") ?? throw new ArgumentException("--rel is required");
        if (!StanceRelsV1.Contains(rel)) throw new ArgumentException("invalid stance relation");
        var delta = ValidateDecisionDeltaV1(rel, options.GetValueOrDefault("decision-delta"));
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_stance_edge_v1(stance_id,passage_id,target_kind,target_id,rel,decision_delta_json,status,rationale,created_at,created_by,target_revision_no,target_content_sha256) VALUES(@id,@passage,@kind,@target,@rel,@delta,'candidate',@rationale,@now,@by,@rev,@hash)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@passage", passage);
            cmd.Parameters.AddWithValue("@kind", targetKind);
            cmd.Parameters.AddWithValue("@target", target);
            cmd.Parameters.AddWithValue("@rel", rel);
            cmd.Parameters.AddWithValue("@delta", (object?)delta ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@rationale", (object?)options.GetValueOrDefault("rationale") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.Parameters.AddWithValue("@by", CurrentActorId ?? CurrentActorKind ?? "unknown");
            cmd.Parameters.AddWithValue("@rev", Convert.ToInt32(targetRow[1]));
            cmd.Parameters.AddWithValue("@hash", Convert.ToString(targetRow[2])!);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_stance_edge_v1", "stance_id", id);
        LogEvent(connection, "sci.stance.added", JsonSerializer.Serialize(new { id, passage, rel, target_kind = targetKind, target_id = target }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, stance_id = id, status = "candidate", target_kind = targetKind, target_id = target, target_revision_no = Convert.ToInt32(targetRow[1]), rel });
        return 0;
    }

    private static string? ValidateDecisionDeltaV1(string rel, string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw))
        {
            if (rel is "supports" or "refutes") throw new ArgumentException("supports/refutes requires --decision-delta JSON");
            return null;
        }
        JsonDocument document;
        try { document = JsonDocument.Parse(raw); }
        catch (JsonException) { throw new ArgumentException("--decision-delta must be valid JSON"); }
        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) throw new ArgumentException("--decision-delta must be a JSON object");
            if (!root.TryGetProperty("kind", out var kindElement) || kindElement.ValueKind != JsonValueKind.String)
                throw new ArgumentException("--decision-delta requires string kind");
            var kind = kindElement.GetString()!;
            if (kind is not ("assumption" or "prediction" or "counterexample" or "queue" or "none"))
                throw new ArgumentException("--decision-delta kind must be assumption|prediction|counterexample|queue|none");
            if (rel is "supports" or "refutes")
            {
                if (kind == "none") throw new ArgumentException("supports/refutes cannot use decision-delta kind=none");
            }
            if (!root.TryGetProperty("explanation", out var explanation) || explanation.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(explanation.GetString()))
                throw new ArgumentException("--decision-delta requires non-empty string explanation");
            foreach (var optional in new[] { "before_ref", "after_ref" })
                if (root.TryGetProperty(optional, out var field) && field.ValueKind != JsonValueKind.String)
                    throw new ArgumentException($"--decision-delta {optional} must be a string when present");
            return CanonicalJsonV1(raw);
        }
    }

    private static int SciCitationCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 2 || args[0] != "add") throw new ArgumentException("usage: sci citation add <citation-id> --src WORK --dst WORK [--provider TEXT] [--snapshot SNAP] [--intent TEXT]");
        RequireRoleActor(connection, options, "literature");
        var id = args[1];
        var src = options.GetValueOrDefault("src") ?? throw new ArgumentException("--src is required");
        var dst = options.GetValueOrDefault("dst") ?? throw new ArgumentException("--dst is required");
        if (Scalar(connection, "SELECT COUNT(*) FROM sci_work_v1 WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", src)) == 0 || Scalar(connection, "SELECT COUNT(*) FROM sci_work_v1 WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", dst)) == 0)
            throw new ArgumentException("citation work not found");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO sci_citation_v1(citation_id,src_work_id,dst_work_id,provider,snapshot_id,intent,created_at) VALUES(@id,@src,@dst,@provider,@snap,@intent,@now)";
            cmd.Parameters.AddWithValue("@id", id);
            cmd.Parameters.AddWithValue("@src", src);
            cmd.Parameters.AddWithValue("@dst", dst);
            cmd.Parameters.AddWithValue("@provider", (object?)options.GetValueOrDefault("provider") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@snap", (object?)options.GetValueOrDefault("snapshot") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@intent", (object?)options.GetValueOrDefault("intent") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "sci_citation_v1", "citation_id", id);
        LogEvent(connection, "sci.citation.added", JsonSerializer.Serialize(new { id, src, dst }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, citation_id = id, src_work_id = src, dst_work_id = dst, note = "citation is not stance/support" });
        return 0;
    }

    private static int SciList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT work_id,title,type,year,lifecycle FROM sci_work_v1 ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { work_id = r[0], title = r[1], type = r[2], year = r[3], lifecycle = r[4] }).ToList());
        return 0;
    }

    private static int SciShow(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: sci show <work-id>");
        var id = args[0];
        var work = QuerySingle(connection, "SELECT work_id,title,type,year,canonical_locator,lifecycle,payload_json FROM sci_work_v1 WHERE work_id=@id", cmd => cmd.Parameters.AddWithValue("@id", id));
        if (work is null) throw new ArgumentException("work not found: " + id);
        var versions = QueryAll(connection, "SELECT version_id,doi,arxiv,openalex_work_id,date,license FROM sci_work_version_v1 WHERE work_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        var passages = QueryAll(connection, "SELECT passage_id,work_version_id,locator_json,quote_original,quote_sha256,quote_kind,access_level,review_status FROM sci_evidence_passage_v1 WHERE work_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        var stances = QueryAll(connection, "SELECT stance_id,passage_id,target_kind,target_id,rel,status,decision_delta_json FROM sci_stance_edge_v1 WHERE passage_id IN (SELECT passage_id FROM sci_evidence_passage_v1 WHERE work_id=@id) ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", id));
        WriteJson(new { work = new { work_id = work[0], title = work[1], type = work[2], year = work[3], canonical_locator = work[4], lifecycle = work[5], payload_json = work[6] }, versions = versions.Select(r => new { version_id = r[0], doi = r[1], arxiv = r[2], openalex_work_id = r[3], date = r[4], license = r[5] }).ToList(), passages = passages.Select(r => new { passage_id = r[0], work_version_id = r[1], locator_json = r[2], quote_original = r[3], quote_sha256 = r[4], quote_kind = r[5], access_level = r[6], review_status = r[7] }).ToList(), stances = stances.Select(r => new { stance_id = r[0], passage_id = r[1], target_kind = r[2], target_id = r[3], rel = r[4], status = r[5], decision_delta_json = r[6] }).ToList() });
        return 0;
    }

    private static string V1ContentHash(string text) => Sha256(text);

    private static bool IsStrictCheckedProof(SqliteConnection connection, string proofId, object?[] row)
    {
        if (Convert.ToString(row[1]) != "lean") return false;
        if (row[3] is DBNull || row[4] is DBNull || row[5] is DBNull) return false;
        if (string.IsNullOrWhiteSpace(Convert.ToString(row[3])) || !IsSha256Hex(Convert.ToString(row[4])) || string.IsNullOrWhiteSpace(Convert.ToString(row[5]))) return false;
        var mathlibRev = row[6] is DBNull ? null : Convert.ToString(row[6]);
        var manifestSha = row[7] is DBNull ? null : Convert.ToString(row[7]);
        var coreOnly = row[11] is not DBNull && Convert.ToInt32(row[11]) != 0;
        if (!string.IsNullOrWhiteSpace(mathlibRev) && (!IsSha256Hex(manifestSha) || coreOnly)) return false;
        if (string.IsNullOrWhiteSpace(mathlibRev) && !coreOnly) return false;
        var nonVacuity = row[10] is DBNull ? null : Convert.ToString(row[10]);
        if (!IsNonVacuousJson(nonVacuity)) return false;
        var axiomsJson = row[8] is DBNull ? "[]" : Convert.ToString(row[8]) ?? "[]";
        string[] axioms;
        try
        {
            using var doc = JsonDocument.Parse(axiomsJson);
            if (doc.RootElement.ValueKind != JsonValueKind.Array) return false;
            axioms = doc.RootElement.EnumerateArray().Select(element => element.GetString() ?? "").ToArray();
        }
        catch (JsonException) { return false; }
        if (axioms.Any(axiom => string.IsNullOrWhiteSpace(axiom))) return false;
        if (axioms.Any(axiom => axiom is "sorryAx" or "Lean.ofReduceBool" or "Lean.ofReduceNat")) return false;
        if (axioms.Length == 0) return true;
        var allowed = new HashSet<string>(StringComparer.Ordinal) { "propext", "Classical.choice", "Quot.sound" };
        if (axioms.All(axiom => allowed.Contains(axiom))) return true;
        var unknown = axioms.Where(axiom => !allowed.Contains(axiom)).ToArray();
        var waiverRows = QueryAll(connection, "SELECT axioms_json,status,expires_at FROM math_waiver_v1 WHERE proof_id=@id AND status='approved' ORDER BY created_at DESC",
            cmd => cmd.Parameters.AddWithValue("@id", proofId));
        foreach (var waiver in waiverRows)
        {
            if (!ExpiryCurrent(waiver[2], DateTimeOffset.UtcNow)) continue;
            var waived = (JsonSerializer.Deserialize<string[]>(Convert.ToString(waiver[0]) ?? "[]") ?? Array.Empty<string>()).ToHashSet(StringComparer.Ordinal);
            if (unknown.All(waived.Contains)) return true;
        }
        return false;
    }

    private static bool IsSha256Hex(string? value)
        => !string.IsNullOrWhiteSpace(value) && value.Length == 64 && value.All(character => Uri.IsHexDigit(character));

    private static bool HasAssertionWitness(string contextJson)
    {
        try
        {
            using var document = JsonDocument.Parse(contextJson);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) return false;
            foreach (var property in root.EnumerateObject())
                if ((property.NameEquals("witness") || property.NameEquals("justification")) && JsonValueNonEmpty(property.Value))
                    return true;
            return false;
        }
        catch (JsonException) { return false; }
    }

    private static bool IsNonVacuousJson(string? json)
    {
        if (string.IsNullOrWhiteSpace(json) || json == "null") return false;
        try
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) return false;
            return root.EnumerateObject().Any(property =>
                (property.NameEquals("witness") || property.NameEquals("example")) && JsonValueNonEmpty(property.Value));
        }
        catch (JsonException) { return false; }
    }

    private static bool JsonValueNonEmpty(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.String => !string.IsNullOrWhiteSpace(element.GetString()),
        JsonValueKind.Number => element.TryGetDecimal(out var number) && number != 0,
        JsonValueKind.True => true,
        JsonValueKind.False => false,
        JsonValueKind.Array => element.EnumerateArray().Any(JsonValueNonEmpty),
        JsonValueKind.Object => element.EnumerateObject().Any(property => JsonValueNonEmpty(property.Value)),
        _ => false
    };

    private static bool WaiverAcceptable(string? json)
    {
        if (string.IsNullOrWhiteSpace(json) || json == "null") return true;
        try
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object) return false;
            return root.TryGetProperty("actor", out var actor) && actor.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(actor.GetString()) &&
                root.TryGetProperty("rationale", out var rationale) && rationale.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(rationale.GetString()) &&
                root.TryGetProperty("scope", out var scope) && JsonValueNonEmpty(scope);
        }
        catch (JsonException) { return false; }
    }

    private static bool WaiverCoversUnknown(string? json, string[] unknown)
    {
        if (unknown.Length == 0) return true;
        if (!WaiverAcceptable(json) || string.IsNullOrWhiteSpace(json) || json == "null") return false;
        try
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            if (!root.TryGetProperty("axioms", out var listed) || listed.ValueKind != JsonValueKind.Array) return false;
            var waived = listed.EnumerateArray().Where(item => item.ValueKind == JsonValueKind.String).Select(item => item.GetString()!).ToHashSet(StringComparer.Ordinal);
            return unknown.All(waived.Contains);
        }
        catch (JsonException) { return false; }
    }

    private static void V1Exec(SqliteConnection connection, SqliteTransaction transaction, string sql, Action<SqliteCommand> configure)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        configure(command);
        command.ExecuteNonQuery();
    }

    private static void EnsureJson(string text, string name)
    {
        try { using var _ = JsonDocument.Parse(text); }
        catch (JsonException) { throw new ArgumentException(name + " must be valid JSON"); }
    }

    private static string RequireNonEmptyText(string? value, string name)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException(name + " must not be empty");
        return value;
    }

    private static void EnsureNonEmptyJsonContainer(string text, string name)
    {
        EnsureJson(text, name);
        using var document = JsonDocument.Parse(text);
        var root = document.RootElement;
        var nonEmpty = root.ValueKind == JsonValueKind.Object
            ? root.EnumerateObject().Any()
            : root.ValueKind == JsonValueKind.Array && root.GetArrayLength() > 0;
        if (!nonEmpty)
            throw new ArgumentException(name + " must be a non-empty JSON object or array");
    }
}
