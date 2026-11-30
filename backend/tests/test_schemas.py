from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from schemas import CheckRequestCreate, Receipt, ReceiptResult


def receipt(**overrides) -> Receipt:
    # Numbers, not strings, because that's what the model sends
    values = {
        "merchant": "DOLLAR TREE",
        "purchase_date": "2024-09-19",
        "items": [{"raw_text": "RING POP", "item_code": None, "quantity": 1, "unit_price": None, "line_total": 1.25}],
        "subtotal": 1.25,
        "tax": 0,
        "tip": None,
        "total": 1.25,
    }
    return Receipt(**(values | overrides))


def test_money_from_the_model_has_no_float_error():
    # Decimal(0.1) is 0.1000000000000000055..., so this checks the conversion keeps the printed digits
    assert receipt(total=0.1).total == Decimal("0.1")


def test_printed_time_is_dropped_from_the_date():
    assert receipt(purchase_date="2024-09-19T14:32:07").purchase_date == date(2024, 9, 19)


@pytest.mark.parametrize("printed", ["2024-02-30", "09/19/2024", "SEPT 19"])
def test_unusable_date_becomes_null_instead_of_failing_the_receipt(printed):
    # Null gets flagged for review, while a validation error would throw away every line item
    assert receipt(purchase_date=printed).purchase_date is None


@pytest.mark.parametrize("printed, amount", [
    ("1.25N", "1.25"),     # Dollar Tree marks untaxed items with N
    ("3.00 T", "3.00"),    # other stores print a taxed flag after a space
    ("$14.75", "14.75"),
    ("1,234.50", "1234.50"),
    ("1.00-", "-1.00"),    # some stores print discounts with the minus at the end
])
def test_printed_money_is_read_as_a_number(printed, amount):
    # Copying a price exactly as printed must not throw away the whole receipt
    item = {"raw_text": "RING POP", "item_code": None, "quantity": 1, "unit_price": printed, "line_total": printed}
    parsed = receipt(items=[item], subtotal=printed, tax=printed, tip=printed, total=printed)
    assert parsed.items[0].line_total == parsed.items[0].unit_price == Decimal(amount)
    assert parsed.subtotal == parsed.tax == parsed.tip == parsed.total == Decimal(amount)


def test_money_leaves_the_api_as_exact_strings():
    data = ReceiptResult(id=uuid4(), receipt=receipt(), issues=[]).model_dump(mode="json")
    assert data["receipt"]["total"] == "1.25"
    assert data["receipt"]["items"][0]["line_total"] == "1.25"


# Check requests

def check_request(**overrides):
    values = {"receipt_ids": [uuid4()], "purpose": "Supplies for our end of year banquet", "balance": "3684.54"}
    return CheckRequestCreate(**(values | overrides))


def test_a_check_request_covers_one_to_five_receipts():
    # Student Central's form has five receipt slots
    assert len(check_request(receipt_ids=[uuid4() for _ in range(5)]).receipt_ids) == 5
    for count in (0, 6):
        with pytest.raises(ValueError):
            check_request(receipt_ids=[uuid4() for _ in range(count)])


def test_a_receipt_cannot_be_listed_twice_in_one_request():
    receipt_id = uuid4()
    with pytest.raises(ValueError, match="once"):
        check_request(receipt_ids=[receipt_id, receipt_id])


def test_a_check_request_needs_a_purpose():
    assert check_request(purpose="  Banquet supplies ").purpose == "Banquet supplies"
    with pytest.raises(ValueError):
        check_request(purpose="   ")
