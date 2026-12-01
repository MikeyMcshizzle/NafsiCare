// Calls to the backend for patients and session notes. Only the signed-in clinician's own
// records come back. The session lives in an HttpOnly cookie that scripts cannot read.
const BASE = "/api/v1/patients";
const UNREACHABLE = "The records service cannot be reached. Check that the backend is running.";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(BASE + path, {
      credentials: "same-origin",
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
      ...options,
    });
  } catch {
    throw new ApiError(UNREACHABLE, 0);
  }
  if (response.ok) return response.json();
  if (response.status === 401) throw new ApiError("Your session has ended. Sign in again.", 401);
  const body = await response.json().catch(() => null);
  // A validation error comes back as a list; show a plain sentence instead.
  const detail =
    typeof body?.detail === "string" ? body.detail : "The server did not accept this request.";
  throw new ApiError(detail, response.status);
}

const send = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// The screens expect string ids and a created_date.
export const toPatient = (patient) => ({
  ...patient,
  id: String(patient.id),
  created_date: patient.created_at,
});

export const toNote = (note) => ({
  ...note,
  id: String(note.id),
  patient_id: String(note.patient_id),
  content_text: note.content,
  created_date: note.created_at,
});

export const clinicalApi = {
  async listPatients() {
    return (await request("?limit=100")).map(toPatient);
  },
  async getPatient(id) {
    return toPatient(await request(`/${encodeURIComponent(id)}`));
  },
  async createPatient({ full_name, date_of_birth }) {
    return toPatient(await request("", send("POST", { full_name, date_of_birth })));
  },
  async listNotes(patientId) {
    return (await request(`/${encodeURIComponent(patientId)}/notes?limit=100`)).map(toNote);
  },
  async createNote(patientId, { session_date, title, content }) {
    const path = `/${encodeURIComponent(patientId)}/notes`;
    return toNote(await request(path, send("POST", { session_date, title, content })));
  },
  async markNote(patientId, noteId, { reason, explanation }) {
    const path = `/${encodeURIComponent(patientId)}/notes/${encodeURIComponent(noteId)}/mark`;
    return toNote(await request(path, send("POST", { reason, explanation })));
  },
};
