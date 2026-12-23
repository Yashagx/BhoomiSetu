interface StatusBadgeProps {
  tone: "ok" | "mock" | "warn" | "off" | "planned";
  label: string;
}

const TONE_CLASSES: Record<StatusBadgeProps["tone"], string> = {
  ok: "bg-emerald-50 text-forest border-emerald-200",
  mock: "bg-teal-50 text-tealbrand border-teal-200",
  warn: "bg-amber-50 text-amber-800 border-amber-200",
  off: "bg-slate-100 text-slate-700 border-slate-300",
  planned: "bg-sky-50 text-navy border-sky-200",
};

export function StatusBadge({ tone, label }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium rounded border whitespace-nowrap ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}
