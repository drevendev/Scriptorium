/* Private cohort report: real bundled measurements, no public label claims. */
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

async function main() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "scriptorium-cohort-"));
  let browser;
  try {
    const file = path.join(temp, "cohort.html");
    const args = ["-m", "scriptorium.cohort_sensitivity", "--snapshot",
      "scriptorium/data/evidence-snapshot.json"];
    const expected = JSON.parse(execFileSync("python", args, {cwd:root, encoding:"utf8"}));
    execFileSync("python", [...args, "--format", "html", "--output", file], {cwd:root});
    fs.mkdirSync(evidence, {recursive:true});
    const url = pathToFileURL(file).href;
    browser = await chromium.launch({headless:true});
    for (const [label,width,height] of [["desktop",1024,768],["mobile",390,844]]) {
      const page = await browser.newPage({viewport:{width,height}, javaScriptEnabled:false});
      try {
        const external = [];
        page.on("request", req => {if(req.url() !== url) external.push(req.url());});
        await page.goto(url, {waitUntil:"load"});
        assert.match(await page.title(), /Private cohort weighting/);
        assert.match(await page.locator(".notice").innerText(), /not a confirmed genre/);
        assert.equal(await page.locator(".metric").count(), 5);
        for (const [index,metric] of expected.metrics.entries()) {
          const card = page.locator(".metric").nth(index);
          assert.deepEqual(await card.locator(".means strong").allTextContents(),
            [metric.mean_per_work.toFixed(6), metric.mean_per_author_group.toFixed(6)]);
          assert.equal(await card.locator("tbody tr").count(),21);
        }
        await page.screenshot({path:path.join(evidence,"cohort-"+label+".png"),fullPage:true});
        await page.keyboard.press("Tab");
        assert.equal(await page.locator("summary").first().evaluate(n=>n===document.activeElement),true);
        await page.keyboard.press("Enter");
        assert.equal(await page.locator("details").first().getAttribute("open"),"");
        assert.equal(await page.locator("details").first().locator("tbody tr").first().isVisible(),true);
        const dims = await page.evaluate(()=>({
          page:document.documentElement.scrollWidth, viewport:innerWidth,
          cards:[...document.querySelectorAll(".metric")].map(n=>[n.scrollWidth,n.clientWidth])
        }));
        assert.ok(dims.page <= dims.viewport+2 && dims.cards.every(([w,c])=>w<=c+2),
          label+": no horizontal overflow "+JSON.stringify(dims));
        await page.screenshot({path:path.join(evidence,"cohort-"+label+"-expanded.png"),fullPage:true});
        assert.deepEqual(external,[]);
      } finally {await page.close();}
    }
    console.log("Private cohort report: five exact means pairs, desktop/mobile, keyboard disclosure, no external requests.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
