// Square line caps and mitered corners keep the icons as boxy as the rest of the UI
function Icon({ children, className = "size-[18px]" }: { children: React.ReactNode; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinecap="square"
      strokeLinejoin="miter" aria-hidden="true" className={className}>
      {children}
    </svg>
  );
}

export function CubeIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="size-6">
      <path d="M12 2 21 7v10l-9 5-9-5V7z" fill="var(--color-surface)" stroke="currentColor" strokeWidth={1.75} />
      <path d="M12 2 21 7l-9 5-9-5z" fill="var(--color-accent)" stroke="var(--color-accent)" strokeWidth={1.75} />
      <path d="M12 12v10" stroke="currentColor" strokeWidth={1.75} />
    </svg>
  );
}

export function ReceiptIcon() {
  return <Icon><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" /><path d="M9 8h6M9 12h6" /></Icon>;
}

export function ChatIcon() {
  return <Icon><path d="M4 4h16v12H9l-5 4z" /></Icon>;
}

export function ArchiveIcon() {
  return <Icon><path d="M3 4h18v5H3zM5 9v11h14V9M10 13h4" /></Icon>;
}

export function CheckIcon() {
  return <Icon><path d="M3 6h18v12H3zM7 14h4M15 10h2" /></Icon>;
}

// Inline arrows sized to sit in a line of text
export function ArrowLeftIcon() {
  return <Icon className="inline size-3.5 align-[-2px]"><path d="M20 12H5M11 6l-6 6 6 6" /></Icon>;
}

export function ArrowRightIcon() {
  return <Icon className="inline size-3.5 align-[-2px]"><path d="M4 12h15M13 6l6 6-6 6" /></Icon>;
}

export function ExternalIcon() {
  return <Icon className="inline size-3.5 align-[-2px]"><path d="M7 17 17 7M9 7h8v8" /></Icon>;
}

export function CloseIcon() {
  return <Icon className="size-4"><path d="M6 6l12 12M18 6 6 18" /></Icon>;
}

export function UploadIcon() {
  return <Icon className="size-7"><path d="M12 15V4M7 9l5-5 5 5M4 20h16" /></Icon>;
}
