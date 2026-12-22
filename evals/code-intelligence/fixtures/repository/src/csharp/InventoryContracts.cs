namespace MarfagenezFixture;

public interface IInventory
{
    ReservationResult Reserve(string sku, int quantity);
    ReservationResult ReserveStock(string sku, int quantity);
}

public sealed record ReservationResult(bool Accepted);
public sealed record Order(string Sku, int Quantity);
