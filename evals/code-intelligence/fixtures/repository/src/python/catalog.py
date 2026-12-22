class StockLedger:
    def reserve(self, sku: str, quantity: int) -> bool:
        return quantity > 0


def reserve_from_warehouse(ledger: StockLedger, sku: str, quantity: int) -> bool:
    return ledger.reserve(sku, quantity)


def ship_order(order: dict) -> str:
    return "shipped"


def pickup_order(order: dict) -> str:
    return "pickup"


def dispatch_dynamic(order: dict, handler_name: str) -> str:
    handler = globals()[handler_name]
    return handler(order)


def invoke_reflective(client: object, method_name: str, payload: dict):
    operation = getattr(client, method_name)
    return operation(payload)
