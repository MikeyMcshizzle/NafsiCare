import { useState } from "react";
import { FileText, RotateCw, Trash2, AlertTriangle } from "lucide-react";
import IngestBadge from "@/components/IngestBadge";
import { formatDate } from "@/lib/patient";

export default function DocumentRow({ document, onRetry, onRemove, busy }) {
  const [confirming, setConfirming] = useState(false);

  return (
    <li className="group flex items-start gap-3.5 px-5 py-3.5 transition-colors hover:bg-muted/35 sm:px-6">
      <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary text-secondary-foreground">
        <FileText className="h-4 w-4" strokeWidth={1.7} />
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <p className="truncate text-[13.5px] font-medium">{document.title || document.file_name}</p>
          <IngestBadge status={document.ingest_status} />
        </div>
        <p className="mt-1 truncate text-[11.5px] text-muted-foreground">
          <span className="uppercase tracking-[0.1em]">{document.doc_type || "file"}</span>
          <span className="mx-1.5 text-border">|</span>
          {formatDate(document.document_date || document.created_date)}
          {document.ingest_status === "ingested" && (
            <>
              <span className="mx-1.5 text-border">|</span>
              {document.chunk_count ?? 0} chunk{document.chunk_count === 1 ? "" : "s"}
            </>
          )}
        </p>
        {document.ingest_status === "failed" && document.ingest_error && (
          <p className="mt-2 flex items-start gap-1.5 rounded-lg bg-destructive/8 px-2.5 py-1.5 text-[11.5px] leading-relaxed text-destructive">
            <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
            {document.ingest_error}
          </p>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-0.5">
        {(document.ingest_status === "failed" || document.ingest_status === "processing") && (
          <button
            type="button"
            onClick={() => onRetry(document)}
            disabled={busy}
            title="Re-run ingestion"
            className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-card hover:text-foreground disabled:opacity-40"
          >
            <RotateCw className="h-3.5 w-3.5" />
          </button>
        )}
        {confirming ? (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => onRemove(document)}
              aria-label="Confirm remove document"
              className="rounded-lg bg-destructive/10 px-2 py-1 text-[11px] font-medium text-destructive"
            >
              Remove
            </button>
            <button
              type="button"
              onClick={() => setConfirming(false)}
              aria-label="Keep document"
              className="rounded-lg px-1.5 py-1 text-[11px] text-muted-foreground"
            >
              Keep
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setConfirming(true)}
            title="Remove document"
            aria-label="Remove document"
            className="rounded-lg p-1.5 text-muted-foreground/60 transition-colors hover:bg-card hover:text-destructive"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </li>
  );
}