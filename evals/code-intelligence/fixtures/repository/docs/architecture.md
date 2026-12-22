# Fixture architecture

The research runner is [Invoke-ResearchRun](../scripts/research-run.ps1#L17).
It obtains the environment from [Get-EnvironmentManifest](../scripts/research-run.ps1#L1)
and checks the archive with [Assert-ArchiveTree](../scripts/research-run.ps1#L5).

The C# order path is [OrderService.PlaceOrder](../src/csharp/OrderService.cs#L8).
The service calls IInventory.Reserve, implemented by
[SqlInventory.Reserve](../src/csharp/SqlInventory.cs#L5).

The Lean specification defines [HasReserve](../math/Threshold.lean#L3)
and theorem [reserve_sufficient](../math/Threshold.lean#L6).
