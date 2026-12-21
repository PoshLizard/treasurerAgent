import type { Metadata } from "next";
import { backendFetch } from "../lib/backend";
import { formatMoney, type CheckRequest, type ReceiptSummary } from "../lib/receipts";
import CheckRequestForm from "../ui/check-request-form";
import Notice from "../ui/notice";
import PageHeader from "../ui/page-header";
import { StatusBadge } from "../ui/receipt-card";

export const metadata: Metadata = { title: "Check requests" };

const STUDENT_CENTRAL = "https://studentcentral.udel.edu";

// Once submitted, Student Central's status (Pending, Approved, Denied) says more than the extension's
const isSubmitted = (request: CheckRequest) => Boolean(request.submission_status && request.submission_status !== "In Progress");

// A queued request opens a tab the browser extension fills. A draft opens on its review page, which
// has the Submit button. A submitted one opens read-only
function studentCentralLink(request: CheckRequest) {
  if (request.status === "queued") {
    return { href: `${STUDENT_CENTRAL}/submissions#treasurer-agent=${request.id}`, label: "Fill in Student Central" };
  }
  if (!isSubmitted(request) && request.submission_guid) {
    return {
      href: `${STUDENT_CENTRAL}/submitter/form/review/${request.submission_guid}`,
      label: request.status === "failed" ? "Finish or delete the draft in Student Central" : "Review and submit in Student Central",
    };
  }
  if (request.submission_id) {
    return { href: `${STUDENT_CENTRAL}/forms/submission/view/${request.submission_id}`, label: "View in Student Central" };
  }
  return null;
}

export default async function CheckRequestsPage() {
  // Only receipts a check can still be requested for: the backend decides, so the rule lives in one place
  const [receiptsResponse, requestsResponse] = await Promise.all([
    backendFetch("/receipts?available=true"), backendFetch("/check-requests"),
  ]);
  if (!receiptsResponse.ok || !requestsResponse.ok) {
    return <Notice title="Couldn't load check requests" message="Try again in a minute." />;
  }
  const available: ReceiptSummary[] = await receiptsResponse.json();
  const requests: CheckRequest[] = await requestsResponse.json();

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <PageHeader
        title="Check requests"
        description="Pick receipts to be reimbursed. The Treasurer Agent browser extension fills Student Central's Request for Check Form in your browser and stops at the review page for you to submit."
      />
      <CheckRequestForm receipts={available} />

      {requests.length > 0 && (
        <section>
          <h2 className="mb-3 text-lg font-semibold">Requested</h2>
          <ul className="border border-ink bg-panel">
            {requests.map((request) => {
              const link = studentCentralLink(request);
              return (
                <li key={request.id} className="space-y-2 border-b border-line px-4 py-3 last:border-b-0 sm:px-5">
                  <div className="flex items-center justify-between gap-4">
                    <span className="font-mono tabular-nums">{formatMoney(request.total)}</span>
                    <StatusBadge status={isSubmitted(request) ? request.submission_status! : request.status} />
                  </div>
                  <p className="text-sm text-muted">
                    {request.receipt_ids.length} receipt{request.receipt_ids.length > 1 && "s"} · {request.purpose}
                  </p>
                  {request.error && <p className="text-sm text-error">{request.error}</p>}
                  {link && (
                    <a href={link.href} target="_blank" rel="noreferrer" className="inline-block text-sm font-medium underline underline-offset-2">
                      {link.label} ↗
                    </a>
                  )}
                  <details className="text-sm">
                    <summary className="cursor-pointer text-muted">What was purchased</summary>
                    <p className="mt-1 whitespace-pre-line">{request.purchased}</p>
                  </details>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </div>
  );
}
