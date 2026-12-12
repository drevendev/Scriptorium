"use strict";
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
async function inspectDash(page,origin,evidence,tag){
  const fresh=await page.context().browser().newContext({javaScriptEnabled:false,viewport:page.viewportSize(),reducedMotion:"reduce"});
  try {
    const reader=await fresh.newPage();
    // Both the original hero entry and the historical-profile warning must
    // navigate to the same diagnostic with JavaScript disabled.
    const entries = [
      '.hero-actions a[href="./dash-comparison.html"]',
      '#pair-historical-profile-warning a[href="./dash-comparison.html"]',
    ];
    for (const selector of entries) {
      assert.equal((await reader.goto(origin+"/")).status(),200);
      assert.equal(await reader.locator('a[href="./dash-comparison.html"]').count(),entries.length);
      const entry=reader.locator(selector);
      assert.equal(await entry.count(),1,tag+": unique entry "+selector);
      await entry.click();
      assert.equal(reader.url(),origin+"/dash-comparison.html",tag+": native navigation "+selector);
    }
    const bytes=fs.readFileSync(path.resolve(__dirname,"../assets/four-work-dash-diagnostic.json"));
    const data=JSON.parse(bytes);
    assert.equal(await reader.locator("[data-work]").count(),4);
    for(const w of data.works){
      const chart=reader.locator('[data-work="'+w.id+'"]');
      for(const [key,value] of [["all",w.native.all],["nonleading",w.native.nonleading],["reference",w.fantlab.dash_per_1000_words]]){
        const label=chart.locator('[data-rate="'+key+'"]');
        assert.equal(Number(await label.getAttribute("data-value")),value);
        assert.equal(await label.innerText(),value.toFixed(2).replace(".",","));
      }
      const row=reader.locator('[data-count-work="'+w.id+'"]');
      for(const key of ["word_count","counted_dash_total","paragraph_leading","between_alnum","whitespace_adjacent","other","excluded_lexical_ascii_hyphens"])
        assert.equal(Number(await row.locator('[data-field="'+key+'"]').innerText()),w[key]);
    }
    assert.ok(await reader.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
    const region=reader.locator('[aria-label="Точные счётчики тире"]');
    await region.focus();
    assert.ok(await region.evaluate(e=>e===document.activeElement));
    await reader.screenshot({path:path.join(evidence,"dash-comparison-"+tag+".png"),fullPage:true,animations:"disabled"});
    const link=reader.locator('a[download][href="./assets/four-work-dash-diagnostic.json"]');
    const [download]=await Promise.all([reader.waitForEvent("download"),link.click()]);
    assert.equal(download.suggestedFilename(),"four-work-dash-diagnostic.json");
    assert.deepEqual(fs.readFileSync(await download.path()),bytes);
    const csvLink=reader.locator('a[download][href="./assets/four-work-dash-diagnostic.csv"]');
    const [csvDownload]=await Promise.all([reader.waitForEvent("download"),csvLink.click()]);
    assert.equal(csvDownload.suggestedFilename(),"four-work-dash-diagnostic.csv");
    assert.deepEqual(fs.readFileSync(await csvDownload.path()),fs.readFileSync(path.resolve(__dirname,"../assets/four-work-dash-diagnostic.csv")));
  } finally {await fresh.close();}
}
module.exports={inspectDash};
