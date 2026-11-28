const MAX_PAYLOAD_CHARS = 45000;
const TIMEOUT_MS = 45000;

export class EngineError extends Error {
  constructor(message, code) {
    super(message);
    this.code = code;
  }
}

function isoDate(value, fallback) {
  const date = new Date(value || fallback || Date.now());
  return Number.isNaN(date.getTime()) ? "" : date.toISOString().slice(0, 10);
}

/**
 * Flatten the patient's session notes and indexed document excerpts into one
 * chronological, size-bounded payload, keeping a source index so returned
 * citations can be validated against real records.
 */
export function buildHistoryPayload(patient, notes = [], chunks = []) {
  const items = [
    ...notes.map((note) => ({
      type: "session_note",
      sourceId: note.id,
      date: isoDate(note.session_date, note.created_date),
      label: note.title || "Session note",
      text: String(note.content_text || "").trim(),
    })),
    // Chunks made from a session note repeat the note above, so skip them.
    ...chunks.filter((chunk) => !chunk.note_id).map((chunk) => ({
      type: "document",
      sourceId: chunk.document_id || chunk.id,
      date: isoDate(chunk.chunk_date, chunk.created_date),
      label: `${chunk.source_label || "Document"}${chunk.page ? ` p.${chunk.page}` : ""}`,
      text: String(chunk.content_text || "").trim(),
    })),
  ]
    .filter((item) => item.text && item.sourceId)
    // Newest first, so the size limit leaves out the oldest records.
    .sort((a, b) => String(b.date).localeCompare(String(a.date)));

  const sources = [];
  const seen = new Set();
  const blocks = [];
  let chars = 0;

  for (const item of items) {
    const block = `\n--- SOURCE_ID: ${item.sourceId} | TYPE: ${item.type} | DATE: ${item.date || "undated"} | ${item.label}\n${item.text}\n`;
    if (chars + block.length > MAX_PAYLOAD_CHARS) break;
    blocks.push(block);
    chars += block.length;

    const key = `${item.type}:${item.sourceId}`;
    if (!seen.has(key)) {
      seen.add(key);
      sources.push({ source_id: item.sourceId, source_type: item.type, label: item.label, date: item.date });
    }
  }

  // Restore chronological reading order.
  blocks.reverse();
  const omitted = items.length - blocks.length;

  const header = `PATIENT RECORD FOR DIFFERENTIAL REVIEW\nPatient: ${patient.full_name || "Unknown"}${
    patient.date_of_birth ? `\nDate of birth: ${isoDate(patient.date_of_birth)}` : ""
  }${patient.gender ? `\nGender: ${patient.gender}` : ""}\n\nRECORDS (chronological):`;

  return { payload: header + blocks.join(""), sources, chars, excerptCount: blocks.length, omitted };
}

function extractText(body) {
  if (typeof body === "string") return body;
  const candidatePaths = [
    (value) => value?.outputs?.[0]?.outputs?.[0]?.outputs?.text,
    (value) => value?.outputs?.[0]?.outputs?.[0]?.results?.message?.text,
    (value) => value?.outputs?.[0]?.outputs?.[0]?.results?.text?.text,
    (value) => value?.outputs?.[0]?.outputs?.[0]?.message,
    (value) => value?.result?.text,
    (value) => value?.text,
    (value) => value?.answer,
    (value) => value?.message,
  ];
  for (const read of candidatePaths) {
    const found = read(body);
    if (typeof found === "string" && found.trim()) return found;
  }
  return "";
}

function parseStructured(text) {
  const cleaned = String(text || "")
    .replace(/^\s*```(?:json)?/i, "")
    .replace(/```\s*$/i, "")
    .trim();
  if (!cleaned) return null;

  try {
    return JSON.parse(cleaned);
  } catch {
    const start = cleaned.indexOf("{");
    const end = cleaned.lastIndexOf("}");
    if (start !== -1 && end > start) {
      try {
        return JSON.parse(cleaned.slice(start, end + 1));
      } catch {
        return null;
      }
    }
    return null;
  }
}

const DIAGNOSIS_KEYS = ["diagnosis", "condition", "name", "title", "label"];

function normalizeDifferentials(parsed, sources) {
  const list = Array.isArray(parsed)
    ? parsed
    : parsed?.differentials || parsed?.diagnoses || parsed?.options || parsed?.candidates;

  if (!Array.isArray(list)) return [];

  const sourceIndex = new Map();
  for (const source of sources) {
    sourceIndex.set(`${source.source_type}:${String(source.source_id)}`, source);
    sourceIndex.set(String(source.source_id), source);
  }

  return list
    .map((raw, index) => {
      if (!raw || typeof raw !== "object") return null;
      const diagnosis = DIAGNOSIS_KEYS.map((key) => raw[key]).find(
        (value) => typeof value === "string" && value.trim(),
      );
      if (!diagnosis) return null;

      const evidence = (Array.isArray(raw.evidence) ? raw.evidence : [])
        .map((item) => {
          if (!item || typeof item !== "object") return null;
          const id = String(item.source_id ?? item.sourceId ?? item.id ?? "");
          const source = sourceIndex.get(id) || sourceIndex.get(`${item.source_type ?? item.type}:${id}`);
          if (!source) return null;
          return {
            source_type: source.source_type,
            source_id: source.source_id,
            label: source.label,
            date: source.date,
            quote: String(item.quote ?? item.excerpt ?? "").slice(0, 500),
          };
        })
        .filter(Boolean)
        .slice(0, 8);

      const citations = (Array.isArray(raw.citations) ? raw.citations : Array.isArray(raw.references) ? raw.references : [])
        .map((citation) =>
          typeof citation === "string"
            ? { label: citation, url: /^https?:\/\//i.test(citation) ? citation : "" }
            : {
                label: String(citation?.label ?? citation?.title ?? citation?.url ?? "").slice(0, 200),
                url: /^https?:\/\//i.test(citation?.url ?? "") ? citation.url : "",
              },
        )
        .filter((citation) => citation.label)
        .slice(0, 5);

      const confidence = Number(raw.confidence ?? raw.probability);
      const rank = Number(raw.rank) || index + 1;

      return {
        rank,
        diagnosis: String(diagnosis).trim().slice(0, 240),
        icd10: String(raw.icd10 ?? raw.icd_10 ?? raw.code ?? "").slice(0, 24),
        confidence: Number.isFinite(confidence) ? Math.max(0, Math.min(100, Math.round(confidence))) : null,
        rationale: String(raw.rationale ?? raw.reasoning ?? raw.summary ?? "").slice(0, 2400),
        research: String(raw.research ?? raw.evidence_summary ?? raw.literature ?? "").slice(0, 3000),
        citations,
        evidence,
      };
    })
    .filter(Boolean)
    .sort((a, b) => a.rank - b.rank)
    .slice(0, 8);
}

/** POST the payload to the configured Langflow runner and normalise its JSON answer. */
export async function callLangflow({ payload, sources }) {
  const endpoint = import.meta.env.VITE_LANGFLOW_ENDPOINT;
  const apiKey = import.meta.env.VITE_LANGFLOW_API_KEY;

  if (!endpoint) {
    throw new EngineError(
      "The Langflow pipeline is not connected yet. Add VITE_LANGFLOW_ENDPOINT to your .env file, then run the engine again.",
      "not_configured",
    );
  }

  const prompt = `${payload}

INSTRUCTIONS
Produce a psychiatric differential diagnosis review grounded only in the records above.
Return JSON only, in this shape:
{"differentials":[{"rank":1,"diagnosis":"...","icd10":"...","confidence":0-100,"rationale":"...","research":"...","citations":[{"label":"...","url":"https://..."}],"evidence":[{"source_id":"<SOURCE_ID from the records>","source_type":"session_note|document","quote":"verbatim excerpt"}]}]}
Give at least three differentials, ordered most likely first. Only cite SOURCE_ID values that appear in the records. Never invent records, dates or citations.`;

  const headers = { "Content-Type": "application/json" };
  if (apiKey) headers["x-api-key"] = apiKey;

  let response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers,
      body: JSON.stringify({
        input_value: prompt,
        output_type: "chat",
        input_type: "chat",
        session_id: `nafsi-${Date.now()}`,
      }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (error) {
    if (error?.name === "TimeoutError" || error?.name === "AbortError") {
      throw new EngineError("The pipeline did not answer in time. Try again, or narrow the chart first.", "timeout");
    }
    throw new EngineError("The pipeline endpoint could not be reached.", "unreachable");
  }

  const raw = await response.text();
  if (!response.ok) {
    throw new EngineError(
      `The pipeline rejected the request (${response.status}). ${raw.slice(0, 160)}`,
      "upstream",
    );
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    const dataLines = raw
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trim())
      .filter((line) => line && line !== "[DONE]");
    body = dataLines.length ? (parseStructured(dataLines[dataLines.length - 1]) ?? dataLines.join("\n")) : raw;
  }

  const text = extractText(body);
  const parsed = parseStructured(text);
  if (!parsed) {
    throw new EngineError("The pipeline reply was not valid structured output, so nothing was saved.", "malformed");
  }

  const differentials = normalizeDifferentials(parsed, sources);
  if (differentials.length < 3) {
    throw new EngineError(
      "The pipeline returned fewer than three usable differentials, so nothing was saved. Run it again.",
      "incomplete",
    );
  }

  return { differentials };
}
