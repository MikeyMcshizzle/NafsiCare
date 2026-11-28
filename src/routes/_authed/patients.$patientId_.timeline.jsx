import { useMemo } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeft, FileText, Layers, NotebookPen } from "lucide-react";
import usePatientChart from "@/hooks/usePatientChart";
import { buildTimeline } from "@/lib/timeline";
import { formatDate } from "@/lib/patient";
import TimelineList from "@/components/timeline/TimelineList";

export const Route = createFileRoute("/_authed/patients/$patientId_/timeline")({
  head: () => ({ meta: [{ title: "Patient timeline · Nafsi Engine" }] }),
  component: PatientTimelinePage,
});

function StatTile({ icon: Icon, label, value }) {
  return (
    <div className="surface px-4 py-3">
      <p className="flex items-center gap-1.5 text-[10.5px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
        <Icon className="h-3 w-3" strokeWidth={1.8} />
        {label}
      </p>
      <p className="mt-1.5 font-display text-[22px] leading-none">{value}</p>
    </div>
  );
}

function PatientTimelinePage() {
  const { patientId } = Route.useParams();
  const { loading, patient, documents, notes, notFound } = usePatientChart(patientId);
  const { entries, groups } = useMemo(() => buildTimeline(documents, notes), [documents, notes]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-4 w-24 rounded-full bg-muted" />
        <div className="h-12 w-64 rounded-xl bg-muted" />
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="h-20 rounded-2xl bg-muted/70" />
          <div className="h-20 rounded-2xl bg-muted/70" />
          <div className="h-20 rounded-2xl bg-muted/70" />
        </div>
        <div className="h-96 rounded-2xl bg-muted/70" />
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

  const latest = entries[0]?.date;
  const earliest = entries[entries.length - 1]?.date;
  const excerpts = documents.reduce((total, document) => total + (document.chunk_count || 0), 0);

  return (
    <div className="space-y-6">
      <header>
        <Link
          to="/patients/$patientId"
          params={{ patientId }}
          className="inline-flex items-center gap-1.5 text-[12px] text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to chart
        </Link>

        <div className="mt-5">
          <p className="eyebrow">Full history</p>
          <h1 className="mt-1.5 font-display text-[2rem] leading-[1.08] tracking-tight sm:text-[2.4rem]">
            {patient.full_name}
          </h1>
          <p className="mt-2 text-[12.5px] text-muted-foreground">
            {latest
              ? `${formatDate(earliest)} – ${formatDate(latest)}`
              : "No dated records yet"}
            <span className="mx-2 text-border">|</span>
            Every document and session note, newest first
          </p>
        </div>
      </header>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatTile icon={FileText} label="Documents" value={documents.length} />
        <StatTile icon={NotebookPen} label="Session notes" value={notes.length} />
        <StatTile icon={Layers} label="Indexed excerpts" value={excerpts} />
      </div>

      <TimelineList groups={groups} />
    </div>
  );
}