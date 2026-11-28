import { ExternalLink } from "lucide-react";
import EvidenceLink from "@/components/engine/EvidenceLink";
import { cn } from "@/lib/utils";

export default function DifferentialCard({ item, selected, locked, onSelect, onEvidence }) {
  return (
    <article
      className={cn(
        "rounded-2xl border p-3.5 transition-colors",
        selected ? "border-primary/45 bg-accent/35" : "border-border/70 bg-card",
      )}
    >
      <div className="flex items-start gap-2.5">
        <button
          type="button"
          role="radio"
          aria-checked={selected}
          aria-label={`Select path ${item.rank}`}
          disabled={locked}
          onClick={() => onSelect(item.rank)}
          className={cn(
            "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors disabled:opacity-70",
            selected ? "border-primary" : "border-input hover:border-primary/60",
          )}
        >
          {selected && <span className="h-2 w-2 rounded-full bg-primary" />}
        </button>

        <div className="min-w-0 flex-1">
          <p className="eyebrow">Differential {item.rank}</p>
          <h3 className="mt-1 text-[13.5px] font-medium leading-snug">{item.diagnosis}</h3>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 font-mono text-[10.5px] text-muted-foreground">
            {item.icd10 && <span>{item.icd10}</span>}
            {typeof item.confidence === "number" && <span>· {item.confidence}% confidence</span>}
          </p>
        </div>
      </div>

      {item.rationale && (
        <p className="mt-2.5 text-[12px] leading-relaxed text-foreground/80">{item.rationale}</p>
      )}

      {(item.research || item.citations?.length > 0) && (
        <details className="group mt-2.5 rounded-xl bg-muted/45 px-2.5 py-2">
          <summary className="cursor-pointer list-none text-[10.5px] font-medium uppercase tracking-[0.12em] text-muted-foreground transition-colors hover:text-foreground">
            Reasoning &amp; references
          </summary>
          {item.research && (
            <p className="mt-2 text-[11.5px] leading-relaxed text-foreground/75">{item.research}</p>
          )}
          {item.citations?.length > 0 && (
            <ul className="mt-2 space-y-1">
              {item.citations.map((citation) => (
                <li key={citation.url || citation.label}>
                  {citation.url ? (
                    <a
                      href={citation.url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-start gap-1 text-[11px] text-primary underline decoration-primary/30 underline-offset-2 hover:decoration-primary"
                    >
                      <ExternalLink className="mt-0.5 h-2.5 w-2.5 shrink-0" />
                      {citation.label || citation.url}
                    </a>
                  ) : (
                    <span className="inline-flex items-start gap-1 text-[11px] text-foreground/70">
                      <ExternalLink className="mt-0.5 h-2.5 w-2.5 shrink-0" />
                      {citation.label}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </details>
      )}

      {item.evidence?.length > 0 && (
        <div className="mt-2.5 border-t border-border/60 pt-2.5">
          <p className="eyebrow">Source records</p>
          <ul className="mt-2 space-y-1.5">
            {item.evidence.map((evidence) => (
              <EvidenceLink
                key={`${evidence.source_type}-${evidence.source_id}-${evidence.quote?.slice(0, 12) ?? ""}`}
                evidence={evidence}
                onOpen={onEvidence}
              />
            ))}
          </ul>
        </div>
      )}
    </article>
  );
}