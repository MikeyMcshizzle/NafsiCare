import { useCallback, useEffect, useMemo, useState } from "react";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { Search, Plus, Users } from "lucide-react";
import { clinicalApi } from "@/lib/clinicalApi";
import PatientRow from "@/components/patients/PatientRow";
import PatientFormDialog from "@/components/patients/PatientFormDialog";
import TodaySessions from "@/components/diary/TodaySessions";

export const Route = createFileRoute("/_authed/patients/")({
  head: () => ({
    meta: [
      { title: "Patients · Nafsi Engine" },
      {
        name: "description",
        content: "Your subject panel — open a chart to review documents, notes and history.",
      },
    ],
  }),
  component: PatientsPage,
});

function PatientsPage() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [query, setQuery] = useState("");
  const [creating, setCreating] = useState(false);

  const load = useCallback(async () => {
    try {
      setPatients(await clinicalApi.listPatients());
      setLoadError("");
    } catch (error) {
      setLoadError(error?.message || "Could not load your patients.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return patients;
    return patients.filter((patient) => (patient.full_name ?? "").toLowerCase().includes(term));
  }, [patients, query]);

  const stats = [{ label: "In your panel", value: patients.length }];

  return (
    <div>
      <header className="flex flex-col gap-6 border-b border-border/60 pb-8">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <p className="eyebrow">Audit Trail Dashboard</p>
            <h1 className="mt-3 font-display text-[2.75rem] leading-[1.02] tracking-tight sm:text-[3.1rem]">
              Patients
            </h1>
            <p className="mt-3 max-w-md text-[13.5px] leading-relaxed text-muted-foreground">
              Your patients and their session notes. Only you can see your own records.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setCreating(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-[13px] font-medium text-primary-foreground transition-transform hover:-translate-y-px active:translate-y-0"
          >
            <Plus className="h-4 w-4" strokeWidth={2} />
            New patient
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:max-w-xs">
          {stats.map((stat) => (
            <div key={stat.label} className="rounded-xl border border-border/60 bg-card/60 px-3.5 py-3">
              <p className="font-display text-2xl leading-none">{loading ? "—" : stat.value}</p>
              <p className="mt-1.5 text-[10.5px] uppercase tracking-[0.14em] text-muted-foreground">
                {stat.label}
              </p>
            </div>
          ))}
        </div>
      </header>

      <TodaySessions />

      <div className="mt-7">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            strokeWidth={1.8}
          />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by name"
            className="h-11 w-full rounded-xl border border-border/70 bg-card pl-10 pr-3 text-[13.5px] outline-none transition-colors placeholder:text-muted-foreground/70 focus:border-primary/40"
          />
        </div>
      </div>

      {loadError && (
        <p role="alert" className="mt-4 rounded-xl border border-destructive/40 px-4 py-3 text-[13px] text-destructive">
          {loadError}
        </p>
      )}

      {patients.length >= 100 && (
        <p className="mt-4 text-[12px] text-muted-foreground">
          Showing your 100 most recent patients.
        </p>
      )}

      <div className="mt-4 flex flex-col gap-2.5">
        {loading &&
          [0, 1, 2].map((index) => (
            <div key={index} className="h-[74px] rounded-2xl bg-muted/40" />
          ))}

        {!loading &&
          visible.map((patient) => (
            <PatientRow
              key={patient.id}
              patient={patient}
            />
          ))}
      </div>

      {!loading && !loadError && visible.length === 0 && (
        <div className="mt-4 flex flex-col items-center justify-center rounded-2xl border border-dashed border-border px-6 py-16 text-center">
          <Users className="h-5 w-5 text-muted-foreground/60" strokeWidth={1.6} />
          <p className="mt-3 text-sm font-medium">
            {patients.length === 0 ? "No patients on your panel yet" : "No patients match that search"}
          </p>
          <p className="mt-1 max-w-xs text-[12.5px] leading-relaxed text-muted-foreground">
            {patients.length === 0
              ? "Create your first chart, then upload documents or log a session note."
              : "Try a different name."}
          </p>
          {patients.length === 0 && (
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-[12.5px] font-medium text-primary-foreground"
            >
              <Plus className="h-3.5 w-3.5" strokeWidth={2} />
              New patient
            </button>
          )}
        </div>
      )}

      <PatientFormDialog
        open={creating}
        onOpenChange={setCreating}
        onSaved={(created) => {
          load();
          if (created?.id) navigate({ to: "/patients/$patientId", params: { patientId: created.id } });
        }}
      />
    </div>
  );
}