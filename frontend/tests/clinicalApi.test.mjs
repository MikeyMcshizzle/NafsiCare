import assert from "node:assert/strict";
import test from "node:test";

import { ApiError, clinicalApi, flagsApi, hoursApi, needsResponse, supervisorApi, toNote, toPatient, waitingSince, wasReopened } from "../src/lib/clinicalApi.js";

function reply(status, body) {
  globalThis.fetch = async (url, options) => {
    reply.last = { url, options };
    return { ok: status < 400, status, json: async () => body };
  };
}

test("ids become strings and notes get the fields the screens read", () => {
  assert.equal(toPatient({ id: 7, created_at: "x" }).id, "7");
  const note = toNote({ id: 3, patient_id: 7, content: "text", created_at: "d" });
  assert.deepEqual([note.id, note.patient_id, note.content_text], ["3", "7", "text"]);
});

test("a successful request sends cookies, not cached, and posts JSON", async () => {
  reply(201, { id: 1, full_name: "A", created_at: "d" });
  await clinicalApi.createPatient({ full_name: "A", date_of_birth: null });
  assert.equal(reply.last.options.credentials, "same-origin");
  assert.equal(reply.last.options.cache, "no-store");
  assert.equal(reply.last.options.body, JSON.stringify({ full_name: "A", date_of_birth: null }));
});

test("a signed-out request says so", async () => {
  reply(401, {});
  await assert.rejects(clinicalApi.listPatients(), (e) => e instanceof ApiError && e.status === 401);
});

test("a server message is shown, and a validation list becomes a plain sentence", async () => {
  reply(403, { detail: "Only the note's author can mark it." });
  await assert.rejects(clinicalApi.markNote(1, 2, {}), /Only the note's author/);
  reply(422, { detail: [{ loc: ["body"], msg: "secret echo" }] });
  await assert.rejects(clinicalApi.createNote(1, {}), (e) => !e.message.includes("secret echo"));
});

test("an unreachable backend gives one clear message", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("network");
  };
  await assert.rejects(clinicalApi.listPatients(), /cannot be reached/);
});

test("ids in the address are encoded", async () => {
  reply(200, []);
  await clinicalApi.listNotes("1/../2");
  assert.ok(reply.last.url.includes("1%2F..%2F2"));
});

test("flag calls go to the flag endpoints", async () => {
  reply(200, []);
  await flagsApi.list();
  assert.equal(reply.last.url, "/api/v1/flags?limit=100");
  reply(200, {});
  await flagsApi.ignore(4, "other", "why");
  assert.equal(reply.last.url, "/api/v1/flags/4/ignore");
  assert.equal(reply.last.options.body, JSON.stringify({ reason: "other", detail: "why" }));
});

test("a flag needs a response only while open or when escalation failed", () => {
  const cases = { open: true, escalation_failed: true, escalated: false, closed: false };
  for (const [status, expected] of Object.entries(cases)) {
    assert.equal(needsResponse({ status }), expected, status);
  }
});

test("waiting restarts when a supervisor reopens", () => {
  const flag = {
    events: [
      { event: "raised", created_at: "2026-12-01T10:00:00Z" },
      { event: "ignored", created_at: "2026-12-01T10:01:00Z" },
      { event: "supervisor_reopened", created_at: "2026-12-01T11:00:00Z" },
    ],
  };
  assert.equal(waitingSince(flag), Date.parse("2026-12-01T11:00:00Z"));
});

test("supervisor decisions and working hours go to their endpoints", async () => {
  reply(200, {});
  await supervisorApi.decide(9, "reopen", "why");
  assert.equal(reply.last.url, "/api/v1/escalations/9/decision");
  assert.equal(reply.last.options.body, JSON.stringify({ decision: "reopen", detail: "why" }));
  await hoursApi.set("16:30");
  assert.equal(reply.last.options.method, "PUT");
  assert.equal(reply.last.options.body, JSON.stringify({ end_time: "16:30" }));
});

test("a reopened flag is recognised from its log", () => {
  assert.equal(wasReopened({ events: [{ event: "raised" }, { event: "ignored" }] }), false);
  assert.equal(wasReopened({ events: [{ event: "raised" }, { event: "supervisor_reopened" }] }), true);
});
