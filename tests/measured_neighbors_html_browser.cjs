/* Actual offline metric-neighbor HTML acceptance, not public Pages. */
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
const cli = ["-c", "from scriptorium.cli import main; raise SystemExit(main())", "metric-neighbors"];
const annaReceipt = path.join(root, "benchmarks", "fantlab", "work270306-current-profile-diagnostic.json");
const annaReceiptBlob = "7a6c6fd90f90be42465638017ab4872a54029463";
const labels = {
  "fantlab.dialogue.share_percent": "Dialogue share",
  "fantlab.general.mean_sentence_length_chars": "Sentence length",
  "fantlab.punctuation.comma.per_1000_words": "Comma rate"
};
function name(book) {
  return book.display_title + " — " + book.display_author +
    (book.translator ? " / translator: " + book.translator.name : "");
}
async function inspect(page, url, expected, label) {
  const unexpected = [];
  page.on("request", r => {if (r.url() !== url) unexpected.push(r.url());});
  await page.goto(url, {waitUntil:"load"});
  assert.match(await page.title(), /Metric neighbors.*Scriptorium/);
  assert.match(await page.locator(".notice").innerText(), /DIAGNOSTIC_ONLY.*M2 0\/5/);
  const tables = page.locator("table");
  const names = [expected.anchor, ...expected.neighbors.map(n=>n.edition)];
  const rows = [[name(expected.anchor), ...expected.metrics.map(m=>m.anchor_value ?? "NOT_RUN"), "Anchor"],
    ...expected.neighbors.map(n=>[name(n.edition), ...n.values.map(v=>v ?? "NOT_RUN"), n.distance])];
  const wanted = [{caption:"Anchor and ranked compatible editions",
    headers:["Edition","Dialogue (%)","Sentence (characters)","Commas / 1000 words","Distance"], rows}];
  const audit = expected.sensitivity;
  assert.equal(await page.getByRole("heading",{name:"Metric sensitivity",exact:true}).count(), audit ? 1 : 0);
  if (audit) {
    for (const fold of audit.folds) {
      names.push(...fold.neighbors.map(n=>n.edition));
      if (fold.neighbors.length) wanted.push({
        caption:"Ranking without "+labels[fold.omitted_metric_id],
        headers:["Rank","Edition","Distance"],
        rows:fold.neighbors.map((n,i)=>[String(i+1),name(n.edition),n.distance])
      });
    }
  }
  const poolAudit = expected.pool_sensitivity;
  assert.equal(await page.getByRole("heading",{name:"Catalogue sensitivity",exact:true}).count(), poolAudit ? 1 : 0);
  if (poolAudit && poolAudit.folds.length) {
    const byKey = new Map(names.map(b=>[b.key,b]));
    const editionName = key => key === null ? "NOT_RUN" : name(byKey.get(key));
    wanted.push({caption:"Leave-one-edition-out results",
      headers:["Omitted edition","Fixed-scale first","Recomputed first","Max rank shift","Status"],
      rows:poolAudit.folds.map(f=>[editionName(f.omitted_key),editionName(f.fixed_first_key),
        editionName(f.recomputed_first_key),String(f.max_rank_shift ?? "NOT_RUN"),f.status])});
  }
  if (expected.ranges) wanted.push({
    caption:"Exact normalization ranges (rational values)",
    headers:["Metric","Minimum","Maximum"],
    rows:expected.ranges.map((v,i)=>[labels[expected.metrics[i].id],v.minimum,v.maximum])
  });
  assert.equal(await tables.count(), wanted.length);
  for (const [i,t] of wanted.entries()) {
    const table = tables.nth(i);
    assert.equal(await table.locator("caption").textContent(),t.caption);
    assert.deepEqual(await table.locator("thead th[scope=col]").allTextContents(),t.headers);
    assert.deepEqual(await table.locator("tbody tr").evaluateAll(rs=>rs.map(r=>
      Array.from(r.children,c=>c.querySelector(".cell-value")?.textContent ?? c.textContent))),t.rows);
    assert.equal(await table.locator("tbody th[scope=row]").count(),t.rows.length);
    const stacked = t.caption === wanted[0].caption || t.caption.startsWith("Exact normalization ranges") || t.caption === "Leave-one-edition-out results";
    assert.equal(await table.getAttribute("class"),stacked?"stacked-table":"ranking-table");
    assert.equal(await table.getAttribute("role"),"table");
    if (stacked) {
      const narrow = label.endsWith("-mobile") || label.endsWith("-narrow");
      const layouts = await table.locator("tbody tr").evaluateAll(rs=>rs.map(r=>({
        row:getComputedStyle(r).display,
        width:r.getBoundingClientRect().width,
        heading:r.firstElementChild.getBoundingClientRect().width,
        cells:Array.from(r.querySelectorAll("td"),c=>({
          display:getComputedStyle(c).display,
          label:c.querySelector(".mobile-label").textContent,
          hidden:c.querySelector(".mobile-label").getAttribute("aria-hidden"),
          labelDisplay:getComputedStyle(c.querySelector(".mobile-label")).display,
          valueWidth:c.querySelector(".cell-value").getBoundingClientRect().width
        }))
      })));
      for (const row of layouts) {
        assert.deepEqual(row.cells.map(c=>c.label),t.headers.slice(1));
        assert.ok(row.cells.every(c=>c.hidden==="true"));
        assert.equal(row.row,narrow?"block":"table-row");
        assert.ok(row.cells.every(c=>c.labelDisplay===(narrow?"block":"none")));
        if(narrow) {
          assert.ok(row.heading>=row.width-3,label+": full-width edition/metric name");
          assert.ok(row.cells.every(c=>c.display==="grid" && c.valueWidth>=130),
            label+": insufficient room for exact numeric values "+JSON.stringify(row));
        }
      }
    }
  }
  const mainText = await page.locator("main").textContent();
  if(expected.rank_scope==="all-compatible-peers") assert.ok(mainText.includes("Return every compatible peer"));
  for (const fragment of [expected.status,expected.snapshot_git_blob_sha1,
      expected.source_snapshot_git_blob_sha1,expected.profile_correction_evidence_url,
      "Compatible complete pool (including anchor if eligible): "+(expected.pool_keys.join(", ")||"none"),
      "Excluded mixed profiles: "+(expected.excluded_mixed_profile_keys.join(", ")||"none"),
      "Excluded missing metrics: "+(expected.excluded_missing_keys.join(", ")||"none")]) {
    assert.ok(mainText.includes(fragment), label+": missing evidence "+fragment);
  }
  if (expected.anna_current_receipt_url) {
    assert.equal(expected.anna_current_receipt_git_blob_sha1, annaReceiptBlob);
    for (const fragment of ["Snapshot mode: current Anna replay (not historical measurements).",
        expected.anna_current_receipt_url, annaReceiptBlob]) {
      assert.ok(mainText.includes(fragment), label+": missing current replay evidence "+fragment);
    }
  } else {
    assert.ok(!mainText.includes("Snapshot mode: current Anna replay"));
  }
  if (!expected.neighbors.length) assert.ok(mainText.includes("No ranked compatible peers."));
  if (audit) {
    const verdict = v=>v===null?"NOT_RUN":v?"Yes":"No";
    assert.ok(mainText.includes("First neighbor retained in all folds: "+verdict(audit.baseline_top1_retained_in_all_folds)));
    assert.ok(mainText.includes("Top-three membership retained in all folds (ignoring order): "+verdict(audit.baseline_top3_membership_retained_in_all_folds)));
    for (const f of audit.folds) assert.ok(mainText.includes("Without "+labels[f.omitted_metric_id]+"Status: "+f.status));
  }
  if (poolAudit) {
    const section = page.locator("section").filter({has:page.getByRole("heading",{name:"Catalogue sensitivity",exact:true})});
    const body = await section.textContent();
    assert.ok(body.includes(poolAudit.method));
    assert.ok(body.includes("Status: "+poolAudit.status));
    assert.ok(body.includes("First-neighbor changes when the original winner survives: "+
      poolAudit.winner_preserving_changes+" / "+poolAudit.winner_preserving_ranked_folds+" ranked folds; "+
      poolAudit.winner_preserving_unranked_folds+" unranked winner-preserving folds. Maximum rank shift: "+
      (poolAudit.max_rank_shift ?? "NOT_RUN")+"."));
    if (!poolAudit.folds.length) assert.ok(body.includes("No eligible folds."));
  }
  assert.equal(await page.locator("script,link,img,iframe,object,embed,form,[href],[src]").count(),0);
  const details = page.locator("details");
  assert.equal(await details.count(),1);
  assert.equal(await details.getAttribute("open"),null);
  if (!label.endsWith("-print"))
    await page.screenshot({path:path.join(evidence,"neighbor-"+label+".png"),fullPage:true});
  await page.keyboard.press("Tab");
  const summary = details.locator("summary");
  assert.equal(await summary.evaluate(n=>n===document.activeElement),true);
  assert.equal(await summary.evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
  await page.keyboard.press("Enter");
  assert.equal(await details.getAttribute("open"),"");
  const unique = [...new Map(names.map(b=>[b.key,b])).values()];
  assert.equal(await details.locator("dl").count(),unique.length);
  assert.deepEqual(await details.locator("h3").allTextContents(),unique.map(name));
  for (const [i,b] of unique.entries()) {
    const dl=details.locator("dl").nth(i);
    assert.ok(await dl.isVisible());
    const values=await dl.locator("dd").allTextContents();
    for (const v of [b.key,b.edition_id,b.source_sha256,b.blob_sha1,b.evidence_url,...Object.values(b.profiles)])
      assert.ok(values.includes(v),label+": missing edition provenance");
  }
  const dims=await page.evaluate(()=>({
    width:document.documentElement.scrollWidth, viewport:innerWidth,
    tables:Array.from(document.querySelectorAll("table"),n=>[n.scrollWidth,n.clientWidth])
  }));
  assert.ok(dims.width<=dims.viewport+2 && dims.tables.every(([w,c])=>w<=c+2),
    label+": overflow "+JSON.stringify(dims));
  if (label.endsWith("-print")) {
    await page.pdf({path:path.join(evidence,"neighbor-"+label+".pdf"),format:"A4",
      printBackground:true,margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
  } else {
    await page.screenshot({path:path.join(evidence,"neighbor-"+label+"-expanded.png"),fullPage:true});
  }
  assert.deepEqual(unexpected,[],label+": no external requests");
}

async function main() {
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"scriptorium-neighbor-"));
  let browser;
  try {
    fs.mkdirSync(evidence,{recursive:true});
    browser=await chromium.launch({headless:true});
    for (const [tag,args] of [
      ["waves",["waves","--sensitivity"]],
      ["waves-expanded",["waves","--sensitivity","--expanded-beketova"]],
      ["anna",["anna","--sensitivity"]],
      ["anna-current",["anna","--sensitivity","--current-anna-receipt",annaReceipt]],
      ["anna-current-expanded",["anna","--sensitivity","--expanded-beketova","--current-anna-receipt",annaReceipt]],
      ["beketova-baseline",["beketova","--expanded-beketova"]],
      ["waves-expanded-all",["waves","--sensitivity","--expanded-beketova","--all-peers"]],
      ["anna-all",["anna","--sensitivity","--all-peers"]],
      ["anna-current-all",["anna","--sensitivity","--current-anna-receipt",annaReceipt,"--all-peers"]],
      ["anna-current-expanded-all",["anna","--sensitivity","--expanded-beketova","--current-anna-receipt",annaReceipt,"--all-peers"]],
      ["pool-waves",["waves","--pool-sensitivity"]],
      ["pool-anna-current-expanded",["anna","--pool-sensitivity","--expanded-beketova","--current-anna-receipt",annaReceipt]],
      ["pool-anna-historical",["anna","--pool-sensitivity"]]
    ]) {
      const expected=JSON.parse(execFileSync("python",[...cli,...args,"--format","json"],
        {cwd:root,encoding:"utf8"}));
      const allPeers=args.includes("--all-peers");
      const historicalAnna=args[0]==="anna" && !args.includes("--current-anna-receipt");
      assert.equal(expected.status,historicalAnna?"NO_COMPATIBLE_PEERS":"RANKED");
      if(allPeers) {
        assert.equal(expected.rank_scope,"all-compatible-peers");
        assert.match(expected.schema,/-all-peers-v1$/);
        assert.match(expected.method,/Return every compatible peer/);
        const count=historicalAnna?0:expected.pool_keys.length-1;
        assert.equal(expected.neighbors.length,count);
        const baseline=JSON.parse(execFileSync("python",[...cli,...args.filter(a=>a!=="--all-peers"),"--format","json"],
          {cwd:root,encoding:"utf8"}));
        assert.deepEqual(expected.neighbors.slice(0,3),baseline.neighbors);
        assert.equal(expected.sensitivity.status,baseline.sensitivity.status);
        assert.equal(expected.sensitivity.baseline_top1_retained_in_all_folds,baseline.sensitivity.baseline_top1_retained_in_all_folds);
        assert.equal(expected.sensitivity.baseline_top3_membership_retained_in_all_folds,baseline.sensitivity.baseline_top3_membership_retained_in_all_folds);
        assert.equal(expected.sensitivity.folds.length,baseline.sensitivity.folds.length);
        for(const [i,fold] of expected.sensitivity.folds.entries()) {
          assert.equal(fold.neighbors.length,count);
          assert.deepEqual(fold.neighbors.slice(0,3),baseline.sensitivity.folds[i].neighbors);
        }
      }
      if(args.includes("--pool-sensitivity")) {
        assert.equal(expected.rank_scope,"all-compatible-peers");
        assert.match(expected.schema,/-all-peers-v1-pool-sensitivity-v1$/);
        assert.equal(expected.sensitivity,undefined);
        const baseline=JSON.parse(execFileSync("python",[...cli,...args.filter(a=>a!=="--pool-sensitivity"),"--all-peers","--format","json"],
          {cwd:root,encoding:"utf8"}));
        assert.deepEqual(expected.neighbors,baseline.neighbors);
        assert.deepEqual(expected.ranges,baseline.ranges);
        assert.deepEqual(expected.pool_keys,baseline.pool_keys);
        const pool=expected.pool_sensitivity;
        assert.equal(pool.status,historicalAnna?"NOT_RUN":"COMPLETE");
        assert.deepEqual(pool.folds.map(f=>f.omitted_key),
          historicalAnna?[]:expected.pool_keys.filter(k=>k!==expected.anchor.key));
        if(!historicalAnna) assert.equal(pool.folds.filter(f=>f.baseline_winner_removed).length,1);
      }
      if(tag.startsWith("anna-current")) {
        assert.equal(expected.schema,"scriptorium-measured-neighbors-current-sensitivity-v1"+(allPeers?"-all-peers-v1":""));
        assert.equal(expected.pool_keys.length,11);
        assert.deepEqual(expected.excluded_mixed_profile_keys,[]);
        assert.deepEqual(expected.excluded_missing_keys,[]);
        assert.equal(expected.anchor.blob_sha1,annaReceiptBlob);
        assert.deepEqual(expected.neighbors.slice(0,3).map(n=>[n.edition.key,n.distance]),
          [["waves","0.066010"],["resurrection","0.131704"],["karamazov","0.143697"]]);
        assert.equal(expected.sensitivity.status,"COMPLETE");
        assert.equal(expected.sensitivity.folds.length,3);
      }
      const report=path.join(temp,tag+".html");
      execFileSync("python",[...cli,...args,"--format","html","--output",report],{cwd:root});
      for (const [label,width,height] of [
        ["desktop",1280,900],["mobile",390,844],["narrow",320,700],["print",718,1047]
      ]) {
        const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
          javaScriptEnabled:false,offline:true});
        try {
          if(label==="print") await page.emulateMedia({media:"print"});
          await inspect(page,pathToFileURL(report).href,expected,tag+"-"+label);
        } finally {await page.close();}
      }
    }
    console.log("Standalone metric-neighbor Chromium PASS: both pinned snapshots, current Anna in both catalogue variants, all-peer and top-three modes, exact ordered rows, metric and catalogue omission folds, no-peer and baseline-only states, edition provenance, native keyboard, desktop/mobile/320px/A4, no external requests.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
