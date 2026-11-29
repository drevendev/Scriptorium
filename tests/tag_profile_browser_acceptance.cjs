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
raw, _, curation = inputs()
root = Path(sys.argv[1])
snapshot, curated = root / "snapshot.json", root / "curation.json"
snapshot.write_bytes(raw)
curated.write_text(json.dumps(curation), encoding="utf-8")
args = ["--snapshot", str(snapshot), "--curation", str(curated)]
(root / "report.html").write_text(invoke(args + ["--format", "html"]), encoding="utf-8")
`;

async function inspect(page, url, label) {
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
    ["5", "6", "1"]);
  assert.match(await membership.innerText(), /not independent samples/);
  assert.match(await membership.innerText(), /not metric-specific observed samples/);
  const rows = await membership.locator("li").allTextContents();
  assert.equal(rows.length, 4);
  for (const [tag, count] of [["fixture-cohort","1 of 4"],["fixture-single","1 of 1"],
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
  if(label === "print") {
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
    const url = pathToFileURL(path.join(temp,"report.html")).href;
    browser = await chromium.launch({headless:true});
    for(const [label,width,height] of [["desktop",1024,768],["mobile",390,844],["print",720,1024]]) {
      const page = await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
        javaScriptEnabled:false});
      try {
        if(label==="print") await page.emulateMedia({media:"print"});
        await inspect(page,url,label);
        if(label==="print") {
          await page.pdf({path:path.join(evidence,"test-only-tag-a4.pdf"),format:"A4",
            margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
        }
      } finally {await page.close();}
    }
    console.log("Private tag report Chromium PASS: 5 distinct / 6 memberships / 1 shared; desktop, mobile, keyboard, A4; synthetic labels only, not published.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
