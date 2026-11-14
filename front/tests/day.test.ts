import { test } from "node:test";
import assert from "node:assert/strict";
import { isPeriodOnDay, isSameDay } from "../src/composables/day.ts";

const DAY = new Date(2026, 1, 3, 9, 30);

test("isSameDay compares the calendar day only", () => {
  assert.ok(isSameDay(new Date(2026, 1, 3, 0, 0), DAY));
  assert.ok(isSameDay(new Date(2026, 1, 3, 23, 59), DAY));
  assert.ok(!isSameDay(new Date(2026, 1, 4, 0, 0), DAY));
  assert.ok(!isSameDay(new Date(2025, 1, 3, 9, 30), DAY));
});

test("a period is on the day when it starts and ends on it", () => {
  assert.ok(isPeriodOnDay(new Date(2026, 1, 3, 14), new Date(2026, 1, 3, 15), DAY));
  assert.ok(!isPeriodOnDay(new Date(2026, 1, 3, 14), new Date(2026, 1, 4, 10), DAY));
  assert.ok(!isPeriodOnDay(new Date(2026, 1, 2, 14), new Date(2026, 1, 3, 10), DAY));
  assert.ok(!isPeriodOnDay(new Date("invalid"), new Date(2026, 1, 3, 10), DAY));
});
