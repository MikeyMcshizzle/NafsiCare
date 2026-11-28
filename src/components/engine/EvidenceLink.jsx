import { FileText, NotebookPen, ArrowUpRight } from "lucide-react";
import { formatDate } from "@/lib/patient";

const KIND = {
  session_note: { icon: NotebookPen, action: "Jump to note" },
  document: { icon: FileText, action: "Open preview" },
};

export default function EvidenceLink({ evidence, onOpen }) {
  const kind = KIND[evidence.source_type] ?? KIND.session_note;
  const Icon = kind.icon;

  return (
    <li>
      <button
        type="button"
        onClick={() => onOpen(evidence)}
        className="group w-full rounded-xl border border-border/60 bg-background/60 px-2.5 py-2 text-left transition-colors hover:border-primary/35 hover:bg-accent/40"
      >
        <span className="flex items-center gap-1.5">
          <Icon className="h-3 w-3 shrink-0 text-muted-foreground" strokeWidth={1.8} />
          <span className="truncate text-[11.5px] font-medium">{evidence.label}</span>
          <span className="ml-auto shrink-0 font-mono text-[10px] uppercase tracking-[0.06em] text-muted-foreground">
            {formatDate(evidence.date, { year: "2-digit" })}
          </span>
        </span>
        {evidence.quote && (
          <span className="mt-1 line-clamp-2 block text-[11px] leading-relaxed text-muted-foreground">
            “{evidence.quote}”
          </span>
        )}
        <span className="mt-1.5 inline-flex items-center gap-1 text-[10px] font-medium uppercase tracking-[0.12em] text-primary/80 group-hover:text-primary">
          {kind.action}
          <ArrowUpRight className="h-2.5 w-2.5" strokeWidth={2.2} />
        </span>
      </button>
    </li>
  );
}