function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

/** Short "14 May" label — the year is carried by the group heading. */
export function dayMonth(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-GB", { day: "2-digit", month: "short", timeZone: "UTC" });
}

function documentEntry(document) {
  return {
    key: `document-${document.id}`,
    kind: "document",
    date: document.document_date || document.created_date || "",
    title: document.title || document.file_name || "Untitled document",
    meta: [
      (document.doc_type || "file").toUpperCase(),
      document.chunk_count ? plural(document.chunk_count, "excerpt") : null,
    ]
      .filter(Boolean)
      .join(" · "),
    body: "",
    status: document.ingest_status,
    error: document.ingest_status === "failed" ? document.ingest_error : "",
  };
}

function noteEntry(note) {
  return {
    key: `note-${note.id}`,
    kind: "note",
    date: note.session_date || note.created_date || "",
    title: note.title || "Session note",
    meta: "Session note",
    body: note.content_text || "",
    status: note.ingest_status,
    error: note.ingest_status === "failed" ? "This note could not be indexed." : "",
  };
}

/** Merge documents and session notes into one newest-first history, grouped by year. */
export function buildTimeline(documents = [], notes = []) {
  const entries = [...documents.map(documentEntry), ...notes.map(noteEntry)]
    .filter((entry) => entry.date)
    .sort((a, b) => String(b.date).localeCompare(String(a.date)));

  const groups = [];
  for (const entry of entries) {
    const year = String(entry.date).slice(0, 4);
    const current = groups[groups.length - 1];
    if (current && current.year === year) current.entries.push(entry);
    else groups.push({ year, entries: [entry] });
  }

  return { entries, groups };
}