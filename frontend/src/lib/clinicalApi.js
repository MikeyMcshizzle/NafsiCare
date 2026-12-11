// Calls to the backend for patients and session notes. Only the signed-in clinician's own
// records come back. The session lives in an HttpOnly cookie that scripts cannot read.
const BASE = "/api/v1";
const UNREACHABLE = "The records service cannot be reached. Check that the backend is running.";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function request(path, options = {}) {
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
    return (await request("/patients?limit=100")).map(toPatient);
  },
  async getPatient(id) {
    return toPatient(await request(`/patients/${encodeURIComponent(id)}`));
  },
  async createPatient({ full_name, date_of_birth }) {
    return toPatient(await request("/patients", send("POST", { full_name, date_of_birth })));
  },
  async listNotes(patientId) {
    return (await request(`/patients/${encodeURIComponent(patientId)}/notes?limit=100`)).map(toNote);
  },
  async createNote(patientId, { session_date, title, content }) {
    const path = `/patients/${encodeURIComponent(patientId)}/notes`;
    return toNote(await request(path, send("POST", { session_date, title, content })));
  },
  async markNote(patientId, noteId, { reason, explanation }) {
    const path = `/patients/${encodeURIComponent(patientId)}/notes/${encodeURIComponent(noteId)}/mark`;
    return toNote(await request(path, send("POST", { reason, explanation })));
  },
};

export const flagsApi = {
  // Polled on a timer. The server does not count these as activity.
  list: () => request("/flags?limit=100"),
  acknowledge: (id, action) =>
    request(`/flags/${encodeURIComponent(id)}/acknowledge`, send("POST", { action })),
  ignore: (id, reason, detail) =>
    request(`/flags/${encodeURIComponent(id)}/ignore`, send("POST", { reason, detail })),
};

export const supervisorApi = {
  list: () => request("/escalations?limit=100"),
  decide: (id, decision, detail) =>
    request(`/escalations/${encodeURIComponent(id)}/decision`, send("POST", { decision, detail })),
};

export const hoursApi = {
  get: () => request("/working-hours"),
  set: (end_time) => request("/working-hours", send("PUT", { end_time })),
};

// A flag is waiting for the clinician unless it has been closed or has gone to a supervisor.
export const needsResponse = (flag) => flag.status === "open" || flag.status === "escalation_failed";

// After a supervisor reopens a flag, the clinician must act on it rather than ignore it.
export const wasReopened = (flag) => flag.events.some((e) => e.event === "supervisor_reopened");

// When the flag started waiting: raised, or reopened by a supervisor.
export function waitingSince(flag) {
  const starts = flag.events.filter((e) => e.event === "raised" || e.event === "supervisor_reopened");
  return starts.length ? new Date(starts[starts.length - 1].created_at).getTime() : null;
}

// The clinician's own diary. Times go in with an offset (+03:00) and come back in UTC.
export const diaryApi = {
  list: ({ start, end, patientId, limit = 200 }) => {
    const patient = patientId ? `&patient_id=${encodeURIComponent(patientId)}` : "";
    const range = `start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`;
    return request(`/appointments?${range}${patient}&limit=${limit}`);
  },
  book: (body) => request("/appointments", send("POST", body)),
  change: (id, body) => request(`/appointments/${encodeURIComponent(id)}/events`, send("POST", body)),
  history: (id) => request(`/appointments/${encodeURIComponent(id)}/history`),
};

// Findings and the checklist differential. Everything is the signed-in clinician's own.
export const engineApi = {
  differential: (patientId) => request(`/patients/${encodeURIComponent(patientId)}/differential`),
  // The server returns at most 100 at a time, so read on until a short page comes back.
  async findings(patientId) {
    const all = [];
    for (let offset = 0; offset < 5000; offset += 100) {
      const page = await request(`/patients/${encodeURIComponent(patientId)}/findings?limit=100&offset=${offset}`);
      all.push(...page);
      if (page.length < 100) break;
    }
    return all;
  },
  addFinding: (patientId, noteId, body) =>
    request(`/patients/${encodeURIComponent(patientId)}/notes/${encodeURIComponent(noteId)}/findings`, send("POST", body)),
  rejectFinding: (patientId, findingId, reason) =>
    request(`/patients/${encodeURIComponent(patientId)}/findings/${encodeURIComponent(findingId)}/reject`, send("POST", { reason })),
};
