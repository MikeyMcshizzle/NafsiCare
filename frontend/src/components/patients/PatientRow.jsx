import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { formatDate, initials, patientMeta } from "@/lib/patient";

export default function PatientRow({ patient }) {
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
        </div>
        <p className="mt-1 truncate text-[12.5px] text-muted-foreground">
          {patientMeta(patient)}
          {patientMeta(patient) && <span className="mx-1.5 text-border">|</span>}
          DOB {formatDate(patient.date_of_birth)}
        </p>
      </div>

      <ChevronRight className="h-4 w-4 shrink-0 text-border transition-all group-hover:translate-x-0.5 group-hover:text-primary" />
    </Link>
  );
}