/* Exact-byte public Pages readback. HTTP success alone is not deployment evidence. */
"use strict";
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const PUBLISHED = Object.freeze([
  "index.html",
  "metrics.html",
  "lexical-grin.html",
  "lexical-pairs.html",
  "robinson-pair.html",
  "assets/robinson-pair.json",
  "klim-samgin.html",
  "beketova-complete.html",
  "assets/beketova-complete-diagnostic.json",
  "assets/anna-current-profile-diagnostic.json",
  "assets/beketova-complete-diagnostic.csv",
  "dash-comparison.html",
  "word-density.html",
  "assets/bely-tolstoy-boundaries-diagnostic.json",
  "punctuation-gap.html",
  "assets/punctuation-gap.json",
  "punctuation-gap-hyperboloid.html",
  "assets/punctuation-gap-hyperboloid.json",
  "profile-pair-anna-beketova.html",
  "profile-pair-resurrection-oblomov.html",
  "assets/four-work-dash-diagnostic.json",
  "assets/four-work-dash-diagnostic.csv",
  "assets/klim-samgin-diagnostic.json",
  "n-uncertainty.html",
  "assets/pages-reader.css",
  "assets/pages-reader.js",
  "assets/evidence-snapshot.json",
  "assets/grin-lexical-diagnostic.json",
  "assets/grin-richness-diagnostic.json",
  "assets/bely-tolstoy-richness-diagnostic.json",
  "assets/bely-tolstoy-frequency-diagnostic.json",
  "assets/bely-tolstoy-frequency-diagnostic.csv",
  "assets/bely-tolstoy-windows-diagnostic.json",
  "assets/grin-windows-diagnostic.json",
  "assets/four-work-window-dispersion.json",
  "assets/four-work-window-dispersion.csv",
  "assets/bely-tolstoy-lexical-diagnostic.json",
  "assets/grin-lexical-diagnostic.csv",
  "assets/lexical-pairs.csv",
  "assets/n-uncertainty-road-summary.json",
  "assets/scriptorium-ru-measured-metrics.csv",
  "assets/scriptorium-ru-expanded-metrics.csv",
  "assets/trusov-1775-interior-metrics.csv",
  "voice/index.html",
  "voice/current.html",
  "voice/holdout-three.csv",
]);
const BASE = "https://drevendev.github.io/Scriptorium/";
const digest = bytes => crypto.createHash("sha256").update(bytes).digest("hex");

async function verifyLiveBytes(request, repoRoot, base = BASE, revision = "unknown", files = PUBLISHED) {
  // An accidental preview or redirect to a different host must never be called live Pages.
  const site = new URL(base);
  if (site.href !== BASE) throw new Error("Unexpected public Pages origin/path");
  const results = [];
  for (const relative of files) {
    if (!PUBLISHED.includes(relative)) throw new Error("Unapproved public readback path");
    const url = new URL(relative === "index.html" ? "" : relative, site);
    url.searchParams.set("scriptorium_probe", revision);
    const response = await request.get(url.href, { timeout: 15000, failOnStatusCode: false });
    if (response.status() !== 200) throw new Error(`${relative}: HTTP ${response.status()} (not verified)`);
    const servedAt = new URL(response.url());
    if (servedAt.origin !== site.origin || servedAt.pathname !== url.pathname) {
      throw new Error(`${relative}: unexpected redirect target (not verified)`);
    }
    const expected = digest(fs.readFileSync(path.join(repoRoot, relative)));
    const observed = digest(await response.body());
    if (observed !== expected) throw new Error(`${relative}: published bytes differ from checkout (not verified)`);
    results.push({ path: relative, sha256: expected });
  }
  return results;
}

async function selfTest() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "scriptorium-pages-readback-"));
  try {
    fs.writeFileSync(path.join(root, "index.html"), "exact published Reader");
    const fake = (bytes, status = 200, redirect) => ({
      get: async url => ({ status: () => status, url: () => redirect || url,
        body: async () => Buffer.from(bytes) }),
    });
    const args = [root, BASE, "test", ["index.html"]];
    const found = await verifyLiveBytes(fake("exact published Reader"), ...args);
    assert.equal(found.length, 1);
    assert.equal(found[0].sha256, digest(Buffer.from("exact published Reader")));
    await assert.rejects(verifyLiveBytes(fake("old Reader"), ...args), /published bytes differ/);
    // Protect the new researcher download as well as the HTML entry point.
    // A stale or missing CSV is a failed live release, not a usable export.
    const csvPath = "assets/trusov-1775-interior-metrics.csv";
    const csvBytes = "metric_id,actual\nfantlab.general.characters,303882\n";
    fs.mkdirSync(path.join(root, "assets"));
    fs.writeFileSync(path.join(root, csvPath), csvBytes);
    const csvResponse = bytes => ({
      get: async url => ({
        status: () => 200, url: () => url,
        body: async () => Buffer.from(url.includes(csvPath) ? bytes : "exact published Reader"),
      }),
    });
    const csvArgs = [root, BASE, "test", ["index.html", csvPath]];
    const matched = await verifyLiveBytes(csvResponse(csvBytes), ...csvArgs);
    assert.deepEqual(matched.map(row => row.path), ["index.html", csvPath]);
    await assert.rejects(
      verifyLiveBytes(csvResponse(csvBytes + "stale"), ...csvArgs),
      /trusov-1775-interior-metrics.csv: published bytes differ/,
    );
    // Passing the homepage or Grin page is insufficient for the two-pair Reader.
    // Reject stale/missing HTML and aggregate JSON independently.
    for (const relative of ["lexical-grin.html", "lexical-pairs.html",
      "assets/grin-lexical-diagnostic.json", "assets/bely-tolstoy-lexical-diagnostic.json",
      "assets/bely-tolstoy-frequency-diagnostic.csv"]) {
      assert.ok(PUBLISHED.includes(relative), relative + ": mandatory default live route");
    }
    for (const [relative, content] of [
      ["lexical-grin.html", "<main>Grin lexical diagnostic</main>"],
      ["lexical-pairs.html", "<main>Two lexical pairs</main>"],
      ["assets/bely-tolstoy-lexical-diagnostic.json", '{"status":"DIAGNOSTIC_ONLY","source_pr":645}'],
      ["assets/grin-lexical-diagnostic.json", '{"status":"DIAGNOSTIC_ONLY"}'],
      ["assets/bely-tolstoy-richness-diagnostic.json", '{"status":"DIAGNOSTIC_ONLY","source_pr":704}'],
      ["assets/grin-windows-diagnostic.json", '{"status":"DIAGNOSTIC_ONLY","source_pr":708}'],
      ["assets/four-work-window-dispersion.json", '{"status":"DIAGNOSTIC_ONLY","source_pr":739}'],
      ["assets/four-work-window-dispersion.csv", "id,window_count,population_sd_distinct_forms\nexample,1,0\n"],
      ["assets/bely-tolstoy-frequency-diagnostic.csv", "work_id,minimum_occurrences,maximum_occurrences\nexample,11,\n"],
      ["assets/grin-lexical-diagnostic.csv", "section,field,value,unit\naggregate,type_jaccard_percent,23.187552,percent\n"],
      ["assets/lexical-pairs.csv", "pair,section,field,value,unit,status\n"],
    ]) {
      const local = path.join(root, relative);
      fs.mkdirSync(path.dirname(local), { recursive: true });
      fs.writeFileSync(local, content);
      const routeArgs = [root, BASE, "test", [relative]];
      assert.deepEqual((await verifyLiveBytes(fake(content), ...routeArgs))
        .map(row => row.path), [relative]);
      await assert.rejects(verifyLiveBytes(fake(content + " stale"), ...routeArgs),
        /published bytes differ/);
      await assert.rejects(verifyLiveBytes(fake("", 404), ...routeArgs), /HTTP 404/);
    }
    await assert.rejects(verifyLiveBytes(fake("", 404), ...args), /HTTP 404/);
    await assert.rejects(verifyLiveBytes(fake("exact published Reader", 200,
      "https://example.com/"), ...args), /redirect target/);
    await assert.rejects(verifyLiveBytes(fake("exact published Reader"), root,
      "https://example.com/Scriptorium/", "test", ["index.html"]), /origin\/path/);
    await assert.rejects(verifyLiveBytes(fake("exact published Reader"), root,
      BASE, "test", ["../secrets.txt"]), /Unapproved/);
    console.log("PASS: exact-byte readback; stale, 404, redirect and path negatives");
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

module.exports = { BASE, PUBLISHED, verifyLiveBytes };
if (require.main === module) selfTest().catch(error => { console.error(error); process.exitCode = 1; });
