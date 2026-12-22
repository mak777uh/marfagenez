namespace MarfagenezFixture;

public sealed class OrderService
{
    private readonly IInventory _inventory;

    public OrderService(IInventory inventory) => _inventory = inventory;

    public ReservationResult PlaceOrder(Order order)
    {
        if (order.Quantity <= 0)
            return new ReservationResult(false);

        return _inventory.Reserve(order.Sku, order.Quantity);
    }
}
