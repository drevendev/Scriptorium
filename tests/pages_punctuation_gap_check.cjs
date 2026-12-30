"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

async function inspectPunctuation(browser, origin, evidenceDir, tag, viewport) {
  const context = await browser.newContext({javaScriptEnabled:false, viewport, reducedMotion:"reduce", acceptDownloads:true});
  try {
    const page = await context.newPage();
    assert.equal((await page.goto(origin+"/")).status(),200);
    await page.locator('.hero-actions a[href="./punctuation-gap.html"]').click();
    assert.equal(page.url(),origin+"/punctuation-gap.html");
    const bytes=fs.readFileSync(path.resolve(__dirname,"../assets/punctuation-gap.json"));
    const data=JSON.parse(bytes);
    assert.deepEqual(data.summary,{NARROWER:61,WIDER:17,UNCHANGED:6});
    assert.equal(data.status,"DIAGNOSTIC_ONLY");
    assert.equal(data.fantlab_input_identity,"UNKNOWN");
    assert.equal(data.m2_source_matched_pass_count,0);
    assert.match(await page.locator(".note").innerText(),/Not parity/);
    const tables=page.locator("section table");
    assert.equal(await tables.count(),6);
    const fields=["mark","scriptorium_events","fantlab_displayed_rate","native_rate","fixed_event_rate","native_signed_gap","fixed_event_signed_gap","absolute_gap_change"];
    for(let i=0;i<data.works.length;i++){
      const rows=await tables.nth(i).locator("tbody tr").evaluateAll(nodes=>nodes.map(row=>Array.from(row.cells,cell=>cell.textContent)));
      assert.deepEqual(rows,data.works[i].rows.map(row=>fields.map(k=>String(row[k]))));
      assert.equal(rows.length,14);
      // A scrollable table is not usable if its first column is one glyph wide.
      // Check real text geometry, not only document overflow or CSS declarations.
      const labels=await tables.nth(i).locator("tr > th:first-child").evaluateAll(cells=>cells.map(cell=>{
        const range=document.createRange();
        range.selectNodeContents(cell);
        const rects=Array.from(range.getClientRects());
        return {text:cell.textContent,lines:rects.length,
          fits:rects.length===1&&rects[0].width<=cell.clientWidth+1};
      }));
      assert.equal(labels.length,15);
      for(const label of labels){
        assert.equal(label.lines,1,`Wrapped mark label at ${viewport.width}px: ${label.text}`);
        assert.ok(label.fits,`Clipped mark label at ${viewport.width}px: ${label.text}`);
      }
    }
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
    const region=page.locator(".scroll").first();
    const link=page.locator('a[download][href="./assets/punctuation-gap.json"]');
    await link.focus();
    await page.keyboard.press("Tab");
    assert.ok(await region.evaluate(e=>e===document.activeElement));
    if(viewport.width===390) assert.ok(await region.evaluate(e=>e.scrollWidth>e.clientWidth));
    await page.screenshot({path:path.join(evidenceDir,"punctuation-gap-"+tag+".png"),fullPage:true,animations:"disabled"});
    const [download]=await Promise.all([page.waitForEvent("download"),link.click()]);
    assert.equal(download.suggestedFilename(),"punctuation-gap.json");
    assert.deepEqual(fs.readFileSync(await download.path()),bytes);
    await page.locator('nav a[href="./punctuation-gap-hyperboloid.html"]').click();
    assert.equal(page.url(),origin+"/punctuation-gap-hyperboloid.html");
    const extraBytes=fs.readFileSync(path.resolve(__dirname,"../assets/punctuation-gap-hyperboloid.json"));
    const extra=JSON.parse(extraBytes);
    assert.deepEqual(extra.summary,{NARROWER:9,WIDER:3,UNCHANGED:2});
    assert.equal(extra.status,"DIAGNOSTIC_ONLY");
    assert.equal(extra.fantlab_input_identity,"UNKNOWN");
    assert.equal(extra.m2_source_matched_pass_count,0);
    assert.match(await page.locator(".note").innerText(),/Not parity/);
    const extraTables=page.locator("section table");
    assert.equal(await extraTables.count(),1);
    const extraRows=await extraTables.locator("tbody tr").evaluateAll(nodes=>nodes.map(row=>Array.from(row.cells,cell=>cell.textContent)));
    assert.equal(extraRows.length,14);
    assert.deepEqual(extraRows,extra.works[0].rows.map(row=>fields.map(k=>String(row[k]))));
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
    const extraRegion=page.locator(".scroll");
    const extraLink=page.locator('a[download][href="./assets/punctuation-gap-hyperboloid.json"]');
    await extraLink.focus();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    assert.ok(await extraRegion.evaluate(e=>e===document.activeElement));
    if(viewport.width===390) assert.ok(await extraRegion.evaluate(e=>e.scrollWidth>e.clientWidth));
    await page.screenshot({path:path.join(evidenceDir,"punctuation-gap-hyperboloid-"+tag+".png"),fullPage:true,animations:"disabled"});
    const [extraDownload]=await Promise.all([page.waitForEvent("download"),extraLink.click()]);
    assert.equal(extraDownload.suggestedFilename(),"punctuation-gap-hyperboloid.json");
    assert.deepEqual(fs.readFileSync(await extraDownload.path()),extraBytes);
    await page.locator('nav a[href="./punctuation-gap.html"]').click();
    assert.equal(page.url(),origin+"/punctuation-gap.html");
    await page.locator('nav a[href="./index.html"]').click();
    assert.ok([origin+"/",origin+"/index.html"].includes(page.url()));
  } finally { await context.close(); }
}
module.exports={inspectPunctuation};
