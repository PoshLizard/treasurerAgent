import type { Metadata } from "next";
import { backendFetch } from "../lib/backend";
import { formatMoney, type CheckDetails, type CheckRequest, type ReceiptSummary } from "../lib/receipts";
import AutoRefresh from "../ui/auto-refresh";
import CheckDetailsForm from "../ui/check-details-form";
import CheckRequestActions from "../ui/check-request-actions";
import FilledFields from "../ui/filled-fields";
import CheckRequestForm from "../ui/check-request-form";
import { ExternalIcon } from "../ui/icons";
import Notice, { buttonClass } from "../ui/notice";
import PageHeader from "../ui/page-header";
import { StatusBadge } from "../ui/receipt-card";

export const metadata: Metadata = { title: "Check requests" };

const STUDENT_CENTRAL = "https://studentcentral.udel.edu";

// Once submitted, Student Central's status (Pending, Approved, Denied) says more than the worker's
const isSubmitted = (request: CheckRequest) => Boolean(request.submission_status && request.submission_status !== "In Progress");

// A draft opens on its review page, which has the Submit button. A submitted one opens read-only
function studentCentralLink(request: CheckRequest) {
  if (!isSubmitted(request) && request.submission_guid) {
    return {
      href: `${STUDENT_CENTRAL}/submitter/form/review/${request.submission_guid}`,
      label: request.status === "failed" || request.status === "cancelled" ? "Finish or delete the draft in Student Central" : "Review and submit in Student Central",
    };
  }
  if (request.submission_id) {
    return { href: `${STUDENT_CENTRAL}/forms/submission/view/${request.submission_id}`, label: "View in Student Central" };
  }
  return null;
}

export default async function CheckRequestsPage() {
  const [receiptsResponse, requestsResponse, detailsResponse] = await Promise.all([
    backendFetch("/receipts"), backendFetch("/check-requests"), backendFetch("/check-details"),
  ]);
  if (!receiptsResponse.ok || !requestsResponse.ok || !detailsResponse.ok) {
    return <Notice title="Couldn't load check requests" message="Try again in a minute." />;
  }
  const receipts: ReceiptSummary[] = await receiptsResponse.json();
  const requests: CheckRequest[] = await requestsResponse.json();
  const details: CheckDetails | null = await detailsResponse.json(); // null until they're saved

  // The backend refuses these too. Hiding them keeps them from being picked at all. Failed, cancelled and
  // denied requests don't count, so their receipts can be requested again
  const requested = new Set(requests
    .filter((request) => !["failed", "cancelled"].includes(request.status) && request.submission_status !== "Denied")
    .flatMap((request) => request.receipt_ids));
  const available = receipts.filter((receipt) => receipt.total !== null && !requested.has(receipt.id));

  // While the worker has something to do, keep the page current so its result shows up on its own
  const working = requests.some((request) => request.status === "queued" || request.status === "filling");

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <AutoRefresh active={working} />
      <PageHeader
        title="Check requests"
        description="Pick receipts to be reimbursed. The worker on your laptop fills Student Central's Request for Check Form and stops at the review page for you to submit."
      />
      <CheckDetailsForm details={details} />
      <CheckRequestForm receipts={available} detailsSaved={details !== null} />

      {requests.length > 0 && (
        <section>
          <h2 className="mb-3 text-lg font-semibold">Requested</h2>
          <ul className="border border-line bg-surface">
            {requests.map((request) => {
              const link = studentCentralLink(request);
              return (
                <li key={request.id} className="space-y-2 border-b border-line px-4 py-3 last:border-b-0 sm:px-5">
                  {/* Watchlist row: what it's for on the left, the amount and its status on the right */}
                  <div className="grid grid-cols-[1fr_auto] items-start gap-x-4 gap-y-1">
                    <span className="line-clamp-2 font-medium">{request.purpose}</span>
                    <span className="text-right font-mono text-lg font-medium tabular-nums">{formatMoney(request.total)}</span>
                    <span className="text-sm text-muted">
                      {request.receipt_ids.length} receipt{request.receipt_ids.length > 1 && "s"}
                    </span>
                    <span className="justify-self-end">
                      <StatusBadge status={isSubmitted(request) ? request.submission_status! : request.status} />
                    </span>
                  </div>
                  {request.error && <p className="text-sm text-error">{request.error}</p>}
                  {(request.status === "queued" || request.status === "filling") && (
                    <p role="status" className="flex items-center gap-2 text-sm text-muted">
                      <span aria-hidden="true" className="size-2 shrink-0 bg-accent motion-safe:animate-blink" />
                      {request.status === "queued"
                        ? "Waiting for the worker on your laptop to pick this up."
                        : "The worker is filling out the form in your browser."}
                    </p>
                  )}
                  {request.status === "ready" && !isSubmitted(request) && link ? (
                    // The worker stopped on the review page: the last step is the treasurer's own Submit
                    <div className="flex flex-wrap items-center justify-between gap-3 border border-ok/40 bg-ok/10 px-3 py-3">
                      <div className="text-sm">
                        <p className="font-semibold text-ok">Filled out successfully</p>
                        <p className="text-muted">Review it in Student Central, then press Submit there.</p>
                      </div>
                      <a href={link.href} target="_blank" rel="noreferrer" className={`${buttonClass} w-full sm:w-auto`}>
                        Review and submit <ExternalIcon />
                      </a>
                    </div>
                  ) : link && (
                    <a href={link.href} target="_blank" rel="noreferrer" className="group inline-block text-sm font-medium">
                      <span className="underline underline-offset-2 group-hover:no-underline">{link.label}</span> <ExternalIcon />
                    </a>
                  )}
                  {request.filled && request.filled.length > 0 && !isSubmitted(request) && <FilledFields filled={request.filled} />}
                  {!isSubmitted(request) && <CheckRequestActions id={request.id} status={request.status} />}
                  <details className="text-sm">
                    <summary className="cursor-pointer text-muted">What was purchased</summary>
                    <p className="mt-1 whitespace-pre-line">{request.purchased}</p>
                    {request.payee && <p className="mt-2 text-muted">Check made out to {request.payee}</p>}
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
