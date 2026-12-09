import { useEffect, useState } from "react";
import { Link } from "@tanstack/react-router";
import { CalendarDays } from "lucide-react";
import { diaryApi } from "@/lib/clinicalApi";
import { bounds, clock, dayLabel, dayOf, today } from "@/lib/time";

// The patient's next scheduled appointment in the coming 90 days, if any.
export default function NextAppointment({ patientId }) {
  const [next, setNext] = useState(undefined);

  useEffect(() => {
    const { start } = bounds(today(), 1);
    const { end } = bounds(today(), 90);
    diaryApi
      .list({ start, end, patientId, limit: 50 })
      .then((rows) => {
        const now = Date.now();
        setNext(rows.find((a) => a.status === "scheduled" && new Date(a.ends_at).getTime() > now) ?? null);
      })
      .catch(() => setNext(null));
  }, [patientId]);

  if (next === undefined) return null;
  return (
    <p className="flex items-center gap-2 rounded-xl border border-border/70 px-4 py-2.5 text-[13px]" data-testid="next-appointment">
      <CalendarDays className="h-4 w-4 text-muted-foreground" strokeWidth={1.8} />
      {next ? (
        <span>
          Next appointment: <strong>{dayLabel(dayOf(next.starts_at))}, {clock(next.starts_at)}</strong>
        </span>
      ) : (
        <span className="text-muted-foreground">No appointment booked in the next 90 days.</span>
      )}
      <Link to="/diary" className="ml-auto text-[12px] underline-offset-2 hover:underline">Open diary</Link>
    </p>
  );
}
