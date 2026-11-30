import base64

import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage
from langchain_google_genai.chat_models import GoogleAPIError

from receipts import DESCRIBE_PROMPT, PROMPT, describe_purchases, extract_receipt
from schemas import Receipt


class FakeExtractor:
    """Stands in for the Gemini extractor: records what it was sent and returns a canned result."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        if self.error:
            raise self.error
        return self.result


def test_sends_the_prompt_and_the_image():
    fake = FakeExtractor()
    extract_receipt(b"photo bytes", "image/png", fake)

    [message] = fake.messages
    assert message["role"] == "user"
    assert message["content"] == [
        {"type": "text", "text": PROMPT},
        {"type": "image", "base64": base64.b64encode(b"photo bytes").decode(), "mime_type": "image/png"},
    ]


def test_returns_the_parsed_receipt():
    receipt = Receipt(merchant="DOLLAR TREE", purchase_date=None, items=[], subtotal=None, tax=None, tip=None, total=None)
    assert extract_receipt(b"photo", "image/jpeg", FakeExtractor(result=receipt)) is receipt


def test_output_that_does_not_fit_the_schema_counts_as_unreadable():
    # Reached only after the fallback model also failed, so the endpoint can say "try a clearer photo"
    fake = FakeExtractor(error=OutputParserException("Failed to parse Receipt"))
    assert extract_receipt(b"photo", "image/jpeg", fake) is None


def test_model_outage_is_not_mistaken_for_an_unreadable_photo():
    # An outage must reach the endpoint as an error, so it says "try again in a minute" instead
    fake = FakeExtractor(error=GoogleAPIError(503, {"error": {"message": "overloaded"}}))
    with pytest.raises(GoogleAPIError):
        extract_receipt(b"photo", "image/jpeg", fake)


# Describing purchases for the check request form

def grocery_receipt(**overrides):
    values = {"merchant": "H MART", "purchase_date": "2026-11-20", "subtotal": None, "tax": None, "tip": None,
              "total": "12.48", "items": [
                  {"raw_text": "PORK BELLY SLC", "item_code": None, "quantity": "2", "unit_price": None, "line_total": "9.98"},
                  {"raw_text": "BEAN SPRT", "item_code": None, "quantity": "1.32", "unit_price": "1.89", "line_total": "2.50"},
              ]}
    return Receipt(**(values | overrides))


def test_describing_sends_every_items_printed_name_and_quantity():
    fake = FakeExtractor(result=AIMessage(content="Meat: Pork belly slices (x2)"))
    describe_purchases([grocery_receipt(), grocery_receipt(merchant="DOLLAR TREE", items=[
        {"raw_text": "PLATES 50CT", "item_code": None, "quantity": "1", "unit_price": None, "line_total": "1.25"}])], fake)

    [message] = fake.messages
    prompt = message["content"]
    assert prompt.startswith(DESCRIBE_PROMPT)
    for expected in ("H MART", "PORK BELLY SLC, quantity 2", "BEAN SPRT, quantity 1.32", "DOLLAR TREE", "PLATES 50CT, quantity 1"):
        assert expected in prompt


def test_describing_returns_the_models_text_without_surrounding_space():
    fake = FakeExtractor(result=AIMessage(content=[{"type": "text", "text": "\nMeat: Pork belly slices (x2)\n"}]))
    assert describe_purchases([grocery_receipt()], fake) == "Meat: Pork belly slices (x2)"
