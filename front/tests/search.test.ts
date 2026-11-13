import { test } from "node:test";
import assert from "node:assert/strict";
import { filterBySearch, normalizeSearchText } from "../src/composables/search.ts";

const RESOURCES = [
  { web_item_name: "La petite fabrique", item_group: "Événementiel", item_code: "ROOM-1" },
  { web_item_name: "Magic Room", item_group: "Réunion", item_code: "ROOM-2" },
  { web_item_name: null, item_name: "Cabine 3", item_group: "Cabines", item_code: "CAB-3" },
];
const FIELDS = ["web_item_name", "item_name", "item_code", "item_group"] as const;

test("normalizeSearchText removes accents and case", () => {
  assert.equal(normalizeSearchText("  Événementiel "), "evenementiel");
  assert.equal(normalizeSearchText(null), "");
});

test("an empty query keeps every item", () => {
  assert.equal(filterBySearch(RESOURCES, "  ", [...FIELDS]).length, 3);
  assert.deepEqual(filterBySearch(undefined, "room", [...FIELDS]), []);
});

test("the query matches any field, without accents", () => {
  const names = (q: string) => filterBySearch(RESOURCES, q, [...FIELDS]).map((r) => r.item_code);
  assert.deepEqual(names("evenement"), ["ROOM-1"]);
  assert.deepEqual(names("room"), ["ROOM-1", "ROOM-2"]);
  assert.deepEqual(names("cabine"), ["CAB-3"]);
});

test("every word of the query must match", () => {
  const names = (q: string) => filterBySearch(RESOURCES, q, [...FIELDS]).map((r) => r.item_code);
  assert.deepEqual(names("petite room"), ["ROOM-1"]);
  assert.deepEqual(names("magic cabine"), []);
});
