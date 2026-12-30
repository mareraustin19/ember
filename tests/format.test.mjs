import assert from "node:assert";
import { createRequire } from "node:module";
import test from "node:test";

const { blocks, spans, handoffToClaude, handoffToZiz } = createRequire(import.meta.url)("../app/src/format.js");

test("paragraphs, lists and code", () => {
  const kinds = blocks("One\ntwo\n\nThree\n- a\n\n- b\n1. x\n```js\n- not a list\n```").map((b) => [b.kind, b.items]);
  assert.deepEqual(kinds, [
    ["p", ["One", "two"]],
    ["p", ["Three"]],
    ["ul", ["a", "b"]],
    ["ol", ["x"]],
    ["pre", ["- not a list"]],
  ]);
});

test("bold, code, and links keep only their words", () => {
  assert.deepEqual(spans("**KNX** is `up` [today](https://x.y)"), [
    { kind: "b", text: "KNX" },
    { kind: "text", text: " is " },
    { kind: "code", text: "up" },
    { kind: "text", text: " " },
    { kind: "text", text: "today" },
  ]);
  assert.deepEqual(spans("2 * 3 * 4"), [{ kind: "text", text: "2 * 3 * 4" }]);
});

const turns = [
  { q: "Old", a: "Older" },
  { q: "Due when?", a: "**Jan 6**\n\n- 9:50" },
];

test("a handoff to Claude leads with what you typed, else asks for judgment", () => {
  assert.ok(handoffToClaude("Add it to my calendar", turns).startsWith("Add it to my calendar\n"));
  assert.ok(handoffToClaude("", turns).startsWith("Use your judgment"));
  assert.ok(handoffToClaude("", turns).includes("Me: Old\nPet: Older"));
  assert.ok(!handoffToClaude("Just this", []).includes("Background"));
});

test("a handoff to Ziz is one short line and always keeps the request whole", () => {
  assert.equal(handoffToZiz("Text Sam\nI'm late", []), "Text Sam I'm late");
  assert.equal(handoffToZiz("", []), "");
  assert.ok(handoffToZiz("Remind me", turns).endsWith('I asked "Due when?" and it said: Jan 6 - 9:50]'));
  // Nothing typed: the last question is the request.
  assert.ok(handoffToZiz("", turns).startsWith("Due when? [Background"));
  const long = handoffToZiz("Email this to me", [{ q: "x", a: "word ".repeat(900) }]);
  assert.ok(long.length <= 1000 && long.startsWith("Email this to me [") && long.endsWith("...]"));
  assert.equal(handoffToZiz("y".repeat(3000), turns).length, 1000);
});
