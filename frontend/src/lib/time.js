// Diary times. Clinicians work in Nairobi time (UTC+3, no daylight saving) wherever the browser
// happens to be, so every date and time here is read and shown in that zone.
export const ZONE = "Africa/Nairobi";
export const OFFSET = "+03:00";

const DAY = 24 * 60 * 60 * 1000;
const parts = (options) => new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, ...options });

// "2026-12-03" and "09:00" to an instant the server accepts.
export const instant = (day, clock) => `${day}T${clock}:00${OFFSET}`;

// The Nairobi calendar day ("YYYY-MM-DD") that contains a moment.
export function dayOf(moment) {
  const date = new Date(moment);
  if (Number.isNaN(date.getTime())) return "";
  const p = Object.fromEntries(
    parts({ year: "numeric", month: "2-digit", day: "2-digit" })
      .formatToParts(date)
      .map((x) => [x.type, x.value]),
  );
  return `${p.year}-${p.month}-${p.day}`;
}

export const today = () => dayOf(Date.now());

export function addDays(day, count) {
  const date = new Date(`${day}T00:00:00Z`);
  return new Date(date.getTime() + count * DAY).toISOString().slice(0, 10);
}

// Monday of the week that contains `day`.
export function weekStart(day) {
  const weekday = new Date(`${day}T00:00:00Z`).getUTCDay(); // 0 is Sunday
  return addDays(day, -((weekday + 6) % 7));
}

export const weekDays = (day) => Array.from({ length: 7 }, (_, i) => addDays(weekStart(day), i));

// The start of a day and the start of the next, as instants.
export const bounds = (day, days = 1) => ({
  start: instant(day, "00:00"),
  end: instant(addDays(day, days), "00:00"),
});

export function clock(moment) {
  return parts({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(moment));
}

export function dayLabel(day) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC",
    weekday: "short",
    day: "numeric",
    month: "short",
  }).format(new Date(`${day}T00:00:00Z`));
}

export const minutesBetween = (a, b) => Math.round((new Date(b) - new Date(a)) / 60000);

// "09:00 to 09:45"
export const range = (a, b) => `${clock(a)}–${clock(b)}`;
