/**
 * Deterministic text splitting for the Nafsi ingestion pipeline.
 * Runs server-side only.
 */

const SECTION_RULES = [
  [/hist(ory|orical)|background|presenting complaint|chief complaint|referral reason/i, "history"],
  [/medication|medications|prescription|pharmac|drug|dosage|titrat/i, "medication"],
  [/assessment|impression|diagnos|formulation|mental state|mse/i, "assessment"],
  [/plan|management|follow.?up|recommendation|next steps/i, "plan"],
  [/progress note|session note|session summary|therapy note/i, "progress_note"],
  [/lab|labs|bloods|investigation|panel|toxicology|results?/i, "lab"],
  [/imaging|mri|\bct\b|scan|x-ray|ultrasound/i, "imaging"],
  [/letter|correspondence|referral|discharge summary/i, "correspondence"],
];

const PAGE_MARKER = /(?:^|\n)\s*(?:\[\[\s*page\s*(\d+)\s*\]\]|[-=]{2,}\s*page\s*(\d+)\s*[-=]{2,}|page\s+(\d+)\s*(?:of\s+\d+)?\s*:?\s*\n)/gi;

function detectSection(text) {
  const head = text.slice(0, 220);
  for (const [pattern, type] of SECTION_RULES) {
    if (pattern.test(head)) return type;
  }
  return "other";
}

function normalize(raw) {
  return String(raw ?? "")
    .replace(/\r\n?/g, "\n")
    .replace(/\u000c/g, "\n\n")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

/** Split into [{page, text}] using recognised page markers, defaulting to page 1. */
function splitPages(text) {
  const pages = [];
  let lastIndex = 0;
  let currentPage = 1;
  let match;
  PAGE_MARKER.lastIndex = 0;

  while ((match = PAGE_MARKER.exec(text)) !== null) {
    const body = text.slice(lastIndex, match.index).trim();
    if (body) pages.push({ page: currentPage, text: body });
    const parsed = Number(match[1] || match[2] || match[3]);
    currentPage = Number.isFinite(parsed) && parsed > 0 ? parsed : currentPage + 1;
    lastIndex = match.index + match[0].length;
  }
  const tail = text.slice(lastIndex).trim();
  if (tail) pages.push({ page: currentPage, text: tail });
  return pages.length ? pages : [{ page: 1, text }];
}

/**
 * Turn raw document text into ordered chunks of roughly `maxChars`,
 * carrying a little overlap so an answer never falls between two chunks.
 */
export function chunkText(raw, { maxChars = 1400, overlap = 160, maxChunks = 300 } = {}) {
  const cleaned = normalize(raw);
  if (!cleaned) return [];

  const chunks = [];
  let index = 0;

  for (const { page, text } of splitPages(cleaned)) {
    const paragraphs = text.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean);
    let buffer = "";
    // True while the buffer holds text that is not in any chunk yet.
    let unsaved = false;

    const flush = () => {
      const content = buffer.trim();
      if (!content) return;
      unsaved = false;
      chunks.push({
        chunk_index: index,
        content_text: content.slice(0, 4000),
        section_type: detectSection(content),
        page,
      });
      index += 1;
      // keep a tail of the previous chunk as overlap for the next one
      buffer = overlap > 0 ? content.slice(-overlap) : "";
    };

    for (const paragraph of paragraphs.length ? paragraphs : [text]) {
      // A short line that reads like a section heading starts a fresh chunk,
      // so one excerpt never mixes an assessment with a follow-up plan.
      const looksLikeHeading =
        paragraph.length < 90 && SECTION_RULES.some(([pattern]) => pattern.test(paragraph));
      if (looksLikeHeading && buffer.trim().length > overlap) flush();

      if (paragraph.length > maxChars) {
        for (let i = 0; i < paragraph.length; i += maxChars - overlap) {
          const slice = paragraph.slice(i, i + maxChars);
          buffer = buffer ? `${buffer}\n\n${slice}` : slice;
          unsaved = true;
          if (buffer.length >= maxChars) flush();
          if (index >= maxChunks) return chunks;
        }
        continue;
      }
      buffer = buffer ? `${buffer}\n\n${paragraph}` : paragraph;
      unsaved = true;
      if (buffer.length >= maxChars) flush();
      if (index >= maxChunks) return chunks;
    }
    // Keep all remaining text, however short: a brief note can carry urgent risk.
    if (unsaved) flush();
  }

  return chunks.slice(0, maxChunks);
}

/** Simple lexical scoring so the most relevant chunks fit the model's context. */
export function rankChunks(chunks, question, limit = 60) {
  const terms = String(question ?? "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((t) => t.length > 3);

  const scored = chunks.map((chunk) => {
    const haystack = String(chunk.content_text ?? "").toLowerCase();
    let score = 0;
    for (const term of terms) if (haystack.includes(term)) score += 2;
    if (chunk.section_type && terms.some((t) => t.startsWith(chunk.section_type.slice(0, 5)))) score += 1;
    return { chunk, score };
  });

  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, limit).map((entry) => entry.chunk);
}