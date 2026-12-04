"use strict";

const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const editors = __dirname;
const errors = [];

function fail(message) {
  errors.push(message);
}

function globToRegExp(glob) {
  let re = "";
  let i = 0;
  while (i < glob.length) {
    if (glob[i] === "*" && glob[i + 1] === "*") {
      if (glob[i + 2] === "/") {
        re += "(?:.*/)?";
        i += 3;
        continue;
      }
      re += ".*";
      i += 2;
      continue;
    }
    if (glob[i] === "*") {
      re += "[^/]*";
      i += 1;
      continue;
    }
    if (glob[i] === "?") {
      re += "[^/]";
      i += 1;
      continue;
    }
    if ("\\.+^$()[]{}|".includes(glob[i])) {
      re += "\\" + glob[i];
    } else {
      re += glob[i];
    }
    i += 1;
  }
  return new RegExp("^" + re + "$");
}

function compileIgnore(line) {
  let pattern = line.trim();
  let negate = false;
  if (pattern.startsWith("!")) {
    negate = true;
    pattern = pattern.slice(1).trim();
  }
  let dirOnly = false;
  if (pattern.endsWith("/")) {
    dirOnly = true;
    pattern = pattern.slice(0, -1);
  }
  if (pattern.startsWith("/")) {
    pattern = pattern.slice(1);
  } else if (!pattern.includes("/")) {
    pattern = "**/" + pattern;
  }
  return { negate, dirOnly, regex: globToRegExp(pattern) };
}

function isIgnored(text, rel) {
  const specs = text.split(/\r?\n/).map((line) => line.trim()).filter((line) => line && !line.startsWith("#")).map(compileIgnore);
  const parts = rel.split("/");
  const paths = [];
  for (let n = 1; n <= parts.length; n += 1) {
    paths.push({ p: parts.slice(0, n).join("/"), isDir: n < parts.length });
  }
  let ignored = false;
  for (const spec of specs) {
    for (const entry of paths) {
      if (spec.dirOnly && !entry.isDir) {
        continue;
      }
      if (spec.regex.test(entry.p)) {
        ignored = !spec.negate;
        break;
      }
    }
  }
  return ignored;
}

function declaredCommands() {
  const manifest = JSON.parse(fs.readFileSync(path.join(editors, "package.json"), "utf8"));
  const commands = manifest.contributes && manifest.contributes.commands;
  if (!Array.isArray(commands)) {
    return [];
  }
  return commands.map((entry) => entry && entry.command).filter((id) => typeof id === "string" && id);
}

function commandsAreRegistered() {
  const source = fs.readFileSync(path.join(editors, "extension.js"), "utf8");
  for (const id of declaredCommands()) {
    const escaped = id.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const registered = new RegExp(`registerCommand\\s*\\(\\s*["']${escaped}["']`).test(source);
    if (!registered) {
      fail(`command ${id} is declared in package.json but not registered in extension.js`);
    }
  }
}

function noFontFiles() {
  const fontExt = new Set([".ttf", ".otf", ".woff", ".woff2"]);
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (fontExt.has(path.extname(entry.name).toLowerCase())) {
        fail(`font file under editors/: ${path.relative(editors, full)}`);
      }
    }
  };
  walk(editors);
}

function ignoreExcludesAssets() {
  const ignorePath = path.join(editors, ".vscodeignore");
  if (!fs.existsSync(ignorePath)) {
    fail("editors/.vscodeignore does not exist");
    return;
  }
  const text = fs.readFileSync(ignorePath, "utf8");
  if (!isIgnored(text, "assets/fonts/Phyrexian-Regular.ttf")) {
    fail("editors/.vscodeignore does not exclude assets/");
  }
  if (!isIgnored(text, "check.js")) {
    fail("editors/.vscodeignore does not exclude check.js");
  }
  if (!isIgnored(text, "fonts.test.js")) {
    fail("editors/.vscodeignore does not exclude *.test.js");
  }
  if (!isIgnored(text, "launch.test.js")) {
    fail("editors/.vscodeignore does not exclude *.test.js");
  }
}

function syntaxCheck() {
  const names = ["extension.js", "fonts.js", "launch.js", "diagnostics.js"];
  for (let i = 0; i < names.length; i += 1) {
    const target = path.join(editors, names[i]);
    const result = spawnSync(process.execPath, ["--check", target], { encoding: "utf8" });
    if (result.status !== 0) {
      const detail = (result.stderr || result.stdout || "node --check failed").trim();
      fail(names[i] + ": " + detail);
    }
  }
}

function manifestLaunchSafety() {
  let manifest;
  try {
    manifest = JSON.parse(fs.readFileSync(path.join(editors, "package.json"), "utf8"));
  } catch (err) {
    fail(`package.json: ${err.message}`);
    return;
  }
  const properties = manifest.contributes
    && manifest.contributes.configuration
    && manifest.contributes.configuration.properties;
  if (!properties || !properties["phyx.pythonPath"]) {
    fail("package.json is missing the phyx.pythonPath setting");
  }
  const trust = manifest.capabilities && manifest.capabilities.untrustedWorkspaces;
  if (!trust) {
    fail("package.json is missing the untrustedWorkspaces capability");
  }
}

function unicodeHighlightDefaults() {
  let manifest;
  try {
    manifest = JSON.parse(fs.readFileSync(path.join(editors, "package.json"), "utf8"));
  } catch (err) {
    fail(`package.json: ${err.message}`);
    return;
  }
  const defaults = manifest.contributes
    && manifest.contributes.configurationDefaults
    && manifest.contributes.configurationDefaults["[phyx]"];
  if (!defaults) {
    fail('package.json is missing contributes.configurationDefaults["[phyx]"]');
    return;
  }
  if (defaults["editor.unicodeHighlight.nonBasicASCII"] !== false) {
    fail("package.json [phyx] editor.unicodeHighlight.nonBasicASCII is not false");
  }
  if (defaults["editor.unicodeHighlight.ambiguousCharacters"] !== false) {
    fail("package.json [phyx] editor.unicodeHighlight.ambiguousCharacters is not false");
  }
}

function readmeImagesAreAbsolute() {
  const readmePath = path.join(editors, "README.md");
  const lines = fs.readFileSync(readmePath, "utf8").split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const lineNo = i + 1;
    const img = /<img\b[^>]*\bsrc\s*=\s*(["'])(.*?)\1/gi;
    const markdown = /!\[[^\]]*]\(([^)\s]+)/g;
    let match;
    while ((match = img.exec(line)) !== null) {
      const address = match[2];
      if (!address.startsWith("https://")) {
        fail(`editors/README.md:${lineNo}: image address does not start with https://: ${address}`);
      }
    }
    while ((match = markdown.exec(line)) !== null) {
      const address = match[1];
      if (!address.startsWith("https://")) {
        fail(`editors/README.md:${lineNo}: image address does not start with https://: ${address}`);
      }
    }
  }
}

commandsAreRegistered();
noFontFiles();
ignoreExcludesAssets();
syntaxCheck();
readmeImagesAreAbsolute();
manifestLaunchSafety();
unicodeHighlightDefaults();

if (errors.length) {
  for (const message of errors) {
    process.stderr.write(`${message}\n`);
  }
  process.exit(1);
}
process.stdout.write("editors/check.js: ok\n");
