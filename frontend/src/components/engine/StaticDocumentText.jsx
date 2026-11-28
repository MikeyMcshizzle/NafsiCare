export default function StaticDocumentText({ preview }) {
  if (preview.isPending) {
    return <p role="status" className="py-8 text-sm text-muted-foreground">Loading document text…</p>;
  }
  if (preview.isError) {
    return (
      <div role="alert" className="py-8 text-sm">
        <p className="text-destructive">The document text could not be loaded.</p>
        <button type="button" onClick={() => preview.refetch()} className="mt-3 font-medium text-primary hover:underline">Try again</button>
      </div>
    );
  }
  if (!preview.data) {
    return <p className="py-8 text-sm text-muted-foreground">This document is no longer available or you do not have access to it.</p>;
  }
  if (!preview.data.pages.length) {
    const processing = preview.data.document.ingest_status === "processing";
    return (
      <p role="status" className="py-8 text-sm leading-relaxed text-muted-foreground">
        {processing
          ? "This document is still being indexed. Open the original file below, or close and reopen this preview after indexing finishes."
          : "No readable indexed text is available. Open the original file below, or retry indexing from the chart."}
      </p>
    );
  }
  return (
    <article aria-label="Indexed document text" className="divide-y divide-border/60">
      {preview.data.pages.map((page, index) => (
        <section key={`${page.number}:${index}`} className="py-6 first:pt-3">
          <h3 className="mb-4 font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Page {page.number}</h3>
          <div className="whitespace-pre-wrap break-words text-[14px] leading-7 text-foreground [overflow-wrap:anywhere]">{page.text}</div>
        </section>
      ))}
    </article>
  );
}