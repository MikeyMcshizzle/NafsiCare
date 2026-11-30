import { Link } from "@tanstack/react-router";
import { ArrowLeft, History, Pencil, Sparkles, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { formatDate, initials, calculateAge, GENDER_LABELS } from "@/lib/patient";

const STATUS_STYLES = {
  active: "bg-[hsl(155_38%_93%)] text-[hsl(158_45%_26%)]",
  inactive: "bg-muted text-muted-foreground",
  archived: "bg-muted text-muted-foreground/80",
};

export default function PatientHeader({ patient, onEdit, onRunEngine, engineRunning }) {
  const status = patient.status || "active";
  return (
    <header>
      <Link
        to="/patients"
        className="inline-flex items-center gap-1.5 text-[12px] text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        All patients
      </Link>

      <div className="mt-5 flex flex-wrap items-start justify-between gap-5">
        <div className="flex items-start gap-4">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-secondary text-[15px] font-semibold text-secondary-foreground">
            {initials(patient.full_name)}
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-display text-[2.1rem] leading-[1.05] tracking-tight sm:text-[2.45rem]">
                {patient.full_name}
              </h1>
              <span
                className={cn(
                  "rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.12em]",
                  STATUS_STYLES[status] ?? STATUS_STYLES.inactive,
                )}
              >
                {status}
              </span>
            </div>
            <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12.5px] text-muted-foreground">
              <span className="font-mono text-[11.5px]">{patient.mrn || "No MRN"}</span>
              <span className="text-border">|</span>
              <span>DOB {formatDate(patient.date_of_birth)}</span>
              <span className="text-border">|</span>
              <span>
                {calculateAge(patient.date_of_birth) !== null
                  ? `${calculateAge(patient.date_of_birth)} yrs`
                  : "—"}
              </span>
              <span className="text-border">|</span>
              <span>{GENDER_LABELS[patient.gender] ?? "Undisclosed"}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onRunEngine}
            disabled={engineRunning}
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-3.5 py-2 text-[12.5px] font-medium text-primary-foreground shadow-sm transition-all hover:shadow-md disabled:opacity-65"
          >
            {engineRunning ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
            ) : (
              <Sparkles className="h-3.5 w-3.5" strokeWidth={1.9} />
            )}
            Run differential
          </button>
          <Link
            to="/patients/$patientId/timeline"
            params={{ patientId: patient.id }}
            className="inline-flex items-center gap-2 rounded-xl border border-border/70 bg-card px-3.5 py-2 text-[12.5px] font-medium text-foreground/80 transition-colors hover:border-primary/30 hover:text-foreground"
          >
            <History className="h-3.5 w-3.5" strokeWidth={1.8} />
            Timeline
          </Link>
          <button
            type="button"
            onClick={onEdit}
            className="inline-flex items-center gap-2 rounded-xl border border-border/70 bg-card px-3.5 py-2 text-[12.5px] font-medium text-foreground/80 transition-colors hover:border-primary/30 hover:text-foreground"
          >
            <Pencil className="h-3.5 w-3.5" strokeWidth={1.8} />
            Edit chart
          </button>
        </div>
      </div>
    </header>
  );
}