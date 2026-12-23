namespace Marfagenez.Science.Core;

/// <summary>
/// Integer-only bookkeeping for material transfer between explicit pools.
/// This model verifies conservation accounting, not biological sufficiency.
/// </summary>
public sealed record MaterialBalanceParameters(
    long IntakeMicrogramsPerStep,
    long ConversionCapacityMicrogramsPerStep,
    int ConversionYieldPermille,
    long RepairCapacityMicrogramsPerStep,
    int RepairYieldPermille,
    long WasteExportCapacityMicrogramsPerStep)
{
    public void Validate()
    {
        if (IntakeMicrogramsPerStep < 0 ||
            ConversionCapacityMicrogramsPerStep < 0 ||
            RepairCapacityMicrogramsPerStep < 0 ||
            WasteExportCapacityMicrogramsPerStep < 0)
            throw new ArgumentOutOfRangeException(nameof(IntakeMicrogramsPerStep),
                "Material flows and capacities cannot be negative.");
        if (ConversionYieldPermille is < 0 or > 1000)
            throw new ArgumentOutOfRangeException(nameof(ConversionYieldPermille));
        if (RepairYieldPermille is < 0 or > 1000)
            throw new ArgumentOutOfRangeException(nameof(RepairYieldPermille));
    }
}

public sealed record MaterialBalanceState(
    long RawMicrograms,
    long UsableMicrograms,
    long StructureMicrograms,
    long WasteMicrograms,
    long ExportedWasteMicrograms)
{
    public void Validate()
    {
        if (RawMicrograms < 0 || UsableMicrograms < 0 ||
            StructureMicrograms < 0 || WasteMicrograms < 0 ||
            ExportedWasteMicrograms < 0)
            throw new ArgumentOutOfRangeException(nameof(RawMicrograms),
                "Material pools and cumulative export cannot be negative.");
    }

    public long AccountedMaterialMicrograms => checked(
        RawMicrograms + UsableMicrograms + StructureMicrograms +
        WasteMicrograms + ExportedWasteMicrograms);
}

public sealed record MaterialBalanceStepResult(
    MaterialBalanceState State,
    long IntakeMicrograms,
    long ConvertedMicrograms,
    long UsableProducedMicrograms,
    long ConversionWasteMicrograms,
    long RepairInputMicrograms,
    long StructureProducedMicrograms,
    long RepairWasteMicrograms,
    long ExportedWasteMicrograms,
    long ConservationResidualMicrograms);

public static class MaterialBalanceModel
{
    public static MaterialBalanceStepResult Step(
        MaterialBalanceState state,
        MaterialBalanceParameters parameters)
    {
        ArgumentNullException.ThrowIfNull(state);
        ArgumentNullException.ThrowIfNull(parameters);
        state.Validate();
        parameters.Validate();

        var before = state.AccountedMaterialMicrograms;
        var rawWithIntake = checked(state.RawMicrograms + parameters.IntakeMicrogramsPerStep);
        var converted = Math.Min(rawWithIntake, parameters.ConversionCapacityMicrogramsPerStep);
        var usableProduced = checked(converted * parameters.ConversionYieldPermille / 1000);
        var conversionWaste = checked(converted - usableProduced);
        var rawAfterConversion = rawWithIntake - converted;

        var usableAvailable = checked(state.UsableMicrograms + usableProduced);
        var repairInput = Math.Min(usableAvailable, parameters.RepairCapacityMicrogramsPerStep);
        var structureProduced = checked(repairInput * parameters.RepairYieldPermille / 1000);
        var repairWaste = checked(repairInput - structureProduced);
        var usableAfterRepair = usableAvailable - repairInput;

        var wasteAvailable = checked(state.WasteMicrograms + conversionWaste + repairWaste);
        var exported = Math.Min(wasteAvailable, parameters.WasteExportCapacityMicrogramsPerStep);
        var wasteAfterExport = wasteAvailable - exported;
        var exportedTotal = checked(state.ExportedWasteMicrograms + exported);
        var structureTotal = checked(state.StructureMicrograms + structureProduced);

        var next = new MaterialBalanceState(
            rawAfterConversion, usableAfterRepair, structureTotal,
            wasteAfterExport, exportedTotal);
        next.Validate();

        var after = next.AccountedMaterialMicrograms;
        var expected = checked(before + parameters.IntakeMicrogramsPerStep);
        var residual = checked(after - expected);
        if (residual != 0)
            throw new InvalidOperationException(
                $"Material conservation violated: expected {expected}, observed {after}.");

        return new MaterialBalanceStepResult(
            next, parameters.IntakeMicrogramsPerStep, converted, usableProduced,
            conversionWaste, repairInput, structureProduced, repairWaste,
            exported, residual);
    }
}
