"""Fills Student Central's Request for Check Form from check requests made in the web app.

It runs on the treasurer's laptop, not on Render, and drives a real browser window (Edge, or the
Chromium browser BROWSER_PATH names, such as Brave): you sign in to
Student Central with UD SSO and Duo yourself, so it never sees your password. It stops on the
review page, so a person always reads the form and presses Submit. Every 10 minutes it copies each
submission's status (Pending, Approved, Denied) from Student Central into the web app.

The organization, payee and mailing address come with each check request, copied from the check details
saved on the web app's Check requests page.

Run from the repo root: python worker/fill_check_request.py
"""
from dotenv import load_dotenv
load_dotenv()  # the repo's .env, shared with the backend

import os
import re
import time
import traceback
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from playwright.sync_api import Error as PlaywrightError, Page, expect, sync_playwright

BACKEND_URL = os.environ["BACKEND_URL"]
API_SECRET = os.environ["API_SECRET"]

SITE = "https://studentcentral.udel.edu"
# "new" starts a fresh submission even when a draft is in progress, so no old answers or files carry over
NEW_SUBMISSION = "/submitter/form/new/694797"
SUBMISSIONS = f"{SITE}/submissions"
# Saved on the web app's Check requests page, not here, because this repo is public
DETAILS = ("organization", "payee", "mailing_address")
# Outside the repo, because it holds your Student Central sign-in
# Optional: a Chromium-based browser to drive instead of the installed Edge, e.g. Brave on a Mac:
# /Applications/Brave Browser.app/Contents/MacOS/Brave Browser
BROWSER_PATH = os.environ.get("BROWSER_PATH") or None
# Each browser gets its own profile, so switching browsers never mixes up two sign-ins
PROFILE_DIR = Path.home() / ".treasurer-agent" / (f"{Path(BROWSER_PATH).stem.lower().replace(' ', '-')}-profile"
                                                 if BROWSER_PATH else "edge-profile")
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
CONFIRMATION_LABELS = ["Follows RSO policies", "I'm the treasurer", "Not reimbursed elsewhere"]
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


def filled_entry(section: str, label: str, expected: str, value: str | None, money: bool = False,
                 ok: bool | None = None) -> dict:
    """One answer on the form as read back after filling it, and whether it holds what was meant.

    Spacing the form tidies up doesn't count as a difference, and amounts compare as money ("$1,014.75" is 1014.75).
    A value that couldn't be read back (None) is flagged, so the treasurer checks it on the review page."""
    if ok is None:
        if value is None:
            ok = False
        elif money:
            try:
                ok = Decimal(value.replace("$", "").replace(",", "").strip()) == Decimal(expected)
            except InvalidOperation:
                ok = False
        else:
            ok = " ".join(value.split()) == " ".join(expected.split())
    return {"section": section, "label": label, "value": value, "expected": expected, "ok": ok}


def read_back(get) -> str | None:
    """A value read back from the page, or None if it can't be read. Reading never fails a fill that worked."""
    try:
        return get()
    except PlaywrightError:
        return None


def check_details(request: dict) -> dict:
    """The organization, payee and mailing address this request goes out with, or ValueError if it has none."""
    details = {field: request.get(field) for field in DETAILS}
    if not all(details.values()):
        raise ValueError("Check details are missing from this request, which was made before they were saved in "
                         "the web app. Save them on the Check requests page, then request the check again.")
    return details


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


def sign_in(browser) -> None:
    """At startup, open Student Central's sign-in when you're signed out, so you sign in now instead of when
    the first request arrives. Signed in already (the profile remembers it), this does nothing."""
    if read_submissions(browser) is not None:
        print("Signed in to Student Central.")
        return
    print(f"Sign in to Student Central in the browser window. Waiting up to {SIGN_IN_MINUTES} minutes.")
    page = browser.pages[0] if browser.pages else browser.new_page()
    page.goto(f"{SITE}/account/login?returnUrl={quote('/submissions')}")
    try:
        page.wait_for_url("**/submissions**", timeout=SIGN_IN_MINUTES * 60_000)
        print("Signed in. You won't be asked again while this keeps running.")
    except PlaywrightError:
        print("Not signed in yet. You'll be asked again when the next check request arrives.")


def read_submissions(browser) -> list[dict] | None:
    """The Submissions page, fetched with the browser's sign-in but without opening a tab. None if you're signed out."""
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
                           "The browser window shows which.")


def choose(page: Page, question: str, choice: str) -> str | None:
    """Answer a dropdown or radio question and return the answer read back (None if it can't be read).
    The event page couldn't be inspected without uploading a receipt."""
    group = page.locator(".form-group", has_text=question)
    dropdown = group.locator("select")
    if dropdown.count():
        dropdown.select_option(label=choice)
        return read_back(lambda: dropdown.evaluate("select => select.options[select.selectedIndex]?.text ?? ''"))
    radio = group.get_by_label(choice, exact=True)
    radio.check()
    checked = read_back(radio.is_checked)
    return None if checked is None else (choice if checked else "Not selected")


def open_new_submission(page: Page) -> str:
    """Start a fresh Request for Check Form submission and return its Guid."""
    page.goto(SITE + NEW_SUBMISSION)
    if "/submitter/form/" not in page.url:  # sent to the home page: the sign-in expired
        print("Sign in to Student Central in the browser window. The form opens after you do.")
        page.goto(f"{SITE}/account/login?returnUrl={quote(NEW_SUBMISSION)}")
        page.wait_for_url("**/submitter/form/**", timeout=SIGN_IN_MINUTES * 60_000)
    guid = parse_qs(urlparse(page.url).query).get("Guid")
    if not guid:
        raise RuntimeError(f"Student Central opened {page.url} instead of a new form.")
    return guid[0]


def fill_form(page: Page, request: dict, details: dict, photos: list[dict], filled: list[dict]) -> None:
    """Fill every page up to the review page, adding each answer, read back from the form, to `filled`."""
    # The organization picker loads after the page, and click() waits for it. A name that matches no
    # option stops with a timeout, and one that matches several stops with an error, so it never picks a guess
    page.get_by_role("combobox").click()
    try:
        page.get_by_role("option", name=details["organization"]).click()
    except PlaywrightError:
        raise RuntimeError(f'Student Central doesn\'t list exactly one organization named "{details["organization"]}". '
                           "Copy the name from its organization list into Check details, then press Retry.") from None
    combobox = page.get_by_role("combobox")
    shown = read_back(lambda: combobox.inner_text(timeout=2000).strip() or combobox.input_value(timeout=2000))
    filled.append(filled_entry("Organization", "Organization", details["organization"], shown,
                               ok=bool(shown) and " ".join(details["organization"].split()) in " ".join(shown.split())))
    next_page(page, "Request for Reimbursement")

    section = "Request for Reimbursement"

    def text(box: str, label: str, value: str, money: bool = False) -> None:
        page.locator(box).fill(value)
        filled.append(filled_entry(section, label, value, read_back(lambda: page.locator(box).input_value()), money))

    text(PURCHASED, "What was purchased", request["purchased"])
    text(PURPOSE, "Purpose", request["purpose"])
    text(TOTAL, "Total", f"{Decimal(request['total']):.2f}", money=True)
    text(BALANCE, "Checking account balance", f"{Decimal(request['balance']):.2f}", money=True)
    for checkbox, label in zip(CONFIRMATIONS, CONFIRMATION_LABELS):
        box = page.locator(f'[id="{checkbox}"]')  # [id=] because a CSS #id can't start with a digit
        box.check()
        checked = read_back(box.is_checked)
        filled.append(filled_entry(section, label, "Checked", None if checked is None else
                                   ("Checked" if checked else "Not checked")))
    text(PAYEE_BOX, "Check made out to", details["payee"])
    pickup = "Yes, this check will be picked up."
    page.locator(PICKUP).select_option(label=pickup)
    filled.append(filled_entry(section, "Check pickup", pickup, read_back(
        lambda: page.locator(PICKUP).evaluate("select => select.options[select.selectedIndex]?.text ?? ''"))))
    text(ADDRESS_BOX, "Mailing address", details["mailing_address"])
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
        recorded = read_back(lambda: slot.locator(".temporaryFileNameField").input_value())
        size = f"{photo['name']} ({len(photo['buffer']) // 1024} KB)"
        filled.append(filled_entry("Receipts", f"Receipt {len([f for f in filled if f['section'] == 'Receipts']) + 1}",
                                   photo["name"], size if recorded else None, ok=bool(recorded)))
    next_page(page, "Event Questions")

    # shortcut: always "No", like every request so far; add the two questions to the web app's
    # form when an event purchase needs a check. The review page shows these before you submit
    for question, label in (("Is this reimbursement for an Event?", "Is this for an event?"),
                            ("Event Supplemental Allocation", "Event Supplemental Allocation")):
        filled.append(filled_entry("Event Questions", label, "No", choose(page, question, "No")))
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
    except (IndexError, PlaywrightError):  # no tabs, or the browser was closed
        time.sleep(seconds)


def launch(playwright):
    if BROWSER_PATH:
        return playwright.chromium.launch_persistent_context(PROFILE_DIR, executable_path=BROWSER_PATH, headless=False)
    return playwright.chromium.launch_persistent_context(PROFILE_DIR, channel="msedge", headless=False)


def new_tab(playwright, browser):
    """Open a tab, reopening the browser if its window was closed. Returns the browser, which may be new, and the tab."""
    try:
        page = browser.new_page()
    except PlaywrightError:
        print("The browser was closed, so it's opening again.")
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
            if response.status == 404:  # cancelled in the web app, or the backend gave up after 30 minutes
                print("This request was cancelled in the web app, so the result wasn't saved. Close its tab, and "
                      "delete the draft in Student Central if one was started.")
                return
            if response.status < 500:  # retrying won't help
                print(f"The web app refused the result: {response.status} {response.text()}")
                return
            problem = f"{response.status} {response.text()}"
        except PlaywrightError as error:
            problem = first_line(error)
        print(f"Couldn't save the result in the web app ({problem}). Trying again in {POLL_SECONDS} seconds.")
        wait(browser, POLL_SECONDS)
    print("Gave up saving the result. The web app marks the request failed after 30 minutes.")


def print_filled(filled: list[dict]) -> None:
    """Everything entered, as read back from the form, with anything that didn't match marked."""
    for entry in filled:
        mark = "ok   " if entry["ok"] else "CHECK"
        value = entry["value"] if entry["value"] is not None else "(couldn't read it back)"
        print(f"  {mark} {entry['section']} / {entry['label']}: {' '.join(value.split())[:100]}")
    problems = [entry for entry in filled if not entry["ok"]]
    if problems:
        print(f"  {len(problems)} answer(s) need checking on the review page.")


def close_tab(page: Page) -> None:
    """Close a request's tab once its result is saved: the web app has the review link and any error."""
    try:
        page.close()
    except PlaywrightError:  # already closed, or the browser was
        pass


def fill(playwright, browser, backend, request: dict):
    """Fill one check request and report the result. Returns the browser, which is new if it had to reopen."""
    print(f"Filling a check request for ${request['total']}...")
    browser, page = new_tab(playwright, browser)
    guid = None
    filled: list[dict] = []
    try:
        # Details and photos first, so a request that can't be filled never starts a draft
        details = check_details(request)
        photos = download_photos(backend, browser, request["receipt_ids"])
        guid = open_new_submission(page)
        fill_form(page, request, details, photos, filled)
    except Exception as error:  # every failure is reported, with its reason shown in the web app
        print(f"Couldn't fill it: {error}")
        print_filled(filled)
        # The Guid links the web app to the half-filled draft, so you can finish or delete it. What was filled
        # before it stopped shows how far it got
        report(backend, browser, request["id"], status="failed", error=first_line(error), submission_guid=guid,
               filled=filled or None)
        close_tab(page)
        return browser
    print_filled(filled)
    report(backend, browser, request["id"], status="ready", submission_guid=guid,
           submission_id=find_submission_id(browser, guid), filled=filled)
    close_tab(page)
    print("Filled out successfully. Open Review and submit in the web app, read the form, then press Submit in "
          "Student Central yourself.")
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
        sign_in(browser)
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
