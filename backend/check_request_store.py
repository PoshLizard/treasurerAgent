from decimal import Decimal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from receipt_store import DATABASE_URL
from schemas import CheckDetails, CheckRequest, CheckRequestStatus, SubmissionStatus

MAX_LISTED_CHECK_REQUESTS = 50
# Longer than the worker's 10 minute wait for you to sign in, plus the time it takes to fill the form
STALE_CLAIM = "30 minutes"
COLUMNS = ("id, receipt_ids, purchased, purpose, balance, total, status, error, submission_guid, submission_id, "
           "submission_status, organization, payee, mailing_address, filled, created_at")


def get_check_details() -> CheckDetails | None:
    """The check details saved in the web app, or None if they haven't been saved yet."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute("select organization, payee, mailing_address from check_details").fetchone()
    return None if row is None else CheckDetails(**row)


def save_check_details(details: CheckDetails) -> CheckDetails:
    """Save the check details, replacing any saved before."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            """insert into check_details (organization, payee, mailing_address) values (%s, %s, %s)
               on conflict (id) do update set organization = excluded.organization, payee = excluded.payee,
                   mailing_address = excluded.mailing_address, updated_at = now()
               returning organization, payee, mailing_address""",
            (details.organization, details.payee, details.mailing_address),
        ).fetchone()
    return CheckDetails(**row)


def requested_receipt_ids(receipt_ids: list[UUID]) -> list[UUID]:
    """Return the receipts already in a check request, so one purchase can't be reimbursed twice.

    Requests that failed to fill, were cancelled or that Student Central denied don't count, so those receipts can be
    requested again."""
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            """select distinct receipt_id from check_requests, unnest(receipt_ids) as receipt_id
               where status not in ('failed', 'cancelled') and submission_status is distinct from 'Denied'
                   and receipt_id = any(%s)""",
            (receipt_ids,),
        ).fetchall()
    return [row[0] for row in rows]


def create_check_request(receipt_ids: list[UUID], purchased: str, purpose: str, balance: Decimal,
                         total: Decimal, details: CheckDetails) -> CheckRequest:
    """Queue a check request for the form-filling worker, with a copy of the check details it goes out with."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            f"""insert into check_requests (receipt_ids, purchased, purpose, balance, total, organization, payee,
                                            mailing_address)
                values (%s, %s, %s, %s, %s, %s, %s, %s) returning {COLUMNS}""",
            (receipt_ids, purchased, purpose, balance, total, details.organization, details.payee,
             details.mailing_address),
        ).fetchone()
    return CheckRequest(**row)


def list_check_requests() -> list[CheckRequest]:
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(
            f"select {COLUMNS} from check_requests order by created_at desc limit %s",
            (MAX_LISTED_CHECK_REQUESTS,),
        ).fetchall()
    return [CheckRequest(**row) for row in rows]


def claim_check_request() -> CheckRequest | None:
    """Mark the oldest queued request as being filled and return it, or None if nothing is queued."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        # A worker that crashed or lost its connection never reports back, so its request would sit in "filling"
        conn.execute(
            f"""update check_requests set status = 'failed', error = %s
                where status = 'filling' and claimed_at < now() - interval '{STALE_CLAIM}'""",
            ("The worker stopped before it finished. Request the check again.",),
        )
        row = conn.execute(
            f"""update check_requests set status = 'filling', claimed_at = now()
                where id = (select id from check_requests where status = 'queued' order by created_at limit 1
                            for update skip locked)
                returning {COLUMNS}"""
        ).fetchone()
    return None if row is None else CheckRequest(**row)


def finish_check_request(check_request_id: UUID, report: CheckRequestStatus) -> bool:
    """Record whether the worker filled the form, and where it is. False if that request isn't being filled."""
    with psycopg.connect(DATABASE_URL) as conn:
        updated = conn.execute(
            """update check_requests set status = %s, error = %s, submission_guid = %s, submission_id = %s,
                   filled = %s
               where id = %s and status = 'filling' returning id""",
            (report.status, report.error, report.submission_guid, report.submission_id,
             Jsonb([field.model_dump() for field in report.filled]) if report.filled else None, check_request_id),
        ).fetchone()
    return updated is not None


def cancel_check_request(check_request_id: UUID) -> CheckRequest | None:
    """Stop a request that is waiting for the worker or being filled. None if it's past that point."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            f"""update check_requests set status = 'cancelled', error = null
                where id = %s and status in ('queued', 'filling') returning {COLUMNS}""",
            (check_request_id,),
        ).fetchone()
    return None if row is None else CheckRequest(**row)


def retry_check_request(check_request_id: UUID, details: CheckDetails) -> CheckRequest | None:
    """Queue a failed or cancelled request again with the check details saved now, so a wrong one can be fixed.

    The worker starts a fresh submission, so the link to any old draft is dropped. None if the request isn't failed or
    cancelled, or if one of its receipts was requested again since (it would be reimbursed twice)."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(
            f"""update check_requests set status = 'queued', error = null, claimed_at = null,
                    submission_guid = null, submission_id = null, submission_status = null, filled = null,
                    organization = %s, payee = %s, mailing_address = %s
                where id = %s and status in ('failed', 'cancelled')
                    and not exists (
                        select 1 from check_requests other, unnest(other.receipt_ids) as receipt_id
                        where other.id <> check_requests.id and other.status not in ('failed', 'cancelled')
                            and other.submission_status is distinct from 'Denied'
                            and receipt_id = any(check_requests.receipt_ids))
                returning {COLUMNS}""",
            (details.organization, details.payee, details.mailing_address, check_request_id),
        ).fetchone()
    return None if row is None else CheckRequest(**row)


def update_submission_statuses(statuses: list[SubmissionStatus]) -> None:
    """Copy statuses from Student Central's Submissions page onto the check requests they belong to."""
    with psycopg.connect(DATABASE_URL) as conn:
        conn.cursor().executemany(
            "update check_requests set submission_status = %s where submission_id = %s",
            [(status.status, status.submission_id) for status in statuses],
        )
