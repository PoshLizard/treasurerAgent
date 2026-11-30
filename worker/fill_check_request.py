"""Fills Student Central's Request for Check Form from check requests made in the web app.

It runs on the treasurer's laptop, not on Render, and drives a real Edge window: you sign in to
Student Central with UD SSO and Duo yourself, so it never sees your password. It stops on the
review page, so a person always reads the form and presses Submit. Every 10 minutes it copies each
submission's status (Pending, Approved, Denied) from Student Central into the web app.

Run from the repo root: python worker/fill_check_request.py
"""
from dotenv import load_dotenv
load_dotenv()  # the repo's .env, shared with the backend

import os
import re
import time
import traceback
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from playwright.sync_api import Error as PlaywrightError, Page, expect, sync_playwright

BACKEND_URL = os.environ["BACKEND_URL"]
API_SECRET = os.environ["API_SECRET"]
# Personal details live in .env, because this repo is public
PAYEE = os.environ["CHECK_PAYEE"]
MAILING_ADDRESS = os.environ["CHECK_MAILING_ADDRESS"]

SITE = "https://studentcentral.udel.edu"
# "new" starts a fresh submission even when a draft is in progress, so no old answers or files carry over
NEW_SUBMISSION = "/submitter/form/new/694797"
SUBMISSIONS = f"{SITE}/submissions"
ORGANIZATION = "Asian & Pacific Islander Student Association"
# Outside the repo, because it holds your Student Central sign-in
PROFILE_DIR = Path.home() / ".treasurer-agent" / "edge-profile"
POLL_SECONDS = 30
SYNC_MINUTES = 10
SIGN_IN_MINUTES = 10
REPORT_ATTEMPTS = 10
REJECTED = "There was a problem with your submission"

# Answer ids read from the live form on 2026-11-29. If the office edits the form they change, and
# filling stops with a timeout instead of typing into the wrong box
PURCHASED = "#answerTextBox-49135444-free"
PURPOSE = "#answerTextBox-49135445-free"
TOTAL = "#answerTextBox-49135446-free"
BALANCE = "#answerTextBox-49135447-free"
CONFIRMATIONS = ["49135448", "49135449", "49135450"]  # RSO policies, I'm the treasurer, not reimbursed elsewhere
PAYEE_BOX = "#answerTextBox-49135451-free"
PICKUP = "#dropDown-14439218"
ADDRESS_BOX = "#answerTextBox-49135454-free"

# Student Central's upload dialog refuses other types (HEIC, WebP) and files of 4 MB or more
ACCEPTED_PHOTO_TYPES = {"image/jpeg", "image/png"}
MAX_PHOTO_BYTES = 4 * 1024 * 1024

# The Submissions page is a plain server-rendered table, so a few patterns read it without a browser tab.
# A draft's links hold its Guid and its submission id; once submitted, only the submission id is left
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
STATUS_CELL = re.compile(r'data-label="Status">\s*([^<]*?)\s*<')
SUBMISSION_ID = re.compile(r"forms/submission/(?:view/)?([0-9a-f-]{36})")
DRAFT_GUID = re.compile(r"submitter/form/review/([0-9a-f-]{36})")


def first_line(error: Exception) -> str:
    """The readable part of an error. Playwright's messages go on to a long call log."""
    return (str(error).strip() or type(error).__name__).splitlines()[0]


def photo_file(number: int, mime_type: str, body: bytes) -> dict:
    """A receipt photo as a file for the upload dialog, or ValueError if Student Central would refuse it."""
    if mime_type not in ACCEPTED_PHOTO_TYPES:
        raise ValueError(f"Receipt {number}'s photo is {mime_type}, and Student Central only takes JPG and PNG. "
                         "Upload it again as a JPG, then request the check again.")
    if len(body) >= MAX_PHOTO_BYTES:
        raise ValueError(f"Receipt {number}'s photo is over Student Central's 4 MB limit.")
    return {"name": f"receipt-{number}.{mime_type.removeprefix('image/')}", "mimeType": mime_type, "buffer": body}


def parse_submissions(html: str) -> list[dict]:
    """Each submission on the Submissions page: its id, its Guid if it's still a draft, and its status."""
    submissions = []
    for row in ROW.findall(html):
        submission_id, status = SUBMISSION_ID.search(row), STATUS_CELL.search(row)
        if submission_id and status:
            guid = DRAFT_GUID.search(row)
            submissions.append({"submission_id": submission_id[1], "guid": guid[1] if guid else None,
                                "status": status[1]})
    return submissions


def read_submissions(browser) -> list[dict] | None:
    """The Submissions page, fetched with Edge's sign-in but without opening a tab. None if you're signed out."""
    response = browser.request.get(SUBMISSIONS)
    if not response.ok or urlparse(response.url).path != "/submissions":  # sent to sign in instead
        return None
    return parse_submissions(response.text())


def download_photos(backend, browser, receipt_ids: list[str]) -> list[dict]:
    photos = []
    for number, receipt_id in enumerate(receipt_ids, start=1):
        link = backend.get(f"/receipts/{receipt_id}/photo")
        if not link.ok:
            raise RuntimeError(f"Couldn't get receipt {number}'s photo: {link.status} {link.text()}")
        # The browser's own client, not the backend one, so the API key isn't sent to Supabase
        photo = browser.request.get(link.json()["url"])
        if not photo.ok:
            raise RuntimeError(f"Couldn't download receipt {number}'s photo: {photo.status}")
        photos.append(photo_file(number, photo.headers.get("content-type", "").split(";")[0], photo.body()))
    return photos


def next_page(page: Page, heading: str) -> None:
    """Press Next and wait for the page with this heading, or fail if Student Central rejects an answer."""
    page.get_by_role("button", name="Next").click()
    rejected = page.get_by_text(REJECTED)
    page.get_by_role("heading", name=heading, exact=True).or_(rejected).first.wait_for()
    if rejected.count():
        raise RuntimeError(f"Student Central didn't accept the answers before the {heading} page. "
                           "The Edge window shows which.")


def choose(page: Page, question: str, choice: str) -> None:
    """Answer a dropdown or radio question. The event page couldn't be inspected without uploading a receipt."""
    group = page.locator(".form-group", has_text=question)
    dropdown = group.locator("select")
    if dropdown.count():
        dropdown.select_option(label=choice)
    else:
        group.get_by_label(choice, exact=True).check()


def open_new_submission(page: Page) -> str:
    """Start a fresh Request for Check Form submission and return its Guid."""
    page.goto(SITE + NEW_SUBMISSION)
    if "/submitter/form/" not in page.url:  # sent to the home page: the sign-in expired
        print("Sign in to Student Central in the Edge window. The form opens after you do.")
        page.goto(f"{SITE}/account/login?returnUrl={quote(NEW_SUBMISSION)}")
        page.wait_for_url("**/submitter/form/**", timeout=SIGN_IN_MINUTES * 60_000)
    guid = parse_qs(urlparse(page.url).query).get("Guid")
    if not guid:
        raise RuntimeError(f"Student Central opened {page.url} instead of a new form.")
    return guid[0]


def fill_form(page: Page, request: dict, photos: list[dict]) -> None:
    # The organization picker loads after the page, and click() waits for it
    page.get_by_role("combobox").click()
    page.get_by_role("option", name=ORGANIZATION).click()
    next_page(page, "Request for Reimbursement")

    page.locator(PURCHASED).fill(request["purchased"])
    page.locator(PURPOSE).fill(request["purpose"])
    page.locator(TOTAL).fill(f"{Decimal(request['total']):.2f}")
    page.locator(BALANCE).fill(f"{Decimal(request['balance']):.2f}")
    for checkbox in CONFIRMATIONS:
        page.locator(f'[id="{checkbox}"]').check()  # [id=] because a CSS #id can't start with a digit
    page.locator(PAYEE_BOX).fill(PAYEE)
    page.locator(PICKUP).select_option(label="Yes, this check will be picked up.")
    page.locator(ADDRESS_BOX).fill(MAILING_ADDRESS)
    next_page(page, "Receipts")

    # The first five upload questions are RECEIPT 1 to 5. The sixth is the merch approval form
    for slot, photo in zip(page.locator(".fileUploadQuestion").all(), photos):
        slot.locator("input[type=button]").click()
        dialog = page.locator(".ui-dialog:visible")
        dialog.locator("input[type=file]").set_input_files(photo)
        dialog.get_by_role("button", name="Ok").click()
        # The page records the uploaded file in this hidden field once the upload finishes
        expect(slot.locator(".temporaryFileNameField")).not_to_have_value("", timeout=60_000)
        expect(dialog).to_be_hidden()
    next_page(page, "Event Questions")

    # shortcut: always "No", like every request so far; add the two questions to the web app's
    # form when an event purchase needs a check. The review page shows these before you submit
    choose(page, "Is this reimbursement for an Event?", "No")
    choose(page, "Event Supplemental Allocation", "No")
    next_page(page, "Review Submission")


def find_submission_id(browser, guid: str) -> str | None:
    """The id the Submissions page lists this draft under. Unlike the Guid, it stays once it's submitted."""
    try:
        for submission in read_submissions(browser) or []:
            if submission["guid"] == guid:
                return submission["submission_id"]
    except PlaywrightError as error:
        print(f"Couldn't read the Submissions page: {first_line(error)}")
    print("Couldn't find this one on the Submissions page, so the web app won't show its status.")
    return None


def wait(browser, seconds: int) -> None:
    """Wait through Playwright while a tab is open, so a dialog you open there still gets handled."""
    try:
        browser.pages[0].wait_for_timeout(seconds * 1000)
    except (IndexError, PlaywrightError):  # no tabs, or Edge was closed
        time.sleep(seconds)


def launch(playwright):
    return playwright.chromium.launch_persistent_context(PROFILE_DIR, channel="msedge", headless=False)


def new_tab(playwright, browser):
    """Open a tab, reopening Edge if its window was closed. Returns the browser, which may be new, and the tab."""
    try:
        page = browser.new_page()
    except PlaywrightError:
        print("Edge was closed, so it's opening again.")
        browser = launch(playwright)
        page = browser.pages[0]
    # Playwright cancels any dialog nobody handles, which would cancel a confirm when you press Submit
    page.on("dialog", lambda dialog: dialog.accept())
    return browser, page


def claim(backend) -> dict | None:
    """The next queued check request, or None if there's none or the backend can't be reached."""
    try:
        response = backend.post("/check-requests/claim")
    except PlaywrightError as error:
        print(f"Couldn't reach the backend: {first_line(error)}")
        return None
    if not response.ok:
        print(f"The backend answered {response.status}: {response.text()}")
        return None
    return response.json()


def report(backend, browser, request_id: str, **result) -> None:
    """Save how filling went, retrying through backend outages so the request doesn't sit in "filling"."""
    for _ in range(REPORT_ATTEMPTS):
        try:
            response = backend.put(f"/check-requests/{request_id}/status", data=result)
            if response.ok:
                return
            if response.status < 500:  # retrying won't help, e.g. 404 once the backend gave up waiting
                print(f"The web app refused the result: {response.status} {response.text()}")
                return
            problem = f"{response.status} {response.text()}"
        except PlaywrightError as error:
            problem = first_line(error)
        print(f"Couldn't save the result in the web app ({problem}). Trying again in {POLL_SECONDS} seconds.")
        wait(browser, POLL_SECONDS)
    print("Gave up saving the result. The web app marks the request failed after 30 minutes.")


def fill(playwright, browser, backend, request: dict):
    """Fill one check request and report the result. Returns the browser, which is new if Edge had to reopen."""
    print(f"Filling a check request for ${request['total']}...")
    browser, page = new_tab(playwright, browser)
    guid = None
    try:
        # Photos first, so a photo Student Central would refuse never starts a draft
        photos = download_photos(backend, browser, request["receipt_ids"])
        guid = open_new_submission(page)
        fill_form(page, request, photos)
    except Exception as error:  # every failure is reported, and the tab stays open to show what happened
        print(f"Couldn't fill it: {error}")
        # The Guid links the web app to the half-filled draft, so you can finish or delete it
        report(backend, browser, request["id"], status="failed", error=first_line(error), submission_guid=guid)
        return browser
    report(backend, browser, request["id"], status="ready", submission_guid=guid,
           submission_id=find_submission_id(browser, guid))
    print("Filled. Read the review page in Edge, then press Submit. The web app links to it too.")
    return browser


def sync_statuses(browser, backend) -> None:
    """Copy each submission's status from Student Central into the web app."""
    submissions = read_submissions(browser)
    if submissions is None:
        print("Not signed in to Student Central, so statuses weren't updated. They will be after the next form.")
        return
    response = backend.put("/check-requests/submission-statuses", data=[
        {"submission_id": submission["submission_id"], "status": submission["status"]} for submission in submissions])
    if not response.ok:
        print(f"Couldn't save the statuses: {response.status} {response.text()}")


def main() -> None:
    with sync_playwright() as playwright:
        # Long timeout: the free Render service takes up to a minute to wake up
        backend = playwright.request.new_context(base_url=BACKEND_URL, extra_http_headers={"X-API-Key": API_SECRET},
                                                 timeout=90_000)
        browser = launch(playwright)
        print(f"Waiting for check requests from {BACKEND_URL}. Leave this running, and press Ctrl+C to stop.")
        synced_at = 0.0

        while True:
            try:
                if time.monotonic() - synced_at > SYNC_MINUTES * 60:
                    synced_at = time.monotonic()
                    sync_statuses(browser, backend)
                request = claim(backend)
                if request is not None:
                    browser = fill(playwright, browser, backend, request)
                    continue  # straight to the next one, in case several are queued
            except Exception:  # an outage or a bug shouldn't stop the worker, so it tries again next round
                traceback.print_exc()
            wait(browser, POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
