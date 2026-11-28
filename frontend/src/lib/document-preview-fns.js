import { base44 } from "@/api/base44Client";

function normalizeItems(result) {
  if (Array.isArray(result)) return result;
  return result?.items ?? [];
}

export async function getDocumentPreview({ data }) {
  const document = await base44.entities.Document.get(data.documentId);
  if (!document) throw new Error("Document not found");

  const chunkPage = await base44.entities.DocumentChunk.filter({
    document_id: document.id,
  });

  const chunks = normalizeItems(chunkPage).sort(
    (a, b) => (a.chunk_index ?? 0) - (b.chunk_index ?? 0),
  );

  return {
    document,
    chunks,
    text: chunks.map((c) => c.content_text).join("\n\n"),
  };
}
