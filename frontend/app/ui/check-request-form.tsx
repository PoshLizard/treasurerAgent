"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { formatDate, formatMoney, type ReceiptSummary } from "../lib/receipts";
import { buttonClass } from "./notice";
import { useToast } from "./toast";

// Student Central's form has five receipt slots
const MAX_RECEIPTS = 5;
const inputClass = "mt-1 w-full border border-line-strong bg-ground px-2 py-1.5 text-sm text-ink";

export default function CheckRequestForm({ receipts, detailsSaved }: { receipts: ReceiptSummary[]; detailsSaved: boolean }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [purpose, setPurpose] = useState("");
  const [balance, setBalance] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const showToast = useToast();

  const toggle = (id: string) => setSelected((ids) => (ids.includes(id) ? ids.filter((other) => other !== id) : [...ids, id]));
  // Whole cents, so adding several totals can't drift by a fraction of one
  const totalCents = receipts.filter((receipt) => selected.includes(receipt.id))
    .reduce((sum, receipt) => sum + Math.round(Number(receipt.total) * 100), 0);

  const ready = selected.length > 0 && detailsSaved;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      // Writing the item list takes the AI model a few seconds
      const response = await fetch("/api/check-requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ receipt_ids: selected, purpose, balance }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        const invalid = response.status === 422 && typeof data?.detail !== "string";
        showToast(invalid ? "Enter the purpose, and the balance as a number." : data?.detail || "Couldn't request the check.");
        return;
      }
      setSelected([]);
      setPurpose("");
      router.refresh(); // shows the new request in the list below
    } catch {
      showToast("Couldn't reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  if (receipts.length === 0) {
    return <p className="border border-line bg-surface p-5 text-sm text-muted">Every saved receipt with a total already has a check request.</p>;
  }

  return (
    <form onSubmit={submit} className="space-y-4 border border-line bg-surface p-4 sm:p-5">
      <fieldset className="min-w-0">
        <legend className="text-sm font-semibold">Receipts (up to {MAX_RECEIPTS})</legend>
        <ul className="mt-2 divide-y divide-line border border-line">
          {receipts.map((receipt) => {
            const checked = selected.includes(receipt.id);
            return (
              <li key={receipt.id}>
                <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-raise">
                  <input type="checkbox" checked={checked} onChange={() => toggle(receipt.id)}
                    disabled={!checked && selected.length >= MAX_RECEIPTS} />
                  {/* Two lines on a phone so the flag count is never cut off; one line from sm up */}
                  <span className="min-w-0 flex-1 sm:truncate">
                    <span className="block truncate sm:inline">{receipt.merchant ?? "Unknown store"}</span>
                    <span className="block text-muted sm:inline">
                      <span className="hidden sm:inline"> · </span>{formatDate(receipt.purchase_date)}
                      {receipt.issues.length > 0 && <span className="text-warn"> · {receipt.issues.length} flagged</span>}
                    </span>
                  </span>
                  <span className="font-mono tabular-nums">{formatMoney(receipt.total)}</span>
                </label>
              </li>
            );
          })}
        </ul>
      </fieldset>

      <label className="block text-sm font-semibold">
        Why was this purchased, and how does it relate to the RSO?
        <textarea required rows={2} value={purpose} onChange={(event) => setPurpose(event.target.value)} className={inputClass}
          placeholder="Supplies for our end of year banquet for APSA's e-board" />
      </label>

      <label className="block text-sm font-semibold">
        Current checking account balance on the online ledger
        <input required inputMode="decimal" value={balance} onChange={(event) => setBalance(event.target.value)}
          className={`${inputClass} block font-mono sm:w-48`} placeholder="3684.54" />
      </label>

      <div className="flex flex-wrap items-end justify-between gap-3 border-t border-line pt-4">
        <p className="text-sm text-muted">
          Check for
          {/* key: the figure remounts on each change, so the tick animation replays like a price update. Green once it can be sent */}
          <span key={totalCents}
            className={`block font-mono text-2xl font-medium tracking-tight tabular-nums motion-safe:animate-tick ${ready ? "text-ok" : "text-ink"}`}>
            {formatMoney(String(totalCents / 100))}
          </span>
          {!detailsSaved && <span className="block">Save the check details above first.</span>}
        </p>
        <button type="submit" className={`${buttonClass} w-full sm:w-auto`} disabled={busy || !ready}>
          {busy ? "Requesting..." : "Request check"}
        </button>
      </div>
    </form>
  );
}
