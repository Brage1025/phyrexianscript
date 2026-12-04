"use strict";

// LSP diagnostic severities. VS Code uses the same names on DiagnosticSeverity.
const SEVERITY_NAME = {
  1: "Error",
  2: "Warning",
  3: "Information",
  4: "Hint",
};

function coordinate(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function codeOf(code) {
  if (typeof code === "number" && Number.isFinite(code)) {
    return code;
  }
  if (typeof code === "string" && code !== "") {
    return code;
  }
  if (code && typeof code === "object" && (typeof code.value === "string" || typeof code.value === "number")) {
    return code.value;
  }
  return undefined;
}

function toDiagnostic(item) {
  const range = item && item.range ? item.range : {};
  const start = range.start || {};
  const end = range.end || {};
  const diagnostic = {
    message: item && item.message != null ? String(item.message) : "",
    severity: SEVERITY_NAME[item && item.severity] || "Error",
    range: {
      start: { line: coordinate(start.line), character: coordinate(start.character) },
      end: { line: coordinate(end.line), character: coordinate(end.character) },
    },
  };
  if (item && item.source != null && item.source !== "") {
    diagnostic.source = String(item.source);
  }
  const code = codeOf(item && item.code);
  if (code !== undefined) {
    diagnostic.code = code;
  }
  return diagnostic;
}

function publishedDiagnostics(params) {
  const body = params || {};
  const uri = typeof body.uri === "string" ? body.uri : "";
  const raw = Array.isArray(body.diagnostics) ? body.diagnostics : [];
  return { uri, diagnostics: raw.map(toDiagnostic) };
}

module.exports = { publishedDiagnostics, SEVERITY_NAME };
