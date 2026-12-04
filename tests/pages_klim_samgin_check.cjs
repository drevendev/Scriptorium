"use strict";
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
async function inspectSamgin(page,origin,evidence,tag){
  const fresh=await page.context().browser().newContext({javaScriptEnabled:false,viewport:page.viewportSize(),reducedMotion:"reduce"});
  try{
    const reader=await fresh.newPage();
    assert.equal((await reader.goto(origin+"/")).status(),200);
    const entry=reader.locator('a[href="./klim-samgin.html"]');
    assert.equal(await entry.count(),1);
    await entry.click();
    assert.match(reader.url(),/klim-samgin\.html$/);
    const bytes=fs.readFileSync(path.resolve(__dirname,"../assets/klim-samgin-diagnostic.json"));
    const data=JSON.parse(bytes);
    const actualLexemes=[...bytes.toString("utf8").matchAll(/"actual": (null|-?\d+(?:\.\d+)?),/g)].map(m=>m[1]);
    assert.equal(await reader.locator("tr[data-metric]").count(),29);
    for(const [i,row] of data.metric_rows.entries()){
      const tr=reader.locator('tr[data-metric="'+row.metric_id+'"]');
      for(const [field,value] of [["actual",actualLexemes[i]==="null"?null:actualLexemes[i]],["reference",row.fantlab_display],["delta",row.actual_minus_fantlab_display_decimal]])
        assert.equal(await tr.locator('[data-field="'+field+'"]').innerText(),value??"Нет данных");
    }
    assert.equal(await reader.locator("[data-chart]").count(),3);
    for(const chart of await reader.locator("[data-chart]").all()){
      const key=await chart.getAttribute("data-chart");
      const source=data.metric_rows.find(x=>x.metric_id===key);
      assert.equal(Number(await chart.locator('[data-field="actual"]').getAttribute("data-value")),source.actual);
      assert.equal(await chart.locator('[data-field="reference"]').getAttribute("data-value"),source.fantlab_display);
    }
    assert.ok(await reader.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
    await reader.locator(".sg-table").focus();
    assert.ok(await reader.locator(".sg-table").evaluate(e=>e===document.activeElement));
    await reader.screenshot({path:path.join(evidence,"samgin-"+tag+".png"),fullPage:true,animations:"disabled"});
    const link=reader.locator('a[download][href="./assets/klim-samgin-diagnostic.json"]');
    const [download]=await Promise.all([reader.waitForEvent("download"),link.click()]);
    assert.equal(download.suggestedFilename(),"klim-samgin-diagnostic.json");
    assert.deepEqual(fs.readFileSync(await download.path()),bytes);
  } finally {await fresh.close();}
}
module.exports={inspectSamgin};
