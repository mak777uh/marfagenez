using System.Security.Cryptography;
using System.Text.Json;
using Marfagenez.Science.Core;

internal static class Program
{
    private static int _assertions;

    private static int Main(string[] args)
    {
        try
        {
            var configPath = ReadConfigPath(args);
            var configBytes = File.ReadAllBytes(configPath);
            var configHash = Convert.ToHexString(SHA256.HashData(configBytes)).ToLowerInvariant();
            var options = new JsonSerializerOptions(JsonSerializerDefaults.Web)
            {
                PropertyNameCaseInsensitive = true
            };
            var experiment = JsonSerializer.Deserialize<ExperimentDefinition>(configBytes, options)
                ?? throw new InvalidDataException("Experiment config deserialized to null.");

            Assert(experiment.SchemaVersion == 1, "Experiment config schema version is 1.");
            Assert(experiment.ExperimentId == "EXP-001", "Experiment ID is stable.");
            Assert(experiment.ModelVersion == "regenerative-cycle-v1", "Model version is explicit.");
            Assert(experiment.Units.TimeStep.Length > 0 && experiment.Units.Integrity.Length > 0 &&
                experiment.Units.Energy.Length > 0, "All state and flow units are declared.");

            experiment.Parameters.Validate();
            experiment.InitialState.Validate(experiment.Parameters);
            experiment.Disturbance.Validate();

            var alignedFirst = RegenerativeCycleModel.Step(
                experiment.InitialState, experiment.Parameters, experiment.Disturbance,
                RepairTopology.RegenerativeClosure);
            Assert(alignedFirst.Activity.AllActive, "All three processes operate before the boundary pulse.");
            Assert(alignedFirst.State.Integrity.C3 < experiment.Parameters.ThresholdPermille,
                "The registered pulse pushes the boundary constraint below its operating threshold.");
            Assert(alignedFirst.TotalRepairOutputPermille == 30 &&
                alignedFirst.CriticalRepairOutputPermille == 30 &&
                alignedFirst.DecoyRepairOutputPermille == 0,
                "The regenerative configuration directs all 30 permille of pulse-step repair to critical constraints.");
            Assert(alignedFirst.EnergyIntakeMicrojoules == 50 && alignedFirst.EnergyConsumedMicrojoules == 40,
                "The pulse step records 50 microjoules of net intake and 40 microjoules of process costs.");

            var misalignedFirst = RegenerativeCycleModel.Step(
                experiment.InitialState, experiment.Parameters, experiment.Disturbance,
                RepairTopology.MisalignedControl);
            Assert(misalignedFirst.Activity == alignedFirst.Activity &&
                misalignedFirst.TotalRepairOutputPermille == alignedFirst.TotalRepairOutputPermille &&
                misalignedFirst.CriticalRepairOutputPermille == 0 &&
                misalignedFirst.DecoyRepairOutputPermille == 30,
                "The control redirects the same 30 permille of pulse-step repair to decoy constraints.");
            Assert(misalignedFirst.EnergyIntakeMicrojoules == alignedFirst.EnergyIntakeMicrojoules &&
                misalignedFirst.EnergyConsumedMicrojoules == alignedFirst.EnergyConsumedMicrojoules,
                "Both topologies have identical pulse-step energy intake and process costs.");

            var alignedState = alignedFirst.State;
            var misalignedState = misalignedFirst.State;
            var alignedRecoverySteps = 0;
            while (alignedState.Integrity.C3 < experiment.Parameters.ThresholdPermille &&
                alignedRecoverySteps < experiment.MaximumRecoverySteps)
            {
                var alignedStep = RegenerativeCycleModel.Step(
                    alignedState, experiment.Parameters, CycleDisturbance.None,
                    RepairTopology.RegenerativeClosure);
                var controlStep = RegenerativeCycleModel.Step(
                    misalignedState, experiment.Parameters, CycleDisturbance.None,
                    RepairTopology.MisalignedControl);
                Assert(alignedStep.Activity == controlStep.Activity &&
                    alignedStep.EnergyIntakeMicrojoules == controlStep.EnergyIntakeMicrojoules &&
                    alignedStep.EnergyConsumedMicrojoules == controlStep.EnergyConsumedMicrojoules &&
                    alignedStep.TotalRepairOutputPermille == controlStep.TotalRepairOutputPermille,
                    $"Both topologies have matched process activity, energy flows and repair capacity during recovery step {alignedRecoverySteps + 1}.");
                alignedState = alignedStep.State;
                misalignedState = controlStep.State;
                alignedRecoverySteps++;
            }

            Assert(alignedState.Integrity.C3 >= experiment.Parameters.ThresholdPermille,
                "The aligned regenerative loop restores the damaged boundary constraint.");
            Assert(alignedRecoverySteps == 12,
                "The registered boundary pulse recovers in exactly 12 discrete steps.");
            Assert(RegenerativeCycleModel.IsOperational(alignedState, experiment.Parameters),
                "The aligned system returns to an operational state after recovery.");
            Assert(alignedState.EnergyMicrojoules == 480,
                "The aligned recovery trace preserves the expected 480 microjoule reserve.");

            for (var step = alignedRecoverySteps; step < experiment.MaximumRecoverySteps; step++)
            {
                misalignedState = RegenerativeCycleModel.Step(
                    misalignedState, experiment.Parameters, CycleDisturbance.None,
                    RepairTopology.MisalignedControl).State;
            }

            Assert(misalignedState.Integrity.C3 < experiment.Parameters.ThresholdPermille,
                "Repair redirected to decoy constraints does not restore the boundary constraint.");
            Assert(!RegenerativeCycleModel.IsOperational(misalignedState, experiment.Parameters),
                "The equal-capacity misaligned control does not return to operation within the registered horizon.");
            Assert(misalignedState.EnergyMicrojoules == 160,
                "The misaligned control spends 800 microjoules on P2/P3 over the 20-step horizon and retains 160 microjoules.");

            var materialConfigPath = Path.Combine(Path.GetDirectoryName(configPath)!,
                "exp-004-material-conservation-ledger-v1.json");
            var materialConfigBytes = File.ReadAllBytes(materialConfigPath);
            var materialConfigHash = Convert.ToHexString(SHA256.HashData(materialConfigBytes)).ToLowerInvariant();
            using var materialDocument = JsonDocument.Parse(materialConfigBytes);
            var materialRoot = materialDocument.RootElement;
            if (materialRoot.GetProperty("schemaVersion").GetInt32() != 1 ||
                materialRoot.GetProperty("experimentId").GetString() != "EXP-004" ||
                materialRoot.GetProperty("modelVersion").GetString() != "material-pool-ledger-v1")
                throw new InvalidDataException("EXP-004 config identity or schema is invalid.");
            var materialParametersJson = materialRoot.GetProperty("registeredParameters");
            var materialParameters = new MaterialBalanceParameters(
                materialParametersJson.GetProperty("intakeMicrogramsPerStep").GetInt64(),
                materialParametersJson.GetProperty("conversionCapacityMicrogramsPerStep").GetInt64(),
                materialParametersJson.GetProperty("conversionYieldPermille").GetInt32(),
                materialParametersJson.GetProperty("repairCapacityMicrogramsPerStep").GetInt64(),
                materialParametersJson.GetProperty("repairYieldPermille").GetInt32(),
                materialParametersJson.GetProperty("wasteExportCapacityMicrogramsPerStep").GetInt64());
            var materialStateJson = materialRoot.GetProperty("initialState");
            var materialInitialState = new MaterialBalanceState(
                materialStateJson.GetProperty("rawMicrograms").GetInt64(),
                materialStateJson.GetProperty("usableMicrograms").GetInt64(),
                materialStateJson.GetProperty("structureMicrograms").GetInt64(),
                materialStateJson.GetProperty("wasteMicrograms").GetInt64(),
                materialStateJson.GetProperty("exportedWasteMicrograms").GetInt64());
            var materialHorizon = materialRoot.GetProperty("horizonSteps").GetInt32();
            var materialBalance = VerifyMaterialBalanceConservation(
                materialParameters, materialInitialState, materialHorizon);
            var recoveryGridCases = VerifyAnalyticRecoveryBound();
            var insufficientReserveRejected = VerifyInsufficientReserveIsNotPredictedToRecover();
            var sweepConfigPath = Path.Combine(Path.GetDirectoryName(configPath)!, "exp-003-recovery-boundary-map-v1.json");
            var sweepConfigBytes = File.ReadAllBytes(sweepConfigPath);
            var sweepConfigHash = Convert.ToHexString(SHA256.HashData(sweepConfigBytes)).ToLowerInvariant();
            var sweepConfig = JsonSerializer.Deserialize<RecoverySweepDefinition>(sweepConfigBytes, options)
                ?? throw new InvalidDataException("EXP-003 sweep config deserialized to null.");
            var recoveryBoundGrid = VerifyRecoveryBoundGrid(sweepConfig);

            var report = new
            {
                SchemaVersion = 1,
                ExperimentId = experiment.ExperimentId,
                ModelVersion = experiment.ModelVersion,
                ConfigSha256 = configHash,
                Units = experiment.Units,
                Parameters = experiment.Parameters,
                InitialState = experiment.InitialState,
                Disturbance = experiment.Disturbance,
                Aligned = new
                {
                    RecoverySteps = alignedRecoverySteps,
                    BoundaryIntegrityPermille = alignedState.Integrity.C3,
                    EnergyMicrojoules = alignedState.EnergyMicrojoules,
                    Operational = RegenerativeCycleModel.IsOperational(alignedState, experiment.Parameters)
                },
                MisalignedControl = new
                {
                    StepsObserved = experiment.MaximumRecoverySteps,
                    BoundaryIntegrityPermille = misalignedState.Integrity.C3,
                    EnergyMicrojoules = misalignedState.EnergyMicrojoules,
                    Operational = RegenerativeCycleModel.IsOperational(misalignedState, experiment.Parameters)
                },
                AnalyticRecoveryGridCases = recoveryGridCases,
                InsufficientReserveRejected = insufficientReserveRejected,
                MaterialBalance = new
                {
                    ConfigSha256 = materialConfigHash,
                    Steps = materialBalance.Steps,
                    InitialTotalMicrograms = materialBalance.InitialTotalMicrograms,
                    CumulativeIntakeMicrograms = materialBalance.CumulativeIntakeMicrograms,
                    FinalState = materialBalance.FinalState
                },
                AnalyticRecoveryGridCases = recoveryGridCases,
                InsufficientReserveRejected = insufficientReserveRejected,
                RecoveryBoundGrid = new { ConfigSha256 = sweepConfigHash, Results = recoveryBoundGrid },
                Interpretation = "In this discrete toy model, repair outputs aligned to process prerequisites restore operation after a bounded boundary pulse; same per-process repair capacities redirected to non-critical decoys do not. This is a model result, not a biological law or empirical claim."
            };
            Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions(JsonSerializerDefaults.Web)
            {
                WriteIndented = true
            }));
            Console.WriteLine($"PASS: {_assertions} scientific assertions.");
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 1;
        }
    }

    private static RecoverySweepResult VerifyRecoveryBoundGrid(RecoverySweepDefinition sweep)
    {
        if (sweep.SchemaVersion != 1 || sweep.ExperimentId != "EXP-003" ||
            sweep.Parameters.SimulationHorizonSteps < 1000 ||
            sweep.Parameters.SustainabilityObservationSteps < 1)
            throw new InvalidDataException("EXP-003 sweep config identity or horizon is invalid.");

        var cases = 0;
        var predictedReentry = 0;
        var actualReentry = 0;
        var falsePositive = 0;
        var conservativeMisses = 0;
        var predictedSustainable = 0;
        var sustainabilityFailures = 0;

        foreach (var threshold in sweep.Parameters.ThresholdPermille)
        foreach (var damage in sweep.Parameters.DamagePermillePerStep)
        foreach (var repair1 in sweep.Parameters.Process1RepairPermillePerStep)
        foreach (var repair2 in sweep.Parameters.Process2RepairPermillePerStep)
        foreach (var repair3 in sweep.Parameters.Process3RepairPermillePerStep)
        foreach (var pulse in sweep.Parameters.PulseC3Permille)
        foreach (var initialEnergy in sweep.Parameters.InitialEnergyMicrojoules)
        foreach (var intake in sweep.Parameters.NetEnergyIntakeMicrojoulesPerStep)
        foreach (var initialC1 in sweep.Parameters.InitialC1Permille)
        foreach (var initialC2 in sweep.Parameters.InitialC2Permille)
        {
            var parameters = new CycleParameters(
                threshold, damage, repair1, repair2, repair3, intake,
                sweep.Parameters.Process2EnergyCostMicrojoulesPerStep,
                sweep.Parameters.Process3EnergyCostMicrojoulesPerStep,
                sweep.Parameters.MaximumEnergyMicrojoules);
            parameters.Validate();
            var initial = new CycleState(
                new CycleIntegrity(
                    initialC1,
                    initialC2,
                    sweep.Parameters.InitialC3Permille,
                    sweep.Parameters.InitialDecoyIntegrityPermille,
                    sweep.Parameters.InitialDecoyIntegrityPermille,
                    sweep.Parameters.InitialDecoyIntegrityPermille),
                initialEnergy);
            initial.Validate(parameters);
            var disturbance = new CycleDisturbance(0, 0, pulse);
            var bound = CycleRecoveryBound.Analyze(initial, parameters, disturbance);
            var state = RegenerativeCycleModel.Step(
                initial, parameters, disturbance, RepairTopology.RegenerativeClosure).State;
            var recovered = RegenerativeCycleModel.IsOperational(state, parameters);
            var observedSteps = 0;

            while (!recovered && observedSteps < sweep.Parameters.SimulationHorizonSteps)
            {
                state = RegenerativeCycleModel.Step(
                    state, parameters, CycleDisturbance.None,
                    RepairTopology.RegenerativeClosure).State;
                observedSteps++;
                recovered = RegenerativeCycleModel.IsOperational(state, parameters);
            }

            cases++;
            if (recovered)
                actualReentry++;

            if (bound.SufficientForReentry)
            {
                predictedReentry++;
                if (!recovered || observedSteps != bound.RecoverySteps)
                    falsePositive++;
            }
            else if (recovered)
            {
                conservativeMisses++;
            }

            if (bound.SufficientForSustainedOperation)
            {
                predictedSustainable++;
                var remainedOperational = true;
                for (var step = 0; step < sweep.Parameters.SustainabilityObservationSteps; step++)
                {
                    state = RegenerativeCycleModel.Step(
                        state, parameters, CycleDisturbance.None,
                        RepairTopology.RegenerativeClosure).State;
                    if (!RegenerativeCycleModel.IsOperational(state, parameters))
                    {
                        remainedOperational = false;
                        break;
                    }
                }

                if (!remainedOperational)
                    sustainabilityFailures++;
            }
        }

        Assert(cases == sweep.GridCardinality && predictedReentry > 0,
            "EXP-003 evaluates exactly the registered grid cardinality and exercises positive sufficient recovery predictions.");
        Assert(falsePositive == 0,
            "No sufficient recovery prediction is contradicted by the deterministic simulator on the EXP-003 grid.");
        Assert(predictedSustainable > 0 && sustainabilityFailures == 0,
            "Every predicted sustainable case remains operational throughout the registered post-recovery horizon.");

        return new RecoverySweepResult(
            cases, predictedReentry, actualReentry, falsePositive, conservativeMisses,
            predictedSustainable, sustainabilityFailures,
            sweep.Parameters.SimulationHorizonSteps,
            sweep.Parameters.SustainabilityObservationSteps);
    }

    private sealed record MaterialBalanceRunResult(
        int Steps,
        long InitialTotalMicrograms,
        long CumulativeIntakeMicrograms,
        MaterialBalanceState FinalState);

    private static MaterialBalanceRunResult VerifyMaterialBalanceConservation(
        MaterialBalanceParameters parameters,
        MaterialBalanceState initialState,
        int steps)
    {
        parameters.Validate();
        initialState.Validate();
        if (steps is < 1 or > 100_000)
            throw new InvalidDataException("EXP-004 horizon is outside the bounded test range.");

        var state = initialState;
        var initialTotal = state.AccountedMaterialMicrograms;
        var cumulativeIntake = 0L;

        for (var i = 0; i < steps; i++)
        {
            var result = MaterialBalanceModel.Step(state, parameters);
            cumulativeIntake = checked(cumulativeIntake + result.IntakeMicrograms);
            Assert(result.ConservationResidualMicrograms == 0,
                $"Material accounting closes exactly at step {i + 1}.");
            Assert(result.State.AccountedMaterialMicrograms ==
                   checked(initialTotal + cumulativeIntake),
                $"Pools plus cumulative export equal initial stock plus intake at step {i + 1}.");
            Assert(result.State.RawMicrograms >= 0 &&
                   result.State.UsableMicrograms >= 0 &&
                   result.State.StructureMicrograms >= 0 &&
                   result.State.WasteMicrograms >= 0,
                $"No material pool becomes negative at step {i + 1}.");
            state = result.State;
        }

        Assert(state.ExportedWasteMicrograms > 0,
            "The trace exercises explicit export across the system boundary.");
        Assert(state.StructureMicrograms > initialState.StructureMicrograms,
            "Conversion and repair transfer material into the structural pool.");

        var closedParameters = parameters with
        {
            IntakeMicrogramsPerStep = 0,
            WasteExportCapacityMicrogramsPerStep = 0
        };
        var closed = MaterialBalanceModel.Step(state, closedParameters);
        Assert(closed.State.AccountedMaterialMicrograms == state.AccountedMaterialMicrograms,
            "With no boundary intake or export, internal transformations conserve total material.");

        var zeroYield = MaterialBalanceModel.Step(
            new MaterialBalanceState(10, 0, 0, 0, 0),
            new MaterialBalanceParameters(0, 10, 0, 0, 0, 0));
        Assert(zeroYield.State.RawMicrograms == 0 && zeroYield.State.WasteMicrograms == 10,
            "Zero-yield conversion transfers all consumed material into the waste pool.");

        var invalidRejected = false;
        try
        {
            (parameters with { RepairYieldPermille = 1001 }).Validate();
        }
        catch (ArgumentOutOfRangeException)
        {
            invalidRejected = true;
        }
        Assert(invalidRejected, "Out-of-range material conversion yields are rejected.");

        var overflowRejected = false;
        try
        {
            _ = MaterialBalanceModel.Step(
                new MaterialBalanceState(long.MaxValue, 0, 0, 0, 0),
                parameters with { IntakeMicrogramsPerStep = 1 });
        }
        catch (OverflowException)
        {
            overflowRejected = true;
        }
        Assert(overflowRejected, "Material arithmetic overflow fails closed.");

        return new MaterialBalanceRunResult(steps, initialTotal, cumulativeIntake, state);
    }

    private static int VerifyAnalyticRecoveryBound()
    {
        var cases = 0;
        const int threshold = 500;
        const int damage = 2;
        const int initialBoundary = 400;
        const long p2Cost = 20;
        const long p3Cost = 20;
        const long cycleCost = p2Cost + p3Cost;

        for (var repair3 = 3; repair3 <= 10; repair3++)
        {
            var netRepair = repair3 - damage;
            var deficit = threshold - initialBoundary;
            var expectedSteps = (deficit + netRepair - 1) / netRepair;
            var reserve = checked(expectedSteps * cycleCost);
            var parameters = new CycleParameters(
                threshold, damage, 10, 10, repair3, cycleCost, p2Cost, p3Cost,
                checked(reserve + cycleCost));
            var state = new CycleState(
                new CycleIntegrity(900, 900, initialBoundary, 1000, 1000, 1000),
                reserve);

            var actualSteps = 0;
            while (state.Integrity.C3 < threshold && actualSteps < expectedSteps + 1)
            {
                state = RegenerativeCycleModel.Step(
                    state, parameters, CycleDisturbance.None,
                    RepairTopology.RegenerativeClosure).State;
                actualSteps++;
            }

            Assert(state.Integrity.C3 >= threshold,
                $"Boundary repair rate {repair3} recovers with the analytically sufficient reserve.");
            Assert(actualSteps == expectedSteps,
                $"Boundary repair rate {repair3} recovers in the predicted {expectedSteps} steps.");
            Assert(RegenerativeCycleModel.IsOperational(state, parameters),
                $"Boundary repair rate {repair3} restores an operational process cycle.");
            cases++;
        }

        return cases;
    }

    private static bool VerifyInsufficientReserveIsNotPredictedToRecover()
    {
        const int threshold = 500;
        const int damage = 2;
        const int repair3 = 10;
        const int expectedSteps = 13;
        const long cycleCost = 40;
        var reserve = checked(expectedSteps * cycleCost - 1);
        var parameters = new CycleParameters(
            threshold, damage, 10, 10, repair3, cycleCost, 20, 20, reserve + cycleCost);
        var state = new CycleState(
            new CycleIntegrity(900, 900, 400, 1000, 1000, 1000),
            reserve);

        for (var step = 0; step < expectedSteps + 2; step++)
        {
            state = RegenerativeCycleModel.Step(
                state, parameters, CycleDisturbance.None,
                RepairTopology.RegenerativeClosure).State;
        }

        var rejected = state.Integrity.C3 < threshold &&
            !RegenerativeCycleModel.IsOperational(state, parameters);
        Assert(rejected, "One microjoule below the sufficient reserve bound does not recover the boundary cycle.");
        return rejected;
    }

    private static string ReadConfigPath(string[] args)
    {
        if (args.Length != 2 || !string.Equals(args[0], "--config", StringComparison.Ordinal))
            throw new ArgumentException("Usage: --config <experiment-config.json>");
        var path = Path.GetFullPath(args[1]);
        if (!File.Exists(path))
            throw new FileNotFoundException("Experiment config file was not found.", path);
        return path;
    }

    private static void Assert(bool condition, string message)
    {
        if (!condition)
            throw new InvalidOperationException("Assertion failed: " + message);
        _assertions++;
        Console.WriteLine("[PASS] " + message);
    }

}

internal sealed class ExperimentDefinition
{
    public ExperimentDefinition() { }

    public int SchemaVersion { get; set; }
    public string ExperimentId { get; set; } = string.Empty;
    public string ModelVersion { get; set; } = string.Empty;
    public UnitDefinition Units { get; set; } = new();
    public CycleParameters Parameters { get; set; } = null!;
    public CycleState InitialState { get; set; } = null!;
    public CycleDisturbance Disturbance { get; set; } = null!;
    public int MaximumRecoverySteps { get; set; }
}

internal sealed class UnitDefinition
{
    public UnitDefinition() { }

    public string TimeStep { get; set; } = string.Empty;
    public string Integrity { get; set; } = string.Empty;
    public string Energy { get; set; } = string.Empty;
}


internal sealed class RecoverySweepDefinition
{
    public int SchemaVersion { get; set; }
    public string ExperimentId { get; set; } = string.Empty;
    public RecoverySweepParameters Parameters { get; set; } = new();
    public int GridCardinality { get; set; }
}

internal sealed class RecoverySweepParameters
{
    public int[] ThresholdPermille { get; set; } = [];
    public int[] DamagePermillePerStep { get; set; } = [];
    public int[] Process1RepairPermillePerStep { get; set; } = [];
    public int[] Process2RepairPermillePerStep { get; set; } = [];
    public int[] Process3RepairPermillePerStep { get; set; } = [];
    public int[] PulseC3Permille { get; set; } = [];
    public long[] InitialEnergyMicrojoules { get; set; } = [];
    public long[] NetEnergyIntakeMicrojoulesPerStep { get; set; } = [];
    public int[] InitialC1Permille { get; set; } = [];
    public int[] InitialC2Permille { get; set; } = [];
    public int InitialC3Permille { get; set; }
    public int InitialDecoyIntegrityPermille { get; set; }
    public long Process2EnergyCostMicrojoulesPerStep { get; set; }
    public long Process3EnergyCostMicrojoulesPerStep { get; set; }
    public long MaximumEnergyMicrojoules { get; set; }
    public int SimulationHorizonSteps { get; set; }
    public int SustainabilityObservationSteps { get; set; }
}

internal sealed record RecoverySweepResult(
    int Cases,
    int SufficientReentryPredictions,
    int ActualReentries,
    int ContradictedSufficientPredictions,
    int RecoveriesOutsideSufficientBound,
    int SufficientSustainabilityPredictions,
    int SustainabilityFailures,
    int SimulationHorizonSteps,
    int SustainabilityObservationSteps);
