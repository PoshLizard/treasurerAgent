// The extension's half that talks to the web app. It holds the API secret, so content.js, which
// runs inside Student Central's pages, only asks it for a few fixed things and never sees the key
import { API_SECRET, BACKEND_URL, MAILING_ADDRESS, PAYEE } from "./config.js";
import { checkPhoto, isCheckRequestId, parseSubmissions } from "./lib.js";

const SUBMISSIONS = "https://studentcentral.udel.edu/submissions";
const SYNC_MINUTES = 10;

function backend(path, options = {}) {
  return fetch(BACKEND_URL + path, { ...options, headers: { "X-API-Key": API_SECRET, "Content-Type": "application/json" } });
}

// Kept in session storage, because Chrome stops this service worker between the form's pages
const jobKey = (tabId) => `job:${tabId}`;
const storedJob = async (tabId) => (await chrome.storage.session.get(jobKey(tabId)))[jobKey(tabId)];
const LOST = "This tab's check request was lost, maybe because the browser restarted. Request the check again.";

async function downloadPhotos(receiptIds) {
  const photos = [];
  for (const [index, receiptId] of receiptIds.entries()) {
    const number = index + 1;
    const link = await backend(`/receipts/${receiptId}/photo`);
    if (!link.ok) throw new Error(`Couldn't get receipt ${number}'s photo: ${link.status} ${await link.text()}`);
    // A plain fetch, so the API key isn't sent to Supabase
    const photo = await fetch((await link.json()).url);
    if (!photo.ok) throw new Error(`Couldn't download receipt ${number}'s photo: ${photo.status}`);
    const type = photo.headers.get("content-type")?.split(";")[0] ?? "";
    const bytes = new Uint8Array(await photo.arrayBuffer());
    // Base64, because messages to content.js are sent as JSON
    photos.push({ name: checkPhoto(number, type, bytes.length), type, base64: bytes.toBase64() });
  }
  return photos;
}

/** The Submissions page, read with your Student Central sign-in. Null if you're signed out. */
async function readSubmissions() {
  const response = await fetch(SUBMISSIONS, { credentials: "include" });
  if (!response.ok || new URL(response.url).pathname !== "/submissions") return null; // sent to sign in instead
  return parseSubmissions(await response.text());
}

/** The id the Submissions page lists this draft under. Unlike the Guid, it stays once it's submitted. */
async function findSubmissionId(guid) {
  try {
    const found = (await readSubmissions())?.find((submission) => submission.guid === guid);
    if (found) return found.submission_id;
  } catch (error) {
    console.warn(`Couldn't read the Submissions page: ${error.message}`);
  }
  console.warn("Couldn't find this one on the Submissions page, so the web app won't show its status.");
  return null;
}

// What content.js can ask for. Each gets the id of the tab asking and the message
const handlers = {
  /** Take the check request you clicked, for this tab. Null if it isn't waiting to be filled anymore. */
  async claim(tabId, { id }) {
    if (!isCheckRequestId(id)) {
      throw new Error("That link didn't come from the Check requests page. Click Fill in Student Central there.");
    }
    const response = await backend(`/check-requests/${id}/claim`, { method: "POST" });
    if (!response.ok) throw new Error(`The web app answered ${response.status}: ${await response.text()}`);
    const request = await response.json();
    if (!request) return null;
    try {
      // Checked now, before content.js opens the form, so a photo Student Central would refuse never starts a draft
      await downloadPhotos(request.receipt_ids);
    } catch (error) {
      // If the web app is unreachable too, it marks the request failed after 30 minutes on its own
      await backend(`/check-requests/${request.id}/status`, {
        method: "PUT", body: JSON.stringify({ status: "failed", error: error.message }),
      }).catch(() => {});
      throw error;
    }
    await chrome.storage.session.set({ [jobKey(tabId)]: request });
    return request;
  },

  /** This tab's check request, with the answers that come from config.js. */
  async job(tabId) {
    const request = await storedJob(tabId);
    if (!request) throw new Error(LOST);
    return { ...request, payee: PAYEE, mailingAddress: MAILING_ADDRESS };
  },

  async photos(tabId) {
    return downloadPhotos((await handlers.job(tabId)).receipt_ids);
  },

  /** Save how filling went. Null once saved, otherwise the problem and whether trying again could help. */
  async report(tabId, { result }) {
    const request = await storedJob(tabId);
    if (!request) return { problem: LOST, retry: false };
    const { id } = request;
    // Failed ones too, when a draft was started, so the web app notices if you delete it
    if (result.submission_guid) result.submission_id = await findSubmissionId(result.submission_guid);
    const response = await backend(`/check-requests/${id}/status`, { method: "PUT", body: JSON.stringify(result) });
    const problem = response.ok ? null : `${response.status} ${await response.text()}`;
    // A 5xx is an outage worth waiting out. A 4xx won't change, e.g. 404 once the web app gave up waiting
    if (problem && response.status >= 500) return { problem, retry: true };
    await chrome.storage.session.remove(jobKey(tabId));
    return problem && { problem: `The web app refused the result: ${problem}`, retry: false };
  },

  /** Copy statuses from the Submissions page open in this tab, e.g. right after you delete a draft. */
  async sync(tabId, { html }) {
    await syncStatuses(parseSubmissions(html));
  },
};

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!Object.hasOwn(handlers, message.type) || !sender.tab) return false;
  handlers[message.type](sender.tab.id, message)
    .then((value) => sendResponse({ value }), (error) => sendResponse({ error: error.message }));
  return true; // the answer comes later
});

/** Copy each submission's status (Pending, Approved, Denied) from Student Central into the web app.
 * The web app marks drafts that aren't listed as deleted. */
async function syncStatuses(submissions) {
  if (!submissions) {
    console.log("Not signed in to Student Central, so statuses weren't updated.");
    return;
  }
  const response = await backend("/check-requests/submission-statuses", {
    method: "PUT", body: JSON.stringify(submissions.map(({ submission_id, status }) => ({ submission_id, status }))),
  });
  if (!response.ok) console.warn(`Couldn't save the statuses: ${response.status} ${await response.text()}`);
}

// Creating an alarm again restarts its countdown, and this file runs each time Chrome wakes the worker
chrome.alarms.get("sync").then((alarm) => alarm || chrome.alarms.create("sync", { periodInMinutes: SYNC_MINUTES }));
chrome.alarms.onAlarm.addListener(() => readSubmissions().then(syncStatuses).catch((error) => console.error(error)));
