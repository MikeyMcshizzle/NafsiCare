import { useRef, useState } from "react";
import { toast } from "sonner";
import { UploadCloud, FileStack } from "lucide-react";
import { base44 } from "@/api/base44Client";
import { deleteDocument, ingestDocument } from "@/lib/server-fns";
import DocumentRow from "@/components/chart/DocumentRow";
import { cn } from "@/lib/utils";

const EXT_TYPES = { pdf: "pdf", docx: "docx", doc: "docx", xlsx: "xlsx", xls: "xlsx", csv: "xlsx", txt: "txt", md: "txt" };

function fileType(name) {
  const ext = name.split(".").pop()?.toLowerCase();
  return EXT_TYPES[ext] ?? "other";
}

export default function DocumentsSection({ patientId, documents, onChanged }) {
  const inputRef = useRef(null);
  const [queue, setQueue] = useState({});
  const [dragging, setDragging] = useState(false);

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList ?? []).slice(0, 10);
    if (!files.length) return;

    for (const file of files) {
      setQueue((current) => ({ ...current, [file.name]: "Uploading" }));
      try {
        const { file_uri } = await base44.integrations.Core.UploadPrivateFile({ file });
        const created = await base44.entities.Document.create({
          patient_id: patientId,
          title: file.name.replace(/\.[^.]+$/, ""),
          doc_type: fileType(file.name),
          source: "upload",
          file_uri,
          file_name: file.name,
          file_size: file.size,
          document_date: new Date().toISOString().slice(0, 10),
          ingest_status: "processing",
        });
        onChanged?.();

        setQueue((current) => ({ ...current, [file.name]: "Extracting text" }));
        const result = await ingestDocument({ data: { documentId: created.id } });
        if (result?.ok) toast.success(`${file.name} indexed (${result.chunkCount} chunks)`);
        else toast.error(result?.error || `${file.name} could not be indexed`);
      } catch (error) {
        toast.error(error?.message || `${file.name} failed to upload`);
      } finally {
        setQueue((current) => {
          const next = { ...current };
          delete next[file.name];
          return next;
        });
        onChanged?.();
      }
    }
  };

  const retry = async (document) => {
    setQueue((current) => ({ ...current, [document.id]: "Re-ingesting" }));
    try {
      const result = await ingestDocument({ data: { documentId: document.id } });
      if (result?.ok) toast.success(`Indexed (${result.chunkCount} chunks)`);
      else toast.error(result?.error || "Ingestion failed again");
    } finally {
      setQueue((current) => {
        const next = { ...current };
        delete next[document.id];
        return next;
      });
      onChanged?.();
    }
  };

  const removeDocument = async (document) => {
    try {
      await deleteDocument({ data: { documentId: document.id } });
      toast.success("Document removed");
    } catch (error) {
      toast.error(error?.message || "Could not remove that document");
    } finally {
      onChanged?.();
    }
  };

  const queueNames = Object.keys(queue);

  return (
    <section className="surface overflow-hidden">
      <div className="flex items-center justify-between border-b border-border/60 px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-[13.5px] font-medium tracking-tight">Documents</h2>
          <p className="mt-0.5 text-[11.5px] text-muted-foreground">
            PDF, DOCX or Excel — text is extracted and indexed per page.
          </p>
        </div>
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className="inline-flex items-center gap-1.5 rounded-xl border border-border/70 bg-card px-3 py-1.5 text-[12px] font-medium transition-colors hover:border-primary/30"
        >
          <UploadCloud className="h-3.5 w-3.5" strokeWidth={1.8} />
          Upload
        </button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.doc,.xlsx,.xls,.csv,.txt,.md"
          className="hidden"
          onChange={(event) => {
            handleFiles(event.target.files);
            event.target.value = "";
          }}
        />
      </div>

      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          handleFiles(event.dataTransfer.files);
        }}
        className={cn("transition-colors", dragging && "bg-accent/40")}
      >
        {queueNames.length > 0 && (
          <ul className="divide-y divide-border/50 border-b border-border/60">
            {queueNames.map((name) => (
              <li key={name} className="flex items-center gap-3 px-5 py-3 sm:px-6">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
                <p className="truncate text-[12.5px]">{name}</p>
                <span className="ml-auto shrink-0 text-[11px] uppercase tracking-[0.1em] text-muted-foreground">
                  {queue[name]}
                </span>
              </li>
            ))}
          </ul>
        )}

        {documents.length === 0 && queueNames.length === 0 ? (
          <div className="flex flex-col items-center px-6 py-12 text-center">
            <FileStack className="h-5 w-5 text-muted-foreground/50" strokeWidth={1.6} />
            <p className="mt-3 text-[13px] font-medium">No documents yet</p>
            <p className="mt-1 max-w-xs text-[11.5px] leading-relaxed text-muted-foreground">
              Drop referral letters, discharge summaries or clinic notes here to build this patient's history.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-border/50">
            {documents.map((document) => (
              <DocumentRow
                key={document.id}
                document={document}
                onRetry={retry}
                onRemove={removeDocument}
                busy={Boolean(queue[document.id])}
              />
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
