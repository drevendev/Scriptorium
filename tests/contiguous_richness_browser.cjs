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
}
module.exports={inspectContiguous};
