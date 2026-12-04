"use strict";

const assert = require("node:assert/strict");
const { test } = require("node:test");

const { publishedDiagnostics } = require("./diagnostics");

function sample(severity, extra) {
  const item = {
    range: { start: { line: 1, character: 7 }, end: { line: 1, character: 8 } },
    severity,
    message: "noted",
  };
  if (extra) {
    Object.assign(item, extra);
  }
  return item;
}

test("maps LSP severities and leaves UTF-16 columns unchanged", () => {
  const result = publishedDiagnostics({
    uri: "file:///tmp/a.phyx",
    diagnostics: [
      sample(1, { source: "phyx", code: "short-call" }),
      sample(2, { source: "phyx" }),
      sample(3, { source: "phyx" }),
      sample(4, { source: "phyx" }),
    ],
  });
  assert.equal(result.uri, "file:///tmp/a.phyx");
  assert.deepEqual(
    result.diagnostics.map((item) => item.severity),
    ["Error", "Warning", "Information", "Hint"],
  );
  assert.equal(result.diagnostics[0].range.start.character, 7);
  assert.equal(result.diagnostics[0].range.end.character, 8);
  assert.equal(result.diagnostics[0].code, "short-call");
  assert.equal(result.diagnostics[0].source, "phyx");
});

test("omits a missing code", () => {
  const result = publishedDiagnostics({
    uri: "untitled:Untitled-1",
    diagnostics: [sample(1, { source: "phyx" })],
  });
  assert.equal(result.diagnostics.length, 1);
  assert.equal(Object.hasOwn(result.diagnostics[0], "code"), false);
  assert.equal(result.diagnostics[0].source, "phyx");
  assert.equal(result.diagnostics[0].message, "noted");
});

test("omits a missing source", () => {
  const result = publishedDiagnostics({
    uri: "untitled:Untitled-1",
    diagnostics: [sample(2, { code: "unused" })],
  });
  assert.equal(Object.hasOwn(result.diagnostics[0], "source"), false);
  assert.equal(result.diagnostics[0].code, "unused");
  assert.equal(result.diagnostics[0].severity, "Warning");
});

test("an empty list stays empty", () => {
  const result = publishedDiagnostics({ uri: "file:///tmp/a.phyx", diagnostics: [] });
  assert.equal(result.uri, "file:///tmp/a.phyx");
  assert.deepEqual(result.diagnostics, []);
});
