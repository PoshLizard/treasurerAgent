from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest

from check_request_store import (MAX_LISTED_CHECK_REQUESTS, available_receipts, claim_check_request,
                                 create_check_request, finish_check_request, list_check_requests,
                                 requested_receipt_ids, update_submission_statuses)
from schemas import CheckRequestStatus, SubmissionStatus
from test_receipt_store import FakeConnection

CHECK_REQUEST_ID = uuid4()
RECEIPT_IDS = [uuid4(), uuid4()]


@pytest.fixture
def db(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(psycopg, "connect", lambda *args, **kwargs: connection)
    return connection


def row(**overrides):
    values = {"id": CHECK_REQUEST_ID, "receipt_ids": RECEIPT_IDS, "purchased": "Meat: Pork belly slices (x2)",
              "purpose": "Banquet supplies", "balance": Decimal("3684.54"), "total": Decimal("188.37"),
              "status": "queued", "error": None, "submission_guid": None, "submission_id": None,
              "submission_status": None, "created_at": datetime(2026, 11, 29, tzinfo=timezone.utc)}
    return values | overrides


def test_receipts_already_in_a_check_request_are_found(db):
    db.rows.append([(RECEIPT_IDS[1],)])

    assert requested_receipt_ids(RECEIPT_IDS) == [RECEIPT_IDS[1]]

    sql, params = db.queries[0]
    assert_counts_only_requests_that_hold_their_receipts(sql)
    assert params == (RECEIPT_IDS,)


def assert_counts_only_requests_that_hold_their_receipts(sql):
    assert "coalesce(submission_status, '') not in ('Denied', 'Deleted')" in sql  # refused, or the draft deleted
    # A failed fill frees its receipts, unless you finished its draft by hand and submitted it
    assert "(status <> 'failed' or coalesce(submission_status, 'In Progress') <> 'In Progress')" in sql


def test_available_receipts_are_the_ones_a_check_can_still_be_requested_for(db):
    receipt_id = uuid4()
    db.rows.append([{"id": receipt_id, "merchant": "DOLLAR TREE", "purchase_date": date(2024, 9, 19),
                     "total": Decimal("3.75"), "status": "needs_review", "issues": [],
                     "created_at": datetime(2026, 11, 2, tzinfo=timezone.utc)}])

    [available] = available_receipts()

    assert available.id == receipt_id
    sql = db.queries[0][0]
    assert "total is not null" in sql  # the form needs every receipt's total
    assert "not exists" in sql and "receipts.id = any(receipt_ids)" in sql
    assert_counts_only_requests_that_hold_their_receipts(sql)
    assert "limit" not in sql  # an old receipt that was never reimbursed must stay pickable


def test_create_saves_what_goes_on_the_form(db):
    db.rows.append(row())

    created = create_check_request(RECEIPT_IDS, "Meat: Pork belly slices (x2)", "Banquet supplies",
                                   Decimal("3684.54"), Decimal("188.37"))

    assert created.id == CHECK_REQUEST_ID
    assert created.status == "queued"
    assert db.params_of("insert into check_requests") == (
        RECEIPT_IDS, "Meat: Pork belly slices (x2)", "Banquet supplies", Decimal("3684.54"), Decimal("188.37"))


def test_list_returns_check_requests_newest_first(db):
    db.rows.append([row()])

    [listed] = list_check_requests()

    assert listed.receipt_ids == RECEIPT_IDS
    assert "order by created_at desc" in db.queries[0][0]
    assert "where submission_status is distinct from 'Deleted'" in db.queries[0][0]  # deleted drafts are hidden
    assert db.params_of("from check_requests") == (MAX_LISTED_CHECK_REQUESTS,)


def test_claim_takes_the_request_you_clicked(db):
    db.rows.append(row(status="filling"))

    claimed = claim_check_request(CHECK_REQUEST_ID)

    assert claimed.status == "filling"
    sql, params = db.queries[-1]
    assert "claimed_at = now()" in sql
    assert "where id = %s and status = 'queued'" in sql  # two tabs can't both fill it
    assert params == (CHECK_REQUEST_ID,)


def test_claim_first_gives_up_on_requests_a_closed_tab_left_behind(db):
    db.rows.append(None)

    claim_check_request(CHECK_REQUEST_ID)

    sql, params = db.queries[0]
    assert "set status = 'failed'" in sql
    assert "where status = 'filling' and claimed_at < now() - interval '30 minutes'" in sql
    assert params == ("Filling the form stopped before it finished. Request the check again.",)


def test_claiming_a_request_that_is_not_queued_is_none(db):
    db.rows.append(None)  # already filled, being filled, or no such request
    assert claim_check_request(CHECK_REQUEST_ID) is None


def test_finish_records_the_result_and_the_student_central_submission(db):
    guid, submission_id = uuid4(), uuid4()
    db.rows.append((CHECK_REQUEST_ID,))
    report = CheckRequestStatus(status="ready", submission_guid=guid, submission_id=submission_id)

    assert finish_check_request(CHECK_REQUEST_ID, report) is True

    sql, params = db.queries[0]
    assert "and status = 'filling'" in sql  # only a request the extension claimed can be finished
    assert params == ("ready", None, guid, submission_id, CHECK_REQUEST_ID)


def test_finishing_a_request_that_is_not_being_filled_changes_nothing(db):
    db.rows.append(None)
    assert finish_check_request(uuid4(), CheckRequestStatus(status="ready")) is False


def test_student_central_statuses_are_matched_by_submission_id(db):
    first, second = uuid4(), uuid4()

    update_submission_statuses([SubmissionStatus(submission_id=first, status="Pending"),
                                SubmissionStatus(submission_id=second, status="Approved")])

    sql, params = db.queries[0]
    assert "set submission_status = %s where submission_id = %s" in sql
    assert params == [("Pending", first), ("Approved", second)]


def test_drafts_missing_from_the_submissions_page_were_deleted(db):
    listed = uuid4()

    update_submission_statuses([SubmissionStatus(submission_id=listed, status="In Progress")])

    sql, params = db.queries[1]
    assert "set submission_status = 'Deleted'" in sql
    # Only drafts can be deleted, so a submitted request that's missing is left alone
    assert "(submission_status is null or submission_status = 'In Progress')" in sql
    assert "not (submission_id = any(%s))" in sql
    assert params == ([listed],)


def test_an_empty_submissions_page_deletes_nothing(db):
    # More likely a page that didn't parse than every draft deleted at once
    update_submission_statuses([])

    assert not any("'Deleted'" in sql for sql, _ in db.queries)
