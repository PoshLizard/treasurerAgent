"""Run from the repo root: python -m pytest worker. Filling the form itself needs Student Central, so
it's checked by watching a real run, not here."""
import os

# Fake settings before the import, which reads them. load_dotenv() never overrides a set variable
os.environ.update({"BACKEND_URL": "http://127.0.0.1:1", "API_SECRET": "test-api-secret",
                   "CHECK_PAYEE": "Test Payee", "CHECK_MAILING_ADDRESS": "1 Test St, Newark, DE 19716"})

import pytest

from fill_check_request import MAX_PHOTO_BYTES, parse_submissions, photo_file


def test_a_jpeg_photo_becomes_a_numbered_upload():
    assert photo_file(2, "image/jpeg", b"photo") == {"name": "receipt-2.jpeg", "mimeType": "image/jpeg", "buffer": b"photo"}


@pytest.mark.parametrize("mime_type", ["image/heic", "image/webp"])
def test_photo_types_student_central_rejects_are_caught_first(mime_type):
    with pytest.raises(ValueError, match=f"Receipt 1's photo is {mime_type}"):
        photo_file(1, mime_type, b"photo")


def test_a_photo_over_student_centrals_size_limit_is_caught_first():
    with pytest.raises(ValueError, match="4 MB"):
        photo_file(1, "image/png", b"x" * MAX_PHOTO_BYTES)


# Rows copied from Student Central's Submissions page on 2026-11-29
DRAFT_ROW = """<tr class="gridrow"><td data-label="Name">Request for Check Form</td><td data-label="Status">In Progress</td><td data-label="Status Date">11/29/2026 1:45 PM</td><td data-label="Date Completed"></td> <td class="mdl-data-table__cell--non-numeric"> <a href="https://studentcentral.udel.edu/submitter/form/review/8bb21df7-5b73-40f2-9049-60549e0b0de0" class="icon-eye" >View Submission: Request for Check Form</a> <a href="https://studentcentral.udel.edu/api/forms/pillar/forms/submission/7d187876-621e-4d69-bc96-85e5d68c2eeb/print" class="icon-print" target="_blank">Print Submission: Request for Check Form</a> <a href="https://studentcentral.udel.edu/submitter/form/deletesubmission/8bb21df7-5b73-40f2-9049-60549e0b0de0" class="icon-delete confirmLink" title="Cancel/Delete for Request for Check Form" data-id="8bb21df7-5b73-40f2-9049-60549e0b0de0">Delete Submission: Request for Check Form </a> </td> </tr>"""
SUBMITTED_ROW = """<tr class="gridrow_alternate"><td data-label="Name">Request for Check Form</td><td data-label="Status">Pending</td><td data-label="Status Date">11/18/2026 3:53 PM</td><td data-label="Date Completed">11/18/2026 3:53 PM</td> <td class="mdl-data-table__cell--non-numeric"> <a href="https://studentcentral.udel.edu/forms/submission/view/61a21f48-51c5-4db5-a9b7-f6cdaf9a858f?backLabel=Back%20To%20My%20Submissions&amp;backUrl=%2Fsubmissions" class="icon-eye" >View Submission: Request for Check Form</a> </td> </tr>"""


def page_of(*rows):
    return f'<table><thead><tr><th>Name</th><th>Status</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'


def test_a_draft_gives_its_submission_id_and_guid():
    assert parse_submissions(page_of(DRAFT_ROW)) == [{"submission_id": "7d187876-621e-4d69-bc96-85e5d68c2eeb",
                                                      "guid": "8bb21df7-5b73-40f2-9049-60549e0b0de0",
                                                      "status": "In Progress"}]


def test_a_submitted_request_has_only_its_submission_id():
    assert parse_submissions(page_of(SUBMITTED_ROW)) == [{"submission_id": "61a21f48-51c5-4db5-a9b7-f6cdaf9a858f",
                                                          "guid": None, "status": "Pending"}]


def test_rows_without_a_submission_link_are_skipped():
    # The header row, for one
    assert [row["status"] for row in parse_submissions(page_of(DRAFT_ROW, SUBMITTED_ROW))] == ["In Progress", "Pending"]
    assert parse_submissions(page_of()) == []
