import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { getDocumentPreview } from "@/lib/document-preview-fns";
import { useAuth } from "@/lib/AuthContext";
import { formatDate } from "@/lib/patient";
import StaticDocumentText from "@/components/engine/StaticDocumentText";
import OriginalDocumentLink from "@/components/engine/OriginalDocumentLink";

export default function DocumentPreviewDialog({ target, onClose }) {
  const { user } = useAuth();
  const documentId = target?.documentId || target?.document?.id;
  const preview = useQuery({
    queryKey: ["document-preview", user?.id, documentId],
    queryFn: () => getDocumentPreview({ data: { documentId } }),
    enabled: Boolean(documentId),
    staleTime: Infinity, gcTime: 0, retry: false,
    refetchOnMount: false, refetchOnWindowFocus: false, refetchOnReconnect: false,
  });
  const document = preview.data?.document ?? target?.document;

  return (
    <Dialog open={Boolean(documentId)} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="flex h-[86vh] max-h-[92vh] flex-col gap-0 overflow-hidden rounded-2xl p-0 data-[state=open]:animate-none data-[state=closed]:animate-none sm:max-w-3xl">
        <DialogHeader className="shrink-0 border-b border-border/60 px-5 py-4 pr-12">
          <DialogTitle className="flex items-center gap-2 text-[14px] font-medium">
            <FileText className="h-3.5 w-3.5 shrink-0 text-muted-foreground" strokeWidth={1.8} />
            {document?.title || document?.file_name || target?.label || "Document"}
          </DialogTitle>
          <DialogDescription className="text-[11.5px]">
            {formatDate(document?.document_date || document?.created_date)} · Indexed text; original formatting may differ.
          </DialogDescription>
        </DialogHeader>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-3 sm:px-7">
          {target?.quote && (
            <blockquote className="mb-4 rounded-xl border-l-2 border-primary/50 bg-accent/30 px-3 py-2 text-[12px] italic leading-relaxed text-foreground/80">
              “{target.quote}”
            </blockquote>
          )}
          <StaticDocumentText preview={preview} />
        </div>
        <footer className="flex h-12 shrink-0 items-center border-t border-border/60 px-5">
          <OriginalDocumentLink fileUri={document?.file_uri} />
        </footer>
      </DialogContent>
    </Dialog>
  );
}
