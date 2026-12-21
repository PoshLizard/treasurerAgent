from decimal import Decimal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from receipt_store import DATABASE_URL
from schemas import CheckRequest, CheckRequestStatus, ReceiptSummary, SubmissionStatus

MAX_LISTED_CHECK_REQUESTS = 50
# Far longer than filling the form takes: the extension claims a request only once you're signed in
STALE_CLAIM = "30 minutes"
COLUMNS = ("id, receipt_ids, purchased, purpose, balance, total, status, error, submission_guid, submission_id, "
           "submission_status, created_at")
# A request holds its receipts, so one purchase can't be reimbursed twice, unless Student Central denied it,
# its draft was deleted there, or filling failed. A failed fill whose draft you finished and submitted by hand
# still holds them
HOLDS_RECEIPTS = """coalesce(submission_status, '') not in ('Denied', 'Deleted')
    and (status <> 'failed' or coalesce(submission_status, 'In Progress') <> 'In Progress')"""


def requested_receipt_ids(receipt_ids: list[UUID]) -> list[UUID]:
    """Return the receipts already in a check request that holds them."""
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            f"""select distinct receipt_id from check_requests, unnest(receipt_ids) as receipt_id
                where {HOLDS_RECEIPTS} and receipt_id = any(%s)""",
            (receipt_ids,),
        ).fetchall()
    return [row[0] for row in rows]


def available_receipts() -> list[ReceiptSummary]:
    """Return every receipt a check can still be requested for, newest first."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(
            f"""select id, merchant, purchase_date, total, status, issues, created_at from receipts
                where total is not null and not exists (
                    select 1 from check_requests where receipts.id = any(receipt_ids) and {HOLDS_RECEIPTS})
                order by created_at desc"""
        ).fetchall()
    return [ReceiptSummary(**row) for row in rows]


def create_check_request(receipt_ids: list[UUID], purchased: str, purpose: str, balance: Decimal,
                         total: Decimal) -> CheckRequest:
    """Queue a check request for the browser extension to fill."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            f"""insert into check_requests (receipt_ids, purchased, purpose, balance, total)
                values (%s, %s, %s, %s, %s) returning {COLUMNS}""",
            (receipt_ids, purchased, purpose, balance, total),
        ).fetchone()
    return CheckRequest(**row)


def list_check_requests() -> list[CheckRequest]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(
            f"""select {COLUMNS} from check_requests where submission_status is distinct from 'Deleted'
                order by created_at desc limit %s""",
            (MAX_LISTED_CHECK_REQUESTS,),
        ).fetchall()
    return [CheckRequest(**row) for row in rows]


def claim_check_request(check_request_id: UUID) -> CheckRequest | None:
    """Mark a queued request as being filled and return it, or None if it isn't queued."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        # A tab that was closed or lost its connection never reports back, so its request would sit in "filling"
        conn.execute(
            f"""update check_requests set status = 'failed', error = %s
                where status = 'filling' and claimed_at < now() - interval '{STALE_CLAIM}'""",
            ("Filling the form stopped before it finished. Request the check again.",),
        )
        row = conn.execute(
            f"""update check_requests set status = 'filling', claimed_at = now()
                where id = %s and status = 'queued' returning {COLUMNS}""",
            (check_request_id,),
        ).fetchone()
    return None if row is None else CheckRequest(**row)


def finish_check_request(check_request_id: UUID, report: CheckRequestStatus) -> bool:
    """Record whether the extension filled the form, and where it is. False if that request isn't being filled."""
    with psycopg.connect(DATABASE_URL) as conn:
        updated = conn.execute(
            """update check_requests set status = %s, error = %s, submission_guid = %s, submission_id = %s
               where id = %s and status = 'filling' returning id""",
            (report.status, report.error, report.submission_guid, report.submission_id, check_request_id),
        ).fetchone()
    return updated is not None


def update_submission_statuses(statuses: list[SubmissionStatus]) -> None:
    """Copy statuses from Student Central's Submissions page onto the check requests they belong to.

    A draft the page no longer lists was deleted there (only drafts can be), so it's marked Deleted. If it
    shows up again, the next copy overwrites that."""
    with psycopg.connect(DATABASE_URL) as conn:
        conn.cursor().executemany(
            "update check_requests set submission_status = %s where submission_id = %s",
            [(status.status, status.submission_id) for status in statuses],
        )
        # An empty page is more likely one that didn't parse than every draft deleted at once
        if statuses:
            conn.execute(
                """update check_requests set submission_status = 'Deleted'
                   where submission_id is not null and (submission_status is null or submission_status = 'In Progress')
                   and not (submission_id = any(%s))""",
                ([status.submission_id for status in statuses],),
            )
