import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { formatDate, initials, patientMeta } from "@/lib/patient";

const STATUS_STYLES = {
  active: "bg-[hsl(158_32%_92%)] text-[hsl(160_40%_26%)]",
  inactive: "bg-muted text-muted-foreground",
  archived: "bg-muted text-muted-foreground/80",
};

export default function PatientRow({ patient }) {
  const status = patient.status || "active";
  return (
    <Link
      to="/patients/$patientId"
      params={{ patientId: patient.id }}
      className="surface surface-hover group flex items-center gap-4 px-4 py-4 sm:px-5"
    >
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-secondary text-[12px] font-semibold tracking-wide text-secondary-foreground">
        {initials(patient.full_name)}
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <p className="truncate text-[15px] font-medium tracking-tight">{patient.full_name}</p>
          <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.12em]", STATUS_STYLES[status] ?? STATUS_STYLES.inactive)}>
            {status}
          </span>
        </div>
        <p className="mt-1 truncate text-[12.5px] text-muted-foreground">
          <span className="font-mono text-[11.5px] tracking-tight">{patient.mrn || "No MRN"}</span>
          <span className="mx-1.5 text-border">|</span>
          {patientMeta(patient)}
          <span className="mx-1.5 text-border">|</span>
          DOB {formatDate(patient.date_of_birth)}
        </p>
      </div>

      <div className="hidden shrink-0 text-right sm:block">
        <p className="text-[11px] uppercase tracking-[0.14em] text-muted-foreground/70">Records</p>
        <p className="mt-0.5 font-mono text-[13px]">{patient.record_count ?? 0}</p>
      </div>

      <ChevronRight className="h-4 w-4 shrink-0 text-border transition-all group-hover:translate-x-0.5 group-hover:text-primary" />
    </Link>
  );
}