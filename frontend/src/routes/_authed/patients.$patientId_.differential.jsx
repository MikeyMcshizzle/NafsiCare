import { useCallback, useEffect, useMemo, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";
import usePatientChart from "@/hooks/usePatientChart";
import { engineApi } from "@/lib/clinicalApi";
import { indexById } from "@/lib/engine";
import ChecklistCard from "@/components/differential/ChecklistCard";
import RejectDialog from "@/components/differential/RejectDialog";

export const Route = createFileRoute("/_authed/patients/$patientId_/differential")({
  head: () => ({ meta: [{ title: "Differential checklists · Nafsi Engine" }] }),
  component: DifferentialPage,
});

function DifferentialPage() {
  const { patientId } = Route.useParams();
  const { loading, patient, notFound } = usePatientChart(patientId);
  const [data, setData] = useState({ state: "loading", differential: null, findings: [], error: "" });
  const [rejecting, setRejecting] = useState(null);

  const load = useCallback(async () => {
    try {
      const [differential, findings] = await Promise.all([engineApi.differential(patientId), engineApi.findings(patientId)]);
      setData({ state: "ready", differential, findings, error: "" });
    } catch (error) {
      setData({ state: "failed", differential: null, findings: [], error: error?.message || "Could not load the checklists." });
    }
  }, [patientId]);

  useEffect(() => {
    load();
  }, [load]);

  const byId = useMemo(() => indexById(data.findings), [data.findings]);

  if (loading) return <div className="h-40 rounded-2xl bg-muted/70" />;
  if (notFound || !patient) {
    return (
      <div className="rounded-2xl border border-dashed border-border px-6 py-20 text-center">
        <p className="font-display text-2xl">This chart isn't available</p>
      </div>
    );
  }

  const basis = data.differential?.basis;
  return (
    <div className="space-y-6">
      <div>
        <Link to="/patients/$patientId" params={{ patientId }} className="inline-flex items-center gap-1.5 text-[12px] text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-3.5 w-3.5" />
          {patient.full_name}
        </Link>
        <h1 className="mt-2 font-display text-3xl">Differential checklists</h1>
      </div>

      <p className="rounded-xl border border-border/70 bg-muted/40 px-4 py-2.5 text-[12px] leading-relaxed text-muted-foreground">
        These checklists show what the findings you recorded do and do not cover. They support your own judgement.
        Nothing here is a diagnosis, a score or a ranking, and the order is alphabetical.
      </p>

      {data.state === "loading" && (
        <div role="status" className="space-y-3">
          <p className="text-[12.5px] text-muted-foreground">Loading the checklists…</p>
          <div className="h-48 rounded-2xl bg-muted/70" />
        </div>
      )}

      {data.state === "failed" && (
        <div role="alert" className="rounded-xl border border-destructive/50 bg-destructive/5 px-4 py-3 text-[12.5px]">
          <p className="font-medium">The checklists could not be loaded.</p>
          <p className="mt-1">{data.error} Nothing is shown rather than a result that might be wrong.</p>
          <button type="button" onClick={load} className="mt-2 underline underline-offset-2">Try again</button>
        </div>
      )}

      {data.state === "ready" && (
        <>
          <p className="text-[12px] text-muted-foreground">
            Based on {basis.notes} {basis.notes === 1 ? "note" : "notes"}
            {basis.notes_marked_wrong > 0 && ` (${basis.notes_marked_wrong} marked wrong and left out)`}.{" "}
            {basis.notes_with_findings} with findings. {basis.findings} {basis.findings === 1 ? "finding" : "findings"} recorded.
          </p>
          {basis.findings === 0 && (
            <p role="status" className="rounded-xl border border-border/70 px-4 py-2.5 text-[12.5px]">
              No findings are recorded yet, so every item below is unknown. Unknown means nothing has been
              recorded. It does not mean the symptom is absent. Add findings from the session notes.
            </p>
          )}
          {data.differential.diagnoses.length === 0 && (
            <p className="text-[12.5px] text-muted-foreground">No checklists are installed.</p>
          )}
          {data.differential.diagnoses.map((group) => (
            <section key={group.diagnosis} className="space-y-3" aria-label={group.diagnosis}>
              <h2 className="font-display text-xl capitalize">{group.diagnosis}</h2>
              <div className="grid items-start gap-4 lg:grid-cols-2">
                {group.results.map((result) => (
                  <ChecklistCard
                    key={result.checklist.id}
                    result={result}
                    findings={byId}
                    patientId={patientId}
                    onReject={setRejecting}
                  />
                ))}
              </div>
            </section>
          ))}
        </>
      )}

      <RejectDialog
        patientId={patientId}
        finding={rejecting}
        onOpenChange={(open) => !open && setRejecting(null)}
        onDone={load}
      />
    </div>
  );
}
