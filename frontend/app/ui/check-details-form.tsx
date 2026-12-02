"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { CheckDetails } from "../lib/receipts";
import { buttonClass } from "./notice";
import { useToast } from "./toast";

const inputClass = "mt-1 w-full border border-line-strong bg-ground px-2 py-1.5 text-sm font-normal text-ink";
const EMPTY: CheckDetails = { organization: "", payee: "", mailing_address: "" };

// Saved once and copied into each check request, so they're never typed per request or kept in the code
export default function CheckDetailsForm({ details }: { details: CheckDetails | null }) {
  const [editing, setEditing] = useState(details === null);
  const [values, setValues] = useState<CheckDetails>(details ?? EMPTY);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const showToast = useToast();

  const field = (name: keyof CheckDetails) => ({
    value: values[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setValues((current) => ({ ...current, [name]: event.target.value })),
  });

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      const response = await fetch("/api/check-details", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(values),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        const invalid = response.status === 422 && typeof data?.detail !== "string";
        showToast(invalid ? "Fill in every check detail." : data?.detail || "Couldn't save the check details.");
        return;
      }
      setValues(await response.json()); // trimmed by the backend
      setEditing(false);
      router.refresh(); // lets the request form below use them
    } catch {
      showToast("Couldn't reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!editing && details) {
    return (
      <section className="flex items-start justify-between gap-4 border border-line bg-surface p-4 sm:p-5">
        <div className="min-w-0 space-y-1 text-sm">
          <h2 className="font-semibold">Check details</h2>
          <p className="text-muted">{details.organization}</p>
          <p>
            Made out to <span className="font-medium">{details.payee}</span>
          </p>
          <p className="whitespace-pre-line text-muted">{details.mailing_address}</p>
        </div>
        <button type="button" onClick={() => setEditing(true)} className="shrink-0 text-sm font-medium underline underline-offset-2">
          Edit
        </button>
      </section>
    );
  }

  return (
    <form onSubmit={save} className="space-y-4 border border-line bg-surface p-4 sm:p-5">
      <div>
        <h2 className="text-sm font-semibold">Check details</h2>
        <p className="mt-1 text-sm text-muted">Saved once and filled into every Request for Check Form. Editing them later doesn&apos;t change requests already made.</p>
      </div>

      <label className="block text-sm font-semibold">
        Organization, exactly as Student Central lists it
        <input required {...field("organization")} className={inputClass} placeholder="Asian & Pacific Islander Student Association" />
      </label>

      <label className="block text-sm font-semibold">
        Who the check is made out to
        <input required {...field("payee")} className={inputClass} autoComplete="name" />
      </label>

      <label className="block text-sm font-semibold">
        Full name and mailing address
        <textarea required rows={3} {...field("mailing_address")} className={inputClass} autoComplete="street-address" />
      </label>

      <div className="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
        {details && (
          <button type="button" onClick={() => { setValues(details); setEditing(false); }} className="text-sm font-medium underline underline-offset-2">
            Cancel
          </button>
        )}
        <button type="submit" className={buttonClass} disabled={busy}>
          {busy ? "Saving..." : "Save check details"}
        </button>
      </div>
    </form>
  );
}
