import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator

# A tax flag printed after a price: "1.25N" at Dollar Tree, "3.00 T" elsewhere
TAX_FLAG = re.compile(r"\s*[A-Za-z]{1,2}$")


def parse_printed_money(value):
    """Turn a price copied exactly as printed into a number, so one "1.25N" can't fail the whole receipt."""
    if not isinstance(value, str):
        return value
    text = TAX_FLAG.sub("", value.strip().replace("$", "").replace(",", ""))
    # Some stores print discounts with the minus at the end: "1.00-"
    return f"-{text[:-1].strip()}" if text.endswith("-") else text

class Link(BaseModel):
    """A page the treasurer can act on"""
    label: str = Field(description="What the page is for, e.g. 'Panda Express fundraiser sign-up'")
    url: str = Field(description="URL returned by a tool")

class Answer(BaseModel):
    """A researched answer to the treasurer's question"""
    summary: str = Field(description="The answer to the treasurer's question, based on the sources")
    action_links: list[Link] = Field(description="Pages where the treasurer can take the next step: sign-up or registration forms, applications, order pages. Only URLs returned by tools. Empty list if none")
    sources: list[str] = Field(description="URLs returned by tools that support the answer. Empty list if no tool returned a URL")

class ChatRequest(BaseModel):
    message: str

class LineItem(BaseModel):
    """One line on a receipt"""
    raw_text: str = Field(description="The item name exactly as printed, without its code or price, e.g. 'GV WHL MLK'")
    item_code: str | None = Field(description="The printed product or UPC code. Null if none is printed")
    quantity: Decimal = Field(description="The printed quantity or weight, 1 if none is printed")
    unit_price: Decimal | None = Field(description="The printed price per unit or per pound. Null if none is printed")
    line_total: Decimal = Field(description="The amount printed for this line. Negative for discounts and coupons")

    _parse_money = field_validator("unit_price", "line_total", mode="before")(parse_printed_money)

# Fields are nullable because a required field pressures the model to invent a value
class Receipt(BaseModel):
    """The values printed on one receipt. Null means missing or unreadable, never a guess"""
    merchant: str | None = Field(description="The store or restaurant name. Null if unreadable")
    purchase_date: date | None = Field(description="The purchase date as YYYY-MM-DD. Null if unreadable")
    items: list[LineItem] = Field(description="Every item, fee, deposit and discount in printed order. Leave out subtotal, tax, tip, total and payment lines")
    subtotal: Decimal | None = Field(description="The printed subtotal. Null if none is printed")
    tax: Decimal | None = Field(description="The printed tax. Null if none is printed")
    tip: Decimal | None = Field(description="The tip, including a handwritten one. Null if none")
    total: Decimal | None = Field(description="The final amount paid, including a handwritten total. Null if unreadable")

    _parse_money = field_validator("subtotal", "tax", "tip", "total", mode="before")(parse_printed_money)

    @field_validator("purchase_date", mode="before")
    @classmethod
    def parse_printed_date(cls, value):
        # The model sometimes copies the time too, which a date field rejects. A date that still
        # won't parse (misread as 2026-02-30, say) becomes null and gets flagged, instead of
        # failing validation and losing every line item with it
        if not isinstance(value, str):
            return value
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None

class ReceiptResult(BaseModel):
    id: UUID
    receipt: Receipt
    issues: list[str]

class ReceiptDetail(ReceiptResult):
    status: str
    created_at: datetime

class PhotoLink(BaseModel):
    url: str = Field(description="A link to the photo that expires after a minute")

class ReceiptSummary(BaseModel):
    id: UUID
    merchant: str | None
    purchase_date: date | None
    total: Decimal | None
    status: str
    issues: list[str]
    created_at: datetime

# Typed into the web app, so trimmed and kept to a sensible length
DetailText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]

class CheckDetails(BaseModel):
    """What goes on every Request for Check Form, saved once in the web app instead of typed for each request"""
    organization: DetailText = Field(description="The organization exactly as Student Central's organization list names it")
    payee: DetailText = Field(description="Who the check is made out to")
    mailing_address: DetailText = Field(description="The payee's full name and mailing address, as the form asks")

class CheckRequestCreate(BaseModel):
    # Student Central's Request for Check Form has five receipt slots
    receipt_ids: list[UUID] = Field(min_length=1, max_length=5)
    purpose: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    balance: Decimal = Field(description="The checking account balance on the online ledger, which the form asks for")

    @field_validator("receipt_ids")
    @classmethod
    def each_receipt_once(cls, receipt_ids):
        if len(set(receipt_ids)) != len(receipt_ids):
            raise ValueError("Each receipt can only be listed once.")
        return receipt_ids

class FilledField(BaseModel):
    """One answer or upload on the Request for Check Form, as the worker read it back after filling it in."""
    section: str = Field(max_length=100)       # the form's page, e.g. "Request for Reimbursement"
    label: str = Field(max_length=200)
    value: str | None = Field(default=None, max_length=5000)     # what the form holds; None if it couldn't be read
    expected: str | None = Field(default=None, max_length=5000)  # what the worker meant to enter
    ok: bool                                   # the two match (for an upload: Student Central recorded the file)

class CheckRequest(BaseModel):
    id: UUID
    receipt_ids: list[UUID]
    purchased: str
    purpose: str
    balance: Decimal
    total: Decimal
    status: str
    error: str | None
    # The submission in Student Central: its Guid while it's a draft (the review page, with Submit),
    # the id its Submissions page lists it under, and the status shown there
    submission_guid: UUID | None
    submission_id: UUID | None
    submission_status: str | None
    # A copy of the check details when it was made. Null on requests made before they were saved in the app
    organization: str | None
    payee: str | None
    mailing_address: str | None
    filled: list[FilledField] | None = None
    created_at: datetime

class CheckRequestStatus(BaseModel):
    """What the form-filling worker reports. "ready" means it stopped at the review page for the treasurer to submit."""
    status: Literal["ready", "failed"]
    error: str | None = None
    submission_guid: UUID | None = None
    submission_id: UUID | None = None
    # Everything the worker entered, read back from the form, so the treasurer can check it before submitting
    filled: list[FilledField] | None = Field(default=None, max_length=100)

class SubmissionStatus(BaseModel):
    """A submission's status on Student Central's Submissions page: In Progress, Pending, Approved or Denied"""
    submission_id: UUID
    status: str = Field(min_length=1, max_length=50)
