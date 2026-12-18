/* Full private-report browser acceptance. Synthetic tags/rights only; not Pages. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {execFileSync} = require("node:child_process");
const {chromium} = require("playwright");
const root = path.resolve(__dirname, "..");
const evidence = path.join(root, "build", "reader-browser-acceptance");
const fixture = String.raw`
import json, sys
from pathlib import Path
sys.path.insert(0, "tests")
from test_tag_profile_real_snapshot import inputs, invoke
from scriptorium.reader_snapshot import packaged_expanded_snapshot
from scriptorium.reader_current_snapshot import RECEIPT_PATH
raw, _, curation = inputs()
root = Path(sys.argv[1])
snapshot, curated = root / "snapshot.json", root / "curation.json"
snapshot.write_bytes(raw)
curated.write_text(json.dumps(curation), encoding="utf-8")
args = ["--snapshot", str(snapshot), "--curation", str(curated)]
(root / "report.html").write_text(invoke(args + ["--format", "html"]), encoding="utf-8")
# Exercise the new current-profile path with both exact source variants.
# Render via saved-report replay as well as direct generation; the receipt
# must remain present, but original curation/snapshot are not replay inputs.
receipt = Path.cwd() / RECEIPT_PATH
for name, source in (("current-legacy", raw), ("current-expanded", packaged_expanded_snapshot())):
    snapshot.write_bytes(source)
    current = args + ["--current-anna-receipt", str(receipt)]
    saved = root / (name + ".json")
    saved.write_text(invoke(current + ["--format", "json"]), encoding="utf-8")
    direct = invoke(current + ["--format", "html"])
    replay = invoke(["--report", str(saved), "--current-anna-receipt", str(receipt), "--format", "html"])
    assert direct == replay
    (root / (name + ".html")).write_text(replay, encoding="utf-8")
# The original fixture deliberately mixes Anna's historical profile with current
# measurements. Keep that historical browser control; explicitly select a
# compatible cohort for the corrected report, retaining the translated,
# overlapping and unconfirmed tags.
curation["editions"] = [c for c in curation["editions"] if c["key"] != "anna"]
snapshot.write_bytes(packaged_expanded_snapshot())
curated.write_text(json.dumps(curation), encoding="utf-8")
corrected = args + ["--corrected-profiles"]
(root / "corrected.json").write_text(invoke(corrected + ["--format", "json"]), encoding="utf-8")
(root / "corrected.html").write_text(invoke(corrected + ["--format", "html"]), encoding="utf-8")
`;

async function inspect(page, url, label, report) {
  const corrected = report?.schema_version === "scriptorium-tag-profile-preview-v2";
  const current = report?.schema_version === "scriptorium-tag-profile-preview-v3";
  const external = [];
  page.on("request", request => {
    if (request.url() !== url) external.push(request.url());
  });
  await page.goto(url, {waitUntil:"load"});
  assert.match(await page.title(), /Private tag profiles/);
  const membership = page.locator("section.membership");
  assert.equal(await membership.getAttribute("aria-labelledby"), "membership-title");
  assert.equal(await membership.locator("h3").innerText(), "Edition membership and overlap");
  assert.deepEqual(await membership.locator("p").first().locator("strong").allTextContents(),
    corrected ? ["4", "5", "1"] : ["5", "6", "1"]);
  assert.match(await membership.innerText(), /not independent samples/);
  assert.match(await membership.innerText(), /not metric-specific observed samples/);
  const rows = await membership.locator("li").allTextContents();
  assert.equal(rows.length, 4);
  for (const [tag, count] of [["fixture-cohort",corrected ? "1 of 3" : "1 of 4"],["fixture-single","1 of 1"],
    ["fixture-translated","0 of 1"],["fixture-unconfirmed","0 of 0"]]) {
    assert.ok(rows.some(row => row.includes(tag) && row.includes(count)),
      label + ": correct overlap for " + tag);
  }
  assert.equal(await page.locator(".metric-chart").count(), 5);
  assert.equal(await page.locator(".tag table").count(), 4);
  assert.equal(await page.locator(".tag table tbody tr").count(), 20);
  assert.equal(await page.locator(".metric-chart .bar-fill").count(), 15);
  assert.equal(await page.locator(".metric-chart .bar-line span").filter({hasText:"NOT_RUN"}).count(), 5);
  assert.match(await page.locator("main > .intro").first().innerText(), /not a public Reader release/);
  const correction = page.locator("main > .intro").filter({hasText:"Corrected profile preview v2"});
  assert.equal(await correction.count(), corrected ? 1 : 0);
  const currentIntro = page.locator("main > .intro").filter({hasText:"Current profile preview v3"});
  assert.equal(await currentIntro.count(), current ? 1 : 0);
  if (report) {
    assert.ok(corrected || current, label + ": recognized report version");
    const provenance = await (current ? currentIntro : correction).innerText();
    assert.equal(report.source_metric_profiles.metrics, "scriptorium-metrics-v4");
    assert.equal(report.source_metric_profiles.punctuation, "scriptorium-punctuation-v2");
    assert.equal(report.scientific_boundary.public_release_ready, false);
    assert.equal(report.scientific_boundary.rights_independently_verified, false);
    const pins = current ? [report.current_snapshot_git_blob_sha1,
      report.anna_current_receipt_git_blob_sha1, report.anna_current_receipt_url] :
      [report.corrected_snapshot_git_blob_sha1];
    for (const value of ["scriptorium-metrics-v4","scriptorium-punctuation-v2",
      report.source_snapshot_git_blob_sha1, report.profile_correction_evidence_url, ...pins]) {
      assert.ok(typeof value === "string" && value.length > 0 && provenance.includes(value),
        label + ": visible provenance " + value);
    }
    if (current) {
      assert.match(provenance, /private curation only/);
      assert.equal(report.anna_current_receipt_git_blob_sha1, "7a6c6fd90f90be42465638017ab4872a54029463");
      const cohort = report.tags.find(tag => tag.tag_id === "fixture-cohort");
      assert.ok(cohort.works.some(work => work.key === "anna"));
      const dash = cohort.metrics.find(metric => metric.id === "fantlab.punctuation.dash.per_1000_words");
      assert.equal(dash.mean_per_work, 45.463961);
      assert.equal(dash.observed_count, 4);
    }
    const sections = page.locator(".tag");
    for (const [index, tag] of report.tags.entries()) {
      const section = sections.nth(index);
      assert.match(await section.locator("h2").innerText(), new RegExp(tag.tag_id));
      const cells = section.locator("table tbody tr");
      for (const [i, metric] of tag.metrics.entries()) {
        const values = await cells.nth(i).locator("td").allTextContents();
        for (const [actual, expected] of [[values[0], metric.mean_per_work],
          [values[1], metric.population_stddev_between_works]]) {
          if (expected === null) assert.equal(actual, "NOT_RUN");
          else {
            assert.notEqual(actual.trim(), "");
            assert.equal(Number(actual), expected);
          }
        }
        assert.equal(values[3], metric.observed_count + " / " + metric.missing_count);
        assert.equal(values[4], metric.unit);
        const chartRow = page.locator(".metric-chart").nth(i).locator(".bar-list li").nth(index);
        assert.equal(await chartRow.locator("strong").innerText(), tag.label);
        const displayed = await chartRow.locator(".bar-line span").innerText();
        const sample = metric.observed_count + " observed / " + metric.missing_count + " missing";
        assert.ok(displayed.endsWith(sample), label + ": chart sample count");
        if (metric.mean_per_work === null) {
          assert.ok(displayed.startsWith("NOT_RUN"));
          assert.equal(await chartRow.locator(".bar-fill").count(), 0);
        } else {
          assert.equal(Number(displayed.split(" ")[0]), metric.mean_per_work);
          assert.ok(displayed.includes(" " + metric.unit + " · "));
          assert.equal(await chartRow.locator(".bar-fill").count(), 1);
        }
      }
    }
  }
  const dims = await page.evaluate(() => {
    const membership = document.querySelector(".membership");
    const firstChart = document.querySelector(".metric-chart");
    return {width:document.documentElement.scrollWidth, viewport:innerWidth,
      memberWidth:membership.scrollWidth, memberClient:membership.clientWidth,
      before:membership.compareDocumentPosition(firstChart) & Node.DOCUMENT_POSITION_FOLLOWING,
      regions:[...document.querySelectorAll(".scroll")].map(n=>({w:n.scrollWidth,c:n.clientWidth}))};
  });
  assert.ok(dims.before, label + ": membership precedes charts");
  assert.ok(dims.width <= dims.viewport+2 && dims.memberWidth <= dims.memberClient+2,
    label + ": no page/membership horizontal overflow " + JSON.stringify(dims));
  assert.ok(dims.regions.every(n=>n.c<=dims.viewport), label + ": contained metric tables");
  if(label.endsWith("print")) {
    assert.ok(dims.regions.every(n=>n.w<=n.c+2), "print: no clipped table columns");
  } else {
    await page.keyboard.press("Tab");
    assert.equal(await page.locator(".scroll").first().evaluate(n=>n===document.activeElement),true);
    assert.equal(await page.locator(".scroll").first().evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
    await page.screenshot({path:path.join(evidence,"test-only-tag-"+label+".png"),fullPage:true});
  }
  assert.deepEqual(external, [], label + ": no external requests");
}

async function main() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(),"scriptorium-tag-fixture-"));
  let browser;
  try {
    execFileSync("python",["-c",fixture,temp],{cwd:root,stdio:"inherit"});
    fs.mkdirSync(evidence,{recursive:true});
    const readReport = name => JSON.parse(fs.readFileSync(path.join(temp,name+".json"),"utf8"));
    const corrected = readReport("corrected");
    const legacy = readReport("current-legacy");
    const expanded = readReport("current-expanded");
    assert.notEqual(legacy.source_snapshot_git_blob_sha1, expanded.source_snapshot_git_blob_sha1);
    assert.notEqual(legacy.current_snapshot_git_blob_sha1, expanded.current_snapshot_git_blob_sha1);
    browser = await chromium.launch({headless:true});
    for (const [file, prefix, report] of [["report.html","",null],["corrected.html","v2-",corrected],
      ["current-legacy.html","v3-legacy-",legacy],["current-expanded.html","v3-expanded-",expanded]]) {
      const url = pathToFileURL(path.join(temp,file)).href;
      for(const [label,width,height] of [["desktop",1024,768],["mobile",390,844],["print",720,1024]]) {
        const page = await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
          javaScriptEnabled:false});
        try {
          if(label==="print") await page.emulateMedia({media:"print"});
          await inspect(page,url,prefix+label,report);
          if(label==="print") {
            await page.pdf({path:path.join(evidence,"test-only-tag-"+prefix+"a4.pdf"),format:"A4",
              margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
          }
        } finally {await page.close();}
      }
    }
    console.log("Private tag reports Chromium PASS: historical 5/6/1, corrected 4/5/1, both current v3 variants 5/6/1 distinct/memberships/shared; desktop, mobile, keyboard, A4; synthetic labels only, not published.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
