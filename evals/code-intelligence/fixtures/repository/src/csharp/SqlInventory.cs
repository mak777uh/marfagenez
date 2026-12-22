namespace MarfagenezFixture;

public sealed class SqlInventory : IInventory
{
    public ReservationResult Reserve(string sku, int quantity) => new(true);

    public ReservationResult ReserveStock(string sku, int quantity) => new(true);
}
