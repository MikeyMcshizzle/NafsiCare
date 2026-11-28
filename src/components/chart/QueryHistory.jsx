import { History } from "lucide-react";
import { formatDateTime } from "@/lib/patient";

export default function QueryHistory({ queries }) {
  return (
    <section className="surface overflow-hidden">
      <div className="border-b border-border/60 px-4 py-3.5">
        <h2 className="text-[13px] font-medium tracking-tight">Audit trail</h2>
        <p className="mt-0.5 text-[11px] text-muted-foreground">Every question asked on this chart.</p>
      </div>

      {queries.length === 0 ? (
        <div className="px-4 py-8 text-center">
          <History className="mx-auto h-4 w-4 text-muted-foreground/40" strokeWidth={1.6} />
          <p className="mt-2 text-[11.5px] text-muted-foreground">No questions yet.</p>
        </div>
      ) : (
        <ul className="divide-y divide-border/50">
          {queries.map((entry) => (
            <li key={entry.id} className="px-4 py-3">
              <p className="line-clamp-2 text-[12px] font-medium leading-snug">{entry.query_text}</p>
              <p className="mt-1 font-mono text-[10.5px] text-muted-foreground">
                {formatDateTime(entry.timestamp || entry.created_date)}
                {entry.chunks_used ? ` · ${entry.chunks_used} excerpts` : ""}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}