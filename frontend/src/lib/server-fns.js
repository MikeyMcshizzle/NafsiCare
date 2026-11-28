import { base44 } from "@/api/base44Client";
import { chunkText, rankChunks } from "@/lib/chunking.server";
import { buildHistoryPayload, callLangflow } from "@/lib/nafsi.server";

const MAX_CONTEXT_CHARS = 42000;
const LOCAL_USER_ID = "local-dev-user";

const EXTRACTION_PROMPT = `You are a clinical document transcription engine.
Transcribe ALL readable text from the attached document exactly as written — do not summarise, interpret, reorder, correct or omit anything.

Rules:
- Output plain text only, no commentary, no introduction, no markdown fences.
- Start each new page with a line in the exact form: [[page N]]
- Preserve headings and section titles on their own lines.
- Preserve dates, medication names, dosages, scores and numbers character for character.
- For tables, write each row on its own line with columns separated by " | ".
- If the document has no readable text, return an empty response.`;

const ANSWER_SCHEMA = {
  type: "object",
  properties: {
    answer: {
      type: "string",
      description:
        "A clear clinical summary answering the question, grounded only in the supplied records. 2-6 short paragraphs.",
    },
    timeline: {
      type: "array",
      description: "Chronological key events drawn from the records, oldest first.",
      items: {
        type: "object",
        properties: {
          date: { type: "string", description: "ISO date (YYYY-MM-DD) or best available date string." },
          event: { type: "string", description: "One sentence describing what happened." },
          source: { type: "string", description: "Document or note title the event came from." },
        },
        required: ["date", "event"],
      },
    },
    coverage: {
      type: "string",
      description: "One sentence on which records the answer draws from, and any evident gap in the record.",
    },
  },
  required: ["answer", "timeline"],
};

function toIsoDate(value) {
  const date = new Date(value ?? Date.now());
  if (Number.isNaN(date.getTime())) return new Date().toISOString().slice(0, 10);
  return date.toISOString().slice(0, 10);
}

function normalizeItems(result) {
  if (Array.isArray(result)) return result;
  return result?.items ?? [];
}

/**
 * Extract text from an uploaded file, split it into ordered chunks and store them.
 */
export async function ingestDocument({ data }) {
  const document = await base44.entities.Document.get(data.documentId);
  if (!document) throw new Error("Document not found");

  await base44.entities.Document.update(document.id, {
    ingest_status: "processing",
    ingest_error: "",
  });

  try {
    const fileUrl = document.file_url || document.file_uri;
    if (!fileUrl) throw new Error("This document has no file attached.");

    const raw = await base44.integrations.Core.InvokeLLM({
      prompt: EXTRACTION_PROMPT,
      file_urls: [fileUrl],
    });

    const text = typeof raw === "string" ? raw : raw?.result || "";
    if (!text.trim()) {
      throw new Error("No readable text was found in this file. Try a text-based PDF or a DOCX export.");
    }

    const chunks = chunkText(text);
    if (!chunks.length) throw new Error("The document produced no usable text chunks.");

    await base44.entities.DocumentChunk.deleteMany({ document_id: document.id });

    const recordDate = toIsoDate(document.document_date || document.created_date);
    await base44.entities.DocumentChunk.bulkCreate(
      chunks.map((chunk) => ({
        owner_id: document.created_by_id || LOCAL_USER_ID,
        patient_id: document.patient_id,
        document_id: document.id,
        source: "document",
        source_label: document.title || document.file_name || "Document",
        chunk_index: chunk.chunk_index,
        content_text: chunk.content_text,
        section_type: chunk.section_type,
        page: chunk.page,
        chunk_date: recordDate,
      })),
    );

    await base44.entities.Document.update(document.id, {
      ingest_status: "ingested",
      ingest_error: "",
      chunk_count: chunks.length,
    });

    return { ok: true, chunkCount: chunks.length };
  } catch (error) {
    const message = error?.message || "Ingestion failed.";
    await base44.entities.Document.update(document.id, {
      ingest_status: "failed",
      ingest_error: message.slice(0, 500),
      chunk_count: 0,
    });
    return { ok: false, error: message };
  }
}

/** Chunk a written session note so it becomes searchable with the rest of the history. */
export async function ingestSessionNote({ data }) {
  const note = await base44.entities.SessionNote.get(data.noteId);
  if (!note) throw new Error("Session note not found");

  const chunks = chunkText(note.content_text || "", { maxChars: 1200 });
  await base44.entities.DocumentChunk.deleteMany({ note_id: note.id });

  if (chunks.length) {
    const recordDate = toIsoDate(note.session_date || note.created_date);
    await base44.entities.DocumentChunk.bulkCreate(
      chunks.map((chunk) => ({
        owner_id: note.created_by_id || LOCAL_USER_ID,
        patient_id: note.patient_id,
        note_id: note.id,
        source: "session_note",
        source_label: note.title || "Session note",
        chunk_index: chunk.chunk_index,
        content_text: chunk.content_text,
        section_type: "progress_note",
        page: 1,
        chunk_date: recordDate,
      })),
    );
  }

  await base44.entities.SessionNote.update(note.id, { ingest_status: "ingested" });
  return { ok: true, chunkCount: chunks.length };
}

/** Answer a natural-language question against one patient's indexed history. */
export async function queryPatientHistory({ data }) {
  const patient = await base44.entities.Patient.get(data.patientId);
  if (!patient) throw new Error("Patient not found");

  const page = await base44.entities.DocumentChunk.filter({ patient_id: patient.id });
  const chunks = normalizeItems(page);

  if (!chunks.length) {
    const message =
      "No indexed history for this subject yet. Upload a document or add a session note, then ask again.";
    await base44.entities.QueryLog.create({
      owner_id: LOCAL_USER_ID,
      user_id: LOCAL_USER_ID,
      patient_id: patient.id,
      query_text: data.question,
      result_summary: message,
      timestamp: new Date().toISOString(),
      chunks_used: 0,
    });
    return { answer: message, timeline: [], coverage: "", chunksUsed: 0, empty: true };
  }

  const selected = rankChunks(chunks, data.question, 80);
  let context_used = "";
  let used = 0;
  for (const chunk of selected) {
    const block = `--- ${chunk.chunk_date || "undated"} | ${chunk.source_label || "record"} | ${chunk.section_type || "other"}${
      chunk.page ? ` | p.${chunk.page}` : ""
    }\n${chunk.content_text}\n`;
    if (context_used.length + block.length > MAX_CONTEXT_CHARS) break;
    context_used += block;
    used += 1;
  }

  const prompt = `You are a psychiatric clinical assistant producing a patient history briefing for a clinician.

PATIENT: ${patient.full_name || "Unknown"}${patient.date_of_birth ? `, born ${patient.date_of_birth}` : ""}${
    patient.mrn ? `, MRN ${patient.mrn}` : ""
  }

CLINICIAN QUESTION: ${data.question}

PATIENT RECORDS (each block is one excerpt: date | source | section | page):
${context_used}

Instructions:
- Answer ONLY from the records above. Never invent dates, medications, diagnoses or events.
- If the records do not contain the answer, say so plainly in the answer and explain what is missing.
- Be concise, clinical and factual. Use plain sentences, no markdown headings.
- Build the timeline from dated events found in the records, oldest first. Leave it empty if the records hold no dated events.`;

  const result = await base44.integrations.Core.InvokeLLM({
    prompt,
    response_json_schema: ANSWER_SCHEMA,
  });

  const answer =
    String(result?.answer ?? result?.result ?? "").trim() || "The records did not return an answer.";
  const timeline = Array.isArray(result?.timeline)
    ? result.timeline
        .filter((item) => item && item.event)
        .slice(0, 40)
        .map((item) => ({
          date: String(item.date ?? "").slice(0, 40),
          event: String(item.event ?? "").slice(0, 1000),
          source: String(item.source ?? "").slice(0, 200),
        }))
    : [];

  await base44.entities.QueryLog.create({
    owner_id: LOCAL_USER_ID,
    user_id: LOCAL_USER_ID,
    patient_id: patient.id,
    query_text: data.question,
    result_summary: answer.slice(0, 4000),
    timestamp: new Date().toISOString(),
    chunks_used: used,
  });

  return {
    answer,
    timeline,
    coverage: String(result?.coverage ?? ""),
    chunksUsed: used,
    empty: false,
  };
}

/** Remove a document together with every chunk it contributed. */
export async function deleteDocument({ data }) {
  const document = await base44.entities.Document.get(data.documentId);
  if (!document) throw new Error("Document not found");

  await base44.entities.DocumentChunk.deleteMany({ document_id: document.id });
  await base44.entities.Document.delete(document.id);
  return { ok: true };
}

/** Remove a session note together with its chunks. */
export async function deleteSessionNote({ data }) {
  const note = await base44.entities.SessionNote.get(data.noteId);
  if (!note) throw new Error("Session note not found");

  await base44.entities.DocumentChunk.deleteMany({ note_id: note.id });
  await base44.entities.SessionNote.delete(note.id);
  return { ok: true };
}

/**
 * Run the Nafsi Engine differential pipeline over one patient's whole chart.
 */
export async function runNafsiEngine({ data }) {
  const patient = await base44.entities.Patient.get(data.patientId);
  if (!patient) throw new Error("Patient not found");

  const [notesPage, chunkPage] = await Promise.all([
    base44.entities.SessionNote.filter({ patient_id: patient.id }),
    base44.entities.DocumentChunk.filter({ patient_id: patient.id }),
  ]);

  const bundle = buildHistoryPayload(
    patient,
    normalizeItems(notesPage),
    normalizeItems(chunkPage),
  );
    if (!bundle.sources.length) {
    return {
      ok: false,
      code: bundle.omitted ? "too_large" : "empty",
      error: bundle.omitted
        ? "The newest record is too large for the engine to read, so nothing was analysed."
        : "This chart has no indexed notes or documents yet. Upload a record or add a session note first.",
    };
  }

  let result;
  try {
    result = await callLangflow({ payload: bundle.payload, sources: bundle.sources });
  } catch (error) {
    return {
      ok: false,
      code: error?.code || "failed",
      error: error?.message || "The engine could not complete.",
    };
  }

  const review = await base44.entities.DiagnosisReview.create({
    patient_id: patient.id,
    owner_id: LOCAL_USER_ID,
    status: "draft",
    differentials_json: JSON.stringify(result.differentials),
    sources_json: JSON.stringify(bundle.sources),
    chunks_used: bundle.excerptCount,
    omitted_count: bundle.omitted,
    payload_chars: bundle.chars,
  });

  return { ok: true, review: { ...review, differentials: result.differentials } };
}
