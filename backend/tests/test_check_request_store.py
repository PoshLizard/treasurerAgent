from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest

from check_request_store import (MAX_LISTED_CHECK_REQUESTS, cancel_check_request, claim_check_request,
                                 create_check_request, finish_check_request, get_check_details, list_check_requests,
                                 requested_receipt_ids, retry_check_request, save_check_details,
                                 update_submission_statuses)
from schemas import CheckDetails, CheckRequestStatus, FilledField, SubmissionStatus
from test_receipt_store import FakeConnection

CHECK_REQUEST_ID = uuid4()
RECEIPT_IDS = [uuid4(), uuid4()]
DETAILS = CheckDetails(organization="Asian & Pacific Islander Student Association", payee="Test Payee",
                       mailing_address="1 Test St, Newark, DE 19716")


@pytest.fixture
def db(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(psycopg, "connect", lambda *args, **kwargs: connection)
    return connection


def row(**overrides):
    values = {"id": CHECK_REQUEST_ID, "receipt_ids": RECEIPT_IDS, "purchased": "Meat: Pork belly slices (x2)",
              "purpose": "Banquet supplies", "balance": Decimal("3684.54"), "total": Decimal("188.37"),
              "status": "queued", "error": None, "submission_guid": None, "submission_id": None,
              "submission_status": None, "created_at": datetime(2026, 11, 29, tzinfo=timezone.utc)} | DETAILS.model_dump()
    return values | overrides


def test_receipts_already_in_a_check_request_are_found(db):
    db.rows.append([(RECEIPT_IDS[1],)])

    assert requested_receipt_ids(RECEIPT_IDS) == [RECEIPT_IDS[1]]

    sql, params = db.queries[0]
    # A request that failed to fill or was cancelled never reached Student Central
    assert "status not in ('failed', 'cancelled')" in sql
    assert "'Denied'" in sql  # Student Central refused it, so the receipt can be requested again
    assert params == (RECEIPT_IDS,)


def test_create_saves_what_goes_on_the_form(db):
    db.rows.append(row())

    created = create_check_request(RECEIPT_IDS, "Meat: Pork belly slices (x2)", "Banquet supplies",
                                   Decimal("3684.54"), Decimal("188.37"), DETAILS)

    assert created.id == CHECK_REQUEST_ID
    assert created.status == "queued"
    assert created.payee == "Test Payee"
    # A copy of the check details, so editing them later doesn't change a request that's already made
    assert db.params_of("insert into check_requests") == (
        RECEIPT_IDS, "Meat: Pork belly slices (x2)", "Banquet supplies", Decimal("3684.54"), Decimal("188.37"),
        "Asian & Pacific Islander Student Association", "Test Payee", "1 Test St, Newark, DE 19716")


def test_check_details_not_saved_yet_are_none(db):
    db.rows.append(None)
    assert get_check_details() is None


def test_saved_check_details_are_returned(db):
    db.rows.append(DETAILS.model_dump())
    assert get_check_details() == DETAILS


def test_saving_check_details_keeps_a_single_row(db):
    db.rows.append(DETAILS.model_dump())

    assert save_check_details(DETAILS) == DETAILS

    sql, params = db.queries[0]
    assert "on conflict (id) do update" in sql  # the second save replaces the first instead of adding a row
    assert params == ("Asian & Pacific Islander Student Association", "Test Payee", "1 Test St, Newark, DE 19716")


def test_list_returns_check_requests_newest_first(db):
    db.rows.append([row()])

    [listed] = list_check_requests()

    assert listed.receipt_ids == RECEIPT_IDS
    assert "order by created_at desc" in db.queries[0][0]
    assert db.params_of("from check_requests") == (MAX_LISTED_CHECK_REQUESTS,)


def test_claim_hands_the_oldest_queued_request_to_one_worker(db):
    db.rows.append(row(status="filling"))

    claimed = claim_check_request()

    assert claimed.status == "filling"
    sql = db.queries[-1][0]
    assert "claimed_at = now()" in sql
    assert "where status = 'queued' order by created_at limit 1" in sql
    assert "for update skip locked" in sql  # two workers can't claim the same request


def test_claim_first_gives_up_on_requests_a_crashed_worker_left_behind(db):
    db.rows.append(None)

    claim_check_request()

    sql, params = db.queries[0]
    assert "set status = 'failed'" in sql
    assert "where status = 'filling' and claimed_at < now() - interval '30 minutes'" in sql
    assert params == ("The worker stopped before it finished. Request the check again.",)


def test_claim_with_nothing_queued_is_none(db):
    db.rows.append(None)
    assert claim_check_request() is None


def test_finish_records_the_result_and_the_student_central_submission(db):
    guid, submission_id = uuid4(), uuid4()
    db.rows.append((CHECK_REQUEST_ID,))
    report = CheckRequestStatus(status="ready", submission_guid=guid, submission_id=submission_id)

    assert finish_check_request(CHECK_REQUEST_ID, report) is True

    sql, params = db.queries[0]
    assert "and status = 'filling'" in sql  # only a request a worker claimed can be finished
    assert params == ("ready", None, guid, submission_id, None, CHECK_REQUEST_ID)


def test_finish_saves_what_the_worker_read_back_from_the_form(db):
    db.rows.append((CHECK_REQUEST_ID,))
    filled = [FilledField(section="Request for Reimbursement", label="Total", value="14.75", expected="14.75", ok=True),
              FilledField(section="Receipts", label="Receipt 1", value=None, expected="receipt-1.jpeg", ok=False)]

    finish_check_request(CHECK_REQUEST_ID, CheckRequestStatus(status="ready", filled=filled))

    saved = db.queries[0][1][4]
    assert "filled = %s" in db.queries[0][0]
    assert saved.obj == [field.model_dump() for field in filled]  # stored as jsonb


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


def test_cancel_stops_a_request_that_is_waiting_or_being_filled(db):
    db.rows.append(row(status="cancelled"))

    cancelled = cancel_check_request(CHECK_REQUEST_ID)

    assert cancelled.status == "cancelled"
    sql, params = db.queries[0]
    assert "set status = 'cancelled'" in sql
    assert "status in ('queued', 'filling')" in sql  # a filled or submitted request is past cancelling
    assert params == (CHECK_REQUEST_ID,)


def test_cancelling_a_request_that_is_past_cancelling_is_none(db):
    db.rows.append(None)
    assert cancel_check_request(CHECK_REQUEST_ID) is None


def test_retry_queues_the_request_again_with_the_current_check_details(db):
    fixed = DETAILS.model_copy(update={"organization": "Asian and Pacific Islander Student Association"})
    db.rows.append(row(organization=fixed.organization))

    retried = retry_check_request(CHECK_REQUEST_ID, fixed)

    assert retried.status == "queued"
    assert retried.organization == "Asian and Pacific Islander Student Association"
    sql, params = db.queries[0]
    assert "set status = 'queued'" in sql
    assert "submission_guid = null" in sql  # the worker starts a fresh submission, so the old draft is unlinked
    assert "filled = null" in sql  # what the last attempt filled in no longer applies
    assert "status in ('failed', 'cancelled')" in sql  # only a request that isn't going anywhere
    # Not if one of its receipts was requested again since, or it would be reimbursed twice
    assert "not exists" in sql and "other.status not in ('failed', 'cancelled')" in sql
    assert params == ("Asian and Pacific Islander Student Association", "Test Payee", "1 Test St, Newark, DE 19716",
                      CHECK_REQUEST_ID)


def test_retrying_a_request_that_cannot_be_retried_is_none(db):
    db.rows.append(None)
    assert retry_check_request(CHECK_REQUEST_ID, DETAILS) is None
