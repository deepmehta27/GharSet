import type { Helper } from "@/lib/api";

/** What they do, as a picture. You can find the cook without reading a word. */
const PICTURES: Record<string, React.ReactNode> = {
  cook: (
    <>
      <path d="M5 11h14v5.5a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3zM2.8 11h18.4" />
      <path d="M9.2 7.8c0-1.5 1.4-1.5 1.4-3M13.6 7.8c0-1.5 1.4-1.5 1.4-3" />
    </>
  ),
  maid: (
    <>
      <path d="M18.5 3.5l-6 8" />
      <path d="M9.3 10.2l6 4.2-2.6 6.1H4.2c2.6-2 4-5.5 5.1-10.3z" />
      <path d="M8.3 20.5l1.5-3.5" />
    </>
  ),
  driver: (
    <>
      <path d="M3.5 16.5v-4l2.3-5.3a2 2 0 0 1 1.8-1.2h8.8a2 2 0 0 1 1.8 1.2l2.3 5.3v4zM4 12h16" />
      <path d="M6 16.5V19M18 16.5V19M7 14.3h.01M17 14.3h.01" />
    </>
  ),
};

interface Props {
  helper?: Helper | null;
  /** They really said yes. */
  sure?: boolean;
  /** Their phone is ringing, or they are talking. */
  live?: boolean;
  big?: boolean;
}

export function Face({ helper, sure, live, big }: Props) {
  return (
    <span
      className="face"
      data-role={helper?.role}
      data-sure={sure || undefined}
      data-live={live || undefined}
      data-big={big || undefined}
      aria-hidden="true"
    >
      <svg viewBox="0 0 24 24">
        {(helper && PICTURES[helper.role]) || (
          <path d="M9 9.2a3 3 0 1 1 4.3 2.7c-.9.5-1.3 1-1.3 2.1M12 17.5h.01" />
        )}
      </svg>
    </span>
  );
}
