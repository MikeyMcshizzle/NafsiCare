import { FileText, NotebookPen } from "lucide-react";
import IngestBadge from "@/components/IngestBadge";
import { dayMonth } from "@/lib/timeline";
import { cn } from "@/lib/utils";

const KINDS = {
  document: { icon: FileText, label: "Document" },
  note: { icon: NotebookPen, label: "Session note" },
};

export default function TimelineEntry({ entry, last }) {
  const kind = KINDS[entry.kind] ?? KINDS.document;
  const Icon = kind.icon;

  return (
    <li className="relative pl-9 sm:pl-11">
      <span
        aria-hidden
        className={cn("absolute left-[11px] top-2 w-px bg-border/70 sm:left-[15px]", last ? "h-4" : "h-full")}
      />
      <span className="absolute left-0 top-1.5 flex h-[22px] w-[22px] items-center justify-center rounded-full border border-border bg-card text-primary sm:left-[4px]">
        <Icon className="h-3 w-3" strokeWidth={1.8} />
      </span>

      <div className="pb-6">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <time className="font-mono text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
            {dayMonth(entry.date)}
          </time>
          <span className="text-[10px] uppercase tracking-[0.14em] text-muted-foreground/70">
            {kind.label}
          </span>
          {entry.status && <IngestBadge status={entry.status} />}
        </div>

        <h3 className="mt-1.5 text-[14px] font-medium leading-snug">{entry.title}</h3>

        {entry.body && (
          <p className="mt-1.5 line-clamp-4 whitespace-pre-line text-[12.5px] leading-relaxed text-foreground/70">
            {entry.body}
          </p>
        )}

        {entry.error && <p className="mt-1.5 text-[11.5px] text-destructive">{entry.error}</p>}

        {entry.meta && (
          <p className="mt-2 font-mono text-[10.5px] uppercase tracking-[0.1em] text-muted-foreground/70">
            {entry.meta}
          </p>
        )}
      </div>
    </li>
  );
}