/** The app name with a small ticket-shaped mark, drawn here, not imported. */
export function Wordmark() {
  return (
    <span className="wordmark">
      <svg
        className="wordmark__mark"
        viewBox="0 0 32 32"
        aria-hidden="true"
        focusable="false"
      >
        <rect width="32" height="32" rx="8" fill="#00BAC7" />
        <path
          d="M7 10a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v3a3 3 0 0 0 0 6v3a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-3a3 3 0 0 0 0-6z"
          fill="#170F4F"
        />
        <rect x="13" y="12" width="8" height="2" rx="1" fill="#00BAC7" />
        <rect x="13" y="18" width="5" height="2" rx="1" fill="#E3D900" />
      </svg>
      <span>Ticketing</span>
    </span>
  );
}
