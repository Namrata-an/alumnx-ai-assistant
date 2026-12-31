/** Our own small robot, drawn in code, so no image file or licence is needed. */
export function Mascot({ wave = false }: { wave?: boolean }) {
  return (
    <svg viewBox="0 0 100 100" className={wave ? "mascot wave" : "mascot"} aria-hidden>
      <line x1="50" y1="12" x2="50" y2="24" stroke="#0b1f4b" strokeWidth="4" strokeLinecap="round" />
      <circle cx="50" cy="10" r="6" fill="#f26b0f" />
      <g className="arm"><path d="M82 66 Q95 58 92 44" fill="none" stroke="#0b1f4b" strokeWidth="6" strokeLinecap="round" /><circle cx="92" cy="42" r="6" fill="#f26b0f" /></g>
      <path d="M18 66 Q8 72 12 82" fill="none" stroke="#0b1f4b" strokeWidth="6" strokeLinecap="round" />
      <rect x="30" y="66" width="40" height="26" rx="11" fill="#f26b0f" />
      <path d="M50 87 l-7 -6 a4.2 4.2 0 0 1 7 -5 a4.2 4.2 0 0 1 7 5 z" fill="#fff" />
      <rect x="16" y="22" width="68" height="48" rx="21" fill="#0b1f4b" />
      <rect x="23" y="30" width="54" height="32" rx="15" fill="#fff1e6" />
      <g className="eyes"><circle cx="39" cy="44" r="5" fill="#0b1f4b" /><circle cx="61" cy="44" r="5" fill="#0b1f4b" /><circle cx="41" cy="42" r="1.6" fill="#fff" /><circle cx="63" cy="42" r="1.6" fill="#fff" /></g>
      <path d="M43 52 Q50 58 57 52" fill="none" stroke="#0b1f4b" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}
