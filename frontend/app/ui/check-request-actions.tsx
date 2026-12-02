"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useToast } from "./toast";

const secondaryButtonClass = "border border-line-strong px-3 py-1.5 text-sm font-medium hover:bg-raise disabled:opacity-50";

// Cancel stops a request before the worker fills it. Retry sends a failed or cancelled one back to the worker
// with the check details saved now, so a wrong organization or payee can be fixed without retyping the request
export default function CheckRequestActions({ id, status }: { id: string; status: string }) {
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const showToast = useToast();

  const action = status === "queued" || status === "filling" ? "cancel"
    : status === "failed" || status === "cancelled" ? "retry" : null;
  if (!action) return null;

  async function run() {
    setBusy(true);
    try {
      const response = await fetch(`/api/check-requests/${id}/${action}`, { method: "POST" });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        showToast(data?.detail || (action === "cancel" ? "Couldn't cancel the request." : "Couldn't retry the request."));
        return;
      }
      router.refresh();
    } catch {
      showToast("Couldn't reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <button type="button" onClick={run} disabled={busy} className={secondaryButtonClass}>
        {action === "cancel" ? (busy ? "Cancelling..." : "Cancel request") : (busy ? "Retrying..." : "Retry")}
      </button>
      <span className="text-xs text-muted">
        {action === "cancel"
          ? status === "filling" && "The worker's tab stays open. Close it and delete any draft it started."
          : "Uses the check details saved above. Delete the old draft in Student Central first."}
      </span>
    </div>
  );
}
