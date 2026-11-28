import { cn } from "@/lib/utils";
import { formatDateTime } from "@/lib/patient";

const STEPS = [
  { key: "pending", label: "Pending" },
  { key: "in_progress", label: "In Progress" },
  { key: "locked", label: "Locked" },
];

const BADGE = {
  pending: "bg-muted text-muted-foreground",
  in_progress: "bg-[hsl(38_72%_92%)] text-[hsl(30_62%_30%)]",
  locked: "bg-[hsl(155_38%_93%)] text-[hsl(158_45%_26%)]",
};

const BAR = {
  pending: "bg-muted-foreground/35",
  in_progress: "bg-[hsl(38_68%_56%)]",
  locked: "bg-[hsl(158_40%_42%)]",
};

/** Where the chart's differential stands: not run yet, under review, or locked. */
export default function EngineStatusTracker({ review, running }) {
  const stage = running ? 1 : review?.status === "locked" ? 2 : review?.selected_rank != null ? 1 : 0;
  const current = STEPS[stage].key;

  let detail = "No review yet — run the differential engine to generate weighted differentials.";
  if (stage === 1 && running) {
    detail = "The engine is reviewing this chart's records.";
  } else if (stage === 1) {
    detail = `${review?.selected_diagnosis || "A differential"} selected — commit it when you are satisfied.`;
  } else if (stage === 2) {
    detail = `${review?.selected_diagnosis || "Path"} committed ${formatDateTime(review?.locked_at)}`;
  } else if (review) {
    detail = "Review ready — compare the differentials and choose one.";
  }

  return (
    <section className="surface px-5 py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="eyebrow">Differential Review</p>
          <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">{detail}</p>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2.5 py-1 text-[10px] font-medium uppercase tracking-[0.12em]",
            BADGE[current],
          )}
        >
          {STEPS[stage].label}
        </span>
      </div>

      <ol className="mt-4 grid grid-cols-3 gap-2">
        {STEPS.map((step, index) => {
          const reached = index <= stage;
          return (
            <li
              key={step.key}
              aria-current={index === stage ? "step" : undefined}
              className="space-y-1.5"
            >
              <span
                className={cn(
                  "block h-1 rounded-full transition-colors",
                  reached ? BAR[step.key] : "bg-muted",
                  running && index === 1 && "animate-pulse",
                )}
              />
              <span
                className={cn(
                  "block text-[10px] font-medium uppercase tracking-[0.12em]",
                  index === stage ? "text-foreground" : "text-muted-foreground/60",
                )}
              >
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}