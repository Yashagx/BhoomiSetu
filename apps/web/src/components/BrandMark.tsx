interface BrandMarkProps {
  compact?: boolean;
}

export function BrandMark({ compact = false }: BrandMarkProps) {
  return (
    <div className="flex items-center gap-2.5 min-w-0">
      <svg
        width="34"
        height="34"
        viewBox="0 0 40 40"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="40" height="40" rx="9" fill="#102A43" />
        <path
          d="M8 25L15 17L22 22L32 13"
          stroke="#14B8A6"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M8 28.5C13 24.2 27 24.2 32 28.5"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <circle cx="15" cy="17" r="2.6" fill="#146C54" stroke="#FFFFFF" strokeWidth="1.3" />
        <circle cx="22" cy="22" r="2.6" fill="#0F766E" stroke="#FFFFFF" strokeWidth="1.3" />
        <circle cx="31.5" cy="13.5" r="2.4" fill="#FDE68A" stroke="#102A43" strokeWidth="1" />
      </svg>
      {!compact && (
        <div className="leading-tight min-w-0">
          <div className="font-semibold text-sm tracking-tight text-navy truncate">
            BhoomiSetu AI
          </div>
          <div className="text-[11px] text-muted truncate">
            Land &amp; Public Record Intelligence
          </div>
        </div>
      )}
    </div>
  );
}
