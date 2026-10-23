export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <span className="brand">
      <svg
        width="33"
        height="33"
        viewBox="0 0 36 36"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M3 30 18 4l15 26h-7L18 16 10 30H3Z"
          stroke="currentColor"
          strokeWidth="2"
        />
        <path d="m14 30 4-7 4 7" stroke="currentColor" strokeWidth="2" />
      </svg>
      {!compact && <span className="wordmark">ADIX</span>}
    </span>
  );
}
