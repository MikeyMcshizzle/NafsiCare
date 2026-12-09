import { useEffect, useState } from "react";
import { Link } from "@tanstack/react-router";
import { diaryApi } from "@/lib/clinicalApi";
import { bounds, range, today } from "@/lib/time";

// Today's sessions, in time order, with a link to each chart. Cancelled ones are left out.
export default function TodaySessions() {
  const [items, setItems] = useState(null);

  useEffect(() => {
    diaryApi.list({ ...bounds(today(), 1) }).then((rows) => setItems(rows.filter((a) => a.status !== "cancelled"))).catch(() => setItems([]));
  }, []);

  if (items === null || items.length === 0) return null;
  return (
    <section aria-label="Today's sessions" className="mt-6 rounded-2xl border border-border/70 bg-card p-4" data-testid="today-sessions">
      <h2 className="text-[13px] font-semibold">Today's sessions</h2>
      <ul className="mt-2 space-y-1.5">
        {items.map((a) => (
          <li key={a.id} className="flex items-center gap-3 text-[13px]">
            <span className="w-24 text-muted-foreground">{range(a.starts_at, a.ends_at)}</span>
            <Link to="/patients/$patientId" params={{ patientId: String(a.patient_id) }} className="hover:underline">
              {a.patient_name}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
