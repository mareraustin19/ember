import assert from "node:assert";
import { createRequire } from "node:module";
import test from "node:test";

const { blocks, spans, handoff } = createRequire(import.meta.url)("../app/src/format.js");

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

test("a handoff leads with what you typed, else asks for judgment", () => {
  const turns = [{ q: "Due when?", a: "Jan 6" }];
  assert.ok(handoff("Add it to my calendar", turns).startsWith("Add it to my calendar\n"));
  assert.ok(handoff("", turns).startsWith("Use your judgment"));
  assert.ok(handoff("", turns).endsWith("Me: Due when?\nPet: Jan 6"));
});
