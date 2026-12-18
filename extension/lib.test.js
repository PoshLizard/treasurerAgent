// Run from extension/: npm test. Filling the form itself needs Student Central, so it's checked by
// watching a real run, not here
import assert from "node:assert/strict";
import { test } from "node:test";
import { checkPhoto, MAX_PHOTO_BYTES, parseSubmissions } from "./lib.js";

test("a JPEG photo becomes a numbered upload", () => {
  assert.equal(checkPhoto(2, "image/jpeg", 5), "receipt-2.jpeg");
});

for (const mimeType of ["image/heic", "image/webp"]) {
  test(`${mimeType} photos Student Central rejects are caught first`, () => {
    assert.throws(() => checkPhoto(1, mimeType, 5), { message: new RegExp(`Receipt 1's photo is ${mimeType}`) });
  });
}

test("a photo over Student Central's size limit is caught first", () => {
  assert.throws(() => checkPhoto(1, "image/png", MAX_PHOTO_BYTES), { message: /4 MB/ });
});

// Rows copied from Student Central's Submissions page on 2026-11-29
const DRAFT_ROW = `<tr class="gridrow"><td data-label="Name">Request for Check Form</td><td data-label="Status">In Progress</td><td data-label="Status Date">11/29/2026 1:45 PM</td><td data-label="Date Completed"></td> <td class="mdl-data-table__cell--non-numeric"> <a href="https://studentcentral.udel.edu/submitter/form/review/8bb21df7-5b73-40f2-9049-60549e0b0de0" class="icon-eye" >View Submission: Request for Check Form</a> <a href="https://studentcentral.udel.edu/api/forms/pillar/forms/submission/7d187876-621e-4d69-bc96-85e5d68c2eeb/print" class="icon-print" target="_blank">Print Submission: Request for Check Form</a> <a href="https://studentcentral.udel.edu/submitter/form/deletesubmission/8bb21df7-5b73-40f2-9049-60549e0b0de0" class="icon-delete confirmLink" title="Cancel/Delete for Request for Check Form" data-id="8bb21df7-5b73-40f2-9049-60549e0b0de0">Delete Submission: Request for Check Form </a> </td> </tr>`;
const SUBMITTED_ROW = `<tr class="gridrow_alternate"><td data-label="Name">Request for Check Form</td><td data-label="Status">Pending</td><td data-label="Status Date">11/18/2026 3:53 PM</td><td data-label="Date Completed">11/18/2026 3:53 PM</td> <td class="mdl-data-table__cell--non-numeric"> <a href="https://studentcentral.udel.edu/forms/submission/view/61a21f48-51c5-4db5-a9b7-f6cdaf9a858f?backLabel=Back%20To%20My%20Submissions&amp;backUrl=%2Fsubmissions" class="icon-eye" >View Submission: Request for Check Form</a> </td> </tr>`;

const pageOf = (...rows) => `<table><thead><tr><th>Name</th><th>Status</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;

test("a draft gives its submission id and Guid", () => {
  assert.deepEqual(parseSubmissions(pageOf(DRAFT_ROW)), [{
    submission_id: "7d187876-621e-4d69-bc96-85e5d68c2eeb", guid: "8bb21df7-5b73-40f2-9049-60549e0b0de0", status: "In Progress",
  }]);
});

test("a submitted request has only its submission id", () => {
  assert.deepEqual(parseSubmissions(pageOf(SUBMITTED_ROW)), [{
    submission_id: "61a21f48-51c5-4db5-a9b7-f6cdaf9a858f", guid: null, status: "Pending",
  }]);
});

test("rows without a submission link are skipped", () => {
  // The header row, for one
  assert.deepEqual(parseSubmissions(pageOf(DRAFT_ROW, SUBMITTED_ROW)).map((row) => row.status), ["In Progress", "Pending"]);
  assert.deepEqual(parseSubmissions(pageOf()), []);
});
