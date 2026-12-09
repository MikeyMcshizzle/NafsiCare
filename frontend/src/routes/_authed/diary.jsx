import { useCallback, useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { clinicalApi, diaryApi } from "@/lib/clinicalApi";
import { addDays, bounds, dayLabel, dayOf, today, weekDays, weekStart } from "@/lib/time";
import { Button } from "@/components/ui/button";
import AppointmentCard from "@/components/diary/AppointmentCard";
import AppointmentDialog from "@/components/diary/AppointmentDialog";

export const Route = createFileRoute("/_authed/diary")({
  head: () => ({ meta: [{ title: "Diary · Nafsi Engine" }] }),
  component: DiaryPage,
});

function DiaryPage() {
  const [view, setView] = useState("week");
  const [anchor, setAnchor] = useState(today());
  const [items, setItems] = useState([]);
  const [patients, setPatients] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [booking, setBooking] = useState(false);

  const days = view === "week" ? weekDays(anchor) : [anchor];
  const first = days[0];

  const load = useCallback(async () => {
    try {
      const { start, end } = bounds(first, days.length);
      setItems(await diaryApi.list({ start, end }));
      setError("");
    } catch (loadError) {
      setError(loadError?.message || "Could not load your diary.");
    } finally {
      setLoaded(true);
    }
    // `days.length` follows `view`, `first` follows `anchor`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [first, days.length]);

  useEffect(() => {
    setLoaded(false);
    load();
  }, [load]);

  useEffect(() => {
    clinicalApi.listPatients().then(setPatients).catch(() => setPatients([]));
  }, []);

  const step = view === "week" ? 7 : 1;
  const booked = (made) => {
    const late = made.filter((a) => a.after_hours).length;
    setNotice(
      `${made.length === 1 ? "Booked." : `Booked ${made.length} weekly sessions.`}` +
        (late ? ` ${late === 1 ? "One ends" : `${late} end`} after your finishing time.` : ""),
    );
    setAnchor(dayOf(made[0].starts_at));
    load(); // The same week stays on screen, so the anchor alone would not reload it.
  };

  return (
    <div>
      <header className="border-b border-border/60 pb-6">
        <p className="eyebrow">Practice</p>
        <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
          <h1 className="font-display text-[2.4rem] leading-tight tracking-tight">Diary</h1>
          <Button onClick={() => setBooking(true)}>
            <Plus className="mr-1.5 h-4 w-4" /> Book appointment
          </Button>
        </div>
        <p className="mt-2 max-w-lg text-[13px] leading-relaxed text-muted-foreground">
          Your own appointments, in Nairobi time. Moving or cancelling one adds to its history and never overwrites it.
        </p>
      </header>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Button variant="outline" size="icon" aria-label="Previous" onClick={() => setAnchor(addDays(anchor, -step))}>
          <ChevronLeft className="h-4 w-4" />
        </Button>
        <Button variant="outline" onClick={() => setAnchor(today())}>Today</Button>
        <Button variant="outline" size="icon" aria-label="Next" onClick={() => setAnchor(addDays(anchor, step))}>
          <ChevronRight className="h-4 w-4" />
        </Button>
        <span className="mx-2 text-[13px] font-medium">
          {view === "week" ? `${dayLabel(weekStart(anchor))} to ${dayLabel(addDays(weekStart(anchor), 6))}` : dayLabel(anchor)}
        </span>
        <div className="ml-auto flex gap-1">
          <Button size="sm" variant={view === "day" ? "default" : "outline"} onClick={() => setView("day")}>Day</Button>
          <Button size="sm" variant={view === "week" ? "default" : "outline"} onClick={() => setView("week")}>Week</Button>
        </div>
      </div>

      {notice && (
        <p role="status" className="mt-4 rounded-xl bg-accent px-4 py-2.5 text-[13px] text-accent-foreground">{notice}</p>
      )}
      {error && <p role="alert" className="mt-4 text-[13px] text-destructive">{error}</p>}

      <div className="mt-6 space-y-6">
        {!loaded && <div className="h-24 rounded-2xl bg-muted/40" />}
        {loaded &&
          days.map((day) => {
            const mine = items.filter((a) => dayOf(a.starts_at) === day);
            return (
              <section key={day} aria-label={dayLabel(day)}>
                <h2 className={`mb-2 text-[13px] font-semibold ${day === today() ? "text-primary" : ""}`}>
                  {dayLabel(day)}
                  {day === today() && " · Today"}
                </h2>
                {mine.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-border px-4 py-3 text-[12.5px] text-muted-foreground">
                    Nothing booked.
                  </p>
                ) : (
                  <ul className="space-y-3">
                    {mine.map((a) => (
                      <AppointmentCard key={a.id} appointment={a} onChanged={load} />
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
      </div>

      <AppointmentDialog
        open={booking}
        onOpenChange={setBooking}
        patients={patients}
        defaultDay={anchor}
        onBooked={booked}
      />
    </div>
  );
}
