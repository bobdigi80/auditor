"""A shopping basket: lines, a multi-buy offer and a delivery charge.

Prices are in pence, so the sums are exact.
"""

from dataclasses import dataclass, field

FREE_DELIVERY_FROM = 4_000
DELIVERY_CHARGE = 399


@dataclass(frozen=True)
class Line:
    sku: str
    unit_price: int
    quantity: int

    def __post_init__(self) -> None:
        if self.unit_price < 0:
            raise ValueError("a price can't be negative")
        if self.quantity < 1:
            raise ValueError("a line needs at least one item")


@dataclass
class Basket:
    lines: list[Line] = field(default_factory=list[Line])

    def add(self, sku: str, unit_price: int, quantity: int = 1) -> None:
        self.lines.append(Line(sku, unit_price, quantity))

    def subtotal(self) -> int:
        return sum(line.unit_price * line.quantity for line in self.lines)

    def three_for_two(self, sku: str) -> int:
        """The saving on `sku`: every third item of it is free."""
        items = sum(line.quantity for line in self.lines if line.sku == sku)
        prices = [line.unit_price for line in self.lines if line.sku == sku]
        if not prices:
            return 0
        return (items // 3) * min(prices)

    def delivery(self, subtotal: int) -> int:
        return 0 if subtotal >= FREE_DELIVERY_FROM else DELIVERY_CHARGE

    def total(self, offer_skus: tuple[str, ...] = ()) -> int:
        subtotal = self.subtotal() - sum(self.three_for_two(sku) for sku in offer_skus)
        return subtotal + self.delivery(subtotal)
