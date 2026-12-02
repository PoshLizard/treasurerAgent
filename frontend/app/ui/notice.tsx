export default function Notice({ title, message, children }: { title: string; message: string; children?: React.ReactNode }) {
  return (
    <div className="border border-line bg-surface p-5">
      <p className="font-semibold">{title}</p>
      <p className="mt-1 text-sm text-muted">{message}</p>
      {children && <div className="mt-4">{children}</div>}
    </div>
  );
}

// Green, like a trading app's Buy button. Disabled turns grey, because a dimmed green still reads as live
export const buttonClass = "inline-block border border-accent bg-accent px-4 py-2 text-center text-sm font-semibold text-ground hover:brightness-110 disabled:cursor-not-allowed disabled:border-line disabled:bg-raise disabled:text-muted disabled:hover:brightness-100";
