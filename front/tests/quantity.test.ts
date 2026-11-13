import { test } from "node:test";
import assert from "node:assert/strict";
import { parseQuantity } from "../src/composables/quantity.ts";

test("parseQuantity reads whole numbers", () => {
  assert.equal(parseQuantity("50"), 50);
  assert.equal(parseQuantity(" 7 "), 7);
  assert.equal(parseQuantity(12), 12);
  assert.equal(parseQuantity("0"), 0);
  assert.equal(parseQuantity("3,0"), 3);
});

test("parseQuantity rejects invalid quantities", () => {
  for (const value of ["", "  ", "-2", "1.5", "2,5", "abc", "1e3", null, undefined]) {
    assert.equal(parseQuantity(value), null, String(value));
  }
});
