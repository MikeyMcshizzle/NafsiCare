import { formatDate } from "@/lib/patient";
import { GENDER_LABELS } from "@/lib/patient";

export default function PatientDetails({ patient, documentCount, noteCount }) {
  const rows = [
    { label: "Date of birth", value: formatDate(patient.date_of_birth) },
    { label: "Gender", value: GENDER_LABELS[patient.gender] ?? "Undisclosed" },
    { label: "MRN", value: patient.mrn || "—" },
    { label: "Documents", value: documentCount },
    { label: "Session notes", value: noteCount },
    { label: "On panel since", value: formatDate(patient.created_date) },
  ];

  return (
    <section className="surface overflow-hidden">
      <div className="border-b border-border/60 px-4 py-3.5">
        <h2 className="text-[13px] font-medium tracking-tight">Chart details</h2>
      </div>

      <dl className="divide-y divide-border/40">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between px-4 py-2.5">
            <dt className="text-[11.5px] text-muted-foreground">{row.label}</dt>
            <dd className="text-[12px] font-medium">{row.value}</dd>
          </div>
        ))}
      </dl>

      {patient.notes && (
        <div className="border-t border-border/60 px-4 py-3.5">
          <p className="eyebrow">Notes</p>
          <p className="mt-1.5 whitespace-pre-line text-[12px] leading-relaxed text-foreground/80">
            {patient.notes}
          </p>
        </div>
      )}
    </section>
  );
}