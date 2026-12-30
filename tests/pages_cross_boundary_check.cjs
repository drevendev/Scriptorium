"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
async function inspectCrossBoundaries(browser,origin,evidence,tag,viewport){
  const context=await browser.newContext({javaScriptEnabled:false,viewport,reducedMotion:"reduce",acceptDownloads:true});
  try {
    const reader=await context.newPage();
    assert.equal((await reader.goto(origin+"/word-density.html")).status(),200);
    await reader.locator('a[href="#cross-boundaries"]').click();
    assert.equal(new URL(reader.url()).hash,"#cross-boundaries");
    const section=reader.locator("#cross-boundaries");
    const bytes=fs.readFileSync(path.resolve(__dirname,"../assets/bely-tolstoy-boundaries-diagnostic.json"));
    const pair=JSON.parse(bytes);
    const anna=JSON.parse(fs.readFileSync(path.resolve(__dirname,"../benchmarks/fantlab/work270306-word-boundaries.json")));
    const cases=[["anna",anna.probe,253275],...["left","right"].map(key=>[key,pair.works[key].probe,pair.works[key].fantlab_reference.word_count])];
    assert.equal(await section.locator("[data-cross-gap]").count(),21);
    for(const [key,probe,reference] of cases){
      for(const row of probe.variants){
        const cell=section.locator('[data-cross-gap="'+key+':'+row.id+'"]');
        assert.equal(Number(await cell.getAttribute("value")),row.word_count-reference);
        assert.equal(Number((await cell.innerText()).replace(/ /g,"").replace("−","-")),row.word_count-reference);
      }
      const rate=probe.variants.find(row=>row.id==="split_ascii_hyphen").delta_per_1000_current_words;
      const label=section.locator('[data-cross-rate="'+key+'"]');
      assert.equal(Number(await label.getAttribute("value")),rate);
      assert.equal(await label.innerText(),rate.toFixed(2).replace(".",","));
    }
    assert.ok(await reader.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
    const region=section.locator('[role="region"]');
    await region.focus();
    assert.ok(await region.evaluate(e=>e===document.activeElement));
    if(viewport.width===390)assert.ok(await region.evaluate(e=>{e.scrollLeft=e.scrollWidth;const ok=e.scrollLeft>0;e.scrollLeft=0;return ok;}));
    await section.screenshot({path:path.join(evidence,"cross-boundaries-"+tag+".png"),animations:"disabled"});
    const link=section.locator('a[download][href="./assets/bely-tolstoy-boundaries-diagnostic.json"]');
    const [download]=await Promise.all([reader.waitForEvent("download"),link.click()]);
    assert.equal(download.suggestedFilename(),"bely-tolstoy-boundaries-diagnostic.json");
    assert.deepEqual(fs.readFileSync(await download.path()),bytes);
  } finally {await context.close();}
}
module.exports={inspectCrossBoundaries};
