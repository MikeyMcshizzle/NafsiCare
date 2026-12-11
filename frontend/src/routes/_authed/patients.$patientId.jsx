import { useEffect } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useWorkspaceChrome } from "@/lib/WorkspaceChrome";
import usePatientChart from "@/hooks/usePatientChart";
import PatientHeader from "@/components/chart/PatientHeader";
import NextAppointment from "@/components/diary/NextAppointment";
import AskPanel from "@/components/chart/AskPanel";
import DocumentsSection from "@/components/chart/DocumentsSection";
import NotesSection from "@/components/chart/NotesSection";
import QueryHistory from "@/components/chart/QueryHistory";
import PatientDetails from "@/components/chart/PatientDetails";
import NafsiEnginePanel from "@/components/engine/NafsiEnginePanel";
import EngineStatusTracker from "@/components/engine/EngineStatusTracker";
import useNafsiEngine from "@/hooks/useNafsiEngine";

export const Route = createFileRoute("/_authed/patients/$patientId")({
  head: () => ({ meta: [{ title: "Patient chart · Nafsi Engine" }] }),
  component: PatientChartPage,
});

function PatientChartPage() {
  const { patientId } = Route.useParams();
  const { loading, patient, documents, notes, queries, notFound, refresh } = usePatientChart(patientId);
  const engine = useNafsiEngine(patientId);
  const { setCompact } = useWorkspaceChrome();

  // The left workspace rail narrows while the analysis panel is open, then returns.
  useEffect(() => {
    setCompact(engine.open);
    return () => setCompact(false);
  }, [engine.open, setCompact]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-4 w-24 rounded-full bg-muted" />
        <div className="h-12 w-72 rounded-xl bg-muted" />
        <div className="h-44 rounded-2xl bg-muted/70" />
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="h-60 rounded-2xl bg-muted/70" />
          <div className="h-60 rounded-2xl bg-muted/70" />
        </div>
      </div>
    );
  }

  if (notFound || !patient) {
    return (
      <div className="rounded-2xl border border-dashed border-border px-6 py-20 text-center">
        <p className="font-display text-2xl">This chart isn't available</p>
        <p className="mx-auto mt-2 max-w-sm text-[12.5px] leading-relaxed text-muted-foreground">
          It may have been removed, or it belongs to another account.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PatientHeader
        patient={patient}
        onRunEngine={engine.start}
        engineRunning={engine.running}
      />

      <NextAppointment patientId={patientId} />

      <p className="rounded-xl border border-border/70 bg-muted/40 px-4 py-2.5 text-[12px] leading-relaxed text-muted-foreground">
        Patients, session notes and checklist findings are saved by the backend. Documents, history
        questions and the older "Run differential" panel are not connected to them yet, so that panel
        cannot see these notes. Use Checklists for findings you record.
      </p>

      <EngineStatusTracker review={engine.review} running={engine.running} />

      <div
        className={
          engine.open
            ? "grid items-start gap-5 md:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[minmax(0,1fr)_400px]"
            : ""
        }
      >
        <div className="min-w-0 space-y-5">
          <AskPanel patientId={patient.id} onLogged={refresh} />


          <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-5">
              <DocumentsSection patientId={patient.id} documents={documents} onChanged={refresh} />
              <NotesSection patientId={patient.id} notes={notes} onChanged={refresh} />
            </div>

            <div className="space-y-5">
              <PatientDetails
                patient={patient}
                noteCount={notes.length}
              />
              <QueryHistory queries={queries} />
            </div>
          </div>
        </div>

        {engine.open && (
          <NafsiEnginePanel
            engine={engine}
            patient={patient}
            documents={documents}
            className="max-md:order-first"
          />
        )}
      </div>

    </div>
  );
}