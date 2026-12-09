import assert from "node:assert/strict";
import test from "node:test";
import {
  addDays, bounds, clock, dayLabel, dayOf, instant, minutesBetween, range, weekDays, weekStart,
} from "../src/lib/time.js";

test("a Nairobi date and time make an instant with the +03:00 offset", () => {
  assert.equal(instant("2026-12-03", "09:00"), "2026-12-03T09:00:00+03:00");
  assert.equal(new Date(instant("2026-12-03", "09:00")).toISOString(), "2026-12-03T06:00:00.000Z");
});

test("the day is read in Nairobi, not UTC", () => {
  assert.equal(dayOf("2026-12-02T21:30:00Z"), "2026-12-03"); // 00:30 in Nairobi
  assert.equal(dayOf("2026-12-02T20:59:00Z"), "2026-12-02");
  assert.equal(dayOf("not a date"), "");
});

test("times are shown in Nairobi", () => {
  assert.equal(clock("2026-12-03T06:00:00Z"), "09:00");
  assert.equal(clock("2026-12-03T21:05:00Z"), "00:05");
  assert.equal(range("2026-12-03T06:00:00Z", "2026-12-03T06:45:00Z"), "09:00–09:45");
  assert.equal(minutesBetween("2026-12-03T06:00:00Z", "2026-12-03T06:45:00Z"), 45);
});

test("day arithmetic crosses months and years", () => {
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2026-03-01", -1), "2026-02-28");
  assert.equal(addDays("2028-02-28", 1), "2028-02-29");
});

test("weeks start on Monday", () => {
  assert.equal(weekStart("2026-12-03"), "2026-11-30"); // a Thursday
  assert.equal(weekStart("2026-11-30"), "2026-11-30");
  assert.equal(weekStart("2026-12-06"), "2026-11-30"); // the Sunday belongs to that week
  assert.deepEqual(weekDays("2026-12-03"), [
    "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06",
  ]);
});

test("a day's bounds and its label", () => {
  assert.deepEqual(bounds("2026-12-03"), {
    start: "2026-12-03T00:00:00+03:00",
    end: "2026-12-04T00:00:00+03:00",
  });
  assert.equal(bounds("2026-11-30", 7).end, "2026-12-07T00:00:00+03:00");
  assert.equal(dayLabel("2026-12-03"), "Thu 3 Dec");
});
