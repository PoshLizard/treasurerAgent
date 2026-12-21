// The parts of the extension that need no browser, so lib.test.js can check them with Node

// Student Central's upload dialog refuses other types (HEIC, WebP) and files of 4 MB or more
const ACCEPTED_PHOTO_TYPES = new Set(["image/jpeg", "image/png"]);
export const MAX_PHOTO_BYTES = 4 * 1024 * 1024;

// The Submissions page is a plain server-rendered table, so a few patterns read it without a tab.
// A draft's links hold its Guid and its submission id; once submitted, only the submission id is left
const ROW = /<tr[^>]*>(.*?)<\/tr>/gs;
const STATUS_CELL = /data-label="Status">\s*([^<]*?)\s*</;
const SUBMISSION_ID = /forms\/submission\/(?:view\/)?([0-9a-f-]{36})/;
const DRAFT_GUID = /submitter\/form\/review\/([0-9a-f-]{36})/;

/** A receipt photo's file name for the upload dialog, or an Error if Student Central would refuse it. */
export function checkPhoto(number, mimeType, size) {
  if (!ACCEPTED_PHOTO_TYPES.has(mimeType)) {
    throw new Error(`Receipt ${number}'s photo is ${mimeType}, and Student Central only takes JPG and PNG. ` +
      "Upload it again as a JPG, then request the check again.");
  }
  if (size >= MAX_PHOTO_BYTES) throw new Error(`Receipt ${number}'s photo is over Student Central's 4 MB limit.`);
  return `receipt-${number}.${mimeType.replace("image/", "")}`;
}

/** Each submission on the Submissions page: its id, its Guid if it's still a draft, and its status. */
export function parseSubmissions(html) {
  const submissions = [];
  for (const [, row] of html.matchAll(ROW)) {
    const submissionId = row.match(SUBMISSION_ID), status = row.match(STATUS_CELL);
    if (submissionId && status) {
      submissions.push({ submission_id: submissionId[1], guid: row.match(DRAFT_GUID)?.[1] ?? null, status: status[1] });
    }
  }
  return submissions;
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** True for a check request id. It comes from a link any page could make, and goes into a backend URL. */
export const isCheckRequestId = (id) => typeof id === "string" && UUID.test(id);
