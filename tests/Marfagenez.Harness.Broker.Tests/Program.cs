using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Marfagenez.Harness.Broker;
using Microsoft.Data.Sqlite;

internal static class Program
{
    private static int _assertions;
    private static readonly DateTimeOffset Now = new(2026, 12, 23, 3, 0, 0, TimeSpan.Zero);
    private const string Digest = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    private static readonly Guid DefaultOperationId = Guid.Parse("00000000-0000-0000-0000-000000000001");

    private static async Task<int> Main()
    {
        try
        {
            var binding = CreateBinding();
            var authority = CreateAuthority();
            Assert(Allowed(Request(), binding, authority), "An explicitly granted task-scoped operation is allowed.");
            Denied(Request(taskId: "other-task"), binding, authority, BrokerDenyReason.TaskMismatch);
            Denied(Request(runId: "other-run"), binding, authority, BrokerDenyReason.RunMismatch);
            Denied(Request(attempt: 2), binding, authority, BrokerDenyReason.AttemptMismatch);
            Denied(Request(bindingDigest: new string('b', 64)), binding, authority, BrokerDenyReason.BindingMismatch);
            Denied(Request(operation: "shell.exec"), binding, authority, BrokerDenyReason.UnknownOperation);
            Denied(Request(operation: BrokerOperations.ArtifactSeal), binding, authority, BrokerDenyReason.CapabilityNotGranted);
            Denied(Request(operation: BrokerOperations.EvidenceRead, sourceId: "source-B"),
                binding, authority, BrokerDenyReason.SourceNotAllowlisted);
            Denied(Request(operation: BrokerOperations.EvidenceRead),
                binding, authority, BrokerDenyReason.SourceNotAllowlisted);
            Denied(Request(declaredBytes: 513), binding, authority, BrokerDenyReason.ByteQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(requestsUsed: 20), BrokerDenyReason.RequestQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(requestsUsed: -1), BrokerDenyReason.RequestQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(bytesUsed: 4097), BrokerDenyReason.ByteQuotaExceeded);
            Denied(Request(), binding, CreateAuthority(revoked: true), BrokerDenyReason.BindingRevoked);
            Denied(Request(), binding, CreateAuthority(status: BrokerRunStatus.Cancelled), BrokerDenyReason.RunNotActive);
            Denied(Request(), CreateBinding(expiresAt: Now), CreateAuthority(), BrokerDenyReason.BindingExpired);
            Denied(Request(), null, authority, BrokerDenyReason.BindingUnavailable);
            Denied(Request(), binding, CreateAuthority(digest: new string('c', 64)), BrokerDenyReason.BindingMismatch);
            Denied(Request(declaredBytes: -1), binding, authority, BrokerDenyReason.InvalidRequest);
            TestWindowsRelativeOpenProbe();
            TestArtifactQuarantine();
            TestEvidenceSnapshotCatalog();
            TestWireCodec();
            TestResponseCodec();
            TestTaskJournalRules();
            await TestIdempotencyLedger();
            await TestRunAuthorityStore();
            await TestDurableArtifactQuarantine();
            await TestLedgerSchemaMigration();
            await TestTaskJournalSchema();
            await TestTaskJournalV1ToV2Migration();
            await TestBrokerTaskHostAuthorityAsync();

            Console.WriteLine($"PASS: {_assertions} broker authorization, task-journal and ledger assertions.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }


    private static void TestTaskJournalRules()
    {
        var checkpoint = new BrokerTaskCheckpoint(
            1, "taskrun-1", "task-1", "run-1", 1, "agent-main", "Main",
            1, 1, "implementation", "Implement bounded recovery",
            ["inspect contracts"], ["add recovery tests"], ["verify restart semantics"],
            ["Use broker-owned state"], ["src/Marfagenez.Harness.Broker/BrokerTaskJournalRules.cs"],
            ["Windows CI passes"], [new BrokerTaskTestResult("unit", "passed", "evidence-1")],
            ["evidence-1"], new string('a', 40), new string('b', 64),
            new BrokerTaskResourceUse(10, 20, 300, 1024),
            new DateTimeOffset(2026, 12, 23, 3, 0, 0, TimeSpan.Zero));
        var options = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
        var json = JsonSerializer.SerializeToUtf8Bytes(checkpoint, options);
        var valid = BrokerTaskJournalRules.ValidateCheckpoint(json);
        Assert(valid.IsValid && valid.CanonicalSha256?.Length == 64,
            "A bounded checkpoint with valid identities, digests and evidence references is accepted and hashed.");
        using (var document = JsonDocument.Parse(json))
        {
            var reordered = new JsonObject();
            foreach (var property in document.RootElement.EnumerateObject().Reverse())
                reordered[property.Name] = JsonNode.Parse(property.Value.GetRawText());
            var reorderedBytes = JsonSerializer.SerializeToUtf8Bytes(reordered);
            var reorderedResult = BrokerTaskJournalRules.ValidateCheckpoint(reorderedBytes);
            Assert(reorderedResult.IsValid && reorderedResult.CanonicalSha256 == valid.CanonicalSha256,
                "Canonical checkpoint hashing is invariant to input JSON property order.");
        }

        Assert(!BrokerTaskJournalRules.ValidateCheckpoint(Encoding.UTF8.GetBytes("{}")).IsValid,
            "An incomplete checkpoint is rejected.");
        Assert(!BrokerTaskJournalRules.ValidateCheckpoint(Encoding.UTF8.GetBytes(
            "{\"schemaVersion\":1,\"schemaVersion\":1}")).IsValid,
            "Duplicate JSON properties are rejected.");
        var unknown = Encoding.UTF8.GetString(json).TrimEnd('}') + ",\"unexpected\":true}";
        Assert(!BrokerTaskJournalRules.ValidateCheckpoint(Encoding.UTF8.GetBytes(unknown)).IsValid,
            "Unknown checkpoint fields are rejected.");
        Assert(!BrokerTaskJournalRules.ValidateCheckpoint(new byte[BrokerTaskJournalRules.MaximumCheckpointBytes + 1]).IsValid,
            "Oversize checkpoint payloads are rejected before parsing.");

        Assert(BrokerTaskJournalRules.IsValidFileClaim("src/module/File.cs"),
            "A normalized repository-relative file claim is accepted.");
        Assert(!BrokerTaskJournalRules.IsValidFileClaim("../outside.txt") &&
               !BrokerTaskJournalRules.IsValidFileClaim("C:/outside.txt") &&
               !BrokerTaskJournalRules.IsValidFileClaim("src/CON.txt") &&
               !BrokerTaskJournalRules.IsValidFileClaim("src/file.cs:secret") &&
               !BrokerTaskJournalRules.IsValidFileClaim("src/naïve.cs"),
            "Traversal, drive/ADS syntax and DOS device names are rejected.");

        var colliding = checkpoint with
        {
            FileClaims = ["src/Module/File.cs", "src/module/file.cs"]
        };
        var collidingJson = JsonSerializer.SerializeToUtf8Bytes(colliding, options);
        Assert(BrokerTaskJournalRules.ValidateCheckpoint(collidingJson).ErrorCode == "CHECKPOINT_FILE_CLAIM_COLLISION",
            "Case-folding collisions in file claims are rejected.");

        Assert(BrokerTaskJournalRules.CanTransition(BrokerTaskRunState.Active, BrokerTaskRunState.Verifying) &&
               BrokerTaskJournalRules.CanTransition(BrokerTaskRunState.Verifying, BrokerTaskRunState.Completed),
            "A task can complete only after entering the verification state.");
        Assert(!BrokerTaskJournalRules.CanTransition(BrokerTaskRunState.Active, BrokerTaskRunState.Completed) &&
               !BrokerTaskJournalRules.CanTransition(BrokerTaskRunState.Completed, BrokerTaskRunState.Active),
            "Direct completion and reopening a terminal task are rejected.");
        Assert(BrokerTaskJournalRules.CanTransition(BrokerTaskAgentState.Active, BrokerTaskAgentState.LeaseExpired) &&
               BrokerTaskJournalRules.CanTransition(BrokerTaskAgentState.LeaseExpired, BrokerTaskAgentState.Ready),
            "A lease-expired agent can be replaced only through the explicit lease renewal transition.");
        Assert(!BrokerTaskJournalRules.CanTransition(BrokerTaskAgentState.Completed, BrokerTaskAgentState.Ready),
            "A terminal agent identity cannot be recycled.");
    }

    private static void TestWindowsRelativeOpenProbe()
    {
        ExpectThrows<ArgumentException>(() => WindowsRelativeOpenProbe.OpenChild(
            new Microsoft.Win32.SafeHandles.SafeFileHandle(IntPtr.Zero, ownsHandle: false),
            "../escape"),
            "The relative-open probe rejects traversal before calling the native API.");
        ExpectThrows<ArgumentException>(() => WindowsRelativeOpenProbe.OpenChild(
            new Microsoft.Win32.SafeHandles.SafeFileHandle(IntPtr.Zero, ownsHandle: false),
            "name:stream"),
            "The relative-open probe rejects alternate data stream syntax.");
        ExpectThrows<ArgumentException>(() => WindowsRelativeOpenProbe.OpenChild(
            new Microsoft.Win32.SafeHandles.SafeFileHandle(IntPtr.Zero, ownsHandle: false),
            "CON.txt"),
            "The relative-open probe rejects reserved DOS device names.");
        ExpectThrows<ArgumentException>(() => WindowsRelativeOpenProbe.OpenChild(
            new Microsoft.Win32.SafeHandles.SafeFileHandle(IntPtr.Zero, ownsHandle: false),
            "naïve"),
            "The relative-open probe rejects non-ASCII names until Unicode normalization policy is explicit.");
        if (!OperatingSystem.IsWindows())
        {
            ExpectThrows<PlatformNotSupportedException>(() => WindowsRelativeOpenProbe.OpenChild(
                new Microsoft.Win32.SafeHandles.SafeFileHandle(new IntPtr(1), ownsHandle: false),
                "child"),
                "The relative-open primitive fails closed outside Windows.");
            return;
        }

        var root = Path.Combine(Path.GetTempPath(), "marfagenez-relative-open-" + Guid.NewGuid().ToString("N"));
        var moved = root + "-moved";
        Directory.CreateDirectory(root);
        try
        {
            File.WriteAllText(Path.Combine(root, "probe.txt"), "anchored");
            using var parent = CreateDirectoryHandleForProbe(root);
            Directory.Move(root, moved);
            Directory.CreateDirectory(root);
            File.WriteAllText(Path.Combine(root, "probe.txt"), "replacement");

            using var child = WindowsRelativeOpenProbe.OpenChild(parent, "probe.txt");
            Assert(!child.IsInvalid && !child.IsClosed,
                "NtCreateFile opens a child relative to a retained directory handle.");
            using var stream = new FileStream(child, FileAccess.Read);
            using var reader = new StreamReader(stream);
            Assert(reader.ReadToEnd() == "anchored",
                "Replacing the original directory path cannot redirect an open anchored to its retained handle.");

            var hardLinkPath = Path.Combine(moved, "probe-hardlink.txt");
            if (!CreateHardLinkForProbe(hardLinkPath, Path.Combine(moved, "probe.txt"), IntPtr.Zero))
                throw new InvalidOperationException("CreateHardLinkW failed: " +
                    System.Runtime.InteropServices.Marshal.GetLastWin32Error());
            using var movedParent = CreateDirectoryHandleForProbe(moved);
            ExpectThrows<InvalidDataException>(() => WindowsRelativeOpenProbe.OpenChild(movedParent, "probe-hardlink.txt"),
                "The handle-relative primitive rejects a file whose NTFS link count is greater than one.");
        }
        finally
        {
            if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
            if (Directory.Exists(moved)) Directory.Delete(moved, recursive: true);
        }
    }

    private static Microsoft.Win32.SafeHandles.SafeFileHandle CreateDirectoryHandleForProbe(string path)
    {
        const uint GenericRead = 0x80000000;
        const uint FileTraverse = 0x00000020;
        const uint ShareRead = 0x00000001;
        const uint ShareWrite = 0x00000002;
        const uint ShareDelete = 0x00000004;
        const uint OpenExisting = 3;
        const uint BackupSemantics = 0x02000000;
        return CreateFileForProbe(path, GenericRead | FileTraverse, ShareRead | ShareWrite | ShareDelete,
            IntPtr.Zero, OpenExisting, BackupSemantics, IntPtr.Zero);
    }

    [System.Runtime.InteropServices.DllImport("kernel32.dll", EntryPoint = "CreateHardLinkW", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
    [return: System.Runtime.InteropServices.MarshalAs(System.Runtime.InteropServices.UnmanagedType.Bool)]
    private static extern bool CreateHardLinkForProbe(string newFileName, string existingFileName, IntPtr securityAttributes);

    [System.Runtime.InteropServices.DllImport("kernel32.dll", EntryPoint = "CreateFileW", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
    private static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFileForProbe(
        string fileName, uint desiredAccess, uint shareMode, IntPtr securityAttributes,
        uint creationDisposition, uint flagsAndAttributes, IntPtr templateFile);

    private static void TestArtifactQuarantine()
    {
        var quarantine = new BrokerArtifactQuarantine(maximumRunBytes: 64);
        var bytes = Encoding.UTF8.GetBytes("{\"answer\":42}");
        var staged = quarantine.Stage("run-1", "artifact-A", "report.json",
            "application/json", bytes, Now);
        Assert(staged.State == BrokerArtifactState.Staged && staged.ContentDigest.Length == 64,
            "Artifact intake creates a private staged record with a kernel-computed digest.");
        Assert(quarantine.Stage("run-1", "artifact-A", "report.json",
            "application/json", bytes, Now) == staged,
            "Exact duplicate artifact intake is idempotent.");
        ExpectThrows<InvalidOperationException>(() => quarantine.Stage("run-2", "artifact-A",
            "report.json", "application/json", bytes, Now),
            "An artifact ID cannot be rebound across runs.");
        Assert(quarantine.Describe("run-2", "artifact-A") is null,
            "A different run cannot discover another run's artifact metadata.");
        ExpectThrows<UnauthorizedAccessException>(() => quarantine.ReadSealed("run-1", "artifact-A"),
            "Staged bytes cannot be read before sealing.");

        var validated = quarantine.Validate("run-1", "artifact-A", "json-validator-v1",
            payload => JsonDocument.Parse(payload).RootElement.GetProperty("answer").GetInt32() == 42);
        Assert(validated.State == BrokerArtifactState.Validated &&
               validated.ValidatorVersion == "json-validator-v1",
            "A trusted validator moves a staged artifact to validated state.");
        ExpectThrows<InvalidOperationException>(() => quarantine.Seal("run-1", "artifact-A", new string('0', 64)),
            "Sealing requires an exact compare-and-swap content digest.");
        var sealedArtifact = quarantine.Seal("run-1", "artifact-A", staged.ContentDigest);
        Assert(sealedArtifact.State == BrokerArtifactState.Sealed &&
               quarantine.Seal("run-1", "artifact-A", staged.ContentDigest) == sealedArtifact,
            "Validated artifacts seal atomically and exact seal retries are idempotent.");
        Assert(quarantine.ReadSealed("run-1", "artifact-A").SequenceEqual(bytes),
            "Only sealed bytes are returned, with integrity rechecked at read time.");

        var rejected = quarantine.Stage("run-1", "artifact-B", "report.json",
            "application/json", Encoding.UTF8.GetBytes("{broken"), Now);
        var rejectedResult = quarantine.Validate("run-1", "artifact-B", "json-validator-v1",
            payload => { try { JsonDocument.Parse(payload); return true; } catch (JsonException) { return false; } });
        Assert(rejected.State == BrokerArtifactState.Staged &&
               rejectedResult.State == BrokerArtifactState.Rejected,
            "A failed content validator leaves the artifact quarantined and non-publishable.");
        ExpectThrows<InvalidOperationException>(() => quarantine.Seal("run-1", "artifact-B", rejected.ContentDigest),
            "Rejected artifacts cannot be sealed.");

        ExpectThrows<ArgumentException>(() => quarantine.Stage("run-1", "artifact-C",
            "../escape", "application/json", bytes, Now),
            "Artifact classes reject path-like values.");
        ExpectThrows<InvalidOperationException>(() => quarantine.Stage("run-1", "artifact-D",
            "report.json", "application/json", new byte[50], Now),
            "Run-scoped quarantine byte quotas are enforced before accepting bytes.");
    }

    private static void TestEvidenceSnapshotCatalog()
    {
        var catalog = new BrokerEvidenceSnapshotCatalog();
        var original = Encoding.UTF8.GetBytes("alpha beta gamma");
        var descriptor = catalog.RegisterSnapshot("source-A", original, "text/plain",
            "snapshot-1", "fixture://trusted-intake/alpha", Now);
        Assert(descriptor.ByteLength == original.Length && descriptor.ContentDigest.Length == 64 &&
               catalog.Count == 1,
            "Trusted intake stores an immutable bounded snapshot with a kernel-computed digest.");

        var request = new BrokerEvidenceReadRequest("task-1", "run-1", 1, Digest,
            Guid.Parse("50000000-0000-0000-0000-000000000001"), "source-A", 0, 512);
        var full = catalog.Resolve(request, CreateBinding(), CreateAuthority(), Now);
        Assert(full.Disposition == BrokerEvidenceReadDisposition.Read && full.IsComplete &&
               full.Content.SequenceEqual(original) && full.Source?.ContentDigest == descriptor.ContentDigest,
            "An allowlisted active run can resolve the complete immutable snapshot by opaque ID.");

        var partial = catalog.Resolve(request with { Offset = 6, MaximumBytes = 4,
            OperationId = Guid.Parse("50000000-0000-0000-0000-000000000002") },
            CreateBinding(), CreateAuthority(), Now);
        Assert(partial.Disposition == BrokerEvidenceReadDisposition.Read && !partial.IsComplete &&
               Encoding.UTF8.GetString(partial.Content) == "beta" && partial.Offset == 6 &&
               partial.TotalLength == original.Length,
            "A bounded range read is explicitly marked incomplete and retains its source locator.");

        var denied = catalog.Resolve(request with { SourceId = "source-B" },
            CreateBinding(), CreateAuthority(), Now);
        Assert(denied.Disposition == BrokerEvidenceReadDisposition.Denied &&
               denied.DenyReason == BrokerDenyReason.SourceNotAllowlisted,
            "An opaque source ID outside the run allowlist is denied before content disclosure.");

        var expired = catalog.Resolve(request, CreateBinding(expiresAt: Now),
            CreateAuthority(), Now);
        Assert(expired.Disposition == BrokerEvidenceReadDisposition.Denied &&
               expired.DenyReason == BrokerDenyReason.BindingExpired,
            "Evidence resolution rechecks current run expiry rather than trusting intake-time authorization.");

        var oversized = catalog.Resolve(request with { MaximumBytes = BrokerEvidenceSnapshotCatalog.MaximumReadBytes + 1 },
            CreateBinding(), CreateAuthority(), Now);
        Assert(oversized.Disposition == BrokerEvidenceReadDisposition.Invalid,
            "Oversized evidence reads are rejected before accessing stored bytes.");

        var unknown = catalog.Resolve(request with { SourceId = "source-missing",
            OperationId = Guid.Parse("50000000-0000-0000-0000-000000000004") },
            CreateBinding(allowedSourceIds: ["source-A", "source-missing"]), CreateAuthority(), Now);
        Assert(unknown.Disposition == BrokerEvidenceReadDisposition.Unknown &&
               unknown.DenyReason == BrokerDenyReason.SourceNotFound,
            "An allowlisted but absent source is UNKNOWN, not a negative evidence finding.");

        var end = catalog.Resolve(request with { Offset = original.Length, MaximumBytes = 1 },
            CreateBinding(), CreateAuthority(), Now);
        Assert(end.Disposition == BrokerEvidenceReadDisposition.Read && !end.IsComplete &&
               end.Content.Length == 0,
            "A zero-byte terminal range is explicit and cannot be confused with missing evidence.");

        var rebindingRejected = false;
        try
        {
            catalog.RegisterSnapshot("source-A", Encoding.UTF8.GetBytes("different bytes"),
                "text/plain", "snapshot-2", "fixture://trusted-intake/other", Now);
        }
        catch (InvalidOperationException)
        {
            rebindingRejected = true;
        }
        Assert(rebindingRejected && catalog.Count == 1,
            "A source ID cannot be rebound to different bytes or provenance.");

        var inputCopy = Encoding.UTF8.GetBytes("immutable input");
        catalog.RegisterSnapshot("source-immutable", inputCopy, "text/plain",
            "snapshot-immutable", "fixture://trusted-intake/immutable", Now);
        inputCopy[0] = (byte)'X';
        var copied = catalog.Resolve(request with { SourceId = "source-immutable",
            OperationId = Guid.Parse("50000000-0000-0000-0000-000000000003"),
            MaximumBytes = 512 }, CreateBinding(allowedSourceIds: ["source-A", "source-immutable"]), CreateAuthority(), Now);
        Assert(copied.Disposition == BrokerEvidenceReadDisposition.Read &&
               Encoding.UTF8.GetString(copied.Content) == "immutable input",
            "The catalog copies caller-owned buffers and cannot be mutated through the intake array.");

        ExpectThrows<ArgumentException>(() => catalog.RegisterSnapshot("../escape",
            original, "text/plain", "snapshot-bad", "fixture://trusted-intake/bad", Now),
            "Path-like source IDs are rejected at trusted intake.");
        ExpectThrows<ArgumentException>(() => catalog.RegisterSnapshot("source-unknown-type",
            original, "application/octet-stream", "snapshot-bad", "fixture://trusted-intake/bad", Now),
            "Unregistered media types are rejected rather than passed through unchecked.");
    }

    private static void TestResponseCodec()
    {
        const string wire = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-response-1","attempt":1,
             "operationId":"40000000-0000-0000-0000-000000000001",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"task.describe","arguments":{}}
            """;
        var request = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(wire)).Request!;
        var responseJson = TaskDescribeResponse(request.OperationId, requestsRemaining: 19);
        var parsed = BrokerResponseCodec.ValidateForRequest(Encoding.UTF8.GetBytes(responseJson), request);
        Assert(parsed.IsValid && parsed.Response?.Quota.RequestsRemaining == 19,
            "A complete task.describe response is decoded and bound to its originating request.");

        var wrongOperation = responseJson.Replace(
            request.OperationId.ToString("D"),
            "40000000-0000-0000-0000-000000000002", StringComparison.Ordinal);
        Assert(!BrokerResponseCodec.ValidateForRequest(Encoding.UTF8.GetBytes(wrongOperation), request).IsValid,
            "Responses carrying another operation ID are rejected.");

        var unknownQuota = responseJson.Replace(
            "\"artifactsRemaining\":0", "\"artifactsRemaining\":0,\"unbounded\":true",
            StringComparison.Ordinal);
        Assert(!BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(unknownQuota)).IsValid,
            "Unknown quota fields are rejected.");

        var malformedResult = responseJson.Replace(
            "\"nonGoals\":[]", "\"nonGoals\":[],\"extra\":true",
            StringComparison.Ordinal);
        Assert(!BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(malformedResult)).IsValid,
            "Operation-specific result objects reject unknown fields.");

        var emptyErrorResult = responseJson.Replace(
            "\"decision\":\"allowed\"", "\"decision\":\"denied\"",
            StringComparison.Ordinal);
        Assert(!BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(emptyErrorResult)).IsValid,
            "Error decisions cannot carry success-shaped result payloads.");

        var duplicate = responseJson.Replace(
            "\"reasonCode\":\"NONE\"", "\"reasonCode\":\"NONE\",\"reasonCode\":\"NONE\"",
            StringComparison.Ordinal);
        Assert(!BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(duplicate)).IsValid,
            "Duplicate response properties are rejected.");

        Assert(!BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(responseJson.Replace(
            "\"schemaVersion\":1", "\"schemaVersion\":2", StringComparison.Ordinal))).IsValid,
            "Unsupported response schema versions are rejected.");
    }

    private static string TaskDescribeResponse(Guid operationId, long requestsRemaining) =>
        JsonSerializer.Serialize(new
        {
            schemaVersion = 1,
            operationId = operationId.ToString("D"),
            bindingDigest = Digest,
            decision = "allowed",
            operation = BrokerOperations.TaskDescribe,
            reasonCode = "NONE",
            result = new
            {
                objective = "verified",
                scope = Array.Empty<string>(),
                acceptance = Array.Empty<string>(),
                nonGoals = Array.Empty<string>()
            },
            quota = new
            {
                requestsRemaining,
                bytesReadRemaining = 4094L,
                artifactBytesRemaining = 0L,
                artifactsRemaining = 0L
            }
        });

    private static async Task TestDurableArtifactQuarantine()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezArtifactQuarantineTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "artifacts.db");
        try
        {
            var runId = "run-artifact-durable";
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            await ledger.RegisterRunAsync(CreateBinding(runId: runId, grantArtifactSeal: true));
            var bytes = Encoding.UTF8.GetBytes("{\"result\":42}");
            var created = DateTimeOffset.UtcNow;
            var staged = await ledger.StageArtifactAsync(runId, "artifact-durable-1",
                "report.json", "application/json", bytes, created);
            Assert(staged.State == BrokerArtifactState.Staged && staged.ContentDigest.Length == 64,
                "Durable artifact intake persists a staged descriptor and kernel-computed digest.");
            var duplicate = await ledger.StageArtifactAsync(runId, "artifact-durable-1",
                "report.json", "application/json", bytes, created);
            Assert(duplicate == staged,
                "An exact durable stage retry is idempotent and preserves its current descriptor.");
            await ExpectThrowsAsync<InvalidOperationException>(
                () => ledger.StageArtifactAsync(runId, "artifact-durable-1",
                    "report.json", "application/json", Encoding.UTF8.GetBytes("changed"), created),
                "Durable artifact IDs cannot be rebound to changed bytes.");

            var validated = await ledger.CompleteArtifactValidationAsync(runId,
                "artifact-durable-1", "json-validator-v1", true);
            Assert(validated.State == BrokerArtifactState.Validated,
                "A trusted external validator result is committed as a durable state transition.");
            await ExpectThrowsAsync<InvalidOperationException>(
                () => ledger.SealArtifactAsync(runId, "artifact-durable-1", new string('0', 64)),
                "Durable sealing rejects an incorrect expected digest.");
            var sealedArtifact = await ledger.SealArtifactAsync(runId,
                "artifact-durable-1", staged.ContentDigest);
            Assert(sealedArtifact.State == BrokerArtifactState.Sealed,
                "A validated durable artifact seals with digest compare-and-swap.");

            var reopened = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var recovered = await reopened.ReadSealedArtifactAsync(runId, "artifact-durable-1");
            Assert(recovered.SequenceEqual(bytes),
                "Sealed artifact bytes and state survive closing and reopening the SQLite ledger.");
            var audit = await reopened.ReadArtifactAuditAsync(runId, "artifact-durable-1");
            Assert(audit.Select(x => x.EventType).SequenceEqual(["STAGED", "VALIDATED", "SEALED", "READ"]) &&
                   await reopened.VerifyArtifactAuditChainAsync(runId, "artifact-durable-1"),
                "Durable artifact lifecycle and reads are recorded in a verifiable per-artifact hash chain.");

            await ExpectThrowsAsync<UnauthorizedAccessException>(
                () => reopened.ReadSealedArtifactAsync("run-other", "artifact-durable-1"),
                "A different run cannot retrieve durable sealed bytes.");
            await reopened.RevokeRunAsync(runId);
            await ExpectThrowsAsync<UnauthorizedAccessException>(
                () => reopened.ReadSealedArtifactAsync(runId, "artifact-durable-1"),
                "Revoked runs cannot retrieve previously sealed artifacts.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); } catch (IOException) { }
        }
    }

    private static async Task TestTaskJournalSchema()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezTaskJournalSchemaTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "journal.db");
        try
        {
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var taskDescription = new BrokerTaskDescription(
                "Persist a bounded task objective",
                ["Use the broker-owned task context", "Keep evidence provenance intact"],
                ["Description is immutable", "Harness receives exact acceptance criteria"],
                ["Do not grant capabilities through descriptive metadata"]);
            var expectedDescription = BrokerTaskDescriptionCodec.Serialize(taskDescription);
            await ledger.RegisterRunAsync(CreateBinding(runId: "journal-run", taskDescription: taskDescription));
            await using var connection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString());
            await connection.OpenAsync();
            await using (var pragmas = connection.CreateCommand())
            {
                pragmas.CommandText = "PRAGMA foreign_keys = ON;";
                await pragmas.ExecuteNonQueryAsync();
            }

            async Task ExecuteAsync(string sql, params (string Name, object Value)[] parameters)
            {
                await using var command = connection.CreateCommand();
                command.CommandText = sql;
                foreach (var parameter in parameters)
                    command.Parameters.AddWithValue(parameter.Name, parameter.Value);
                await command.ExecuteNonQueryAsync();
            }

            async Task<object?> ScalarAsync(string sql)
            {
                await using var command = connection.CreateCommand();
                command.CommandText = sql;
                return await command.ExecuteScalarAsync();
            }

            Assert(string.Equals(Convert.ToString(await ScalarAsync(
                       "SELECT description_json FROM broker_task_descriptions WHERE run_id = 'journal-run';")),
                       expectedDescription.Json, StringComparison.Ordinal) &&
                   string.Equals(Convert.ToString(await ScalarAsync(
                       "SELECT description_digest FROM broker_task_descriptions WHERE run_id = 'journal-run';")),
                       expectedDescription.Digest, StringComparison.Ordinal),
                "Run registration stores the canonical task description and its SHA-256 digest.");
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_descriptions SET description_json = '{}'
                WHERE run_id = 'journal-run';
                """), "Task descriptions are immutable after run registration.");
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                DELETE FROM broker_task_descriptions WHERE run_id = 'journal-run';
                """), "Task descriptions cannot be deleted while their run provenance is retained.");
            await ExpectThrowsAsync<ArgumentException>(() => ledger.RegisterRunAsync(
                CreateBinding(runId: "invalid-description-run",
                    taskDescription: new BrokerTaskDescription(" ", [], [], []))),
                "Invalid task descriptions fail before run registration.");

            Assert(Convert.ToInt64(await ScalarAsync(
                "SELECT schema_version FROM broker_task_journal_meta WHERE singleton = 1;")) == 3,
                "Opening the broker ledger initializes task-journal schema v3.");

            await ExecuteAsync("""
                INSERT INTO broker_task_runs
                    (task_run_id, run_id, task_id, attempt, state, revision, created_at_utc, updated_at_utc)
                VALUES ('taskrun-1', 'journal-run', 'task-1', 1, 'Created', 0, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            await ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-main', 'taskrun-1', 'Main', NULL, 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_runs SET task_id = 'rebound-task', revision = 1,
                    updated_at_utc = '2026-12-23T00:00:01Z'
                WHERE task_run_id = 'taskrun-1';
                """), "Task/run/attempt identity cannot be rebound after task-run creation.");
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-second-main', 'taskrun-1', 'Main', NULL, 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """), "The SQLite partial unique index rejects a second main agent.");
            await ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-planner', 'taskrun-1', 'Planner', 'agent-main', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-invalid-parent', 'taskrun-1', 'Implementer', 'agent-planner', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """), "A subagent cannot delegate to another subagent; its parent must be the main agent.");
            await ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-implementer', 'taskrun-1', 'Implementer', 'agent-main', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            await ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-reviewer', 'taskrun-1', 'Reviewer', 'agent-main', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            await ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-researcher', 'taskrun-1', 'Researcher', 'agent-main', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """);
            Assert(Convert.ToInt64(await ScalarAsync(
                "SELECT COUNT(*) FROM broker_task_agents WHERE task_run_id = 'taskrun-1';")) == 5,
                "The task journal stores one main agent and four direct subagents.");
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_agents
                    (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                VALUES ('agent-sixth', 'taskrun-1', 'Planner', 'agent-main', 'Registered', 1, '2026-12-23T00:00:00Z', '2026-12-23T00:00:00Z');
                """), "The SQLite guard rejects a sixth agent.");

            await ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'Ready'
                WHERE task_run_id = 'taskrun-1';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'Completed'
                WHERE agent_id = 'agent-planner';
                """), "Agent state transitions reject skipping directly from Ready to Completed.");
            await ExecuteAsync("""
                INSERT INTO broker_task_agent_leases
                    (agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc, state)
                VALUES ('agent-main', 1, $digest, '2026-12-23T00:00:00Z', '2099-12-31T23:59:59Z', 'Active');
                """, ("$digest", Digest));
            await ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'Active'
                WHERE agent_id = 'agent-main';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_agent_leases
                    (agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc, state)
                VALUES ('agent-main', 2, $digest, '2026-12-23T00:00:00Z', '2099-12-31T23:59:59Z', 'Active');
                """, ("$digest", Digest)), "Only one active session lease can exist per agent.");
            await ExecuteAsync("""
                UPDATE broker_task_agent_leases SET state = 'Revoked'
                WHERE agent_id = 'agent-main' AND lease_epoch = 1;
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_agent_leases SET state = 'Active'
                WHERE agent_id = 'agent-main' AND lease_epoch = 1;
                """), "A revoked agent lease cannot be reactivated.");
            await ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'LeaseExpired'
                WHERE agent_id = 'agent-main';
                """);
            await ExecuteAsync("""
                UPDATE broker_task_agents SET lease_epoch = 2, state = 'Ready'
                WHERE agent_id = 'agent-main';
                """);
            await ExecuteAsync("""
                INSERT INTO broker_task_agent_leases
                    (agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc, state)
                VALUES ('agent-main', 2, $digest, '2026-12-23T00:00:00Z', '2099-12-31T23:59:59Z', 'Active');
                """, ("$digest", Digest));
            await ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'Active'
                WHERE agent_id = 'agent-main';
                """);
            await ExecuteAsync("""
                UPDATE broker_task_agents SET state = 'Active'
                WHERE task_run_id = 'taskrun-1' AND role <> 'Main';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_agent_leases SET session_binding_digest = $digest
                WHERE agent_id = 'agent-main' AND lease_epoch = 2;
                """, ("$digest", new string('b', 64))),
                "A lease's session identity and expiry cannot be rewritten after issuance.");

            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Completed', revision = 1,
                    updated_at_utc = '2026-12-23T00:01:00Z'
                WHERE task_run_id = 'taskrun-1';
                """), "The SQLite task-state guard rejects direct Created-to-Completed transition.");
            await ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Planned', revision = 1,
                    updated_at_utc = '2026-12-23T00:01:00Z'
                WHERE task_run_id = 'taskrun-1';
                """);
            await ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Active', revision = 2,
                    updated_at_utc = '2026-12-23T00:02:00Z'
                WHERE task_run_id = 'taskrun-1';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Completed', revision = 3,
                    updated_at_utc = '2026-12-23T00:03:00Z'
                WHERE task_run_id = 'taskrun-1';
                """), "The SQLite task-state guard requires verification before completion.");

            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_checkpoints
                    (task_run_id, agent_id, checkpoint_sequence, lease_epoch, phase,
                     payload_json, payload_digest, canonical_sha256, created_at_utc,
                     previous_hash, event_hash)
                VALUES ('taskrun-1', 'agent-main', 1, 1, 'implementation',
                        '{"ok":true}', $digest, $canonical, '2026-12-23T00:02:00Z', $zero, $event);
                """,
                ("$digest", Digest),
                ("$canonical", new string('b', 64)),
                ("$zero", new string('0', 64)),
                ("$event", new string('c', 64))),
                "The v1 checkpoint table remains frozen after migration to schema v3.");
            await ExecuteAsync("""
                INSERT INTO broker_task_file_claims
                    (task_run_id, path_key, display_path, agent_id, claim_mode, created_at_utc)
                VALUES ('taskrun-1', 'SRC/FILE.CS', 'src/file.cs', 'agent-main', 'Exclusive', '2026-12-23T00:02:00Z');
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_file_claims
                    (task_run_id, path_key, display_path, agent_id, claim_mode, created_at_utc)
                VALUES ('taskrun-1', 'SRC/FILE.CS', 'src/file.cs', 'agent-planner', 'SharedReadOnly', '2026-12-23T00:02:00Z');
                """), "An exclusive file claim blocks another agent's shared read claim.");
            await ExecuteAsync("""
                INSERT INTO broker_task_file_claims
                    (task_run_id, path_key, display_path, agent_id, claim_mode, created_at_utc)
                VALUES ('taskrun-1', 'DOCS/PLAN.MD', 'docs/plan.md', 'agent-main', 'SharedReadOnly', '2026-12-23T00:02:00Z');
                """);
            await ExecuteAsync("""
                INSERT INTO broker_task_file_claims
                    (task_run_id, path_key, display_path, agent_id, claim_mode, created_at_utc)
                VALUES ('taskrun-1', 'DOCS/PLAN.MD', 'docs/plan.md', 'agent-planner', 'SharedReadOnly', '2026-12-23T00:02:00Z');
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_file_claims SET claim_mode = 'Exclusive'
                WHERE task_run_id = 'taskrun-1' AND path_key = 'DOCS/PLAN.MD' AND agent_id = 'agent-main';
                """), "File-claim ownership and mode cannot be rewritten in place.");
            Assert(Convert.ToInt64(await ScalarAsync("""
                SELECT COUNT(*) FROM broker_task_file_claims
                WHERE task_run_id = 'taskrun-1' AND path_key = 'DOCS/PLAN.MD';
                """)) == 2, "Multiple agents may hold a shared-read-only file claim.");

            await ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Verifying', revision = 3,
                    updated_at_utc = '2026-12-23T00:03:00Z'
                WHERE task_run_id = 'taskrun-1';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                INSERT INTO broker_task_events
                    (task_run_id, revision, event_type, actor_agent_id, prior_state, next_state,
                     payload_digest, occurred_at_utc, previous_hash, event_hash)
                VALUES ('taskrun-1', 3, 'TASK_STATE_CHANGED', 'agent-main', 'Active', 'Verifying',
                        $digest, '2026-12-23T00:03:00Z', $zero, $event);
                """, ("$digest", Digest), ("$zero", new string('0', 64)), ("$event", new string('d', 64))),
                "The v1 event table remains frozen after migration to schema v3.");
            await ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Completed', revision = 4,
                    updated_at_utc = '2026-12-23T00:04:00Z'
                WHERE task_run_id = 'taskrun-1';
                """);
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_runs SET state = 'Active', revision = 5,
                    updated_at_utc = '2026-12-23T00:05:00Z'
                WHERE task_run_id = 'taskrun-1';
                """), "A terminal task run cannot be reopened.");

            await ExecuteAsync("""
                INSERT INTO broker_task_journal_operations
                    (task_run_id, operation_id, operation_type, request_digest,
                     response_json, response_digest, completed_at_utc)
                VALUES ('taskrun-1', 'op-1', 'checkpoint.append', $digest,
                        '{"accepted":true}', $response, '2026-12-23T00:04:00Z');
                """, ("$digest", Digest), ("$response", new string('e', 64)));
            await ExpectThrowsAsync<SqliteException>(() => ExecuteAsync("""
                UPDATE broker_task_journal_operations SET response_json = '{}'
                WHERE task_run_id = 'taskrun-1' AND operation_id = 'op-1';
                """), "Task-journal idempotency records are immutable.");

            await BrokerIdempotencyLedger.OpenAsync(databasePath);
            Assert(Convert.ToInt64(await ScalarAsync(
                "SELECT schema_version FROM broker_task_journal_meta WHERE singleton = 1;")) == 3,
                "Reopening an existing broker ledger leaves task-journal schema v3 stable.");
        }
        finally
        {
            if (Directory.Exists(root))
                Directory.Delete(root, recursive: true);
        }
    }

    private static async Task TestTaskJournalV1ToV2Migration()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezTaskJournalV1MigrationTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "legacy-journal.db");
        try
        {
            await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            await ledger.RegisterRunAsync(CreateBinding(runId: "migration-journal-run", taskId: "task-migration"));

            await using (var connection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await connection.OpenAsync();
                await using (var pragmas = connection.CreateCommand())
                {
                    pragmas.CommandText = "PRAGMA foreign_keys = ON;";
                    await pragmas.ExecuteNonQueryAsync();
                }
                await using (var unfreeze = connection.CreateCommand())
                {
                    unfreeze.CommandText = """
                        DROP TRIGGER broker_task_events_v1_frozen_insert;
                        DROP TRIGGER broker_task_checkpoints_v1_frozen_insert;
                        """;
                    await unfreeze.ExecuteNonQueryAsync();
                }

                async Task ExecuteAsync(string sql, params (string Name, object Value)[] parameters)
                {
                    await using var command = connection.CreateCommand();
                    command.CommandText = sql;
                    foreach (var parameter in parameters)
                        command.Parameters.AddWithValue(parameter.Name, parameter.Value);
                    await command.ExecuteNonQueryAsync();
                }

                await ExecuteAsync("""
                    INSERT INTO broker_task_runs
                        (task_run_id, run_id, task_id, attempt, state, revision, created_at_utc, updated_at_utc)
                    VALUES ('migration-task-run', 'migration-journal-run', 'task-migration', 1,
                            'Verifying', 1, '2026-12-24T00:00:00Z', '2026-12-24T00:00:01Z');
                    """);
                await ExecuteAsync("""
                    INSERT INTO broker_task_agents
                        (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc)
                    VALUES ('migration-agent-main', 'migration-task-run', 'Main', NULL, 'Active', 1,
                            '2026-12-24T00:00:00Z', '2026-12-24T00:00:01Z');
                    """);
                await ExecuteAsync("""
                    INSERT INTO broker_task_agent_leases
                        (agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc, state)
                    VALUES ('migration-agent-main', 1, $digest, '2026-12-24T00:00:00Z',
                            '2099-12-31T23:59:59Z', 'Active');
                    """, ("$digest", Digest));
                await ExecuteAsync("""
                    INSERT INTO broker_task_events
                        (task_run_id, revision, event_type, actor_agent_id, prior_state, next_state,
                         payload_digest, occurred_at_utc, previous_hash, event_hash)
                    VALUES ('migration-task-run', 1, 'TASK_STATE_CHANGED', 'migration-agent-main',
                            'Active', 'Verifying', $digest, '2026-12-24T00:00:01Z', $zero, $event);
                    """, ("$digest", Digest), ("$zero", new string('0', 64)), ("$event", new string('a', 64)));
                await ExecuteAsync("""
                    INSERT INTO broker_task_checkpoints
                        (task_run_id, agent_id, checkpoint_sequence, lease_epoch, phase,
                         payload_json, payload_digest, canonical_sha256, created_at_utc,
                         previous_hash, event_hash)
                    VALUES ('migration-task-run', 'migration-agent-main', 1, 1, 'verification',
                            '{}', $digest, $canonical, '2026-12-24T00:00:01Z', $zero, $event);
                    """, ("$digest", Digest), ("$canonical", new string('b', 64)),
                    ("$zero", new string('0', 64)), ("$event", new string('c', 64)));

                // Recreate a genuine v1 state: retain all legacy rows, remove only v2 additions.
                await ExecuteAsync("""
                    DROP TABLE broker_task_descriptions;
                    DROP TABLE broker_task_journal_entries;
                    DROP TABLE broker_task_journal_heads;
                    UPDATE broker_task_journal_meta SET schema_version = 1 WHERE singleton = 1;
                    """);
            }

            var migrated = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            Assert(await migrated.VerifyTaskJournalLegacyBaselineAsync("migration-task-run"),
                "Independent recomputation verifies the migrated legacy event/checkpoint set commitment.");

            var checkpoint = new BrokerTaskCheckpoint(
                SchemaVersion: 1,
                TaskRunId: "migration-task-run",
                TaskId: "task-migration",
                RunId: "migration-journal-run",
                Attempt: 1,
                AgentId: "migration-agent-main",
                Role: "Main",
                AgentLeaseEpoch: 1,
                CheckpointSequence: 2,
                Phase: "verification",
                Objective: "Continue the task after the durable migration boundary.",
                CompletedItems: [],
                NextActions: ["verify-recovery"],
                OpenQuestions: [],
                Decisions: [],
                FileClaims: [],
                AcceptanceCriteria: ["checkpoint-is-durable"],
                TestResults: [],
                EvidenceSnapshotIds: [],
                RepositoryCommit: null,
                WorktreePatchDigest: null,
                ResourceUse: new BrokerTaskResourceUse(0, 0, 1, 1),
                CreatedAtUtc: DateTimeOffset.UtcNow);
            var checkpointEnvelope = JsonSerializer.SerializeToUtf8Bytes(new
            {
                schemaVersion = 1,
                taskId = "task-migration",
                runId = "migration-journal-run",
                attempt = 1,
                operationId = Guid.NewGuid(),
                bindingDigest = Digest,
                operation = BrokerOperations.TaskCheckpointAppend,
                arguments = new { checkpoint }
            }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var parsedCheckpointRequest = BrokerWireCodec.Parse(checkpointEnvelope);
            Assert(parsedCheckpointRequest.IsValid && parsedCheckpointRequest.Request is not null,
                "The task checkpoint append wire request passes the strict codec.");
            var actorSession = new BrokerTaskActorSession("migration-agent-main", Digest);
            var appendResult = await migrated.AppendTaskCheckpointAsync(
                parsedCheckpointRequest.Request!, actorSession);
            Assert(appendResult.Disposition == BrokerLedgerDisposition.Executed,
                "A current agent session appends a checkpoint through the authorized broker transaction.");
            var appendResponse = BrokerResponseCodec.Parse(Encoding.UTF8.GetBytes(appendResult.ResponseJson!));
            Assert(appendResponse.IsValid &&
                   appendResponse.Response!.Result.GetProperty("journalSequence").GetInt64() == 1 &&
                   appendResponse.Response.Result.GetProperty("checkpointSequence").GetInt64() == 2,
                "The first v2 entry starts at shared sequence one while preserving the agent checkpoint sequence.");
            var replayResult = await migrated.AppendTaskCheckpointAsync(
                parsedCheckpointRequest.Request!, actorSession);
            Assert(replayResult.Disposition == BrokerLedgerDisposition.Replayed,
                "A checkpoint append replay is idempotent while its agent session remains current.");
            var staleReplay = await migrated.AppendTaskCheckpointAsync(
                parsedCheckpointRequest.Request!,
                new BrokerTaskActorSession("migration-agent-main", new string('9', 64)));
            Assert(staleReplay.Disposition == BrokerLedgerDisposition.Denied &&
                   staleReplay.Authorization?.Reason == BrokerDenyReason.AgentSessionMismatch,
                "A stale session cannot replay a previously accepted checkpoint mutation.");
            Assert(await ScalarLongForPath(databasePath,
                "SELECT COUNT(*) FROM broker_task_journal_entries WHERE task_run_id = 'migration-task-run';") == 1,
                "Checkpoint append and replay create exactly one v2 journal entry.");

            var chainVerification = await migrated.VerifyTaskJournalChainAsync("migration-task-run");
            Assert(chainVerification.IsValid && chainVerification.VerifiedEntries == 1,
                "The v2 chain verifies its legacy anchor, payload digest, sequence and entry hash.");
            Assert(await migrated.ClassifyTaskJournalRecoveryAsync("migration-task-run") ==
                   BrokerTaskJournalRecoveryState.AwaitingHostProcessVerification,
                "A valid journal with an active lease still requires host process-liveness verification.");

            await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var reopened = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var reopenedVerification = await reopened.VerifyTaskJournalChainAsync("migration-task-run");
            Assert(reopenedVerification.IsValid && reopenedVerification.VerifiedEntries == 1,
                "The v2 journal verifies after closing and reopening the broker database.");

            await using (var revoke = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await revoke.OpenAsync();
                await using var revokeCommand = revoke.CreateCommand();
                revokeCommand.CommandText = """
                    UPDATE broker_task_agent_leases SET state = 'Revoked'
                    WHERE agent_id = 'migration-agent-main' AND lease_epoch = 1;
                    UPDATE broker_task_agents SET state = 'LeaseExpired'
                    WHERE agent_id = 'migration-agent-main';
                    """;
                await revokeCommand.ExecuteNonQueryAsync();
            }
            Assert(await reopened.ClassifyTaskJournalRecoveryAsync("migration-task-run") ==
                   BrokerTaskJournalRecoveryState.RecoveryRequired,
                "An intact journal with no active agent lease is classified as requiring recovery.");
            await using (var verify = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadOnly,
                Pooling = false
            }.ToString()))
            {
                await verify.OpenAsync();
                async Task<long> ScalarLong(string sql)
                {
                    await using var command = verify.CreateCommand();
                    command.CommandText = sql;
                    return Convert.ToInt64(await command.ExecuteScalarAsync(), System.Globalization.CultureInfo.InvariantCulture);
                }

                Assert(await ScalarLong("SELECT schema_version FROM broker_task_journal_meta WHERE singleton = 1;") == 3,
                    "A v1 task-journal schema migrates through v2 to v3.");
                Assert(await ScalarLong("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'broker_task_descriptions';") == 1,
                    "The v2-to-v3 migration creates the immutable task-description store.");
                Assert(await ScalarLong("SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name IN ('broker_task_descriptions_no_update', 'broker_task_descriptions_no_delete');") == 2,
                    "The v3 task-description store has update/delete immutability triggers.");
                Assert(await ScalarLong("SELECT COUNT(*) FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';") == 1,
                    "Migration creates one shared-order head for each legacy task run.");
                Assert(await ScalarLong("SELECT legacy_event_count FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';") == 1 &&
                       await ScalarLong("SELECT legacy_checkpoint_count FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';") == 1,
                    "The baseline records the exact legacy event and checkpoint counts.");
                Assert(await ScalarLong("SELECT next_sequence FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';") == 2,
                    "After the first journal append, the shared head advances from sequence one to two.");

                await using var hashCommand = verify.CreateCommand();
                hashCommand.CommandText = """
                    SELECT length(head_hash) = 64 AND length(legacy_baseline_hash) = 64
                           AND head_hash <> legacy_baseline_hash
                    FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';
                    """;
                Assert(Convert.ToInt64(await hashCommand.ExecuteScalarAsync(),
                    System.Globalization.CultureInfo.InvariantCulture) == 1,
                    "The first v2 append advances the head while retaining the 64-character legacy baseline.");
            }

            await using (var frozen = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await frozen.OpenAsync();
                await using var insert = frozen.CreateCommand();
                insert.CommandText = """
                    INSERT INTO broker_task_events
                        (task_run_id, revision, event_type, actor_agent_id, prior_state, next_state,
                         payload_digest, occurred_at_utc, previous_hash, event_hash)
                    VALUES ('migration-task-run', 2, 'TASK_STATE_CHANGED', 'migration-agent-main',
                            'Verifying', 'Completed', $digest, '2026-12-24T00:00:02Z', $zero, $event);
                    """;
                insert.Parameters.AddWithValue("$digest", Digest);
                insert.Parameters.AddWithValue("$zero", new string('0', 64));
                insert.Parameters.AddWithValue("$event", new string('d', 64));
                await ExpectThrowsAsync<SqliteException>(() => insert.ExecuteNonQueryAsync(),
                    "Legacy v1 event inserts are frozen after migration.");
                await using var checkpointInsert = frozen.CreateCommand();
                checkpointInsert.CommandText = """
                    INSERT INTO broker_task_checkpoints
                        (task_run_id, agent_id, checkpoint_sequence, lease_epoch, phase,
                         payload_json, payload_digest, canonical_sha256, created_at_utc,
                         previous_hash, event_hash)
                    VALUES ('migration-task-run', 'migration-agent-main', 2, 1, 'later',
                            '{}', $digest, $canonical, '2026-12-24T00:00:02Z', $zero, $event);
                    """;
                checkpointInsert.Parameters.AddWithValue("$digest", Digest);
                checkpointInsert.Parameters.AddWithValue("$canonical", new string('b', 64));
                checkpointInsert.Parameters.AddWithValue("$zero", new string('0', 64));
                checkpointInsert.Parameters.AddWithValue("$event", new string('e', 64));
                await ExpectThrowsAsync<SqliteException>(() => checkpointInsert.ExecuteNonQueryAsync(),
                    "Legacy v1 checkpoint inserts are frozen after migration.");
                await ExpectThrowsAsync<SqliteException>(() => ExecuteFrozenAsync(frozen, """
                    UPDATE broker_task_journal_heads SET legacy_baseline_hash = $hash
                    WHERE task_run_id = 'migration-task-run';
                    """, ("$hash", new string('8', 64))),
                    "The migrated legacy baseline hash cannot be rewritten.");
                await ExpectThrowsAsync<SqliteException>(() => ExecuteFrozenAsync(frozen, """
                    DELETE FROM broker_task_journal_heads WHERE task_run_id = 'migration-task-run';
                    """),
                    "A task-journal head cannot be deleted.");

            }

            await BrokerIdempotencyLedger.OpenAsync(databasePath);
            await using (var repeat = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadOnly,
                Pooling = false
            }.ToString()))
            {
                await repeat.OpenAsync();
                await using var command = repeat.CreateCommand();
                command.CommandText = """
                    SELECT legacy_baseline_hash FROM broker_task_journal_heads
                    WHERE task_run_id = 'migration-task-run';
                    """;
                var baseline = Convert.ToString(await command.ExecuteScalarAsync(),
                    System.Globalization.CultureInfo.InvariantCulture);
                Assert(baseline is { Length: 64 },
                    "Reopening an already migrated journal preserves its legacy baseline.");
            }

            await using (var tamper = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await tamper.OpenAsync();
                await using var mutate = tamper.CreateCommand();
                mutate.CommandText = """
                    DROP TRIGGER broker_task_events_no_update;
                    UPDATE broker_task_events SET payload_digest = $digest
                    WHERE task_run_id = 'migration-task-run' AND revision = 1;
                    """;
                mutate.Parameters.AddWithValue("$digest", new string('9', 64));
                await mutate.ExecuteNonQueryAsync();
            }
            Assert(!await migrated.VerifyTaskJournalLegacyBaselineAsync("migration-task-run"),
                "An altered retained v1 event invalidates the recomputed legacy baseline.");
            var corruptChain = await migrated.VerifyTaskJournalChainAsync("migration-task-run");
            Assert(!corruptChain.IsValid && corruptChain.ErrorCode == "LEGACY_BASELINE_MISMATCH",
                "The full v2 verifier fails closed when retained v1 history no longer matches its baseline.");
            Assert(await migrated.ClassifyTaskJournalRecoveryAsync("migration-task-run") ==
                   BrokerTaskJournalRecoveryState.Corrupt,
                "A tampered legacy baseline classifies the task journal as corrupt.");

        // A malformed legacy timestamp forces failure after v2 DDL begins.
        // SQLite must roll back both schema and metadata to v1.
        var rollbackPath = Path.Combine(root, "rollback.db");
        await BrokerIdempotencyLedger.OpenAsync(rollbackPath);
        var rollbackLedger = await BrokerIdempotencyLedger.OpenAsync(rollbackPath);
        await rollbackLedger.RegisterRunAsync(CreateBinding(runId: "rollback-journal-run"));
        await using (var rollback = new SqliteConnection(new SqliteConnectionStringBuilder
        {
            DataSource = rollbackPath,
            Mode = SqliteOpenMode.ReadWrite,
            Pooling = false
        }.ToString()))
        {
            await rollback.OpenAsync();
            await using var seed = rollback.CreateCommand();
            seed.CommandText = """
                DROP TRIGGER broker_task_events_v1_frozen_insert;
                DROP TRIGGER broker_task_checkpoints_v1_frozen_insert;
                INSERT INTO broker_task_runs
                    (task_run_id, run_id, task_id, attempt, state, revision, created_at_utc, updated_at_utc)
                VALUES ('rollback-task-run', 'rollback-journal-run', 'task-rollback', 1,
                        'Created', 0, '2026-12-24T00:00:00Z', '2026-12-24T00:00:00Z');
                INSERT INTO broker_task_events
                    (task_run_id, revision, event_type, actor_agent_id, prior_state, next_state,
                     payload_digest, occurred_at_utc, previous_hash, event_hash)
                VALUES ('rollback-task-run', 1, 'TASK_CREATED', NULL, NULL, 'Created',
                        $digest, 'not-a-timestamp', $zero, $event);
                DROP TABLE broker_task_journal_entries;
                DROP TABLE broker_task_journal_heads;
                UPDATE broker_task_journal_meta SET schema_version = 1 WHERE singleton = 1;
                """;
            seed.Parameters.AddWithValue("$digest", Digest);
            seed.Parameters.AddWithValue("$zero", new string('0', 64));
            seed.Parameters.AddWithValue("$event", new string('f', 64));
            await seed.ExecuteNonQueryAsync();
        }

        await ExpectThrowsAsync<FormatException>(
            () => BrokerIdempotencyLedger.OpenAsync(rollbackPath),
            "Malformed legacy timestamps abort the v1-to-v2 migration.");
        await using (var rollbackCheck = new SqliteConnection(new SqliteConnectionStringBuilder
        {
            DataSource = rollbackPath,
            Mode = SqliteOpenMode.ReadOnly,
            Pooling = false
        }.ToString()))
        {
            await rollbackCheck.OpenAsync();
            await using var check = rollbackCheck.CreateCommand();
            check.CommandText = """
                SELECT
                    (SELECT schema_version FROM broker_task_journal_meta WHERE singleton = 1),
                    (SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'broker_task_journal_heads');
                """;
            await using var reader = await check.ExecuteReaderAsync();
            Assert(await reader.ReadAsync() && reader.GetInt64(0) == 1 && reader.GetInt64(1) == 0,
                "A failed v1 migration rolls back v2 tables and retains schema-v1 metadata atomically.");
        }
        }
        finally
        {
            if (Directory.Exists(root))
                Directory.Delete(root, recursive: true);
        }
    }

    private static async Task<long> ScalarLongForPath(string databasePath, string sql)
    {
        await using var connection = new SqliteConnection(new SqliteConnectionStringBuilder
        {
            DataSource = databasePath,
            Mode = SqliteOpenMode.ReadOnly,
            Pooling = false
        }.ToString());
        await connection.OpenAsync();
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        return Convert.ToInt64(await command.ExecuteScalarAsync(),
            System.Globalization.CultureInfo.InvariantCulture);
    }

    private static async Task ExecuteFrozenAsync(
        SqliteConnection connection,
        string sql,
        params (string Name, object Value)[] parameters)
    {
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        foreach (var parameter in parameters)
            command.Parameters.AddWithValue(parameter.Name, parameter.Value);
        await command.ExecuteNonQueryAsync();
    }

    private static async Task TestLedgerSchemaMigration()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezBrokerMigrationTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "migration.db");
        try
        {
            var original = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var originalRequest = new BrokerLedgerRequest(
                "run-migrated", Guid.Parse("30000000-0000-0000-0000-000000000001"),
                Digest, BrokerOperations.TaskDescribe);
            var originalResult = await original.ExecuteAsync(originalRequest, (_, _, _) =>
                Task.FromResult("{\"objective\":\"preserved\",\"scope\":[],\"acceptance\":[],\"nonGoals\":[]}"));
            Assert(originalResult.Disposition == BrokerLedgerDisposition.Executed,
                "A pre-migration ledger fixture is populated with a committed response and audit event.");

            await using (var connection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await connection.OpenAsync();
                await using var downgrade = connection.CreateCommand();
                downgrade.CommandText = """
                    DROP TABLE broker_outbox_dispatch_events;
                    DROP TABLE broker_outbox_dispatch_attempts;
                    DROP TABLE broker_outbox_audit;
                    DROP TABLE broker_outbox;
                    DROP TABLE broker_run_lifecycle_audit;
                    DROP TABLE broker_run_capabilities;
                    DROP TABLE broker_run_sources;
                    DROP TABLE broker_runs;

                    ALTER TABLE broker_audit RENAME TO broker_audit_v2;
                    CREATE TABLE broker_audit (
                        sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id TEXT NOT NULL,
                        operation_id TEXT NOT NULL,
                        request_digest TEXT NOT NULL,
                        operation TEXT NOT NULL,
                        outcome TEXT NOT NULL CHECK(outcome IN
                            ('COMPLETED', 'REPLAYED', 'IDEMPOTENCY_CONFLICT', 'ABORTED')),
                        response_digest TEXT NULL,
                        occurred_at_utc TEXT NOT NULL,
                        previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                        event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
                    );
                    INSERT INTO broker_audit
                        (sequence, run_id, operation_id, request_digest, operation, outcome,
                         response_digest, occurred_at_utc, previous_hash, event_hash)
                    SELECT sequence, run_id, operation_id, request_digest, operation, outcome,
                           response_digest, occurred_at_utc, previous_hash, event_hash
                    FROM broker_audit_v2;
                    DROP TABLE broker_audit_v2;
                    CREATE INDEX broker_audit_run_sequence ON broker_audit(run_id, sequence);
                    PRAGMA user_version = 1;
                    """;
                await downgrade.ExecuteNonQueryAsync();
            }

            var migrated = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var recovered = await migrated.GetAsync(originalRequest.RunId, originalRequest.OperationId);
            Assert(recovered is not null && recovered.ResponseJson == originalResult.ResponseJson &&
                   await migrated.VerifyAuditChainAsync(originalRequest.RunId),
                "Schema v1 migration preserves idempotency responses and the existing audit hash chain.");

            var persistentRun = "run-evidence-persistent";
            await migrated.RegisterRunAsync(CreateBinding(runId: persistentRun,
                allowedSourceIds: ["source-A", "source-B", "source-C"]));
            var evidenceBytes = Encoding.UTF8.GetBytes("alpha beta gamma");
            var evidenceDescriptor = await migrated.RegisterEvidenceSnapshotAsync(persistentRun,
                "source-A", evidenceBytes, "text/plain", "snapshot-persist-1",
                "fixture://trusted-intake/persistent", DateTimeOffset.UtcNow);
            Assert(evidenceDescriptor.ByteLength == evidenceBytes.Length &&
                   evidenceDescriptor.ContentDigest.Length == 64,
                "Persistent evidence intake binds immutable bytes to a kernel-computed digest.");
            var duplicateEvidence = await migrated.RegisterEvidenceSnapshotAsync(persistentRun,
                "source-A", evidenceBytes, "text/plain", "snapshot-persist-1",
                "fixture://trusted-intake/persistent", evidenceDescriptor.CapturedAtUtc);
            Assert(duplicateEvidence == evidenceDescriptor,
                "Exact evidence intake retries are idempotent.");
            await ExpectThrowsAsync<InvalidOperationException>(
                () => migrated.RegisterEvidenceSnapshotAsync(persistentRun, "source-A",
                    Encoding.UTF8.GetBytes("different"), "text/plain", "snapshot-persist-2",
                    "fixture://trusted-intake/changed", evidenceDescriptor.CapturedAtUtc),
                "Persistent evidence IDs cannot be rebound to changed content or provenance.");

            var firstEvidenceRequest = new BrokerEvidenceReadRequest("task-1", persistentRun, 1, Digest,
                Guid.Parse("60000000-0000-0000-0000-000000000001"), "source-A", 0, 512);
            var firstEvidenceRead = await migrated.ResolveEvidenceSnapshotAsync(firstEvidenceRequest);
            Assert(firstEvidenceRead.Disposition == BrokerEvidenceReadDisposition.Read &&
                   firstEvidenceRead.IsComplete && firstEvidenceRead.Content.SequenceEqual(evidenceBytes),
                "Persistent evidence reads reauthorize and return a bounded, digest-verified snapshot.");
            var replayEvidenceRead = await migrated.ResolveEvidenceSnapshotAsync(firstEvidenceRequest);
            Assert(replayEvidenceRead.Disposition == BrokerEvidenceReadDisposition.Read &&
                   replayEvidenceRead.IsReplay && replayEvidenceRead.Content.SequenceEqual(evidenceBytes),
                "An identical evidence read operation replays its persisted response without repeating quota reservation.");
            var conflictEvidenceRead = await migrated.ResolveEvidenceSnapshotAsync(
                firstEvidenceRequest with { Offset = 1 });
            Assert(conflictEvidenceRead.Disposition == BrokerEvidenceReadDisposition.Conflict &&
                   conflictEvidenceRead.DenyReason == BrokerDenyReason.IdempotencyConflict,
                "Reusing an evidence operation ID with a changed range is an idempotency conflict.");

            var missingEvidence = await migrated.ResolveEvidenceSnapshotAsync(new BrokerEvidenceReadRequest(
                "task-1", persistentRun, 1, Digest,
                Guid.Parse("60000000-0000-0000-0000-000000000002"),
                "source-B", 0, 128));
            Assert(missingEvidence.Disposition == BrokerEvidenceReadDisposition.Unknown &&
                   missingEvidence.DenyReason == BrokerDenyReason.SourceNotFound,
                "An allowlisted but absent persistent source is UNKNOWN, not a negative evidence result.");

            await migrated.RegisterEvidenceSnapshotAsync(persistentRun, "source-C",
                Encoding.UTF8.GetBytes("tamper-me"), "text/plain", "snapshot-corrupt-1",
                "fixture://trusted-intake/corrupt", DateTimeOffset.UtcNow);
            await using (var tamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath, Mode = SqliteOpenMode.ReadWrite, Pooling = false
            }.ToString()))
            {
                await tamperConnection.OpenAsync();
                await using var tamper = tamperConnection.CreateCommand();
                tamper.CommandText = "UPDATE broker_evidence_snapshots SET content = $bytes WHERE source_id = 'source-C';";
                tamper.Parameters.AddWithValue("$bytes", Encoding.UTF8.GetBytes("tamper-XX"));
                await tamper.ExecuteNonQueryAsync();
            }

            var restartedLedger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var secondEvidenceRead = await restartedLedger.ResolveEvidenceSnapshotAsync(new BrokerEvidenceReadRequest(
                "task-1", persistentRun, 1, Digest,
                Guid.Parse("60000000-0000-0000-0000-000000000003"),
                "source-A", 6, 4));
            Assert(secondEvidenceRead.Disposition == BrokerEvidenceReadDisposition.Read &&
                   !secondEvidenceRead.IsComplete &&
                   Encoding.UTF8.GetString(secondEvidenceRead.Content) == "beta",
                "Evidence snapshots survive ledger reopen and return explicit partial ranges.");
            var corruptedEvidence = await restartedLedger.ResolveEvidenceSnapshotAsync(new BrokerEvidenceReadRequest(
                "task-1", persistentRun, 1, Digest,
                Guid.Parse("60000000-0000-0000-0000-000000000005"),
                "source-C", 0, 128));
            Assert(corruptedEvidence.Disposition == BrokerEvidenceReadDisposition.Unavailable &&
                   corruptedEvidence.Content.Length == 0,
                "A modified persistent BLOB fails its stored digest check and discloses no bytes.");
            var evidenceAudit = await restartedLedger.ReadEvidenceAuditAsync(persistentRun);
            Assert(evidenceAudit.Count == 6 &&
                   evidenceAudit[0].Outcome == "READ" &&
                   evidenceAudit[1].Outcome == "REPLAYED" &&
                   evidenceAudit[2].Outcome == "IDEMPOTENCY_CONFLICT" &&
                   evidenceAudit[3].Outcome == "UNKNOWN_SOURCE" &&
                   evidenceAudit[4].Outcome == "READ" &&
                   evidenceAudit[5].Outcome == "CONTENT_INVALID" &&
                   await restartedLedger.VerifyEvidenceAuditChainAsync(persistentRun),
                "Evidence reads, including unknown-source probes, are transactionally recorded in a verifiable hash chain.");
            Assert(await restartedLedger.RevokeRunAsync(persistentRun),
                "The kernel can revoke the evidence-owning run.");
            var revokedEvidenceRead = await restartedLedger.ResolveEvidenceSnapshotAsync(new BrokerEvidenceReadRequest(
                "task-1", persistentRun, 1, Digest,
                Guid.Parse("60000000-0000-0000-0000-000000000004"),
                "source-A", 0, 128));
            Assert(revokedEvidenceRead.Disposition == BrokerEvidenceReadDisposition.Denied &&
                   revokedEvidenceRead.DenyReason == BrokerDenyReason.BindingRevoked,
                "Persistent evidence reads recheck revocation after restart and disclose no bytes.");
            var auditAfterRevocation = await restartedLedger.ReadEvidenceAuditAsync(persistentRun);
            Assert(auditAfterRevocation.Count == 7 && auditAfterRevocation[^1].Outcome == "DENIED" &&
                   await restartedLedger.VerifyEvidenceAuditChainAsync(persistentRun),
                "Revoked evidence read attempts are denied, audited and retained in the same verifiable chain.");

            await migrated.RegisterRunAsync(CreateBinding(runId: "run-migrated"));
            Assert((await migrated.ReadRunLifecycleAuditAsync("run-migrated")).Single().EventType == "REGISTERED" &&
                   await migrated.VerifyRunLifecycleAuditAsync("run-migrated"),
                "A v1-to-v5 migrated ledger initializes valid lifecycle, outbox and dispatch-recovery storage for newly registered runs.");
            const string wrongTask = """
                {"schemaVersion":1,"taskId":"different-task","runId":"run-migrated","attempt":1,
                 "operationId":"30000000-0000-0000-0000-000000000002",
                 "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 "operation":"task.describe","arguments":{}}
                """;
            var denied = await migrated.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(wrongTask), (_, _, _) =>
                Task.FromResult("{}"));
            Assert(denied.Disposition == BrokerLedgerDisposition.Denied &&
                   denied.Authorization?.Reason == BrokerDenyReason.TaskMismatch &&
                   await migrated.VerifyAuditChainAsync("run-migrated"),
                "The migrated audit constraint accepts new authorization-denial events.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static async Task TestRunAuthorityStore()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezBrokerAuthorityTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var databasePath = Path.Combine(root, "authority.db");
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var runId = "run-authority-1";
            await ledger.RegisterRunAsync(CreateBinding(runId: runId));
            const string wire = """
                {"schemaVersion":1,"taskId":"task-1","runId":"run-authority-1","attempt":1,
                 "operationId":"20000000-0000-0000-0000-000000000001",
                 "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 "operation":"task.describe","arguments":{}}
                """;
            var executions = 0;
            var first = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(wire), (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult(TaskDescribeResponse(
                    Guid.Parse("20000000-0000-0000-0000-000000000001"), requestsRemaining: 19));
            });
            Assert(first.Disposition == BrokerLedgerDisposition.Executed &&
                   first.Authorization?.IsAllowed == true,
                "A registered active run authorizes and executes an explicitly granted operation.");

            var replay = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(wire), (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{}");
            });
            Assert(replay.Disposition == BrokerLedgerDisposition.Replayed && executions == 1,
                "An authorized replay returns the stored response without consuming execution quota.");

            Assert(await ledger.RevokeRunAsync(runId), "The kernel can revoke an active run binding.");
            var lifecycle = await ledger.ReadRunLifecycleAuditAsync(runId);
            Assert(lifecycle.Count == 2 &&
                   lifecycle[0].EventType == "REGISTERED" &&
                   lifecycle[1].EventType == "REVOKED" &&
                   lifecycle[1].PriorStatus == "Active" &&
                   lifecycle[1].NextStatus == "Active" &&
                   lifecycle[1].Revoked &&
                   await ledger.VerifyRunLifecycleAuditAsync(runId),
                "Run registration and revocation are atomically recorded in a verifiable lifecycle hash chain.");
            Assert(!await ledger.RevokeRunAsync(runId) &&
                   (await ledger.ReadRunLifecycleAuditAsync(runId)).Count == 2,
                "Repeated revocation is idempotent and does not create duplicate lifecycle events.");
            Assert(!await ledger.TransitionRunAsync(runId, BrokerRunStatus.Completed, BrokerRunStatus.Sealed) &&
                   (await ledger.ReadRunLifecycleAuditAsync(runId)).Count == 2,
                "A failed compare-and-swap state transition does not append a false lifecycle event.");
            var revokedReplay = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(wire), (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{}");
            });
            Assert(revokedReplay.Disposition == BrokerLedgerDisposition.Denied &&
                   revokedReplay.Authorization?.Reason == BrokerDenyReason.BindingRevoked &&
                   executions == 1,
                "Revocation is checked before replay and blocks even a previously completed operation.");

            const string sourceWire = """
                {"schemaVersion":1,"taskId":"task-1","runId":"run-source-1","attempt":1,
                 "operationId":"20000000-0000-0000-0000-000000000002",
                 "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 "operation":"evidence.read",
                 "arguments":{"sourceId":"source-B","startLine":1,"endLine":2,"maxBytes":64}}
                """;
            await ledger.RegisterRunAsync(CreateBinding(runId: "run-source-1"));
            var sourceDenied = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(sourceWire), (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{}");
            });
            Assert(sourceDenied.Disposition == BrokerLedgerDisposition.Denied &&
                   sourceDenied.Authorization?.Reason == BrokerDenyReason.SourceNotAllowlisted &&
                   executions == 1,
                "The authority store denies evidence IDs that are not in the immutable run source manifest.");

            var quotaRunId = "run-quota-1";
            await ledger.RegisterRunAsync(CreateBinding(runId: quotaRunId, maximumRequests: 1));
            const string quotaWire = """
                {"schemaVersion":1,"taskId":"task-1","runId":"run-quota-1","attempt":1,
                 "operationId":"20000000-0000-0000-0000-000000000003",
                 "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 "operation":"task.describe","arguments":{}}
                """;
            var aborted = false;
            try
            {
                await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(quotaWire), (_, _, _) =>
                    throw new InvalidOperationException("Simulated authorized handler failure."));
            }
            catch (InvalidOperationException exception) when (exception.Message == "Simulated authorized handler failure.")
            {
                aborted = true;
            }
            Assert(aborted, "A failed authorized handler aborts its transaction.");

            var quotaRetry = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(quotaWire), (_, _, _) =>
                Task.FromResult(TaskDescribeResponse(
                    Guid.Parse("20000000-0000-0000-0000-000000000003"), requestsRemaining: 0)));
            Assert(quotaRetry.Disposition == BrokerLedgerDisposition.Executed,
                "Quota reservation rolls back with a failed operation, allowing the same idempotency key to retry.");

            var exhaustedWire = quotaWire.Replace(
                "20000000-0000-0000-0000-000000000003",
                "20000000-0000-0000-0000-000000000004", StringComparison.Ordinal);
            var quotaExecutions = 0;
            var exhausted = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(exhaustedWire), (_, _, _) =>
            {
                Interlocked.Increment(ref quotaExecutions);
                return Task.FromResult("{}");
            });
            Assert(exhausted.Disposition == BrokerLedgerDisposition.Denied &&
                   exhausted.Authorization?.Reason == BrokerDenyReason.RequestQuotaExceeded &&
                   quotaExecutions == 0,
                "A new operation is denied when the registered per-operation request quota is exhausted.");

            var quotaReplay = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(quotaWire), (_, _, _) =>
            {
                Interlocked.Increment(ref quotaExecutions);
                return Task.FromResult("{}");
            });
            Assert(quotaReplay.Disposition == BrokerLedgerDisposition.Replayed && quotaExecutions == 0,
                "A completed operation remains recoverable by idempotent replay after its execution quota is exhausted.");

            Assert(await ledger.TransitionRunAsync("run-source-1", BrokerRunStatus.Active, BrokerRunStatus.Cancelled),
                "The kernel can move an active run into a terminal cancelled state.");
            var transitionAudit = await ledger.ReadRunLifecycleAuditAsync("run-source-1");
            Assert(transitionAudit.Count == 2 &&
                   transitionAudit[0].EventType == "REGISTERED" &&
                   transitionAudit[1].EventType == "STATE_TRANSITION" &&
                   transitionAudit[1].PriorStatus == "Active" &&
                   transitionAudit[1].NextStatus == "Cancelled" &&
                   await ledger.VerifyRunLifecycleAuditAsync("run-source-1"),
                "State transitions are appended atomically and preserve the previous/next state in the lifecycle chain.");
            await using (var tamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await tamperConnection.OpenAsync();
                await using var tamper = tamperConnection.CreateCommand();
                tamper.CommandText = """
                    UPDATE broker_run_lifecycle_audit
                    SET next_status = 'Active'
                    WHERE run_id = 'run-source-1' AND event_type = 'STATE_TRANSITION';
                    """;
                await tamper.ExecuteNonQueryAsync();
            }
            Assert(!await ledger.VerifyRunLifecycleAuditAsync("run-source-1"),
                "Lifecycle hash-chain verification detects mutation of a retained event.");
            var cancelled = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(sourceWire), (_, _, _) =>
                Task.FromResult("{}"));
            Assert(cancelled.Disposition == BrokerLedgerDisposition.Denied &&
                   cancelled.Authorization?.Reason == BrokerDenyReason.RunNotActive,
                "Terminal run state blocks subsequent broker operations.");

            var audit = await ledger.ReadAuditAsync(quotaRunId);
            Assert(audit.Any(item => item.Outcome == "ABORTED") &&
                   audit.Any(item => item.Outcome == "DENIED") &&
                   await ledger.VerifyAuditChainAsync(quotaRunId),
                "Authorized aborts, quota denials and successful retries are durably hash-chained.");

            const string outboxRun = "run-outbox-1";
            const string outboxOperation = "30000000-0000-0000-0000-000000000001";
            await ledger.RegisterRunAsync(CreateBinding(runId: outboxRun));
            const string outboxWire = """
                {"schemaVersion":1,"taskId":"task-1","runId":"run-outbox-1","attempt":1,
                 "operationId":"30000000-0000-0000-0000-000000000001",
                 "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 "operation":"task.describe","arguments":{}}
                """;
            var effectId = string.Empty;
            var outboxResult = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(outboxWire),
                async (connection, transaction, token) =>
                {
                    effectId = await BrokerIdempotencyLedger.EnqueueOutboxAsync(
                        connection, transaction, outboxRun, Guid.Parse(outboxOperation),
                        "artifact.publish", """{"artifactId":"artifact-1"}""", token);
                    return TaskDescribeResponse(Guid.Parse(outboxOperation), requestsRemaining: 19);
                });
            Assert(outboxResult.Disposition == BrokerLedgerDisposition.Executed &&
                   await ledger.GetOutboxStateAsync(effectId) == "Pending",
                "An outbox intent is committed with its parent broker operation.");
            var outboxReplay = await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(outboxWire),
                (_, _, _) => throw new InvalidOperationException("A replay must not enqueue or execute again."));
            Assert(outboxReplay.Disposition == BrokerLedgerDisposition.Replayed,
                "Idempotent replay does not repeat the outbox enqueue callback.");

            const string rollbackRun = "run-outbox-rollback";
            const string rollbackOperation = "30000000-0000-0000-0000-000000000004";
            await ledger.RegisterRunAsync(CreateBinding(runId: rollbackRun));
            var rollbackWire = outboxWire
                .Replace(outboxRun, rollbackRun, StringComparison.Ordinal)
                .Replace(outboxOperation, rollbackOperation, StringComparison.Ordinal);
            var rolledBack = false;
            var rollbackEffectId = string.Empty;
            try
            {
                await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(rollbackWire),
                    async (connection, transaction, token) =>
                    {
                        rollbackEffectId = await BrokerIdempotencyLedger.EnqueueOutboxAsync(
                            connection, transaction, rollbackRun, Guid.Parse(rollbackOperation),
                            "artifact.publish", """{"artifactId":"must-rollback"}""", token);
                        throw new InvalidOperationException("Simulated failure after outbox enqueue.");
                    });
            }
            catch (InvalidOperationException exception) when (
                exception.Message == "Simulated failure after outbox enqueue.")
            {
                rolledBack = true;
            }
            Assert(rolledBack && await ledger.GetOutboxStateAsync(rollbackEffectId) is null,
                "An outbox intent rolls back with its parent operation when the handler fails.");

            var firstLease = (await ledger.ClaimOutboxAsync(leaseDuration: TimeSpan.FromSeconds(5))).Single();
            Assert(firstLease.EffectId == effectId && firstLease.Attempt == 1 &&
                   firstLease.PayloadDigest.Length == 64 &&
                   await ledger.IsOutboxLeaseDispatchableAsync(effectId, firstLease.LeaseToken),
                "The dispatcher claims a bounded payload with a stable effect ID and payload digest.");
            Assert(!await ledger.AcknowledgeOutboxAsync(effectId, firstLease.LeaseToken, "premature"),
                "A lease alone is not sufficient to acknowledge an external effect as delivered.");
            var firstDispatch = await ledger.BeginOutboxDispatchAsync(effectId, firstLease.LeaseToken);
            Assert(firstDispatch.PayloadDigest == firstLease.PayloadDigest &&
                   await ledger.RecoverOutboxDispatchesAsync() == 1,
                "Startup recovery converts an abandoned dispatch into a durable unknown outcome.");
            Assert(await ledger.FailOutboxAsync(effectId, firstLease.LeaseToken, retryable: true) &&
                   await ledger.GetOutboxStateAsync(effectId) == "Leased",
                "A retryable worker failure cannot requeue an effect after its external dispatch may have started.");
            await Task.Delay(TimeSpan.FromMilliseconds(5200));
            Assert((await ledger.ClaimOutboxAsync(leaseDuration: TimeSpan.FromSeconds(30))).Count == 0,
                "An expired lease is not reclaimed while an external effect may already have started.");
            Assert(await ledger.ResolveOutboxDispatchAsync(effectId, firstDispatch.DispatchToken,
                       "NotApplied", "reconcile:confirmed-not-applied"),
                "Only an explicit trusted reconciliation result can release an ambiguous dispatch for retry.");
            var secondLease = (await ledger.ClaimOutboxAsync(leaseDuration: TimeSpan.FromSeconds(30))).Single();
            Assert(secondLease.EffectId == effectId && secondLease.Attempt == 2 &&
                   !await ledger.AcknowledgeOutboxAsync(effectId, firstLease.LeaseToken, "stale"),
                "A reconciled non-delivery can be retried, while stale workers cannot acknowledge it.");
            _ = await ledger.BeginOutboxDispatchAsync(effectId, secondLease.LeaseToken);
            Assert(await ledger.AcknowledgeOutboxAsync(effectId, secondLease.LeaseToken, "fake-adapter-receipt") &&
                   await ledger.GetOutboxStateAsync(effectId) == "Delivered",
                "Only a recorded current dispatch attempt can acknowledge delivery.");

            var outboxAudit = await ledger.ReadOutboxAuditAsync(effectId);
            Assert(outboxAudit.Select(item => item.EventType).SequenceEqual(
                       ["ENQUEUED", "LEASE_ACQUIRED", "RETRY_SCHEDULED", "LEASE_ACQUIRED", "DELIVERED"]) &&
                   outboxAudit[1].PriorState == "Pending" &&
                   outboxAudit[3].PriorState == "Pending" &&
                   outboxAudit[4].PriorState == "Leased" &&
                   await ledger.VerifyOutboxAuditChainAsync(effectId),
                "Enqueue, reconciliation, lease reclamation and delivery are recorded in an ordered per-effect hash chain.");
            var dispatchEvents = await ledger.ReadOutboxDispatchEventsAsync(effectId);
            Assert(dispatchEvents.Select(item => item.EventType).SequenceEqual(
                       ["DISPATCH_STARTED", "OUTCOME_UNKNOWN", "RESOLVED_NOT_APPLIED",
                        "DISPATCH_STARTED", "RESOLVED_DELIVERED"]) &&
                   await ledger.VerifyOutboxDispatchJournalAsync(effectId),
                "Ambiguous dispatch attempts and trusted reconciliation form a verifiable per-effect journal.");
            await using (var outboxTamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await outboxTamperConnection.OpenAsync();
                await using var tamper = outboxTamperConnection.CreateCommand();
                tamper.CommandText = """
                    UPDATE broker_outbox_audit SET next_state = 'Pending'
                    WHERE effect_id = $effect AND sequence = (
                        SELECT MAX(sequence) FROM broker_outbox_audit WHERE effect_id = $effect);
                    UPDATE broker_outbox_dispatch_events SET state = 'Started'
                    WHERE effect_id = $effect AND sequence = (
                        SELECT MAX(sequence) FROM broker_outbox_dispatch_events WHERE effect_id = $effect);
                    """;
                tamper.Parameters.AddWithValue("$effect", effectId);
                await tamper.ExecuteNonQueryAsync();
            }
            Assert(!await ledger.VerifyOutboxAuditChainAsync(effectId) &&
                   !await ledger.VerifyOutboxDispatchJournalAsync(effectId),
                "Outbox state and dispatch journal verification detect mutation of committed lifecycle events.");

            const string retryOperation = "30000000-0000-0000-0000-000000000003";
            var retryWire = outboxWire.Replace(outboxOperation, retryOperation, StringComparison.Ordinal);
            var retryEffect = string.Empty;
            await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(retryWire),
                async (connection, transaction, token) =>
                {
                    retryEffect = await BrokerIdempotencyLedger.EnqueueOutboxAsync(
                        connection, transaction, outboxRun, Guid.Parse(retryOperation),
                        "artifact.publish", """{"artifactId":"artifact-retry"}""", token);
                    return TaskDescribeResponse(Guid.Parse(retryOperation), requestsRemaining: 17);
                });
            var retryLease = (await ledger.ClaimOutboxAsync()).Single(item => item.EffectId == retryEffect);
            Assert(await ledger.FailOutboxAsync(retryEffect, retryLease.LeaseToken, retryable: true) &&
                   await ledger.GetOutboxStateAsync(retryEffect) == "Pending",
                "A retryable adapter failure returns an active run's effect to Pending.");
            var terminalLease = (await ledger.ClaimOutboxAsync()).Single(item => item.EffectId == retryEffect);
            Assert(await ledger.FailOutboxAsync(retryEffect, terminalLease.LeaseToken, retryable: false) &&
                   await ledger.GetOutboxStateAsync(retryEffect) == "DeadLetter",
                "A non-retryable adapter failure moves the effect to DeadLetter.");

            const string cancelOperation = "30000000-0000-0000-0000-000000000002";
            var cancelWire = outboxWire.Replace(outboxOperation, cancelOperation, StringComparison.Ordinal);
            var pendingEffect = string.Empty;
            await ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes(cancelWire),
                async (connection, transaction, token) =>
                {
                    pendingEffect = await BrokerIdempotencyLedger.EnqueueOutboxAsync(
                        connection, transaction, outboxRun, Guid.Parse(cancelOperation),
                        "artifact.publish", """{"artifactId":"artifact-2"}""", token);
                    return TaskDescribeResponse(Guid.Parse(cancelOperation), requestsRemaining: 18);
                });
            var leasedBeforeRevocation = (await ledger.ClaimOutboxAsync()).Single(item => item.EffectId == pendingEffect);
            Assert(await ledger.RevokeRunAsync(outboxRun) &&
                   !await ledger.IsOutboxLeaseDispatchableAsync(pendingEffect, leasedBeforeRevocation.LeaseToken) &&
                   await ledger.GetOutboxStateAsync(pendingEffect) == "Leased",
                "Revocation blocks a leased effect at the final pre-dispatch authorization check.");

            await ExpectThrowsAsync<InvalidDataException>(
                () => ledger.ExecuteAuthorizedAsync(Encoding.UTF8.GetBytes("{"), (_, _, _) => Task.FromResult("{}")),
                "Malformed raw harness bytes cannot enter the authorized execution path.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static async Task TestIdempotencyLedger()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezBrokerLedgerTests", Guid.NewGuid().ToString("N"));
        var databasePath = Path.Combine(root, "broker.db");
        Directory.CreateDirectory(root);
        try
        {
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var operationId = Guid.Parse("10000000-0000-0000-0000-000000000001");
            var request = new BrokerLedgerRequest(
                "run-ledger-1", operationId, Digest, BrokerOperations.ProgressAppend);
            var executions = 0;

            var first = await ledger.ExecuteAsync(request, async (connection, transaction, cancellationToken) =>
            {
                Interlocked.Increment(ref executions);
                await using var command = connection.CreateCommand();
                command.Transaction = transaction;
                command.CommandText = """
                    CREATE TABLE IF NOT EXISTS broker_test_effects (id INTEGER PRIMARY KEY, value TEXT NOT NULL);
                    INSERT INTO broker_test_effects(value) VALUES ('one');
                    """;
                await command.ExecuteNonQueryAsync(cancellationToken);
                return "{\"ok\":true,\"eventSequence\":1}";
            });
            Assert(first.Disposition == BrokerLedgerDisposition.Executed && first.ResponseJson == "{\"ok\":true,\"eventSequence\":1}",
                "The first operation executes and returns its committed response.");

            var replay = await ledger.ExecuteAsync(request, (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{\"wrong\":true}");
            });
            Assert(replay.Disposition == BrokerLedgerDisposition.Replayed &&
                   replay.ResponseJson == first.ResponseJson && executions == 1,
                "A duplicate key and digest replays the original response without executing again.");

            var conflict = await ledger.ExecuteAsync(request with { RequestDigest = new string('b', 64) }, (_, _, _) =>
            {
                Interlocked.Increment(ref executions);
                return Task.FromResult("{\"wrong\":true}");
            });
            Assert(conflict.Disposition == BrokerLedgerDisposition.Conflict &&
                   conflict.ResponseJson is null && executions == 1,
                "Reusing an operation key with a different digest is a conflict, never a second execution.");

            var recoveredLedger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var recovered = await recoveredLedger.GetAsync(request.RunId, request.OperationId);
            Assert(recovered is not null && recovered.ResponseJson == first.ResponseJson &&
                   recovered.RequestDigest == request.RequestDigest,
                "A committed result survives closing and reopening the broker ledger.");

            var audit = await recoveredLedger.ReadAuditAsync(request.RunId);
            Assert(audit.Count == 3 &&
                   audit.Select(item => item.Outcome).SequenceEqual(
                       ["COMPLETED", "REPLAYED", "IDEMPOTENCY_CONFLICT"]),
                "Completion, replay and digest conflict are durably audited in order.");
            Assert(await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "The per-run audit hash chain verifies after committed operations.");

            var concurrentRequest = request with
            {
                OperationId = Guid.Parse("10000000-0000-0000-0000-000000000002"),
                RequestDigest = new string('c', 64)
            };
            var concurrentExecutions = 0;
            var concurrentResults = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
                recoveredLedger.ExecuteAsync(concurrentRequest, async (_, _, cancellationToken) =>
                {
                    Interlocked.Increment(ref concurrentExecutions);
                    await Task.Delay(25, cancellationToken);
                    return "{\"ok\":true}";
                })));
            Assert(concurrentExecutions == 1 &&
                   concurrentResults.Count(item => item.Disposition == BrokerLedgerDisposition.Executed) == 1 &&
                   concurrentResults.Count(item => item.Disposition == BrokerLedgerDisposition.Replayed) == 7,
                "Concurrent duplicate requests serialize to exactly one execution and seven replays.");

            var retryRequest = request with
            {
                OperationId = Guid.Parse("10000000-0000-0000-0000-000000000003"),
                RequestDigest = new string('d', 64)
            };
            var rolledBack = false;
            try
            {
                await recoveredLedger.ExecuteAsync(retryRequest, async (connection, transaction, cancellationToken) =>
                {
                    await using var command = connection.CreateCommand();
                    command.Transaction = transaction;
                    command.CommandText = """
                        CREATE TABLE IF NOT EXISTS broker_rollback_probe (id INTEGER PRIMARY KEY);
                        INSERT INTO broker_rollback_probe DEFAULT VALUES;
                        """;
                    await command.ExecuteNonQueryAsync(cancellationToken);
                    throw new InvalidOperationException("Simulated crash before commit.");
                });
            }
            catch (InvalidOperationException exception) when (exception.Message == "Simulated crash before commit.")
            {
                rolledBack = true;
            }
            Assert(rolledBack && await recoveredLedger.GetAsync(retryRequest.RunId, retryRequest.OperationId) is null,
                "A handler failure rolls back the idempotency record and transactional side effects.");

            var retried = await recoveredLedger.ExecuteAsync(retryRequest, (_, _, _) =>
                Task.FromResult("{\"recovered\":true}"));
            Assert(retried.Disposition == BrokerLedgerDisposition.Executed,
                "A request whose transaction rolled back can safely retry with the same idempotency key.");

            var completeAudit = await recoveredLedger.ReadAuditAsync(request.RunId);
            Assert(completeAudit.Any(item => item.Outcome == "ABORTED"),
                "A rolled-back operation attempt is recorded as aborted without consuming its idempotency key.");
            Assert(await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "The audit chain remains valid after concurrent replays and a retried transaction.");

            await using (var tamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await tamperConnection.OpenAsync();
                await using var tamper = tamperConnection.CreateCommand();
                tamper.CommandText = """
                    UPDATE broker_audit SET outcome = 'REPLAYED'
                    WHERE sequence = (SELECT MIN(sequence) FROM broker_audit WHERE run_id = 'run-ledger-1');
                    """;
                await tamper.ExecuteNonQueryAsync();
            }
            Assert(!await recoveredLedger.VerifyAuditChainAsync(request.RunId),
                "Audit verification detects mutation of a previously committed event.");

            await using (var responseTamperConnection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = databasePath,
                Mode = SqliteOpenMode.ReadWrite,
                Pooling = false
            }.ToString()))
            {
                await responseTamperConnection.OpenAsync();
                await using var tamper = responseTamperConnection.CreateCommand();
                tamper.CommandText = """
                    UPDATE broker_idempotency SET response_json = '{"tampered":true}'
                    WHERE run_id = 'run-ledger-1';
                    """;
                await tamper.ExecuteNonQueryAsync();
            }
            await ExpectThrowsAsync<InvalidDataException>(
                () => recoveredLedger.GetAsync(request.RunId, request.OperationId),
                "A modified persisted response is rejected before it can be replayed.");

            await ExpectThrowsAsync<ArgumentException>(
                () => BrokerIdempotencyLedger.OpenAsync(@"\\server\share\broker.db"),
                "UNC database paths are rejected; the ledger must live on a local kernel-owned volume.");
            await ExpectThrowsAsync<ArgumentException>(
                () => BrokerIdempotencyLedger.OpenAsync(databasePath + ":untrusted-stream"),
                "Alternate data stream paths are rejected for the broker ledger.");
            await ExpectThrowsAsync<ArgumentException>(
                () => recoveredLedger.ExecuteAsync(request with { RequestDigest = "not-a-digest" },
                    (_, _, _) => Task.FromResult("{}")),
                "Malformed request digests are rejected before opening a write transaction.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static void ExpectThrows<TException>(Action action, string message)
        where TException : Exception
    {
        try
        {
            action();
        }
        catch (TException)
        {
            Assert(true, message);
            return;
        }
        throw new InvalidOperationException(message);
    }

    private static async Task ExpectThrowsAsync<TException>(Func<Task> action, string message)
        where TException : Exception
    {
        try
        {
            await action();
        }
        catch (TException)
        {
            Assert(true, message);
            return;
        }
        throw new InvalidOperationException(message);
    }

    private static void TestWireCodec()
    {
        const string valid = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000001",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"task.describe","arguments":{}}
            """;
        var parsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid));
        Assert(parsed.IsValid && parsed.Request?.Operation == BrokerOperations.TaskDescribe,
            "A valid v1 task.describe envelope is decoded.");

        const string reordered = """
            {"arguments":{},"operation":"task.describe","bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operationId":"00000000-0000-0000-0000-000000000001","attempt":1,"runId":"run-1","taskId":"task-1","schemaVersion":1}
            """;
        var reorderedParsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(reordered));
        Assert(parsed.Request is not null && reorderedParsed.Request is not null &&
               parsed.Request.ComputeCanonicalDigest() == reorderedParsed.Request.ComputeCanonicalDigest(),
            "Canonical request digests are independent of JSON property order and whitespace.");
        Assert(parsed.Request is not null &&
               parsed.Request.ToLedgerRequest().RequestDigest == parsed.Request.ComputeCanonicalDigest(),
            "The trusted broker derives the idempotency digest from the validated wire request.");

        const string evidence = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000002",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"evidence.read",
             "arguments":{"sourceId":"source-A","startLine":2,"endLine":8,"maxBytes":128}}
            """;
        var evidenceParsed = BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(evidence));
        Assert(evidenceParsed.IsValid,
            "Evidence reads require a bounded opaque source locator and valid line/byte ranges.");
        Assert(evidenceParsed.Request is not null &&
               BrokerAuthorization.Evaluate(evidenceParsed.Request.ToAuthorizationRequest(),
                   CreateBinding(), CreateAuthority(), Now).IsAllowed,
            "A structurally valid evidence request is passed into the same task-scoped authorization policy.");

        const string artifactStage = """
            {"schemaVersion":1,"taskId":"task-1","runId":"run-1","attempt":1,
             "operationId":"00000000-0000-0000-0000-000000000003",
             "bindingDigest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
             "operation":"artifact.stage",
             "arguments":{"artifactClass":"report.json","mediaType":"application/json","contentLength":12}}
            """;
        Assert(BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(artifactStage)).IsValid,
            "Artifact staging accepts a bounded content declaration with a syntactically valid media type.");
        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(artifactStage.Replace(
            "application/json", "application/json/extra", StringComparison.Ordinal))).IsValid,
            "Artifact media types reject additional path separators.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{},\"extra\":true", StringComparison.Ordinal))).IsValid,
            "Unknown top-level properties are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{},\"arguments\":{}", StringComparison.Ordinal))).IsValid,
            "Duplicate JSON properties are rejected rather than relying on last-value-wins parsing.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"operation\":\"task.describe\"", "\"operation\":\"shell.exec\"", StringComparison.Ordinal))).IsValid,
            "Unknown operation names are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{\"unexpected\":1}", StringComparison.Ordinal))).IsValid,
            "Operation-specific unknown arguments are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"operationId\":\"00000000-0000-0000-0000-000000000001\"",
            "\"operationId\":\"not-a-uuid\"", StringComparison.Ordinal))).IsValid,
            "Non-UUID operation identifiers are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"schemaVersion\":1", "\"schemaVersion\":2", StringComparison.Ordinal))).IsValid,
            "Unknown schema versions are rejected.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "00000000-0000-0000-0000-000000000001",
            "00000000-0000-0000-0000-000000000000", StringComparison.Ordinal))).IsValid,
            "The nil UUID cannot be used as an idempotency key.");

        Denied(Request(operationId: Guid.Empty), CreateBinding(), CreateAuthority(),
            BrokerDenyReason.InvalidRequest);

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes(valid.Replace(
            "\"arguments\":{}", "\"arguments\":{\"maxBytes\":0}", StringComparison.Ordinal))).IsValid,
            "Arguments are validated against the selected operation, not just the envelope.");

        Assert(!BrokerWireCodec.Parse(Encoding.UTF8.GetBytes("{")).IsValid,
            "Malformed JSON is rejected without escaping the parser boundary.");

        Assert(!BrokerWireCodec.Parse(new byte[BrokerWireCodec.MaximumRequestBytes + 1]).IsValid,
            "Oversized wire requests are rejected before JSON parsing.");
    }

    private static async Task TestBrokerTaskHostAuthorityAsync()
    {
        var root = Path.Combine(Path.GetTempPath(), "MarfagenezBrokerTaskHostAuthorityTests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        var databasePath = Path.Combine(root, "task-host.db");
        try
        {
            var ledger = await BrokerIdempotencyLedger.OpenAsync(databasePath);
            var binding = CreateBinding(runId: "host-run-1", taskId: "host-task-1", allowedSourceIds: []);
            await ledger.RegisterRunAsync(binding);
            var task = await ledger.CreateTaskRunAsync(binding.RunId, "host-task-run-1", "host-main-1");
            Assert(task.TaskId == binding.TaskId && task.Attempt == binding.Attempt,
                "Broker-owned task bootstrap derives task identity and attempt from the registered run authority.");

            var worker = await ledger.RegisterTaskAgentAsync(task.TaskRunId, "host-planner-1", "Planner", task.MainAgentId);
            Assert(worker.Role == "Planner" && worker.ParentAgentId == task.MainAgentId && worker.LeaseEpoch == 1,
                "Broker registers a typed worker as a direct child of Main.");
            await ExpectThrowsAsync<InvalidOperationException>(
                () => ledger.RegisterTaskAgentAsync(task.TaskRunId, "host-planner-2", "Planner", task.MainAgentId),
                "Broker rejects duplicate worker roles.");

            var mainSession = await ledger.IssueTaskAgentSessionAsync(
                task.TaskRunId, task.MainAgentId, 12001, DateTimeOffset.UtcNow.AddSeconds(-2),
                "native-main-session", "host-instance-1");
            var workerSession = await ledger.IssueTaskAgentSessionAsync(
                task.TaskRunId, worker.AgentId, 12002, DateTimeOffset.UtcNow.AddSeconds(-2),
                "native-planner-session", "host-instance-1");
            Assert(mainSession.LeaseEpoch == 1 && workerSession.LeaseEpoch == 1 &&
                   mainSession.SessionBindingDigest != workerSession.SessionBindingDigest,
                "Broker issues distinct unguessable leases bound to process, start time, native session and host instance.");

            var checkpoint = new BrokerTaskCheckpoint(
                SchemaVersion: 1,
                TaskRunId: task.TaskRunId,
                TaskId: task.TaskId,
                RunId: task.RunId,
                Attempt: task.Attempt,
                AgentId: task.MainAgentId,
                Role: "Main",
                AgentLeaseEpoch: mainSession.LeaseEpoch,
                CheckpointSequence: 1,
                Phase: "planning",
                Objective: "Persist a broker-issued main-agent checkpoint.",
                CompletedItems: [],
                NextActions: ["continue-host-integration"],
                OpenQuestions: [],
                Decisions: [],
                FileClaims: [],
                AcceptanceCriteria: ["checkpoint-is-verified"],
                TestResults: [],
                EvidenceSnapshotIds: [],
                RepositoryCommit: null,
                WorktreePatchDigest: null,
                ResourceUse: new BrokerTaskResourceUse(0, 0, 1, 1),
                CreatedAtUtc: DateTimeOffset.UtcNow);
            var envelope = JsonSerializer.SerializeToUtf8Bytes(new
            {
                schemaVersion = 1,
                taskId = task.TaskId,
                runId = task.RunId,
                attempt = task.Attempt,
                operationId = Guid.NewGuid(),
                bindingDigest = binding.Digest,
                operation = BrokerOperations.TaskCheckpointAppend,
                arguments = new { checkpoint }
            }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var parsed = BrokerWireCodec.Parse(envelope);
            Assert(parsed.IsValid && parsed.Request is not null,
                "Host-generated checkpoint request passes the strict broker wire codec.");
            var appended = await ledger.AppendTaskCheckpointAsync(parsed.Request!, mainSession);
            Assert(appended.Disposition == BrokerLedgerDisposition.Executed,
                "A broker-issued ACP session can append a checkpoint through the authorized transaction.");

            Assert(await ledger.RevokeTaskAgentSessionAsync(task.TaskRunId, workerSession),
                "Worker lease can be revoked by its trusted host context.");
            Assert(await ledger.RevokeTaskAgentSessionAsync(task.TaskRunId, mainSession),
                "Main lease can be revoked by its trusted host context.");
            var staleReplay = await ledger.AppendTaskCheckpointAsync(parsed.Request!, mainSession);
            Assert(staleReplay.Disposition == BrokerLedgerDisposition.Denied &&
                   staleReplay.Authorization?.Reason == BrokerDenyReason.AgentSessionMismatch,
                "A revoked main session cannot replay a checkpoint mutation.");

            var verification = await ledger.VerifyTaskJournalChainAsync(task.TaskRunId);
            Assert(verification.IsValid && verification.VerifiedEntries >= 10,
                "Task creation, agent registration, lease lifecycle and checkpoint form one verified v2 journal chain.");
            Assert(await ledger.ClassifyTaskJournalRecoveryAsync(task.TaskRunId) ==
                   BrokerTaskJournalRecoveryState.RecoveryRequired,
                "A task with no active agent lease is classified for recovery rather than silently resumed.");

            var recoveryBinding = CreateBinding(runId: "recovery-run-1", taskId: "recovery-task-1", allowedSourceIds: []);
            await ledger.RegisterRunAsync(recoveryBinding);
            var recoveryTask = await ledger.CreateTaskRunAsync(
                recoveryBinding.RunId, "recovery-task-run-1", "recovery-main-1");
            var recoverySession = await ledger.IssueTaskAgentSessionAsync(
                recoveryTask.TaskRunId, recoveryTask.MainAgentId, 12003,
                DateTimeOffset.UtcNow.AddSeconds(-1), "recovery-native-session", "host-instance-before-restart");
            var recoveryCheckpoint = new BrokerTaskCheckpoint(
                SchemaVersion: 1,
                TaskRunId: recoveryTask.TaskRunId,
                TaskId: recoveryTask.TaskId,
                RunId: recoveryTask.RunId,
                Attempt: recoveryTask.Attempt,
                AgentId: recoveryTask.MainAgentId,
                Role: "Main",
                AgentLeaseEpoch: recoverySession.LeaseEpoch,
                CheckpointSequence: 1,
                Phase: "planning",
                Objective: "Preserve checkpoint but require a new trusted host after restart.",
                CompletedItems: ["checkpoint-written"],
                NextActions: ["verify-process-identity-before-resume"],
                OpenQuestions: [],
                Decisions: [],
                FileClaims: [],
                AcceptanceCriteria: ["old-lease-revoked", "task-recovery-required"],
                TestResults: [],
                EvidenceSnapshotIds: [],
                RepositoryCommit: null,
                WorktreePatchDigest: null,
                ResourceUse: new BrokerTaskResourceUse(0, 0, 1, 1),
                CreatedAtUtc: DateTimeOffset.UtcNow);
            var recoveryEnvelope = JsonSerializer.SerializeToUtf8Bytes(new
            {
                schemaVersion = 1,
                taskId = recoveryTask.TaskId,
                runId = recoveryTask.RunId,
                attempt = recoveryTask.Attempt,
                operationId = Guid.NewGuid(),
                bindingDigest = recoveryBinding.Digest,
                operation = BrokerOperations.TaskCheckpointAppend,
                arguments = new { checkpoint = recoveryCheckpoint }
            }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var recoveryParsed = BrokerWireCodec.Parse(recoveryEnvelope);
            Assert(recoveryParsed.IsValid && recoveryParsed.Request is not null,
                "Recovery fixture checkpoint passes the strict broker wire codec.");
            Assert((await ledger.AppendTaskCheckpointAsync(recoveryParsed.Request!, recoverySession)).Disposition ==
                   BrokerLedgerDisposition.Executed,
                "Checkpoint is committed before host restart quarantine.");

            await ledger.QuarantineTaskRunAfterHostRestartAsync(recoveryTask.TaskRunId);
            Assert(await ledger.ClassifyTaskJournalRecoveryAsync(recoveryTask.TaskRunId) ==
                   BrokerTaskJournalRecoveryState.RecoveryRequired,
                "The public host-startup entry point quarantines a task without process/job proof and exposes RecoveryRequired.");
            var recoveryVerification = await ledger.VerifyTaskJournalChainAsync(recoveryTask.TaskRunId);
            Assert(recoveryVerification.IsValid && recoveryVerification.VerifiedEntries >= 8,
                "Recovery quarantine preserves the checkpoint and appends lease/task recovery events to the verified journal.");
            Assert(await ledger.ClassifyTaskJournalRecoveryAsync(recoveryTask.TaskRunId) ==
                   BrokerTaskJournalRecoveryState.RecoveryRequired,
                "Recovery quarantine remains visible to the journal recovery classifier.");
            Assert(!await ledger.RevokeTaskAgentSessionAsync(recoveryTask.TaskRunId, recoverySession),
                "A pre-restart actor session cannot revoke or reuse its already-quarantined lease.");
            Assert(await ledger.QuarantineTaskRunForRecoveryAsync(recoveryTask.TaskRunId, "HOST_RESTART") ==
                   BrokerTaskJournalRecoveryState.RecoveryRequired,
                "Repeated host-restart quarantine is idempotent and does not append duplicate recovery transitions.");
        }
        finally
        {
            try { Directory.Delete(root, recursive: true); } catch (IOException) { }
        }
    }

    private static BrokerRunBinding CreateBinding(DateTimeOffset? expiresAt = null, string runId = "run-1", long maximumRequests = 20, IEnumerable<string>? allowedSourceIds = null, bool grantArtifactSeal = false, string taskId = "task-1", BrokerTaskDescription? taskDescription = null)
    {
        var grants = new Dictionary<string, BrokerCapabilityGrant>(StringComparer.Ordinal)
        {
            [BrokerOperations.TaskDescribe] = new(maximumRequests, 512, 4096),
            [BrokerOperations.EvidenceRead] = new(maximumRequests, 512, 4096),
            [BrokerOperations.ArtifactStage] = new(maximumRequests, 512, 4096),
            [BrokerOperations.TaskCheckpointAppend] = new(maximumRequests, BrokerTaskJournalRules.MaximumCheckpointBytes, 262_144),
        };
        if (grantArtifactSeal)
            grants[BrokerOperations.ArtifactSeal] = new(maximumRequests, 0, 0);
        return new BrokerRunBinding(
            taskId, runId, 1, Digest, expiresAt ?? DateTimeOffset.UtcNow.AddHours(1),
            grants.Keys, grants, allowedSourceIds ?? ["source-A"], taskDescription);
    }

    private static BrokerRunAuthority CreateAuthority(
        string? digest = null,
        BrokerRunStatus status = BrokerRunStatus.Active,
        bool revoked = false,
        long requestsUsed = 0,
        long bytesUsed = 0) =>
        new("task-1", "run-1", 1, digest ?? Digest, status, revoked, requestsUsed, bytesUsed);

    private static BrokerAuthorizationRequest Request(
        string operation = BrokerOperations.TaskDescribe,
        string taskId = "task-1",
        string runId = "run-1",
        int attempt = 1,
        string bindingDigest = Digest,
        string? sourceId = null,
        long declaredBytes = 0,
        Guid? operationId = null) =>
        new(operation, operationId ?? DefaultOperationId, taskId, runId, attempt,
            bindingDigest, sourceId, declaredBytes);

    private static bool Allowed(
        BrokerAuthorizationRequest request,
        BrokerRunBinding binding,
        BrokerRunAuthority authority)
    {
        var result = BrokerAuthorization.Evaluate(request, binding, authority, Now);
        Assert(result.Decision == BrokerDecision.Allowed && result.Reason == BrokerDenyReason.None,
            "Expected request to be allowed.");
        return result.IsAllowed;
    }

    private static void Denied(
        BrokerAuthorizationRequest request,
        BrokerRunBinding? binding,
        BrokerRunAuthority? authority,
        BrokerDenyReason expected)
    {
        var result = BrokerAuthorization.Evaluate(request, binding, authority, Now);
        var expectedDecision = expected switch
        {
            BrokerDenyReason.UnknownOperation => BrokerDecision.Unknown,
            BrokerDenyReason.BindingUnavailable => BrokerDecision.Unavailable,
            BrokerDenyReason.InvalidRequest => BrokerDecision.Invalid,
            _ => BrokerDecision.Denied
        };
        Assert(result.Decision == expectedDecision && result.Reason == expected,
            $"Expected {expectedDecision}/{expected}, received {result.Decision}/{result.Reason}.");
    }

    private static void Assert(bool condition, string message)
    {
        _assertions++;
        if (!condition)
            throw new InvalidOperationException(message);
    }
}
