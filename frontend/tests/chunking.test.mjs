import assert from "node:assert/strict";
import { test } from "node:test";
import { chunkText } from "../src/lib/chunking.server.js";

const joined = (chunks) => chunks.map((chunk) => chunk.content_text).join("\n");

test("a very short note is still searchable", () => {
  for (const note of ["Wants to die.", "Patient says she wants to die", "x".repeat(160)]) {
    const chunks = chunkText(note, { maxChars: 1200 });
    assert.equal(chunks.length, 1);
    assert.equal(chunks[0].content_text, note);
  }
});

test("empty text makes no chunk", () => {
  assert.deepEqual(chunkText("  \n "), []);
});

test("a short last page is kept", () => {
  const chunks = chunkText(`${"First page. ".repeat(40)}\n[[page 2]]\nRisk noted today.`);
  assert.ok(chunks.some((chunk) => chunk.page === 2 && chunk.content_text === "Risk noted today."));
});

test("a short ending after a full chunk is kept", () => {
  const text = `${"a".repeat(1200)}\n\nWants to die.`;
  assert.ok(joined(chunkText(text, { maxChars: 1200 })).includes("Wants to die."));
});

test("leftover overlap alone does not become an extra chunk", () => {
  assert.equal(chunkText("b".repeat(1200), { maxChars: 1200 }).length, 1);
});
