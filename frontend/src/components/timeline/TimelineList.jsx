import { CalendarRange } from "lucide-react";
import TimelineEntry from "@/components/timeline/TimelineEntry";

export default function TimelineList({ groups }) {
  if (!groups.length) {
    return (
      <div className="surface flex flex-col items-center px-6 py-16 text-center">
        <CalendarRange className="h-5 w-5 text-muted-foreground/50" strokeWidth={1.6} />
        <p className="mt-3 text-[13px] font-medium">Nothing on the timeline yet</p>
        <p className="mt-1 max-w-xs text-[11.5px] leading-relaxed text-muted-foreground">
          Upload a document or log a session note in the chart and it will appear here in date order.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-7">
      {groups.map((group) => (
        <section key={group.year}>
          <div className="flex items-baseline gap-3">
            <h2 className="font-display text-[22px] leading-none">{group.year}</h2>
            <span className="h-px flex-1 bg-border/70" />
            <span className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-muted-foreground">
              {group.entries.length} {group.entries.length === 1 ? "entry" : "entries"}
            </span>
          </div>

          <ol className="mt-4">
            {group.entries.map((entry, index) => (
              <TimelineEntry key={entry.key} entry={entry} last={index === group.entries.length - 1} />
            ))}
          </ol>
        </section>
      ))}
    </div>
  );
}