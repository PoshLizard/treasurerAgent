// Shapes of the backend's JSON. Amounts arrive as strings so no cents are lost to float rounding.
export type LineItem = {
  raw_text: string;
  item_code: string | null;
  quantity: string;
  unit_price: string | null;
  line_total: string;
};
export type Receipt = {
  merchant: string | null;
  purchase_date: string | null;
  items: LineItem[];
  subtotal: string | null;
  tax: string | null;
  tip: string | null;
  total: string | null;
};
export type ReceiptResult = { id: string; receipt: Receipt; issues: string[] };
export type ReceiptDetail = ReceiptResult & { status: string; created_at: string };
export type ReceiptSummary = {
  id: string;
  merchant: string | null;
  purchase_date: string | null;
  total: string | null;
  status: string;
  issues: string[];
  created_at: string;
};

const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export const formatMoney = (amount: string | null) => (amount === null ? "Not shown" : dollars.format(Number(amount)));

// "2024-09-19" parses as midnight UTC, so format it in UTC too. In local time, anyone west of
// London would see the day before.
const dates = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });
export const formatDate = (isoDate: string | null) => (isoDate === null ? "Unknown date" : dates.format(new Date(isoDate)));

// One answer or upload on the Request for Check Form, as the worker read it back after filling it in
export type FilledField = {
  section: string;
  label: string;
  value: string | null; // null when it couldn't be read back
  expected: string | null;
  ok: boolean;
};

export type CheckRequest = {
  id: string;
  receipt_ids: string[];
  purchased: string;
  purpose: string;
  balance: string;
  total: string;
  status: string;
  error: string | null;
  // Where it is in Student Central: the draft's Guid, its id on the Submissions page, and the status there
  submission_guid: string | null;
  submission_id: string | null;
  submission_status: string | null;
  // A copy of the check details when it was made. Null on requests made before they were saved in the app
  organization: string | null;
  payee: string | null;
  mailing_address: string | null;
  // Everything the worker entered, read back from the form. Null before it has filled anything
  filled: FilledField[] | null;
  created_at: string;
};

// What goes on every Request for Check Form, saved once on the Check requests page
export type CheckDetails = { organization: string; payee: string; mailing_address: string };

// Receipt statuses, then check request statuses
export const STATUS_LABELS: Record<string, string> = {
  needs_review: "Needs review", approved: "Approved",
  queued: "Waiting for worker", filling: "Filling form", ready: "Ready to submit", failed: "Failed", cancelled: "Cancelled",
};
