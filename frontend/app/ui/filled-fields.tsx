import type { FilledField } from "../lib/receipts";

// No hooks, so the check requests page (a Server Component) can render it

// Everything the worker entered on the Request for Check Form, grouped by the form's pages, so a wrong or
// missing answer is easy to spot before pressing Submit. Opens on its own when something needs checking
export default function FilledFields({ filled }: { filled: FilledField[] }) {
  const problems = filled.filter((field) => !field.ok).length;
  const sections = [...new Set(filled.map((field) => field.section))];

  return (
    <details open={problems > 0} className="border border-line text-sm">
      <summary className="cursor-pointer px-3 py-2 font-medium">
        What was filled in
        <span className={problems ? "text-warn" : "text-muted"}>
          {problems ? ` · ${problems} to check` : ` · all ${filled.length} answers read back as entered`}
        </span>
      </summary>
      <div className="space-y-4 border-t border-line px-3 py-3">
        {sections.map((section) => (
          <section key={section}>
            <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted">{section}</h3>
            <dl className="divide-y divide-line">
              {filled.filter((field) => field.section === section).map((field, index) => (
                <div key={index} className="grid gap-x-4 gap-y-0.5 py-1.5 sm:grid-cols-[12rem_1fr]">
                  <dt className="flex items-start gap-2 text-muted">
                    <span aria-hidden="true" className={`mt-1.5 size-2 shrink-0 ${field.ok ? "bg-ok" : "bg-warn"}`} />
                    {field.label}
                    {!field.ok && <span className="sr-only">(needs checking)</span>}
                  </dt>
                  <dd className="min-w-0 pl-4 sm:pl-0">
                    {field.value === null ? (
                      <span className="text-warn">Couldn&apos;t read this back. Check it on the review page.</span>
                    ) : (
                      <span className="whitespace-pre-line break-words">{field.value || "(empty)"}</span>
                    )}
                    {!field.ok && field.value !== null && field.expected !== null && (
                      <span className="block text-warn">Meant to enter: {field.expected}</span>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </details>
  );
}
