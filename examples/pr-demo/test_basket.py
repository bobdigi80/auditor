import pytest

from basket import DELIVERY_CHARGE, Basket


def test_subtotal_adds_every_line() -> None:
    basket = Basket()
    basket.add("tea", 250, 2)
    basket.add("milk", 120)
    assert basket.subtotal() == 620


def test_every_third_item_on_offer_is_free() -> None:
    basket = Basket()
    basket.add("soap", 300, 7)
    assert basket.three_for_two("soap") == 600


def test_delivery_is_free_from_forty_pounds() -> None:
    basket = Basket()
    basket.add("kettle", 4_000)
    assert basket.total() == 4_000


def test_delivery_is_charged_below_forty_pounds() -> None:
    basket = Basket()
    basket.add("mug", 800)
    assert basket.total() == 800 + DELIVERY_CHARGE


def test_a_line_needs_an_item() -> None:
    with pytest.raises(ValueError):
        Basket().add("tea", 250, 0)
