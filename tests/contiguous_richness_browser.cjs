"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
async function inspectContiguous(page,origin,root){
  const section=page.locator("#contiguous-richness");
  assert.equal(await section.locator("figure").count(),4);
  for(const relative of ["assets/grin-windows-diagnostic.json","assets/bely-tolstoy-windows-diagnostic.json"]){
  const bytes=fs.readFileSync(path.join(root,relative));
  const response=await page.request.get(origin+"/"+relative);
  assert.equal(response.status(),200);
  assert.deepEqual(await response.body(),bytes);
  const d=JSON.parse(bytes);
  for(const w of d.works){
    const fig=section.locator('[data-window-work="'+w.id+'"]');
    for(const field of ["expected_distinct_forms","mean_distinct_forms","min_distinct_forms","max_distinct_forms","window_count"]){
      assert.equal(Number((await fig.locator('[data-window-metric="'+field+'"]').innerText()).replace(",",".")),w[field]);
    }
    // Independent arithmetic on the already-published aggregate observations.
    const delta=w.mean_distinct_forms-w.expected_distinct_forms;
    for(const [field,value] of [["mean_minus_expected_forms",delta],
      ["mean_minus_expected_percent",100*delta/w.expected_distinct_forms]]){
      const metric=fig.locator('[data-window-metric="'+field+'"]');
      assert.ok(await metric.isVisible());
      const label=await metric.innerText();
      assert.match(label,/^[+−]?[0-9]+,[0-9]{6}$/u);
      assert.ok(Math.abs(Number(label.replace("−","-").replace(",","."))-value)<0.000000501);
      assert.equal(await metric.evaluate(e=>e.scrollWidth<=e.clientWidth || e.clientWidth===0),true);
    }
    for(const [i,field] of ["expected_distinct_forms","mean_distinct_forms"].entries()){
      const ratio=await fig.locator(".lex-meter span").nth(i).evaluate(e=>e.getBoundingClientRect().width/e.parentElement.clientWidth);
      assert.ok(Math.abs(ratio-w[field]/1000)<0.002);
    }
  }
  const link=section.locator('a[download][href="./'+relative+'"]');
  await link.focus();
  assert.ok(await link.evaluate(e=>document.activeElement===e));
  const url=page.url(), pending=page.waitForEvent("download");
  await link.press("Enter");
  const download=await pending;
  assert.equal(download.suggestedFilename(),path.basename(relative));
  assert.deepEqual(fs.readFileSync(await download.path()),bytes);
  assert.equal(await download.failure(),null);
  assert.equal(page.url(),url);
  assert.equal(await section.locator("figure").count(),4);
  }
  const dispersion=page.locator("#window-dispersion");
  const relative="assets/four-work-window-dispersion.json";
  const bytes=fs.readFileSync(path.join(root,relative));
  const response=await page.request.get(origin+"/"+relative);
  assert.equal(response.status(),200);
  assert.deepEqual(await response.body(),bytes);
  const d=JSON.parse(bytes);
  assert.equal(await dispersion.locator("[data-dispersion-work]").count(),4);
  for(const [i,w] of d.works.entries()){
    const label=dispersion.locator('[data-dispersion-work="'+w.id+'"]');
    assert.ok(await label.isVisible());
    assert.match(await label.innerText(),/^[0-9]+,[0-9]{6}$/u);
    assert.equal(Number((await label.innerText()).replace(",",".")),w.population_sd_distinct_forms);
    const ratio=await dispersion.locator(".lex-meter span").nth(i).evaluate(e=>e.getBoundingClientRect().width/e.parentElement.clientWidth);
    assert.ok(Math.abs(ratio-w.population_sd_distinct_forms/50)<0.002);
  }
  const link=dispersion.locator('a[download][href="./'+relative+'"]');
  await link.focus();
  assert.ok(await link.evaluate(e=>document.activeElement===e));
  const url=page.url(), pending=page.waitForEvent("download");
  await link.press("Enter");
  const download=await pending;
  assert.equal(download.suggestedFilename(),path.basename(relative));
  assert.deepEqual(fs.readFileSync(await download.path()),bytes);
  assert.equal(await download.failure(),null);
  assert.equal(page.url(),url);
  const csvRelative="assets/four-work-window-dispersion.csv";
  const csvBytes=fs.readFileSync(path.join(root,csvRelative));
  const csvResponse=await page.request.get(origin+"/"+csvRelative);
  assert.equal(csvResponse.status(),200);
  assert.deepEqual(await csvResponse.body(),csvBytes);
  const csvLink=dispersion.locator('a[download][href="./'+csvRelative+'"]');
  await csvLink.focus();
  assert.ok(await csvLink.evaluate(e=>document.activeElement===e));
  const csvPending=page.waitForEvent("download");
  await csvLink.press("Enter");
  const csvDownload=await csvPending;
  assert.equal(csvDownload.suggestedFilename(),path.basename(csvRelative));
  assert.deepEqual(fs.readFileSync(await csvDownload.path()),csvBytes);
  assert.equal(await csvDownload.failure(),null);
  assert.equal(page.url(),url);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
}
module.exports={inspectContiguous};
