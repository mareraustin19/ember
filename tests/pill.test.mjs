// Where the hover pill goes near the screen edges (app/src/pill.js).
// Run: node --test tests/pill.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

// pill.js is a plain browser script: run it the way the pet window does.
const context = { module: { exports: {} } };
vm.runInNewContext(readFileSync(new URL("../app/src/pill.js", import.meta.url), "utf8"), context);
const { placePill, PILL } = context.module.exports;

// A 120 px pet in its 220 x 218 window, like geometry.rs makes it, and the pill.
const win = { w: 220, h: 218 };
const pet = { x: 58, y: 40, w: 104, h: 124 };
const bar = { w: 70, h: 36 };
// The work area far around the window: nothing near.
const open = { left: -1000, top: -1000, right: 1000, bottom: 1000 };

// Plain objects of this context, so deepEqual compares values only.
function place(over) {
  return JSON.parse(JSON.stringify(placePill({ win, pet, bar, edges: open, ...over })));
}

test("in the open the pill sits under the pet, centred", () => {
  const p = place();
  assert.equal(p.above, false);
  assert.equal(p.top, pet.y + pet.h + PILL.gap);
  assert.equal(p.x, (win.w - bar.w) / 2);
  // Its hit rect starts at the pet, so the cursor can cross the gap.
  assert.deepEqual(p.rect, { x: p.x, y: pet.y + pet.h, w: bar.w, h: PILL.gap + bar.h });
  assert.deepEqual(place({ edges: null }), p, "no work area known yet: the same");
});

test("at the bottom edge it goes right above the pet", () => {
  const p = place({ edges: { ...open, bottom: 190 } });
  assert.equal(p.above, true);
  assert.equal(p.top + bar.h, pet.y - PILL.gap, "as close as it sits under the pet");
  assert.deepEqual(p.rect, { x: p.x, y: p.top, w: bar.w, h: pet.y - p.top });
  // Just fits under the pet: it stays there.
  assert.equal(place({ edges: { ...open, bottom: pet.y + pet.h + PILL.gap + bar.h } }).above, false);
});

test("at the right edge it slides left, at the left edge right", () => {
  const right = place({ edges: { ...open, right: 150 } });
  assert.equal(right.x + bar.w, 150 - PILL.margin);
  assert.equal(right.above, false);
  const left = place({ edges: { ...open, left: 120 } });
  assert.equal(left.x, 120 + PILL.margin);
  assert.equal(left.rect.x, left.x);
});

test("in the bottom right corner both happen", () => {
  const p = place({ edges: { ...open, right: 140, bottom: 180 } });
  assert.equal(p.above, true);
  assert.equal(p.x + bar.w, 140 - PILL.margin);
  assert.equal(p.top + bar.h, pet.y - PILL.gap);
});

test("at the top edge nothing changes", () => {
  assert.deepEqual(place({ edges: { ...open, top: 60 } }), place());
});

test("it never leaves the window", () => {
  // The pet dragged far past the right edge: the pill stays at the window's left side.
  assert.equal(place({ edges: { ...open, right: 40 } }).x, 0);
  assert.equal(place({ edges: { ...open, left: 200 } }).x, win.w - bar.w);
  // No room above inside the window: it stops at the window's top.
  assert.equal(place({ pet: { ...pet, y: 20 }, edges: { ...open, bottom: 170 } }).top, 0);
});
