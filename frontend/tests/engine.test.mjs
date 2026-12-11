import assert from "node:assert/strict";
import test from "node:test";
import {
  coverageText, durationText, labelOptions, missingText, notCounted, quoteInNote,
} from "../src/lib/engine.js";

const differential = {
  diagnoses: [{ diagnosis: "x", results: [
    { checklist: { title: "List A" }, criteria: [
      { id: "c1", label: "One", finding_labels: ["a.one", "a.one_b"] },
      { id: "c2", label: "Two", finding_labels: ["a.two"] }] },
    { checklist: { title: "List B" }, criteria: [{ id: "c1", label: "One again", finding_labels: ["a.one"] }] },
  ] }],
};

test("each label is offered once, in checklist order, with its criterion", () => {
  const options = labelOptions(differential);
  assert.deepEqual(options.map((o) => o.label), ["a.one", "a.one_b", "a.two"]);
  assert.equal(options[0].text, "One (List A)");
  assert.deepEqual(labelOptions(null), []);
});

test("a quote must be the note's own words", () => {
  assert.equal(quoteInNote("stopped sleeping", "He stopped sleeping well."), true);
  assert.equal(quoteInNote("slept fine", "He stopped sleeping well."), false);
  assert.equal(quoteInNote("", "anything"), false);
  assert.equal(quoteInNote("café", "a café visit"), true); // same text, different Unicode form
});

test("coverage and duration read plainly", () => {
  assert.equal(
    coverageText({ met: 1, not_met: 0, unknown: 3, conflicting: 0, needed: 3, total: 4 }),
    "1 met · 0 not met · 3 unknown · 0 conflicting. 3 of 4 needed.",
  );
  assert.match(durationText({ status: "unknown", needed_days: 14 }), /Not enough recorded/);
  assert.match(durationText({ status: "short", needed_days: 14, days: 3 }), /not long enough yet/);
  assert.match(durationText({ status: "not_required" }), /No minimum/);
});

test("what to ask next names the criterion", () => {
  const criteria = [{ id: "c1", label: "Low mood" }];
  assert.match(missingText({ kind: "unknown", criterion: "c1" }, criteria), /Nothing is recorded about: Low mood/);
  assert.match(missingText({ kind: "conflict", criterion: "c1" }, criteria), /disagree/);
  assert.match(missingText({ kind: "duration", criterion: null }, criteria), /how long/i);
});

test("a finding that does not count says why", () => {
  const base = { rejected: false, note_marked_wrong: false, subject: "client", timing: "current" };
  assert.equal(notCounted(base), null);
  assert.match(notCounted({ ...base, rejected: true, reject_reason: "Misread" }), /Rejected: Misread/);
  assert.match(notCounted({ ...base, note_marked_wrong: true }), /marked wrong/);
  assert.match(notCounted({ ...base, subject: "other" }), /someone else/);
  assert.match(notCounted({ ...base, timing: "past" }), /past/);
});
