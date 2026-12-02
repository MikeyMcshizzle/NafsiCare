import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

// fileURLToPath gives a real folder on Windows too ("C:\\dev\\..."), unlike URL.pathname.
const SRC = fileURLToPath(new URL("../src/", import.meta.url));

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(jsx?|tsx?)$/.test(name) ? [path] : [];
  });
}
const sources = files(SRC).map((path) => ({ path: relative(SRC, path).split(sep).join("/"), text: readFileSync(path, "utf8") }));

test("no code writes raw HTML or runs text as code", () => {
  const sinks = /dangerouslySetInnerHTML|\.innerHTML\s*=|\.outerHTML\s*=|insertAdjacentHTML|document\.write|\beval\(|new Function\(|javascript:/;
  const found = sources.filter((s) => sinks.test(s.text)).map((s) => s.path);
  // The chart template is the only raw-HTML spot. It is fed by developer code, never by notes.
  assert.deepEqual(found, ["components/ui/chart.jsx"]);
});

test("the one raw-HTML component stays unused unless someone reviews it", () => {
  const users = sources.filter((s) => s.path !== "components/ui/chart.jsx" && /ui\/chart["']/.test(s.text));
  assert.deepEqual(users.map((s) => s.path), [], "Review chart.jsx before using it: it writes HTML");
});

test("links that open other sites cannot control the page that opened them", () => {
  // App.jsx is the unused Vite starter page. Nothing imports it; delete it when convenient.
  for (const s of sources.filter((s) => s.path !== "App.jsx")) {
    for (const tag of s.text.match(/<a\b[^>]*target=["']_blank["'][^>]*>/g) ?? []) {
      assert.match(tag, /rel=["'][^"']*noopener/, `${s.path}: ${tag}`);
    }
  }
});

test("patient data is not written to browser storage by the patient and flag screens", () => {
  const screens = sources.filter((s) => /^(lib\/(clinicalApi|FlagsContext)|components\/(flags|chart\/NotesSection))/.test(s.path));
  for (const s of screens) assert.doesNotMatch(s.text, /localStorage|sessionStorage|indexedDB/, s.path);
});

// Known violation of the repo rules, shown as "todo" so it stays visible until fixed.
test("browser code reads no secret key", { todo: "The Langflow key moves to the backend in step C" }, () => {
  const secrets = sources.filter((s) => /VITE_[A-Z_]*(KEY|SECRET|TOKEN|PASSWORD)/.test(s.text));
  assert.deepEqual(secrets.map((s) => s.path), []);
});
