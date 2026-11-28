import { useState } from "react";
import { X, Lock, LockOpen, Ban, Loader2, AlertCircle } from "lucide-react";
import DifferentialCard from "@/components/engine/DifferentialCard";
import DocumentPreviewDialog from "@/components/engine/DocumentPreviewDialog";
import { Textarea } from "@/components/ui/textarea";
import { focusNote } from "@/lib/highlight";
import { cn } from "@/lib/utils";

export default function NafsiEnginePanel({ engine, patient, documents = [], className }) {
  const [denying, setDenying] = useState(false);
  const [hypothesis, setHypothesis] = useState("");
  const [preview, setPreview] = useState(null);

  const review = engine.review;
  const differentials = review?.differentials ?? [];
  const locked = review?.status === "locked";
  const isOwnHypothesis = locked && review?.selected_rank == null;

  const openEvidence = (evidence) => {
    if (evidence.source_type === "session_note" && focusNote(evidence.source_id)) return;
    setPreview({
      documentId: evidence.source_id,
      document: documents.find((item) => item.id === evidence.source_id),
      label: evidence.label,
      quote: evidence.quote,
    });
  };

  const submitHypothesis = () => {
    engine.commitHypothesis(hypothesis);
    setHypothesis("");
    setDenying(false);
  };

  const statusLabel = engine.running
    ? "Analyzing chart"
    : locked
      ? "Review locked"
      : review
        ? "Ready for review"
        : "Not run";

  return (
    <aside
      className={cn(
        "engine-in flex flex-col overflow-hidden rounded-2xl border border-border/70 bg-card shadow-[0_18px_50px_-30px_rgba(23,42,44,0.45)] md:sticky md:top-6 md:max-h-[calc(100vh-3rem)]",
        className,
      )}
    >
      <header className="border-b border-border/60 px-4 pb-3.5 pt-4">
        <div className="flex items-start justify-between gap-3">
          <h2 className="font-mono text-[11.5px] font-medium uppercase leading-snug tracking-[0.14em]">
            DIFFERENTIAL REVIEW
          </h2>
          <button
            type="button"
            onClick={engine.close}
            aria-label="Close panel"
            className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="mt-3 space-y-1 font-mono text-[10.5px] uppercase tracking-[0.06em] text-muted-foreground">
          <p className="flex flex-wrap items-baseline gap-x-1.5">
            <span>Patient:</span>
            <span className="text-foreground/80">{patient?.full_name || "—"}</span>
          </p>
          <p className="flex flex-wrap items-baseline gap-x-1.5">
            <span>Status:</span>
            <span className={cn("font-medium", locked ? "text-[hsl(158_45%_26%)]" : "text-foreground/70")}>
              [ {statusLabel} ]
            </span>
          </p>
          {review && (
            <p className="flex flex-wrap items-baseline gap-x-1.5">
              <span>Differentials:</span>
              <span className="text-foreground/80">
                {differentials.length} · {review.chunks_used ?? 0} excerpts
              </span>
            </p>
          )}
        </div>
      </header>

      <div className="min-h-0 flex-1 space-y-2.5 overflow-y-auto p-3.5">
        {engine.running && (
          <div className="space-y-2.5">
            <p className="flex items-center gap-2 text-[12px] text-muted-foreground">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Reviewing this chart&rsquo;s records…
            </p>
            {[0, 1, 2].map((index) => (
              <div key={index} className="h-20 animate-pulse rounded-2xl bg-muted/60" />
            ))}
          </div>
        )}

        {!engine.running && engine.error && (
          <div className="rounded-2xl border border-destructive/30 bg-destructive/5 p-3">
            <p className="flex items-center gap-1.5 text-[11.5px] font-medium text-destructive">
              <AlertCircle className="h-3.5 w-3.5" />
              The engine stopped
            </p>
            <p className="mt-1.5 text-[11.5px] leading-relaxed text-foreground/75">{engine.error}</p>
          </div>
        )}

        {!engine.running && !review && !engine.error && (
          <p className="rounded-2xl border border-dashed border-border px-3.5 py-6 text-center text-[12px] leading-relaxed text-muted-foreground">
            Run the differential engine to review this chart&rsquo;s weighted differentials.
          </p>
        )}

        {!engine.running && review?.omitted_count > 0 && (
          <p
            role="alert"
            className="flex items-start gap-1.5 rounded-2xl border border-destructive/30 bg-destructive/5 p-3 text-[11.5px] leading-relaxed text-destructive"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            Incomplete review: {review.omitted_count} record excerpt(s) were left out because of the size limit. Read
            the full chart before deciding.
          </p>
        )}

        {!engine.running &&
          differentials.map((item) => (
            <DifferentialCard
              key={item.rank}
              item={item}
              selected={engine.selectedRank === item.rank}
              locked={locked}
              onSelect={engine.select}
              onEvidence={openEvidence}
            />
          ))}
      </div>

      <footer className="space-y-2 border-t border-border/60 bg-card/95 px-4 py-3.5">
        {locked ? (
          <div className="space-y-2">
            <p className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-[hsl(158_45%_26%)]">
              <Lock className="h-3 w-3" />
              {isOwnHypothesis ? "Your hypothesis committed" : "Differential committed"}
            </p>
            <p className="border-l-2 border-[hsl(158_40%_42%)] pl-2.5 text-[12px] leading-relaxed text-foreground/80">
              {review?.selected_diagnosis}
            </p>
            <button
              type="button"
              onClick={engine.unlock}
              disabled={engine.saving}
              className="inline-flex items-center gap-1.5 rounded-xl border border-border/70 px-3 py-1.5 font-mono text-[11px] font-medium hover:border-primary/35 disabled:opacity-60"
            >
              <LockOpen className="h-3 w-3" />
              Reopen to revise
            </button>
          </div>
        ) : (
          <>
            <button
              type="button"
              onClick={engine.lock}
              disabled={engine.selectedRank == null || engine.saving}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-primary px-3 py-2.5 font-mono text-[11.5px] font-medium uppercase tracking-[0.12em] text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-45"
            >
              {engine.saving ? <Loader2 className="h-3 w-3 animate-spin" /> : <Lock className="h-3 w-3" />}
              [ COMMIT DIFFERENTIAL ]
            </button>

            {denying ? (
              <div className="space-y-2 pt-0.5">
                <Textarea
                  value={hypothesis}
                  onChange={(event) => setHypothesis(event.target.value)}
                  placeholder="Enter your own working hypothesis for this patient…"
                  className="min-h-[78px] resize-y text-[12px]"
                  aria-label="Your own hypothesis"
                />
                <button
                  type="button"
                  onClick={submitHypothesis}
                  disabled={!hypothesis.trim() || engine.saving}
                  className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-destructive px-3 py-2.5 font-mono text-[11.5px] font-medium uppercase tracking-[0.12em] text-destructive-foreground transition-opacity hover:opacity-90 disabled:opacity-45"
                >
                  <Lock className="h-3 w-3" />
                  [ COMMIT MY HYPOTHESIS ]
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setDenying(true)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-border/70 px-3 py-2 font-mono text-[11px] font-medium uppercase tracking-[0.1em] text-muted-foreground transition-colors hover:border-destructive/40 hover:text-destructive"
              >
                <Ban className="h-3 w-3" />
                Deny engine output
              </button>
            )}
          </>
        )}
      </footer>

      <DocumentPreviewDialog target={preview} onClose={() => setPreview(null)} />
    </aside>
  );
}