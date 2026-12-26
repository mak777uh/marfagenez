using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Workbench;

public static partial class WorkbenchCli
{
    private static readonly string[] KnowledgeNoteKinds = { "finding", "question", "hypothesis", "interpretation", "summary", "method", "plan", "observation" };
    private static readonly string[] KnowledgeEndpointKinds = { "note", "math_assertion", "math_concept", "sci_work", "sci_passage", "sci_stance", "experiment", "run" };
    private static readonly string[] KnowledgeRels = { "derived_from", "explains", "raises_question", "searches", "supports", "refutes", "qualifies", "contradicts", "uses", "defines", "tests", "tested_by", "reports", "feeds_back", "related_to", "refined_by", "supersedes" };
    private static readonly string[] KnowledgeTaskKinds = { "literature_search", "math_feedback", "lab_decision", "note_followup" };
    private static readonly string[] KnowledgeTaskStatuses = { "pending", "in_progress", "done", "blocked", "cancelled" };

    private static int KnowledgeCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) throw new ArgumentException("usage: knowledge note|link|task|search ...");
        return args[0] switch
        {
            "note" => KnowledgeNoteCommand(connection, args.Skip(1).ToList(), options),
            "link" => KnowledgeLinkCommand(connection, args.Skip(1).ToList(), options),
            "task" => KnowledgeTaskCommand(connection, args.Skip(1).ToList(), options),
            "search" => KnowledgeSearch(connection, args.Skip(1).ToList()),
            "board" => KnowledgeBoard(connection, args.Skip(1).ToList(), options),
            _ => throw new ArgumentException("usage: knowledge note|link|task|search|board ...")
        };
    }

    private static int KnowledgeNoteCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) throw new ArgumentException("usage: knowledge note add|revise|show|list ...");
        return args[0] switch
        {
            "add" => KnowledgeNoteAdd(connection, args.Skip(1).ToList(), options),
            "classify" => KnowledgeNoteClassify(connection, args.Skip(1).ToList(), options),
            "revise" => KnowledgeNoteRevise(connection, args.Skip(1).ToList(), options),
            "show" => KnowledgeNoteShow(connection, args.Skip(1).ToList()),
            "list" => KnowledgeNoteList(connection, options),
            _ => throw new ArgumentException("usage: knowledge note add|classify|revise|show|list ...")
        };
    }

    private static int KnowledgeNoteClassify(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge note classify <note-id> [--goal-level L1|L2|L3|L4] [--novelty low|medium|high] [--testability low|medium|high] [--cost low|medium|high]");
        var noteId = args[0];
        RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var row = QuerySingle(connection, "SELECT goal_level FROM knowledge_note_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId))
            ?? throw new ArgumentException("note not found: " + noteId);
        var currentGoal = row[0] is DBNull ? null : Convert.ToString(row[0]);
        var goalLevel = options.ContainsKey("goal-level") ? NormalizeGoalLevel(options.GetValueOrDefault("goal-level")) : currentGoal ?? "unclassified";
        var links = Convert.ToInt32(Scalar(connection, "SELECT COUNT(*) FROM knowledge_link_v1 WHERE (src_kind='note' AND src_id=@id) OR (dst_kind='note' AND dst_id=@id)", cmd => cmd.Parameters.AddWithValue("@id", noteId)));
        var significance = ComputeKnowledgeSignificance(goalLevel, options.GetValueOrDefault("novelty") ?? "medium", options.GetValueOrDefault("testability") ?? "medium", options.GetValueOrDefault("cost") ?? "medium", links);
        object storedLevel = goalLevel == "unclassified" ? DBNull.Value : goalLevel;
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE knowledge_note_v1 SET goal_level=@level, significance_score=@score, significance_json=@sig, updated_at=@now WHERE note_id=@id", cmd =>
        {
            cmd.Parameters.AddWithValue("@level", storedLevel); cmd.Parameters.AddWithValue("@score", significance.Score); cmd.Parameters.AddWithValue("@sig", JsonSerializer.Serialize(significance.Explanation)); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@id", noteId);
        });
        LogV1Row(connection, transaction, "knowledge_note_v1", "note_id", noteId);
        LogEvent(connection, "knowledge.note.classified", JsonSerializer.Serialize(new { note_id = noteId, goal_level = goalLevel, significance_score = significance.Score }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, note_id = noteId, goal_level = goalLevel == "unclassified" ? null : goalLevel, significance_score = significance.Score, significance = significance.Explanation });
        return 0;
    }

    private static int KnowledgeNoteAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge note add <note-id> --title TEXT --body TEXT [--kind finding|question|hypothesis|interpretation|summary|method|plan|observation] [--scope TEXT] [--goal-level L1|L2|L3|L4] [--novelty low|medium|high] [--testability low|medium|high] [--cost low|medium|high] [--formula ASSERTION]");
        var noteId = args[0];
        var actor = RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var title = RequireNonEmptyText(options.GetValueOrDefault("title"), "--title");
        var body = RequireNonEmptyText(options.GetValueOrDefault("body"), "--body");
        var kind = options.GetValueOrDefault("kind") ?? "finding";
        if (!KnowledgeNoteKinds.Contains(kind, StringComparer.Ordinal)) throw new ArgumentException("invalid note kind: " + kind);
        var scope = options.GetValueOrDefault("scope");
        var goalLevel = NormalizeGoalLevel(options.GetValueOrDefault("goal-level"));
        var significance = ComputeKnowledgeSignificance(goalLevel, options.GetValueOrDefault("novelty") ?? "medium", options.GetValueOrDefault("testability") ?? "medium", options.GetValueOrDefault("cost") ?? "medium", options.ContainsKey("formula") ? 1 : 0);
        using var transaction = BeginWrite(connection);
        if (KnowledgeNoteExists(connection, transaction, noteId)) throw new ArgumentException("note already exists: " + noteId);
        InsertKnowledgeNote(connection, transaction, noteId, title, body, kind, scope, goalLevel, significance, actor, options.GetValueOrDefault("formula"), true);
        transaction.Commit();
        WriteJson(new { ok = true, note_id = noteId, kind, goal_level = goalLevel, significance_score = significance.Score, significance = significance.Explanation, tasks_enqueued = new[] { "literature_search", "lab_decision" }, formula = options.GetValueOrDefault("formula") });
        return 0;
    }

    private static int KnowledgeNoteRevise(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge note revise <note-id> [--title TEXT] [--body TEXT] --rationale TEXT");
        var noteId = args[0];
        var actor = RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var current = QuerySingle(connection, "SELECT n.title,r.body,n.significance_score FROM knowledge_note_v1 n JOIN knowledge_note_revision_v1 r ON r.note_id=n.note_id AND r.revision_no=(SELECT MAX(revision_no) FROM knowledge_note_revision_v1 WHERE note_id=n.note_id) WHERE n.note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId))
            ?? throw new ArgumentException("note not found: " + noteId);
        var title = options.GetValueOrDefault("title") ?? Convert.ToString(current[0])!;
        var body = options.GetValueOrDefault("body") ?? Convert.ToString(current[1])!;
        if (string.IsNullOrWhiteSpace(title) || string.IsNullOrWhiteSpace(body)) throw new ArgumentException("title and body must be non-empty");
        var maxRev = Convert.ToInt32(Scalar(connection, "SELECT COALESCE(MAX(revision_no),0) FROM knowledge_note_revision_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId)));
        var revisionNo = maxRev + 1;
        var revisionId = "knr-" + Guid.NewGuid().ToString("N")[..12];
        var hash = Sha256(title + "\n" + body);
        var now = Now();
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE knowledge_note_v1 SET title=@title, updated_at=@now WHERE note_id=@id", cmd => { cmd.Parameters.AddWithValue("@title", title); cmd.Parameters.AddWithValue("@now", now); cmd.Parameters.AddWithValue("@id", noteId); });
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_note_revision_v1(revision_id,note_id,revision_no,title,body,content_sha256,created_by,created_at) VALUES(@rid,@nid,@rev,@title,@body,@hash,@by,@now)";
            cmd.Parameters.AddWithValue("@rid", revisionId); cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@rev", revisionNo); cmd.Parameters.AddWithValue("@title", title); cmd.Parameters.AddWithValue("@body", body); cmd.Parameters.AddWithValue("@hash", hash); cmd.Parameters.AddWithValue("@by", actor); cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "knowledge_note_v1", "note_id", noteId);
        LogV1Row(connection, transaction, "knowledge_note_revision_v1", "revision_id", revisionId);
        LogEvent(connection, "knowledge.note.revised", JsonSerializer.Serialize(new { note_id = noteId, revision_no = revisionNo, content_sha256 = hash, rationale, actor }), transaction);
        EnsureKnowledgeTask(connection, transaction, "kt-note_followup-" + noteId + "-r" + revisionNo, noteId, "note_followup", Convert.ToInt32(Scalar(connection, "SELECT significance_score FROM knowledge_note_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId))), "Note revised: reassess literature, mathematical implications and lab testability (" + rationale + ")", actor);
        transaction.Commit();
        WriteJson(new { ok = true, note_id = noteId, revision_no = revisionNo, revision_id = revisionId, content_sha256 = hash });
        return 0;
    }

    private static int KnowledgeNoteShow(SqliteConnection connection, List<string> args)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge note show <note-id>");
        var noteId = args[0];
        var note = QuerySingle(connection, "SELECT note_id,title,kind,scope,lifecycle,goal_level,significance_score,significance_json,created_by,created_at,updated_at FROM knowledge_note_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId))
            ?? throw new ArgumentException("note not found: " + noteId);
        var rev = QuerySingle(connection, "SELECT revision_id,revision_no,title,body,content_sha256,created_by,created_at FROM knowledge_note_revision_v1 WHERE note_id=@id ORDER BY revision_no DESC LIMIT 1", cmd => cmd.Parameters.AddWithValue("@id", noteId));
        var links = QueryAll(connection, "SELECT link_id,src_kind,src_id,rel,dst_kind,dst_id,rationale,created_by,created_at FROM knowledge_link_v1 WHERE (src_kind='note' AND src_id=@id) OR (dst_kind='note' AND dst_id=@id) ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", noteId));
        var tasks = QueryAll(connection, "SELECT task_id,task_kind,status,priority,rationale,result_ref,created_by,created_at,updated_at FROM knowledge_task_v1 WHERE note_id=@id ORDER BY created_at", cmd => cmd.Parameters.AddWithValue("@id", noteId));
        WriteJson(new
        {
            ok = true,
            note = new { note_id = note[0], title = note[1], kind = note[2], scope = note[3] is DBNull ? null : note[3], lifecycle = note[4], goal_level = note[5] is DBNull ? null : note[5], significance_score = note[6], significance_json = note[7], created_by = note[8], created_at = note[9], updated_at = note[10] },
            current_revision = rev is null ? null : new { revision_id = rev[0], revision_no = rev[1], title = rev[2], body = rev[3], content_sha256 = rev[4], created_by = rev[5], created_at = rev[6] },
            links = links.Select(r => new { link_id = r[0], src_kind = r[1], src_id = r[2], rel = r[3], dst_kind = r[4], dst_id = r[5], rationale = r[6], created_by = r[7], created_at = r[8] }).ToList(),
            tasks = tasks.Select(r => new { task_id = r[0], task_kind = r[1], status = r[2], priority = r[3], rationale = r[4], result_ref = r[5] is DBNull ? null : r[5], created_by = r[6], created_at = r[7], updated_at = r[8] }).ToList()
        });
        return 0;
    }

    private static int KnowledgeNoteList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT n.note_id,n.title,n.kind,n.goal_level,n.significance_score,n.updated_at,(SELECT COUNT(*) FROM knowledge_task_v1 t WHERE t.note_id=n.note_id AND t.status IN ('pending','in_progress')) FROM knowledge_note_v1 n ORDER BY n.significance_score DESC, n.updated_at DESC", null);
        WriteJson(rows.Select(r => new { note_id = r[0], title = r[1], kind = r[2], goal_level = r[3] is DBNull ? null : r[3], significance_score = r[4], updated_at = r[5], open_tasks = r[6] }).ToList());
        return 0;
    }

    private static int KnowledgeLinkCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) throw new ArgumentException("usage: knowledge link add|list ...");
        return args[0] switch
        {
            "add" => KnowledgeLinkAdd(connection, args.Skip(1).ToList(), options),
            "list" => KnowledgeLinkList(connection, options),
            _ => throw new ArgumentException("usage: knowledge link add|list ...")
        };
    }

    private static int KnowledgeLinkAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge link add <link-id> --src-kind KIND --src-id ID --rel REL --dst-kind KIND --dst-id ID --rationale TEXT");
        var linkId = args[0];
        var actor = RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var srcKind = options.GetValueOrDefault("src-kind") ?? throw new ArgumentException("--src-kind is required");
        var srcId = RequireNonEmptyText(options.GetValueOrDefault("src-id"), "--src-id");
        var rel = options.GetValueOrDefault("rel") ?? throw new ArgumentException("--rel is required");
        var dstKind = options.GetValueOrDefault("dst-kind") ?? throw new ArgumentException("--dst-kind is required");
        var dstId = RequireNonEmptyText(options.GetValueOrDefault("dst-id"), "--dst-id");
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        if (!KnowledgeEndpointKinds.Contains(srcKind, StringComparer.Ordinal) || !KnowledgeEndpointKinds.Contains(dstKind, StringComparer.Ordinal)) throw new ArgumentException("unsupported knowledge endpoint kind");
        if (!KnowledgeRels.Contains(rel, StringComparer.Ordinal)) throw new ArgumentException("invalid knowledge relation: " + rel);
        if (!KnowledgeEndpointExists(connection, srcKind, srcId)) throw new ArgumentException("knowledge src endpoint not found: " + srcKind + ":" + srcId);
        if (!KnowledgeEndpointExists(connection, dstKind, dstId)) throw new ArgumentException("knowledge dst endpoint not found: " + dstKind + ":" + dstId);
        if (string.Equals(srcKind, dstKind, StringComparison.Ordinal) && string.Equals(srcId, dstId, StringComparison.Ordinal) && rel != "related_to") throw new ArgumentException("self-link requires rel=related_to");
        using var transaction = BeginWrite(connection);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_link_v1(link_id,src_kind,src_id,rel,dst_kind,dst_id,rationale,created_by,created_at) VALUES(@id,@sk,@si,@rel,@dk,@di,@r,@by,@now)";
            cmd.Parameters.AddWithValue("@id", linkId); cmd.Parameters.AddWithValue("@sk", srcKind); cmd.Parameters.AddWithValue("@si", srcId); cmd.Parameters.AddWithValue("@rel", rel); cmd.Parameters.AddWithValue("@dk", dstKind); cmd.Parameters.AddWithValue("@di", dstId); cmd.Parameters.AddWithValue("@r", rationale); cmd.Parameters.AddWithValue("@by", actor); cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "knowledge_link_v1", "link_id", linkId);
        LogEvent(connection, "knowledge.link.added", JsonSerializer.Serialize(new { link_id = linkId, src_kind = srcKind, src_id = srcId, rel, dst_kind = dstKind, dst_id = dstId, actor }), transaction);
        var noteId = srcKind == "note" ? srcId : dstKind == "note" ? dstId : null;
        var otherKind = srcKind == "note" ? dstKind : dstKind == "note" ? srcKind : null;
        var otherId = srcKind == "note" ? dstId : dstKind == "note" ? srcId : null;
        if (noteId is not null && otherKind is not null && otherKind is not ("note" or "math_assertion" or "math_concept") && rel is "supports" or "refutes" or "qualifies" or "contradicts" or "uses" or "defines" or "tests" or "tested_by" or "reports" or "feeds_back")
        {
            var score = Convert.ToInt32(Scalar(connection, "SELECT significance_score FROM knowledge_note_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId)));
            EnsureKnowledgeTask(connection, transaction, "kt-math_feedback-" + noteId + "-" + linkId, noteId, "math_feedback", Math.Min(100, score + 5), "New " + otherKind + ":" + otherId + " link (" + rel + ") suggests possible refinement/new formula; return to math review", "knowledge-trigger");
        }
        transaction.Commit();
        WriteJson(new { ok = true, link_id = linkId, src_kind = srcKind, src_id = srcId, rel, dst_kind = dstKind, dst_id = dstId, triggered = noteId is not null });
        return 0;
    }

    private static int KnowledgeLinkList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT link_id,src_kind,src_id,rel,dst_kind,dst_id,rationale,created_by,created_at FROM knowledge_link_v1 ORDER BY created_at", null);
        WriteJson(rows.Select(r => new { link_id = r[0], src_kind = r[1], src_id = r[2], rel = r[3], dst_kind = r[4], dst_id = r[5], rationale = r[6], created_by = r[7], created_at = r[8] }).ToList());
        return 0;
    }

    private static int KnowledgeTaskCommand(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count == 0) throw new ArgumentException("usage: knowledge task list|add|update ...");
        return args[0] switch
        {
            "list" => KnowledgeTaskList(connection, options),
            "add" => KnowledgeTaskAdd(connection, args.Skip(1).ToList(), options),
            "update" => KnowledgeTaskUpdate(connection, args.Skip(1).ToList(), options),
            _ => throw new ArgumentException("usage: knowledge task list|add|update ...")
        };
    }

    private static int KnowledgeTaskList(SqliteConnection connection, Dictionary<string, string> options)
    {
        var rows = QueryAll(connection, "SELECT task_id,note_id,task_kind,status,priority,rationale,result_ref,created_by,created_at,updated_at FROM knowledge_task_v1 ORDER BY priority DESC, created_at", null);
        var noteFilter = options.GetValueOrDefault("note");
        var statusFilter = options.GetValueOrDefault("status");
        var kindFilter = options.GetValueOrDefault("kind");
        WriteJson(rows.Where(r => (noteFilter is null || Convert.ToString(r[1]) == noteFilter) && (statusFilter is null || Convert.ToString(r[3]) == statusFilter) && (kindFilter is null || Convert.ToString(r[2]) == kindFilter))
            .Select(r => new { task_id = r[0], note_id = r[1], task_kind = r[2], status = r[3], priority = r[4], rationale = r[5], result_ref = r[6] is DBNull ? null : r[6], created_by = r[7], created_at = r[8], updated_at = r[9] }).ToList());
        return 0;
    }

    private static int KnowledgeTaskAdd(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge task add <note-id> --kind literature_search|math_feedback|lab_decision|note_followup --rationale TEXT [--priority N]");
        var noteId = args[0];
        var actor = RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var kind = options.GetValueOrDefault("kind") ?? throw new ArgumentException("--kind is required");
        if (!KnowledgeTaskKinds.Contains(kind, StringComparer.Ordinal)) throw new ArgumentException("invalid knowledge task kind: " + kind);
        var rationale = RequireNonEmptyText(options.GetValueOrDefault("rationale"), "--rationale");
        var priority = options.TryGetValue("priority", out var p) && int.TryParse(p, out var parsed) ? parsed : Convert.ToInt32(Scalar(connection, "SELECT significance_score FROM knowledge_note_v1 WHERE note_id=@id", cmd => cmd.Parameters.AddWithValue("@id", noteId)));
        using var transaction = BeginWrite(connection);
        if (!KnowledgeNoteExists(connection, transaction, noteId)) throw new ArgumentException("note not found: " + noteId);
        var activeId = QuerySingle(connection, "SELECT task_id FROM knowledge_task_v1 WHERE note_id=@nid AND task_kind=@kind AND status IN ('pending','in_progress') ORDER BY created_at LIMIT 1", cmd => { cmd.Transaction = transaction; cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@kind", kind); })?[0] is string existingActive ? existingActive : null;
        if (activeId is not null)
        {
            V1Exec(connection, transaction, "UPDATE knowledge_task_v1 SET priority=MAX(priority,@pr), rationale=@r, updated_at=@now WHERE task_id=@id", cmd => { cmd.Parameters.AddWithValue("@pr", priority); cmd.Parameters.AddWithValue("@r", rationale); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@id", activeId); });
            LogV1Row(connection, transaction, "knowledge_task_v1", "task_id", activeId);
            LogEvent(connection, "knowledge.task.coalesced", JsonSerializer.Serialize(new { task_id = activeId, note_id = noteId, task_kind = kind, priority, actor }), transaction);
            transaction.Commit();
            WriteJson(new { ok = true, task_id = activeId, note_id = noteId, task_kind = kind, status = "active", priority, coalesced = true });
            return 0;
        }
        var taskId = options.GetValueOrDefault("id") ?? ("kt-" + Guid.NewGuid().ToString("N")[..12]);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_task_v1(task_id,note_id,task_kind,status,priority,rationale,created_by,created_at,updated_at) VALUES(@id,@nid,@kind,'pending',@pr,@r,@by,@now,@now)";
            cmd.Parameters.AddWithValue("@id", taskId); cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@kind", kind); cmd.Parameters.AddWithValue("@pr", priority); cmd.Parameters.AddWithValue("@r", rationale); cmd.Parameters.AddWithValue("@by", actor); cmd.Parameters.AddWithValue("@now", Now());
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "knowledge_task_v1", "task_id", taskId);
        LogEvent(connection, "knowledge.task.enqueued", JsonSerializer.Serialize(new { task_id = taskId, note_id = noteId, task_kind = kind, priority, actor }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, task_id = taskId, note_id = noteId, task_kind = kind, status = "pending", priority, coalesced = false });
        return 0;
    }

    private static int KnowledgeTaskUpdate(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 1) throw new ArgumentException("usage: knowledge task update <task-id> --status pending|in_progress|done|blocked|cancelled [--result-ref REF]");
        var taskId = args[0];
        var actor = RequireV1Actor(connection, options, "main", "mathematician", "literature", "lab", "worker");
        var status = options.GetValueOrDefault("status") ?? throw new ArgumentException("--status is required");
        if (!KnowledgeTaskStatuses.Contains(status, StringComparer.Ordinal)) throw new ArgumentException("invalid task status: " + status);
        var row = QuerySingle(connection, "SELECT note_id,task_kind,status FROM knowledge_task_v1 WHERE task_id=@id", cmd => cmd.Parameters.AddWithValue("@id", taskId))
            ?? throw new ArgumentException("knowledge task not found: " + taskId);
        var resultRef = options.GetValueOrDefault("result-ref");
        using var transaction = BeginWrite(connection);
        V1Exec(connection, transaction, "UPDATE knowledge_task_v1 SET status=@status, result_ref=COALESCE(@ref,result_ref), updated_at=@now WHERE task_id=@id", cmd => { cmd.Parameters.AddWithValue("@status", status); cmd.Parameters.AddWithValue("@ref", (object?)resultRef ?? DBNull.Value); cmd.Parameters.AddWithValue("@now", Now()); cmd.Parameters.AddWithValue("@id", taskId); });
        LogV1Row(connection, transaction, "knowledge_task_v1", "task_id", taskId);
        LogEvent(connection, "knowledge.task.updated", JsonSerializer.Serialize(new { task_id = taskId, status, result_ref = resultRef, actor }), transaction);
        transaction.Commit();
        WriteJson(new { ok = true, task_id = taskId, status, result_ref = resultRef });
        return 0;
    }

    private static int KnowledgeBoard(SqliteConnection connection, List<string> args, Dictionary<string, string> options)
    {
        if (args.Count != 0) throw new ArgumentException("usage: knowledge board [--role main|mathematics|literature|lab] [--limit N]");
        var limit = 3;
        if (options.TryGetValue("limit", out var rawLimit) && int.TryParse(rawLimit, out var parsedLimit)) limit = Math.Clamp(parsedLimit, 1, 10);
        var role = options.GetValueOrDefault("role");
        if (role is not null && role is not ("main" or "mathematics" or "literature" or "lab")) throw new ArgumentException("invalid role: " + role);
        var rows = QueryAll(connection, "SELECT task_id,note_id,task_kind,status,priority,rationale,result_ref,updated_at FROM knowledge_task_v1 ORDER BY priority DESC, created_at", null);
        object Row(object?[] r) => new { task_id = r[0], note_id = r[1], task_kind = r[2], status = r[3], priority = r[4], rationale = r[5], result_ref = r[6] is DBNull ? null : r[6], updated_at = r[7] };
        var activeScience = rows.Where(r => Convert.ToString(r[3]) is "pending" or "in_progress" && Convert.ToString(r[2]) != "lab_decision").OrderByDescending(r => Convert.ToInt32(r[4])).Take(limit).Select(Row).ToList();
        var math = rows.Where(r => Convert.ToString(r[2]) is "math_feedback" or "note_followup" && Convert.ToString(r[3]) is "pending" or "in_progress").OrderByDescending(r => Convert.ToInt32(r[4])).Take(limit).Select(Row).ToList();
        var literature = rows.Where(r => Convert.ToString(r[2]) == "literature_search" && Convert.ToString(r[3]) is "pending" or "in_progress").OrderByDescending(r => Convert.ToInt32(r[4])).Take(limit).Select(Row).ToList();
        var lab = rows.Where(r => Convert.ToString(r[2]) == "lab_decision" && Convert.ToString(r[3]) == "in_progress").OrderByDescending(r => Convert.ToInt32(r[4])).Take(limit).Select(Row).ToList();
        var handoffs = QueryAll(connection, "SELECT id,thread,created_at FROM message WHERE recipient='cab-lab' AND acked_at IS NULL ORDER BY created_at", null)
            .Select(r => new { id = r[0], thread = r[1], created_at = r[2] }).ToList();
        var counts = rows.GroupBy(r => Convert.ToString(r[3]) ?? "unknown").ToDictionary(g => g.Key, g => g.Count());
        var activeWip = rows.Count(r => Convert.ToString(r[3]) is "pending" or "in_progress" && Convert.ToString(r[2]) != "lab_decision");
        var evidenceRow = QuerySingle(connection, "SELECT (SELECT COUNT(*) FROM sci_work_v1), (SELECT COUNT(*) FROM sci_evidence_passage_v1 WHERE review_status='verified'), (SELECT COUNT(*) FROM sci_stance_edge_v1 WHERE status='verified')", null);
        long evidenceWorks = evidenceRow is null ? 0 : Convert.ToInt64(evidenceRow[0]);
        long verifiedPassages = evidenceRow is null ? 0 : Convert.ToInt64(evidenceRow[1]);
        long verifiedStances = evidenceRow is null ? 0 : Convert.ToInt64(evidenceRow[2]);
        var coverageByLevel = new List<object>();
        foreach (var level in new[] { "L1", "L2", "L3", "L4" })
        {
            long notesAtLevel = Scalar(connection, "SELECT COUNT(*) FROM knowledge_note_v1 WHERE goal_level=@lvl", cmd => cmd.Parameters.AddWithValue("@lvl", level));
            long acceptedAtLevel = Scalar(connection, "SELECT COUNT(DISTINCT a.assertion_id) FROM math_assertion_v1 a JOIN math_acceptance_v1 m ON m.object_kind='assertion' AND m.object_id=a.assertion_id AND m.revoked_at IS NULL JOIN knowledge_link_v1 l ON l.src_kind='note' AND l.dst_kind='math_assertion' AND l.dst_id=a.assertion_id JOIN knowledge_note_v1 n ON n.note_id=l.src_id WHERE n.goal_level=@lvl AND a.kind IN ('formula','theorem','lemma')", cmd => cmd.Parameters.AddWithValue("@lvl", level));
            long passagesAtLevel = Scalar(connection, "SELECT COUNT(DISTINCT p.passage_id) FROM sci_evidence_passage_v1 p JOIN knowledge_link_v1 l ON l.src_kind='note' AND l.dst_kind='sci_passage' AND l.dst_id=p.passage_id JOIN knowledge_note_v1 n ON n.note_id=l.src_id WHERE n.goal_level=@lvl AND p.review_status='verified'", cmd => cmd.Parameters.AddWithValue("@lvl", level));
            long stancesAtLevel = Scalar(connection, "SELECT COUNT(DISTINCT s.stance_id) FROM sci_stance_edge_v1 s JOIN knowledge_link_v1 l ON l.src_kind='note' AND l.dst_kind='math_assertion' AND l.dst_id=s.target_id JOIN knowledge_note_v1 n ON n.note_id=l.src_id WHERE n.goal_level=@lvl AND s.status='verified'", cmd => cmd.Parameters.AddWithValue("@lvl", level));
            long blockedAtLevel = Scalar(connection, "SELECT COUNT(*) FROM knowledge_task_v1 t JOIN knowledge_note_v1 n ON n.note_id=t.note_id WHERE n.goal_level=@lvl AND t.status='blocked'", cmd => cmd.Parameters.AddWithValue("@lvl", level));
            coverageByLevel.Add(new { goal_level = level, notes = notesAtLevel, accepted_formulas_or_theorems = acceptedAtLevel, verified_passages = passagesAtLevel, verified_stances = stancesAtLevel, blocked_tasks = blockedAtLevel });
        }
        var blockedTasks = rows.Where(r => Convert.ToString(r[3]) == "blocked").Select(r =>
        {
            var blockedNote = Convert.ToString(r[1]) ?? "";
            var verifiedLinks = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM knowledge_link_v1 l JOIN sci_evidence_passage_v1 p ON l.dst_kind='sci_passage' AND l.dst_id=p.passage_id WHERE l.src_kind='note' AND l.src_id=@nid AND p.review_status='verified'", cmd => cmd.Parameters.AddWithValue("@nid", blockedNote)));
            var acceptedFormulaLinks = Convert.ToInt64(Scalar(connection, "SELECT COUNT(*) FROM knowledge_link_v1 l JOIN math_assertion_v1 a ON l.dst_kind='math_assertion' AND l.dst_id=a.assertion_id JOIN math_acceptance_v1 m ON m.object_kind='assertion' AND m.object_id=a.assertion_id AND m.revoked_at IS NULL WHERE l.src_kind='note' AND l.src_id=@nid", cmd => cmd.Parameters.AddWithValue("@nid", blockedNote)));
            return new
            {
                task_id = r[0],
                note_id = r[1],
                task_kind = r[2],
                result_ref = r[6] is DBNull ? null : r[6],
                linked_verified_passages = verifiedLinks,
                linked_accepted_formula = acceptedFormulaLinks,
                stale_blocker = verifiedLinks > 0
            };
        }).ToList();
        WriteJson(new
        {
            ok = true,
            role = role,
            limit,
            wip_active = activeWip,
            blocked = counts.GetValueOrDefault("blocked", 0),
            stale_blocked = blockedTasks.Count(x => x.stale_blocker),
            counts,
            evidence = new { works = evidenceWorks, verified_passages = verifiedPassages, verified_stances = verifiedStances },
            coverage_by_level = coverageByLevel,
            blocked_tasks = blockedTasks,
            next = new Dictionary<string, object?>
            {
                ["main"] = activeScience,
                ["mathematics"] = math,
                ["literature"] = literature,
                ["lab_external"] = lab
            },
            external_handoffs = new { count = handoffs.Count, items = handoffs }
        });
        return 0;
    }

    private static int KnowledgeSearch(SqliteConnection connection, List<string> args)
    {
        if (args.Count == 0) throw new ArgumentException("usage: knowledge search <text>");
        var query = string.Join(" ", args);
        var rows = QueryAll(connection, "SELECT n.note_id,n.title,n.kind,n.goal_level,n.significance_score,r.body FROM knowledge_note_v1 n JOIN knowledge_note_revision_v1 r ON r.note_id=n.note_id AND r.revision_no=(SELECT MAX(revision_no) FROM knowledge_note_revision_v1 WHERE note_id=n.note_id) WHERE lower(n.title) LIKE @q OR lower(r.body) LIKE @q ORDER BY n.significance_score DESC", cmd => cmd.Parameters.AddWithValue("@q", "%" + query.ToLowerInvariant() + "%"));
        WriteJson(rows.Select(r => new { note_id = r[0], title = r[1], kind = r[2], goal_level = r[3] is DBNull ? null : r[3], significance_score = r[4], snippet = Convert.ToString(r[5]) is string body && body.Length > 240 ? body[..240] : Convert.ToString(r[5]) }).ToList());
        return 0;
    }

    private static bool KnowledgeNoteExists(SqliteConnection connection, SqliteTransaction transaction, string noteId)
    {
        using var cmd = connection.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = "SELECT COUNT(*) FROM knowledge_note_v1 WHERE note_id=@id";
        cmd.Parameters.AddWithValue("@id", noteId);
        return Convert.ToInt64(cmd.ExecuteScalar()) != 0;
    }

    private static void InsertKnowledgeNote(SqliteConnection connection, SqliteTransaction transaction, string noteId, string title, string body, string kind, string? scope, string goalLevel, (int Score, Dictionary<string, object?> Explanation) significance, string createdBy, string? formulaAssertionId, bool enqueueDefaultTasks)
    {
        var now = Now();
        var revId = "knr-" + Guid.NewGuid().ToString("N")[..12];
        var hash = Sha256(title + "\n" + body);
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_note_v1(note_id,title,kind,scope,lifecycle,goal_level,significance_score,significance_json,created_by,created_at,updated_at) VALUES(@id,@title,@kind,@scope,'active',@level,@score,@sig,@by,@now,@now)";
            object storedLevel = string.IsNullOrWhiteSpace(goalLevel) || goalLevel == "unclassified" ? (object)DBNull.Value : goalLevel;
            cmd.Parameters.AddWithValue("@id", noteId); cmd.Parameters.AddWithValue("@title", title); cmd.Parameters.AddWithValue("@kind", kind); cmd.Parameters.AddWithValue("@scope", (object?)scope ?? DBNull.Value); cmd.Parameters.AddWithValue("@level", storedLevel); cmd.Parameters.AddWithValue("@score", significance.Score); cmd.Parameters.AddWithValue("@sig", JsonSerializer.Serialize(significance.Explanation)); cmd.Parameters.AddWithValue("@by", createdBy); cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_note_revision_v1(revision_id,note_id,revision_no,title,body,content_sha256,created_by,created_at) VALUES(@rid,@nid,1,@title,@body,@hash,@by,@now)";
            cmd.Parameters.AddWithValue("@rid", revId); cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@title", title); cmd.Parameters.AddWithValue("@body", body); cmd.Parameters.AddWithValue("@hash", hash); cmd.Parameters.AddWithValue("@by", createdBy); cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "knowledge_note_v1", "note_id", noteId);
        LogV1Row(connection, transaction, "knowledge_note_revision_v1", "revision_id", revId);
        LogEvent(connection, "knowledge.note.added", JsonSerializer.Serialize(new { note_id = noteId, kind, goal_level = goalLevel, significance_score = significance.Score, created_by = createdBy }), transaction);
        if (!string.IsNullOrWhiteSpace(formulaAssertionId))
        {
            var linkId = "kl-" + Guid.NewGuid().ToString("N")[..12];
            using (var cmd = connection.CreateCommand())
            {
                cmd.Transaction = transaction;
                cmd.CommandText = "INSERT INTO knowledge_link_v1(link_id,src_kind,src_id,rel,dst_kind,dst_id,rationale,created_by,created_at) VALUES(@id,'note',@nid,'derived_from','math_assertion',@aid,@r,@by,@now)";
                cmd.Parameters.AddWithValue("@id", linkId); cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@aid", formulaAssertionId); cmd.Parameters.AddWithValue("@r", "Note is derived from accepted formula assertion; record what was established and next questions"); cmd.Parameters.AddWithValue("@by", createdBy); cmd.Parameters.AddWithValue("@now", now);
                cmd.ExecuteNonQuery();
            }
            LogV1Row(connection, transaction, "knowledge_link_v1", "link_id", linkId);
            LogEvent(connection, "knowledge.link.added", JsonSerializer.Serialize(new { link_id = linkId, src_kind = "note", src_id = noteId, rel = "derived_from", dst_kind = "math_assertion", dst_id = formulaAssertionId, created_by = createdBy }), transaction);
        }
        if (enqueueDefaultTasks)
        {
            EnsureKnowledgeTask(connection, transaction, "kt-literature_search-" + noteId, noteId, "literature_search", significance.Score, "Search literature around this note; create Work/Version/Passage/Stance links and flag supports/refutes/qualifies feedback", createdBy);
            EnsureKnowledgeTask(connection, transaction, "kt-lab_decision-" + noteId, noteId, "lab_decision", Math.Max(0, significance.Score - 2), "Decide whether this note contains a short testable prediction for laboratory; if yes create/attach experiment plan", createdBy);
        }
    }

    private static void EnsureKnowledgeTask(SqliteConnection connection, SqliteTransaction transaction, string taskId, string noteId, string kind, int priority, string rationale, string createdBy)
    {
        var existingId = QuerySingle(connection, "SELECT task_id FROM knowledge_task_v1 WHERE task_id=@id OR (note_id=@nid AND task_kind=@kind AND status IN ('pending','in_progress')) ORDER BY CASE WHEN task_id=@id THEN 0 ELSE 1 END, created_at LIMIT 1", cmd =>
        {
            cmd.Transaction = transaction;
            cmd.Parameters.AddWithValue("@id", taskId);
            cmd.Parameters.AddWithValue("@nid", noteId);
            cmd.Parameters.AddWithValue("@kind", kind);
        })?[0] is string found ? found : null;
        if (existingId is not null)
        {
            if (existingId == taskId) return;
            var coalesceNow = Now();
            V1Exec(connection, transaction, "UPDATE knowledge_task_v1 SET priority=MAX(priority,@pr), rationale=@r, updated_at=@now WHERE task_id=@id", cmd => { cmd.Parameters.AddWithValue("@pr", priority); cmd.Parameters.AddWithValue("@r", rationale); cmd.Parameters.AddWithValue("@now", coalesceNow); cmd.Parameters.AddWithValue("@id", existingId); });
            LogV1Row(connection, transaction, "knowledge_task_v1", "task_id", existingId);
            LogEvent(connection, "knowledge.task.coalesced", JsonSerializer.Serialize(new { task_id = existingId, requested_task_id = taskId, note_id = noteId, task_kind = kind, priority, rationale }), transaction);
            return;
        }
        var now = Now();
        using (var cmd = connection.CreateCommand())
        {
            cmd.Transaction = transaction;
            cmd.CommandText = "INSERT INTO knowledge_task_v1(task_id,note_id,task_kind,status,priority,rationale,created_by,created_at,updated_at) VALUES(@id,@nid,@kind,'pending',@pr,@r,@by,@now,@now)";
            cmd.Parameters.AddWithValue("@id", taskId); cmd.Parameters.AddWithValue("@nid", noteId); cmd.Parameters.AddWithValue("@kind", kind); cmd.Parameters.AddWithValue("@pr", priority); cmd.Parameters.AddWithValue("@r", rationale); cmd.Parameters.AddWithValue("@by", createdBy); cmd.Parameters.AddWithValue("@now", now);
            cmd.ExecuteNonQuery();
        }
        LogV1Row(connection, transaction, "knowledge_task_v1", "task_id", taskId);
        LogEvent(connection, "knowledge.task.enqueued", JsonSerializer.Serialize(new { task_id = taskId, note_id = noteId, task_kind = kind, priority, rationale }), transaction);
    }

    private static void OnFormulaAcceptedKnowledgeTrigger(SqliteConnection connection, SqliteTransaction transaction, string assertionId)
    {
        var noteId = "note-auto-" + assertionId;
        if (KnowledgeNoteExists(connection, transaction, noteId)) return;
        var statement = Convert.ToString(QuerySingle(connection, "SELECT statement FROM math_assertion_v1 WHERE assertion_id=@id", cmd => cmd.Parameters.AddWithValue("@id", assertionId))?[0]) ?? assertionId;
        var body = "Auto-created after formula acceptance.\n\nFormula: " + statement + "\n\nWhat we established: (fill in concise meaning and conditions)\nScope and limits: (fill in assumptions, domain, units)\nWhat to check next: (literature or short lab prediction)\n";
        var significance = ComputeKnowledgeSignificance("unclassified", "medium", "medium", "medium", 1);
        InsertKnowledgeNote(connection, transaction, noteId, "Accepted formula: " + assertionId, body, "finding", "auto-created formula note; requires human/agent elaboration", "unclassified", significance, "knowledge-trigger", assertionId, true);
    }

    private static string NormalizeGoalLevel(string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw)) return "unclassified";
        var level = raw.Trim().ToUpperInvariant();
        if (level is not ("L1" or "L2" or "L3" or "L4" or "UNCLASSIFIED")) throw new ArgumentException("goal-level must be L1|L2|L3|L4");
        return level.ToLowerInvariant() == "unclassified" ? "unclassified" : level;
    }

    private static (int Score, Dictionary<string, object?> Explanation) ComputeKnowledgeSignificance(string goalLevel, string novelty, string testability, string cost, int existingLinks)
    {
        static string Norm(string value, string[] allowed, string name) { var v = value.Trim().ToLowerInvariant(); if (!allowed.Contains(v, StringComparer.Ordinal)) throw new ArgumentException(name + " must be one of: " + string.Join("|", allowed)); return v; }
        novelty = Norm(novelty, new[] { "low", "medium", "high" }, "novelty");
        testability = Norm(testability, new[] { "low", "medium", "high" }, "testability");
        cost = Norm(cost, new[] { "low", "medium", "high" }, "cost");
        var goalPoints = goalLevel switch { "L1" => 25, "L2" => 18, "L3" => 12, "L4" => 10, _ => 5 };
        var noveltyPoints = novelty switch { "high" => 25, "medium" => 15, _ => 5 };
        var testabilityPoints = testability switch { "high" => 20, "medium" => 10, _ => 3 };
        var leveragePoints = Math.Min(20, Math.Max(0, existingLinks) * 5);
        var costPenalty = cost switch { "low" => 0, "medium" => 5, _ => 10 };
        var score = Math.Clamp(goalPoints + noveltyPoints + testabilityPoints + leveragePoints - costPenalty, 0, 100);
        var explanation = new Dictionary<string, object?>
        {
            ["policy"] = "transparent heuristic; periodic audit may revise weights; not a truth score",
            ["goal_level"] = goalLevel, ["goal_points"] = goalPoints, ["novelty"] = novelty, ["novelty_points"] = noveltyPoints,
            ["testability"] = testability, ["testability_points"] = testabilityPoints, ["existing_links"] = existingLinks, ["leverage_points"] = leveragePoints,
            ["cost"] = cost, ["cost_penalty"] = costPenalty, ["total"] = score
        };
        return (score, explanation);
    }

    private static bool KnowledgeEndpointExists(SqliteConnection connection, string kind, string id)
    {
        var (table, column) = kind switch
        {
            "note" => ("knowledge_note_v1", "note_id"),
            "math_assertion" => ("math_assertion_v1", "assertion_id"),
            "math_concept" => ("math_concept_v1", "concept_id"),
            "sci_work" => ("sci_work_v1", "work_id"),
            "sci_passage" => ("sci_evidence_passage_v1", "passage_id"),
            "sci_stance" => ("sci_stance_edge_v1", "stance_id"),
            "experiment" => ("experiment_spec", "id"),
            "run" => ("run_manifest", "id"),
            _ => (null, null)
        };
        if (table is null) return false;
        return Scalar(connection, $"SELECT COUNT(*) FROM {table} WHERE {column}=@id", cmd => cmd.Parameters.AddWithValue("@id", id)) > 0;
    }
}
