// Fills Student Central's Request for Check Form in a tab the web app opened, signed in as you. It
// stops on the review page, so a person always reads the form and presses Submit. It does nothing
// in tabs the web app's "Fill in Student Central" link didn't open.

// The web app's link ends with this and the check request's id. Both are remembered in the tab's
// sessionStorage, which outlasts the trip through UD sign-in and every page of the form
const MARK = "#treasurer-agent=";
const STATE = "treasurer-agent";
const REQUEST = "treasurer-agent-request";
const GUID = "treasurer-agent-guid";

// "new" starts a fresh submission even when a draft is in progress, so no old answers or files carry over
const NEW_SUBMISSION = "/submitter/form/new/694797";
const ORGANIZATION = "Asian & Pacific Islander Student Association";
const REJECTED = "There was a problem with your submission";

// Answer ids read from the live form on 2026-11-29. If the office edits the form they change, and
// filling stops with a timeout instead of typing into the wrong box
const PURCHASED = "#answerTextBox-49135444-free";
const PURPOSE = "#answerTextBox-49135445-free";
const TOTAL = "#answerTextBox-49135446-free";
const BALANCE = "#answerTextBox-49135447-free";
const CONFIRMATIONS = ["49135448", "49135449", "49135450"]; // RSO policies, I'm the treasurer, not reimbursed elsewhere
const PAYEE_BOX = "#answerTextBox-49135451-free";
const PICKUP = "#dropDown-14439218";
const ADDRESS_BOX = "#answerTextBox-49135454-free";

// The form's pages in order, by heading. The first one, where you pick the organization, has none we rely on
const PAGES = ["Organization", "Request for Reimbursement", "Receipts", "Event Questions", "Review Submission"];
const TIMEOUT_MS = 30_000;
const UPLOAD_TIMEOUT_MS = 60_000;
const REPORT_ATTEMPTS = 10;
const RETRY_SECONDS = 30;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const normalize = (text) => text.replace(/\s+/g, " ").trim();

/** Ask background.js for something. It throws the background's error here. */
async function ask(type, data = {}) {
  const { value, error } = await chrome.runtime.sendMessage({ type, ...data });
  if (error) throw new Error(error);
  return value;
}

/** Show what's happening in a box on Student Central's page. */
function show(message) {
  let box = document.getElementById("treasurer-agent-status");
  if (!box) {
    box = document.createElement("div");
    box.id = "treasurer-agent-status";
    box.setAttribute("role", "status"); // screen readers announce each change
    box.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647;max-width:24rem;padding:12px 16px;"
      + "background:#1c1917;color:#fff;font:14px/1.4 system-ui,sans-serif;box-shadow:0 2px 8px rgb(0 0 0/.3)";
    document.body.append(box);
  }
  box.textContent = `Treasurer Agent: ${message}`;
}

/** Wait for find() to return something, and return it. */
async function waitFor(find, what, ms = TIMEOUT_MS) {
  for (const deadline = Date.now() + ms; Date.now() < deadline; await sleep(100)) {
    const found = find();
    if (found) return found;
  }
  throw new Error(`Timed out waiting for ${what}. Student Central's form may have changed.`);
}

const visible = (element) => element.checkVisibility();
const findVisible = (container, selector) => [...container.querySelectorAll(selector)].find(visible);
const heading = (name) => [...document.querySelectorAll("h1, h2, h3, h4, h5, h6, [role=heading]")]
  .find((element) => visible(element) && normalize(element.textContent) === name);
// Matched like the worker's Playwright did: any part of the name, in any case
const button = (container, name) => [...container.querySelectorAll("button, input[type=button], input[type=submit], [role=button]")]
  .find((element) => visible(element) && normalize(element.getAttribute("aria-label") || element.textContent || element.value)
    .toLowerCase().includes(name.toLowerCase()));
const rejected = () => document.body.innerText.includes(REJECTED);

/** Click like a person: some pickers open on mousedown and ignore a bare click(). */
function press(element) {
  element.scrollIntoView({ block: "center" });
  for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup"]) {
    const EventType = type.startsWith("pointer") ? PointerEvent : MouseEvent;
    element.dispatchEvent(new EventType(type, { bubbles: true, cancelable: true, button: 0 }));
  }
  element.click();
}

/** Set a box's value the way typing does, so the page's own scripts notice. */
function setValue(element, value) {
  element.value = value;
  element.dispatchEvent(new Event("input", { bubbles: true }));
  element.dispatchEvent(new Event("change", { bubbles: true }));
}

async function type(selector, value) {
  setValue(await waitFor(() => document.querySelector(selector), selector), value);
}

function selectLabel(select, label) {
  const option = [...select.options].find((candidate) => normalize(candidate.text) === label);
  if (!option) throw new Error(`"${label}" isn't one of the choices for ${select.id || "a dropdown"}.`);
  setValue(select, option.value);
}

function check(box) {
  if (!box.checked) box.click();
  if (!box.checked) throw new Error(`Couldn't check ${box.id}.`);
}

/** Answer a dropdown or radio question. The event page couldn't be inspected without uploading a receipt. */
function choose(question, choice) {
  // The innermost group with the question, since groups can be nested
  const group = [...document.querySelectorAll(".form-group")].findLast((element) => element.textContent.includes(question));
  if (!group) throw new Error(`Couldn't find the question "${question}".`);
  const dropdown = group.querySelector("select");
  if (dropdown) return selectLabel(dropdown, choice);
  const label = [...group.querySelectorAll("label")].find((element) => normalize(element.textContent) === choice);
  if (!label?.control) throw new Error(`Couldn't find "${choice}" for "${question}".`);
  check(label.control);
}

/** Press Next and wait for the page with this heading, or fail if Student Central rejects an answer. */
async function nextPage(name) {
  press(await waitFor(() => button(document, "Next"), "the Next button"));
  // If Next loads a whole new page, this script stops here and the new page's copy carries on
  await waitFor(() => heading(name) || rejected(), `the ${name} page`);
  if (rejected()) throw new Error(`Student Central didn't accept the answers before the ${name} page. This tab shows which.`);
}

const fill = {
  async Organization() {
    // The organization picker loads after the page
    press(await waitFor(() => findVisible(document, "[role=combobox]"), "the organization picker"));
    press(await waitFor(() => [...document.querySelectorAll("[role=option]")]
      .find((option) => visible(option) && normalize(option.textContent).includes(ORGANIZATION)), ORGANIZATION));
  },

  async "Request for Reimbursement"(job) {
    await type(PURCHASED, job.purchased);
    await type(PURPOSE, job.purpose);
    await type(TOTAL, Number(job.total).toFixed(2));
    await type(BALANCE, Number(job.balance).toFixed(2));
    for (const id of CONFIRMATIONS) check(await waitFor(() => document.getElementById(id), `checkbox ${id}`));
    await type(PAYEE_BOX, job.payee);
    selectLabel(await waitFor(() => document.querySelector(PICKUP), PICKUP), "Yes, this check will be picked up.");
    await type(ADDRESS_BOX, job.mailingAddress);
  },

  async Receipts() {
    const photos = await ask("photos");
    // The first five upload questions are RECEIPT 1 to 5. The sixth is the merch approval form
    const slots = document.querySelectorAll(".fileUploadQuestion");
    for (const [index, photo] of photos.entries()) {
      const slot = slots[index];
      press(slot.querySelector("input[type=button]"));
      const dialog = await waitFor(() => findVisible(document, ".ui-dialog"), "the upload dialog");
      // A file input can't be typed into, but it accepts files handed over this way, as a drop would
      const files = new DataTransfer();
      files.items.add(new File([Uint8Array.fromBase64(photo.base64)], photo.name, { type: photo.type }));
      const input = dialog.querySelector("input[type=file]");
      input.files = files.files;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      press(await waitFor(() => button(dialog, "Ok"), "the upload dialog's Ok button"));
      // The page records the uploaded file in this hidden field once the upload finishes
      await waitFor(() => slot.querySelector(".temporaryFileNameField")?.value, `receipt ${index + 1}'s upload`, UPLOAD_TIMEOUT_MS);
      await waitFor(() => !visible(dialog), "the upload dialog to close");
    }
  },

  async "Event Questions"() {
    // shortcut: always "No", like every request so far; add the two questions to the web app's
    // form when an event purchase needs a check. The review page shows these before you submit
    choose("Is this reimbursement for an Event?", "No");
    choose("Event Supplemental Allocation", "No");
  },
};

/** Which page of the form this is. The organization page is the one with a picker and no known heading. */
const currentPage = () => PAGES.slice(1).find((name) => heading(name)) ?? (findVisible(document, "[role=combobox]") && "Organization");

/** Report how filling went, retrying through web app outages so the request doesn't sit in "filling". */
async function finish(result, message) {
  sessionStorage.removeItem(STATE);
  sessionStorage.removeItem(GUID);
  show(message);
  for (let attempt = 0; attempt < REPORT_ATTEMPTS; attempt++) {
    let problem;
    try {
      const outcome = await ask("report", { result });
      if (!outcome) return;
      if (!outcome.retry) return show(`${message} ${outcome.problem}`);
      problem = outcome.problem;
    } catch (error) {
      problem = error.message;
    }
    show(`${message} Couldn't save the result in the web app (${problem}). Trying again in ${RETRY_SECONDS} seconds.`);
    await sleep(RETRY_SECONDS * 1000);
  }
  show(`${message} Gave up saving the result. The web app marks the request failed after 30 minutes.`);
}

/** Take the check request you clicked and open a new form for it, after you've signed in. */
async function start() {
  if (location.pathname === "/account/login") return; // this runs again when sign-in brings you back
  // Without following redirects, the Submissions page loads only if you're signed in
  if (!(await fetch("/submissions", { redirect: "manual" })).ok) {
    show("Sign in to Student Central. The form fills after you do.");
    location.assign(`/account/login?returnUrl=${encodeURIComponent("/submissions")}`);
    return;
  }
  show("Getting the check request from the web app...");
  const id = sessionStorage.getItem(REQUEST);
  sessionStorage.removeItem(REQUEST);
  let request;
  try {
    request = await ask("claim", { id });
  } catch (error) {
    sessionStorage.removeItem(STATE);
    return show(`Couldn't start: ${error.message}`);
  }
  if (!request) {
    sessionStorage.removeItem(STATE);
    return show("That check request isn't waiting to be filled anymore. Refresh the Check requests page to see where it is.");
  }
  sessionStorage.setItem(STATE, "filling");
  sessionStorage.removeItem(GUID);
  location.assign(NEW_SUBMISSION);
}

/** Fill the form from whichever page this is to the review page. */
async function fillForm() {
  // The Guid links the web app to the draft, so you can finish or delete it if filling fails
  if (!sessionStorage.getItem(GUID)) {
    const guid = new URLSearchParams(location.search).get("Guid");
    if (guid) sessionStorage.setItem(GUID, guid);
  }
  const guid = sessionStorage.getItem(GUID);
  try {
    const job = await ask("job");
    for (;;) {
      if (rejected()) throw new Error("Student Central didn't accept the answers. This tab shows which.");
      const page = await waitFor(currentPage, "a page of the Request for Check Form");
      if (page === "Review Submission") break;
      show(`Filling the ${page} page...`);
      await fill[page](job);
      await nextPage(PAGES[PAGES.indexOf(page) + 1]);
    }
  } catch (error) {
    return finish({ status: "failed", error: error.message, submission_guid: guid }, `Couldn't fill it: ${error.message}`);
  }
  await finish({ status: "ready", submission_guid: guid }, "Filled. Read it, then press Submit.");
}

async function main() {
  if (location.pathname === "/submissions") {
    // Deleting a draft brings you back here, so the web app hears about it right away, not at the next 10-minute
    // sync. Fetched again rather than read from this tab, whose table Student Central's scripts may have changed
    fetch("/submissions").then((response) => response.text()).then((html) => ask("sync", { html }))
      .catch((error) => console.warn(`Treasurer Agent couldn't sync statuses: ${error.message}`));
  }
  if (location.hash.startsWith(MARK)) {
    sessionStorage.setItem(STATE, "start");
    sessionStorage.setItem(REQUEST, location.hash.slice(MARK.length));
    history.replaceState(null, "", location.pathname + location.search);
  }
  const state = sessionStorage.getItem(STATE);
  if (state === "start") await start();
  else if (state === "filling" && location.pathname.startsWith("/submitter/form/")) await fillForm();
}

main().catch((error) => show(`Something went wrong: ${error.message}`));
