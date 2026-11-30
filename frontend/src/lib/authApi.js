// Calls to our backend. The session lives in an HttpOnly cookie that scripts cannot read.
const BASE = "/api/v1/auth";
const UNREACHABLE = "The sign-in service cannot be reached. Check that the backend is running.";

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
    throw new Error(UNREACHABLE);
  }
  return response;
}

async function failure(response) {
  const body = await response.json().catch(() => null);
  return new Error(typeof body?.detail === "string" ? body.detail : UNREACHABLE);
}

export const authApi = {
  // The signed-in user, or null when signed out.
  async me() {
    const response = await request("/me");
    if (response.status === 401) return null;
    if (!response.ok) throw await failure(response);
    return response.json();
  },
  async login(email, password) {
    const response = await request("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) throw await failure(response);
    return response.json();
  },
  // Tells the server the clinician is active, which delays the idle sign-out.
  async activity() {
    const response = await request("/activity", { method: "POST" });
    if (!response.ok && response.status !== 401) throw await failure(response);
  },
  async logout() {
    const response = await request("/logout", { method: "POST" });
    if (!response.ok) throw await failure(response);
  },
};
