/* No-JavaScript branch-root Grin lexical Reader: actual mobile/desktop Chromium. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), http = require("node:http");
const {chromium} = require("playwright");
const root = path.resolve(__dirname, "../build/branch-root-preview");
const screenshots = path.resolve(__dirname, "../build/reader-browser-acceptance");
function server() {
  return http.createServer((req,res) => {
    try {
      const url = new URL(req.url, "http://127.0.0.1");
      if (req.method !== "GET") {res.writeHead(405).end();return;}
      const rel = decodeURIComponent(url.pathname).replace(/^\//,"");
      const file = path.resolve(root, rel || "index.html");
      if (!file.startsWith(root + path.sep) || !fs.statSync(file).isFile()) {
        res.writeHead(404).end();return;
      }
      const type = file.endsWith(".json") ? "application/json" :
        file.endsWith(".csv") ? "text/csv" :
        file.endsWith(".css") ? "text/css" : "text/html";
      res.writeHead(200,{"Content-Type":type+"; charset=utf-8","X-Content-Type-Options":"nosniff","Cache-Control":"no-store"});
      fs.createReadStream(file).pipe(res);
    } catch(_) {res.writeHead(404).end();}
  });
}
async function inspect(browser, origin, tag, width, height) {
  const context = await browser.newContext({javaScriptEnabled:false,viewport:{width,height},reducedMotion:"no-preference"});
  const page = await context.newPage();
  const errors = [],external=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{if(!r.url().startsWith(origin+"/"))external.push(r.url());});
  try {
    const response = await page.goto(origin+"/lexical-grin.html",{waitUntil:"networkidle"});
    assert.equal(response.status(),200,tag+": lexical route");
    assert.match(await page.title(),/Scriptorium/);
    assert.match(await page.locator("h1").innerText(),/Грин/);
    assert.equal(await page.locator("#lex-exact-table tbody tr").count(),5);
    assert.equal(await page.locator("#lex-type-chart span").count(),3);
    assert.equal(await page.locator("#lex-token-chart span").count(),1);
    assert.match(await page.locator(".lex-stats").innerText(),/23,19%/);
    assert.match(await page.locator(".lex-stats").innerText(),/59,84%/);
    assert.match(await page.locator(".lex-stats").innerText(),/0,29/);
    assert.match(await page.locator(".lex-callout").innerText(),/M2: 0\/5/);
    const resource = await page.request.get(origin+"/assets/grin-lexical-diagnostic.json");
    assert.equal(resource.status(),200,tag+": source-free JSON route");
    const data = await resource.json();
    assert.equal(data.status,"DIAGNOSTIC_ONLY");
    assert.equal(data.source_text_included,false);
    assert.equal(data.per_form_data_included,false);
    assert.equal(data.corpus_admission,"NOT_VERIFIED");
    assert.equal(data.aggregate.shared_form_count,5901);
    assert.equal(data.aggregate.token_distribution_overlap_percent,59.843147);
    assert.equal(data.provenance.ci_run_id,45009800452);
    const richnessPath="assets/grin-richness-diagnostic.json";
    const richnessBytes=fs.readFileSync(path.join(root,richnessPath));
    const richnessResource=await page.request.get(origin+"/"+richnessPath);
    assert.equal(richnessResource.status(),200);
    assert.deepEqual(await richnessResource.body(),richnessBytes);
    const richness=JSON.parse(richnessBytes);
    const richnessSection=page.locator("#equal-token-richness");
    assert.equal(await richnessSection.locator("figure").count(),3);
    for(const row of richness.rows){
      const fig=richnessSection.locator('figure[data-sample="'+row.sample_word_tokens+'"]');
      for(const [index,side] of ["left","right"].entries()){
        const value=row[side+"_expected_distinct_forms"];
        assert.equal(Number((await fig.locator('[data-side="'+side+'"]').innerText()).replaceAll(" ","").replace(",",".")),value);
        const ratio=await fig.locator(".lex-meter span").nth(index).evaluate(e=>e.getBoundingClientRect().width/e.parentElement.clientWidth);
        assert.ok(Math.abs(ratio-value/row.sample_word_tokens)<0.002,tag+": richness bar scale");
      }
    }
    const richnessLink=richnessSection.locator('a[download][href="./'+richnessPath+'"]');
    await richnessLink.focus();
    assert.equal(await richnessLink.evaluate(e=>document.activeElement===e),true);
    const richnessDownloadPromise=page.waitForEvent("download");
    await richnessLink.press("Enter");
    const richnessDownload=await richnessDownloadPromise;
    assert.equal(richnessDownload.suggestedFilename(),"grin-richness-diagnostic.json");
    assert.deepEqual(fs.readFileSync(await richnessDownload.path()),richnessBytes);
    // A native download must leave the reader document and all charts intact.
    assert.equal(await richnessDownload.failure(),null,tag+": richness download completed");
    assert.equal(page.isClosed(),false,tag+": reader stays open after JSON download");
    assert.equal(page.url(),origin+"/lexical-grin.html",tag+": reader route after JSON download");
    assert.equal(await richnessSection.count(),1,tag+": richness section after JSON download");
    assert.equal(await richnessSection.isVisible(),true,tag+": richness section remains visible");
    assert.equal(await richnessSection.locator("figure").count(),3,tag+": charts remain attached");
    // Match the existing real full-page capture path. Locator screenshots wait
    // for element stability (which failed in the no-JS Chromium context).
    const capture=await page.screenshot({path:path.join(screenshots,"grin-richness-"+tag+".png"),fullPage:true,animations:"disabled"});
    assert.ok(capture.length>2000,tag+": nonempty full-page richness evidence");
    assert.equal(page.url(),origin+"/lexical-grin.html",tag+": reader route after capture");
    const csvRel="assets/grin-lexical-diagnostic.csv";
    const csvResource=await page.request.get(origin+"/"+csvRel);
    assert.equal(csvResource.status(),200,tag+": CSV route");
    const expectedCsv=fs.readFileSync(path.join(root,csvRel));
    assert.deepEqual(await csvResource.body(),expectedCsv);
    const link=page.locator('a[download][href="./'+csvRel+'"]');
    assert.equal(await link.count(),1);
    const downloadPromise=page.waitForEvent("download");
    await link.click();
    const download=await downloadPromise;
    assert.equal(download.suggestedFilename(),"grin-lexical-diagnostic.csv");
    assert.deepEqual(fs.readFileSync(await download.path()),expectedCsv);
    assert.deepEqual(errors,[]);
    assert.deepEqual(external,[],tag+": no external tracking/fonts/manuscript requests");
    const dims = await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,inner:innerWidth}));
    assert.ok(dims.scroll <= dims.inner+2,tag+": no horizontal overflow "+JSON.stringify(dims));
    await page.screenshot({path:path.join(screenshots,"lexical-grin-"+tag+".png"),fullPage:true,animations:"disabled"});
    // Return from the late download region, not from an already visible header.
    await link.scrollIntoViewIfNeeded();
    assert.ok(await page.evaluate(()=>scrollY>0),tag+": skip focus starts below the header");
    assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).scrollBehavior),"smooth");
    const skip = page.locator(".skip-link").first();
    await skip.focus();
    const geometry = await skip.evaluate(e=>{
      const r=e.getBoundingClientRect(), nav=e.parentElement;
      const n=nav.getBoundingClientRect(), h=document.querySelector(".site-top").getBoundingClientRect();
      return {focused:e===document.activeElement,
        visible:r.top>=-1 && r.bottom<=innerHeight+1 && r.left>=0 && r.right<=innerWidth+1 && r.height>=44,
        hit:e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)),
        flow:getComputedStyle(nav).position==="static" && n.bottom<=h.top+1,
        clip:getComputedStyle(nav).clipPath,
        behavior:getComputedStyle(document.documentElement).scrollBehavior};
    });
    assert.ok(geometry.focused && geometry.visible && geometry.hit && geometry.flow,
      tag+": immediately visible keyboard skip link without overlay "+JSON.stringify(geometry));
    assert.equal(geometry.clip,"none");
    assert.equal(geometry.behavior,"auto",tag+": skip focus scroll is immediate");
    const table = page.locator(".lex-table-scroll");
    const hint = page.locator("#lex-table-help");
    assert.equal(await hint.count(),1,tag+": scroll instruction exists");
    assert.match(await hint.innerText(),/прокрутите таблицу вправо/);
    assert.equal(await table.getAttribute("aria-describedby"),"lex-table-help");
    await table.focus();
    assert.equal(await table.evaluate(e=>e===document.activeElement),true);
    assert.equal(await page.locator(".skip-links").evaluate(e=>getComputedStyle(e).clipPath),"inset(50%)");
    assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).scrollBehavior),"smooth",
      tag+": ordinary scrolling restored after skip focus");
    if(tag==="mobile"){
      const size=await table.evaluate(e=>({visible:e.clientWidth,content:e.scrollWidth}));
      assert.ok(size.content > size.visible+100,tag+": second book requires horizontal scroll");
      await table.press("ArrowRight");
      // Poll from the Node runner: waitForFunction can stall in a no-JS context
      // while native keyboard scrolling continues asynchronously.
      let keyboardMoved=false;
      for(let poll=0;poll<30;poll++){
        const left=await table.evaluate(e=>e.scrollLeft);
        if(left>0){keyboardMoved=true;break;}
        await new Promise(resolve=>setTimeout(resolve,80));
      }
      assert.ok(keyboardMoved,tag+": ArrowRight must move the native scroll region");
      let lastVisible=false;
      for(let step=0;step<20;step++){
        lastVisible=await table.evaluate(e=>{
          const box=e.getBoundingClientRect();
          const last=e.querySelector("thead th:last-child").getBoundingClientRect();
          return last.left>=box.left-2 && last.right<=box.right+2;
        });
        if(lastVisible)break;
        await table.press("ArrowRight");
        await new Promise(resolve=>setTimeout(resolve,80));
      }
      assert.ok(lastVisible,tag+": keyboard arrows must reveal the third column");
      await page.screenshot({path:path.join(screenshots,"lexical-grin-mobile-third-column.png"),animations:"disabled"});
    }
    if(tag==="desktop"){
      await page.emulateMedia({media:"print"});
      const printTable=await table.evaluate(e=>({width:e.clientWidth,content:e.scrollWidth}));
      assert.ok(printTable.content<=printTable.width+2,"Print table must fit its region without horizontal clipping");
      const printColors = await page.locator(".lex-hero h1").evaluate(e => ({
        color: getComputedStyle(e).color,
        background: getComputedStyle(e.parentElement).backgroundColor,
      }));
      assert.equal(printColors.color, "rgb(0, 0, 0)",
        "Print must render the literary hero heading in readable ink");
      const pdf=await page.pdf({path:path.join(screenshots,"lexical-grin-a4.pdf"),format:"A4",printBackground:true});
      assert.ok(pdf.length>2000,"nonempty printable evidence page");
      await page.emulateMedia({media:"screen"});
    }
  } finally {await context.close();}
}
(async()=>{
  assert.ok(fs.existsSync(path.join(root,"lexical-grin.html")));
  assert.ok(fs.existsSync(path.join(root,"assets/grin-lexical-diagnostic.json")));
  fs.mkdirSync(screenshots,{recursive:true});
  const s=server();await new Promise(ok=>s.listen(0,"127.0.0.1",ok));
  let browser;
  try {
    browser=await chromium.launch({headless:true});
    const origin="http://127.0.0.1:"+s.address().port;
    await inspect(browser,origin,"desktop",1440,900);
    await inspect(browser,origin,"mobile",390,844);
    for(const [tag,width,height] of [["desktop",1440,900],["mobile",390,844]]){
      const ctx=await browser.newContext({javaScriptEnabled:false,viewport:{width,height}});
      const page=await ctx.newPage(), external=[];
      page.on("request",r=>{if(!r.url().startsWith(origin+"/"))external.push(r.url());});
      try{
        assert.equal((await page.goto(origin+"/lexical-grin.html")).status(),200);
        await page.locator('a[href="./lexical-pairs.html"]').click();
        assert.match(page.url(),/lexical-pairs\.html$/);
        assert.equal(await page.locator("[data-metric]").count(),6);
        for(const [pair,asset] of [["grin","grin-lexical-diagnostic.json"],["cross","bely-tolstoy-lexical-diagnostic.json"]]){
          const response=await page.request.get(origin+"/assets/"+asset);
          assert.equal(response.status(),200);
          const d=await response.json();
          for(const key of ["type_jaccard_percent","token_distribution_overlap_percent","jensen_shannon_divergence_bits"]){
            const value=page.locator('[data-pair="'+pair+'"][data-metric="'+key+'"]');
            assert.equal(Number(await value.getAttribute("data-value")),d.aggregate[key]);
          }
        }
        assert.equal(await page.locator("#cross-table tbody tr").count(),5);
        assert.equal(await page.locator("#pair-aggregates tbody tr").count(),13);
        const richnessSection=page.locator("#four-work-richness");
        assert.equal(await richnessSection.locator("figure").count(),3);
        for (const asset of ["grin-richness-diagnostic.json","bely-tolstoy-richness-diagnostic.json"]){
          const relative="assets/"+asset;
          const expected=fs.readFileSync(path.join(root,relative));
          const response=await page.request.get(origin+"/"+relative);
          assert.equal(response.status(),200);
          assert.deepEqual(await response.body(),expected);
          const receipt=JSON.parse(expected);
          for(const row of receipt.rows){
            const fig=richnessSection.locator('figure[data-richness-sample="'+row.sample_word_tokens+'"]');
            assert.equal(await fig.locator(".lex-meter").count(),4);
            for(const [index,side] of ["left","right"].entries()){
              const label=fig.locator('[data-richness-work="'+receipt.works[index].id+'"]');
              const value=row[side+"_expected_distinct_forms"];
              assert.equal(Number((await label.innerText()).replaceAll(" ","").replace(",",".")),value);
              const ratio=await label.locator("xpath=../following-sibling::div[1]/span").evaluate(e=>e.getBoundingClientRect().width/e.parentElement.clientWidth);
              assert.ok(Math.abs(ratio-value/row.sample_word_tokens)<0.002,tag+": four-work richness scale");
            }
          }
        }
        const crossRichness="assets/bely-tolstoy-richness-diagnostic.json";
        const richLink=richnessSection.locator('a[download][href="./'+crossRichness+'"]');
        await richLink.focus();
        assert.equal(await richLink.evaluate(e=>document.activeElement===e),true);
        const richPromise=page.waitForEvent("download");
        await richLink.press("Enter");
        const richDownload=await richPromise;
        assert.equal(richDownload.suggestedFilename(),"bely-tolstoy-richness-diagnostic.json");
        assert.deepEqual(fs.readFileSync(await richDownload.path()),fs.readFileSync(path.join(root,crossRichness)));
        assert.equal(await richDownload.failure(),null);
        assert.equal(page.url(),origin+"/lexical-pairs.html");
        assert.equal(await richnessSection.locator("figure").count(),3);
        await require("./contiguous_richness_browser.cjs").inspectContiguous(page,origin,root);
        const pairCsv = "assets/lexical-pairs.csv";
        const pairCsvExpected = fs.readFileSync(path.join(root,pairCsv));
        const pairCsvResponse = await page.request.get(origin+"/"+pairCsv);
        assert.equal(pairCsvResponse.status(),200);
        assert.deepEqual(await pairCsvResponse.body(),pairCsvExpected);
        const pairDownloadPromise = page.waitForEvent("download");
        await page.locator('a[href="./assets/lexical-pairs.csv"][download]').click();
        const pairDownload = await pairDownloadPromise;
        assert.equal(pairDownload.suggestedFilename(),"lexical-pairs.csv");
        assert.deepEqual(fs.readFileSync(await pairDownload.path()),pairCsvExpected);
        assert.deepEqual(external,[]);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await page.locator('[aria-label="Полная таблица двух пар"]').focus();
        assert.equal(await page.locator('[aria-label="Полная таблица двух пар"]').evaluate(e=>e===document.activeElement),true);
        await page.screenshot({path:path.join(screenshots,"lexical-pairs-"+tag+".png"),fullPage:true});
        await require("./pages_robinson_pair_check.cjs").inspectRobinson(page,origin,screenshots,tag);
        await require("./pages_klim_samgin_check.cjs").inspectSamgin(page,origin,screenshots,tag);
        await require("./pages_dash_comparison_check.cjs").inspectDash(page,origin,screenshots,tag);
      }finally{await ctx.close();}
    }
    console.log("Grin lexical branch-root Chromium PASS: desktop/mobile/no-JS, exact data, keyboard, print; LIVE_NOT_VERIFIED.");
  } finally {if(browser)await browser.close();await new Promise(ok=>s.close(ok));}
})().catch(e=>{console.error(e);process.exitCode=1;});
