import { test } from "node:test";
import assert from "node:assert/strict";
import { getUomToAutoSelect } from "../src/composables/uom.ts";

test("the only price is selected", () => {
  assert.equal(getUomToAutoSelect([{ from_uom: "Hour" }], ""), "Hour");
  assert.equal(getUomToAutoSelect([{ from_uom: "Hour" }], null), "Hour");
});

test("nothing is selected when the user must choose", () => {
  assert.equal(getUomToAutoSelect([{ from_uom: "Hour" }, { from_uom: "Day" }], ""), null);
  assert.equal(getUomToAutoSelect([], ""), null);
  assert.equal(getUomToAutoSelect(undefined, ""), null);
});

test("the selection of the user is kept", () => {
  assert.equal(getUomToAutoSelect([{ from_uom: "Hour" }], "Day"), null);
});
