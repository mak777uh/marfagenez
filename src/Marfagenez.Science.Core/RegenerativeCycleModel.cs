namespace Marfagenez.Science.Core;

/// <summary>
/// A deliberately small mechanism model: three processes form a cycle in which
/// boundary exchange enables P1, P1 restores C1, P2 restores C2, and P3 restores C3.
/// This is a model class, not a biological definition or empirical claim.
/// </summary>
public enum RepairTopology
{
    RegenerativeClosure,
    MisalignedControl
}

public sealed record CycleParameters(
    int ThresholdPermille,
    int DamagePermillePerStep,
    int Process1RepairPermillePerStep,
    int Process2RepairPermillePerStep,
    int Process3RepairPermillePerStep,
    long NetEnergyIntakeMicrojoulesPerStep,
    long Process2EnergyCostMicrojoulesPerStep,
    long Process3EnergyCostMicrojoulesPerStep,
    long MaximumEnergyMicrojoules)
{
    public void Validate()
    {
        ValidateIntegrity(ThresholdPermille, nameof(ThresholdPermille), allowZero: false);
        ValidateIntegrity(DamagePermillePerStep, nameof(DamagePermillePerStep));
        ValidateIntegrity(Process1RepairPermillePerStep, nameof(Process1RepairPermillePerStep));
        ValidateIntegrity(Process2RepairPermillePerStep, nameof(Process2RepairPermillePerStep));
        ValidateIntegrity(Process3RepairPermillePerStep, nameof(Process3RepairPermillePerStep));
        if (NetEnergyIntakeMicrojoulesPerStep < 0)
            throw new ArgumentOutOfRangeException(nameof(NetEnergyIntakeMicrojoulesPerStep));
        if (Process2EnergyCostMicrojoulesPerStep < 0)
            throw new ArgumentOutOfRangeException(nameof(Process2EnergyCostMicrojoulesPerStep));
        if (Process3EnergyCostMicrojoulesPerStep < 0)
            throw new ArgumentOutOfRangeException(nameof(Process3EnergyCostMicrojoulesPerStep));
        if (MaximumEnergyMicrojoules <= 0)
            throw new ArgumentOutOfRangeException(nameof(MaximumEnergyMicrojoules));
        var completeCycleCost = checked(Process2EnergyCostMicrojoulesPerStep + Process3EnergyCostMicrojoulesPerStep);
        if (MaximumEnergyMicrojoules < completeCycleCost)
            throw new ArgumentException("Energy capacity must be able to fund one complete P2/P3 cycle.");
    }

    private static void ValidateIntegrity(int value, string name, bool allowZero = true)
    {
        if (value is < 0 or > 1000 || (!allowZero && value == 0))
            throw new ArgumentOutOfRangeException(name, "Integrity and per-step rates must be in [0,1000].");
    }
}

public sealed record CycleIntegrity(int C1, int C2, int C3, int D1, int D2, int D3)
{
    public void Validate()
    {
        foreach (var value in new[] { C1, C2, C3, D1, D2, D3 })
        {
            if (value is < 0 or > 1000)
                throw new ArgumentException("Constraint integrity must be in [0,1000] permille.");
        }
    }
}

public sealed record CycleState(CycleIntegrity Integrity, long EnergyMicrojoules)
{
    public void Validate(CycleParameters parameters)
    {
        ArgumentNullException.ThrowIfNull(parameters);
        ArgumentNullException.ThrowIfNull(Integrity);
        Integrity.Validate();
        if (EnergyMicrojoules < 0 || EnergyMicrojoules > parameters.MaximumEnergyMicrojoules)
            throw new ArgumentException("Energy must be within the configured storage capacity.");
    }
}

public sealed record CycleDisturbance(int C1Permille, int C2Permille, int C3Permille)
{
    public void Validate()
    {
        foreach (var value in new[] { C1Permille, C2Permille, C3Permille })
        {
            if (value is < 0 or > 1000)
                throw new ArgumentException("Disturbance magnitudes must be in [0,1000] permille.");
        }
    }

    public static CycleDisturbance None { get; } = new(0, 0, 0);
}

public sealed record ProcessActivity(bool P1, bool P2, bool P3)
{
    public bool AllActive => P1 && P2 && P3;
}

public sealed record CycleStepResult(
    CycleState State,
    ProcessActivity Activity,
    long EnergyIntakeMicrojoules,
    long EnergyConsumedMicrojoules,
    int TotalRepairOutputPermille,
    int CriticalRepairOutputPermille,
    int DecoyRepairOutputPermille);

public static class RegenerativeCycleModel
{
    public static CycleStepResult Step(
        CycleState state,
        CycleParameters parameters,
        CycleDisturbance disturbance,
        RepairTopology topology)
    {
        ArgumentNullException.ThrowIfNull(state);
        ArgumentNullException.ThrowIfNull(parameters);
        ArgumentNullException.ThrowIfNull(disturbance);
        parameters.Validate();
        state.Validate(parameters);
        disturbance.Validate();
        if (!Enum.IsDefined(topology))
            throw new ArgumentOutOfRangeException(nameof(topology));

        var allocation = Evaluate(state, parameters);
        var p1Repair = allocation.Activity.P1 ? parameters.Process1RepairPermillePerStep : 0;
        var p2Repair = allocation.Activity.P2 ? parameters.Process2RepairPermillePerStep : 0;
        var p3Repair = allocation.Activity.P3 ? parameters.Process3RepairPermillePerStep : 0;

        var c1Repair = topology == RepairTopology.RegenerativeClosure ? p1Repair : 0;
        var c2Repair = topology == RepairTopology.RegenerativeClosure ? p2Repair : 0;
        var c3Repair = topology == RepairTopology.RegenerativeClosure ? p3Repair : 0;
        var d1Repair = topology == RepairTopology.MisalignedControl ? p1Repair : 0;
        var d2Repair = topology == RepairTopology.MisalignedControl ? p2Repair : 0;
        var d3Repair = topology == RepairTopology.MisalignedControl ? p3Repair : 0;

        var old = state.Integrity;
        var nextIntegrity = new CycleIntegrity(
            ClampIntegrity((long)old.C1 + c1Repair - parameters.DamagePermillePerStep - disturbance.C1Permille),
            ClampIntegrity((long)old.C2 + c2Repair - parameters.DamagePermillePerStep - disturbance.C2Permille),
            ClampIntegrity((long)old.C3 + c3Repair - parameters.DamagePermillePerStep - disturbance.C3Permille),
            ClampIntegrity((long)old.D1 + d1Repair - parameters.DamagePermillePerStep),
            ClampIntegrity((long)old.D2 + d2Repair - parameters.DamagePermillePerStep),
            ClampIntegrity((long)old.D3 + d3Repair - parameters.DamagePermillePerStep));

        var nextState = new CycleState(nextIntegrity, allocation.EnergyAfterProcesses);
        nextState.Validate(parameters);

        return new CycleStepResult(
            nextState,
            allocation.Activity,
            allocation.EnergyIntake,
            allocation.EnergyConsumed,
            checked(p1Repair + p2Repair + p3Repair),
            checked(c1Repair + c2Repair + c3Repair),
            checked(d1Repair + d2Repair + d3Repair));
    }

    public static bool IsOperational(CycleState state, CycleParameters parameters)
    {
        ArgumentNullException.ThrowIfNull(state);
        ArgumentNullException.ThrowIfNull(parameters);
        parameters.Validate();
        state.Validate(parameters);
        var activity = Evaluate(state, parameters).Activity;
        return activity.AllActive &&
            state.Integrity.C1 >= parameters.ThresholdPermille &&
            state.Integrity.C2 >= parameters.ThresholdPermille &&
            state.Integrity.C3 >= parameters.ThresholdPermille;
    }

    private static Allocation Evaluate(CycleState state, CycleParameters parameters)
    {
        var p1 = state.Integrity.C3 >= parameters.ThresholdPermille;
        var intake = p1
            ? Math.Min(parameters.NetEnergyIntakeMicrojoulesPerStep,
                parameters.MaximumEnergyMicrojoules - state.EnergyMicrojoules)
            : 0;
        var energy = checked(state.EnergyMicrojoules + intake);

        var p2 = state.Integrity.C1 >= parameters.ThresholdPermille &&
            energy >= parameters.Process2EnergyCostMicrojoulesPerStep;
        if (p2)
            energy -= parameters.Process2EnergyCostMicrojoulesPerStep;

        var p3 = state.Integrity.C2 >= parameters.ThresholdPermille &&
            energy >= parameters.Process3EnergyCostMicrojoulesPerStep;
        if (p3)
            energy -= parameters.Process3EnergyCostMicrojoulesPerStep;

        var consumed = checked((p2 ? parameters.Process2EnergyCostMicrojoulesPerStep : 0) +
            (p3 ? parameters.Process3EnergyCostMicrojoulesPerStep : 0));
        return new Allocation(new ProcessActivity(p1, p2, p3), energy, intake, consumed);
    }

    private static int ClampIntegrity(long value) => (int)Math.Clamp(value, 0L, 1000L);

    private sealed record Allocation(
        ProcessActivity Activity,
        long EnergyAfterProcesses,
        long EnergyIntake,
        long EnergyConsumed);
}
