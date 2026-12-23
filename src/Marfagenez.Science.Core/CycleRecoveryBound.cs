namespace Marfagenez.Science.Core;

public sealed record CycleRecoveryBoundResult(
    bool SufficientForReentry,
    bool SufficientForSustainedOperation,
    int RecoverySteps,
    long MinimumC1PermilleDuringRecovery,
    long MinimumC2PermilleDuringRecovery,
    long EnergyAfterRecoveryMicrojoules,
    IReadOnlyList<string> ReentryConditionsNotMet,
    IReadOnlyList<string> SustainabilityConditionsNotMet);

/// <summary>
/// Evaluates a conservative sufficient recovery bound for the registered update order.
/// A positive result guarantees re-entry under the stated assumptions; a negative
/// result is inconclusive and is not proof that recovery is impossible.
/// </summary>
public static class CycleRecoveryBound
{
    public static CycleRecoveryBoundResult Analyze(
        CycleState initialState,
        CycleParameters parameters,
        CycleDisturbance disturbance)
    {
        ArgumentNullException.ThrowIfNull(initialState);
        ArgumentNullException.ThrowIfNull(parameters);
        ArgumentNullException.ThrowIfNull(disturbance);
        parameters.Validate();
        initialState.Validate(parameters);
        disturbance.Validate();

        var pulse = RegenerativeCycleModel.Step(
            initialState, parameters, disturbance, RepairTopology.RegenerativeClosure);
        var reentryFailures = new List<string>();
        var sustainabilityFailures = new List<string>();

        if (!pulse.Activity.AllActive)
            reentryFailures.Add("ALL_PROCESSES_NOT_ACTIVE_BEFORE_PULSE");

        var threshold = (long)parameters.ThresholdPermille;
        var c3AfterPulse = (long)pulse.State.Integrity.C3;
        var recoverySteps = 0;
        var boundaryNetRepair = (long)parameters.Process3RepairPermillePerStep -
                                parameters.DamagePermillePerStep;

        if (c3AfterPulse < threshold)
        {
            if (boundaryNetRepair <= 0)
            {
                recoverySteps = -1;
                reentryFailures.Add("BOUNDARY_HAS_NO_POSITIVE_NET_REPAIR");
            }
            else
            {
                var gap = threshold - c3AfterPulse;
                recoverySteps = checked((int)((gap + boundaryNetRepair - 1) / boundaryNetRepair));
            }
        }

        var safeSteps = Math.Max(0, recoverySteps);
        var c1Minimum = (long)pulse.State.Integrity.C1 -
                        safeSteps * parameters.DamagePermillePerStep;
        var c2AfterPulse = (long)pulse.State.Integrity.C2;
        var c2NetRepair = (long)parameters.Process2RepairPermillePerStep -
                          parameters.DamagePermillePerStep;
        var c2AtRecovery = c2AfterPulse + safeSteps * c2NetRepair;
        var c2Minimum = Math.Min(c2AfterPulse, c2AtRecovery);
        var cycleCost = checked(parameters.Process2EnergyCostMicrojoulesPerStep +
                                parameters.Process3EnergyCostMicrojoulesPerStep);
        var pulseEnergy = (long)pulse.State.EnergyMicrojoules;
        var energyAfterRecovery = cycleCost > 0 && safeSteps > pulseEnergy / cycleCost
            ? -1
            : pulseEnergy - safeSteps * cycleCost;

        if (c1Minimum < threshold)
            reentryFailures.Add("P2_PREREQUISITE_C1_NOT_MAINTAINED");
        if (c2Minimum < threshold)
            reentryFailures.Add("P3_PREREQUISITE_C2_NOT_MAINTAINED");
        if (energyAfterRecovery < 0)
            reentryFailures.Add("ENERGY_RESERVE_EXHAUSTED_BEFORE_BOUNDARY_RECOVERY");
        else
        {
            var availableRoom = parameters.MaximumEnergyMicrojoules - energyAfterRecovery;
            var boundedIntake = Math.Min(
                parameters.NetEnergyIntakeMicrojoulesPerStep, availableRoom);
            var energyAfterReactivation = energyAfterRecovery + boundedIntake;
            if (energyAfterReactivation < cycleCost)
                reentryFailures.Add("REACTIVATED_BOUNDARY_INTAKE_CANNOT_FUND_FULL_CYCLE");
        }

        if (parameters.Process1RepairPermillePerStep < parameters.DamagePermillePerStep)
            sustainabilityFailures.Add("C1_HAS_NEGATIVE_DRIFT");
        if (parameters.Process2RepairPermillePerStep < parameters.DamagePermillePerStep)
            sustainabilityFailures.Add("C2_HAS_NEGATIVE_DRIFT");
        if (parameters.Process3RepairPermillePerStep < parameters.DamagePermillePerStep)
            sustainabilityFailures.Add("C3_HAS_NEGATIVE_DRIFT");
        if (parameters.NetEnergyIntakeMicrojoulesPerStep < cycleCost)
            sustainabilityFailures.Add("ENERGY_INTAKE_BELOW_FULL_CYCLE_COST");

        return new CycleRecoveryBoundResult(
            reentryFailures.Count == 0,
            reentryFailures.Count == 0 && sustainabilityFailures.Count == 0,
            recoverySteps,
            c1Minimum,
            c2Minimum,
            energyAfterRecovery,
            reentryFailures,
            sustainabilityFailures);
    }
}
