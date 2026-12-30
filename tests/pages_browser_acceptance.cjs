/* Real Chromium acceptance for the branch-root Reader, not a mockup or live-deploy claim. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const http = require("node:http");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../build/branch-root-preview");
const output = path.resolve(__dirname, "../build/reader-browser-acceptance");
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".csv": "text/csv; charset=utf-8",
};

function contrastRatio(foreground, background) {
  function luminance(color) {
    const parts = color.match(/\d+(?:\.\d+)?/g);
    assert.ok(parts && parts.length >= 3, "Expected computed RGB color");
    const [r, g, b] = parts.slice(0, 3).map(Number).map(value => {
      const x = value / 255;
      return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126*r + 0.7152*g + 0.0722*b;
  }
  const a = luminance(foreground), b = luminance(background);
  return (Math.max(a,b) + 0.05) / (Math.min(a,b) + 0.05);
}

async function checkChartStripeContrast(page, label) {
  const details = page.locator(".chart-table");
  const wasOpen = await details.evaluate(node => node.open);
  await details.evaluate(node => { node.open = true; });
  const row = await page.locator("#chart-table-rows tr:nth-child(2)").evaluate(node => ({
    background: getComputedStyle(node).backgroundColor,
    foregrounds: [...node.cells].map(cell => getComputedStyle(cell).color),
  }));
  for (const foreground of row.foregrounds)
    assert.ok(contrastRatio(foreground, row.background) >= 4.5,
      label + ": chart striped table text must meet 4.5:1; got " +
      contrastRatio(foreground, row.background).toFixed(2));
  const evidenceLinks = await page.locator("#chart-table-rows th a").evaluateAll(links =>
    links.map(link => link.getAttribute("href")));
  const bookEvidence = await page.locator("#books .book[data-status='measured'] a[data-book]").evaluateAll(links =>
    links.map(link => link.getAttribute("href")));
  assert.equal(evidenceLinks.length, 11, label + ": chart evidence links for all measured editions");
  assert.deepEqual([...evidenceLinks].sort(), [...bookEvidence].sort(),
    label + ": chart and catalogue must use identical source-backed evidence URLs");
  await details.evaluate((node, open) => { node.open = open; }, wasOpen);
}

// Test actual keyboard focus rings against the surface underneath their outline.
async function checkKeyboardFocusContrast(page, label) {
  const chart = page.locator(".chart-table");
  const wasOpen = await chart.evaluate(node => node.open);
  await chart.evaluate(node => { node.open = true; });
  await chart.locator("summary").focus();
  await page.keyboard.press("Tab");
  const dark = await page.locator(".chart-table .table-region").evaluate(node => {
    const ring = getComputedStyle(node);
    return {
      focused: node === document.activeElement,
      style: ring.outlineStyle, pixels: parseFloat(ring.outlineWidth),
      ring: ring.outlineColor,
      surface: getComputedStyle(node.closest(".hero-visual")).backgroundColor,
    };
  });
  assert.equal(dark.focused, true, label + ": Tab reaches the dark chart table");
  assert.equal(dark.style, "solid", label + ": dark focus ring is visible");
  assert.ok(dark.pixels >= 3, label + ": dark focus ring thickness");
  assert.ok(contrastRatio(dark.ring, dark.surface) >= 3,
    label + ": dark focus ring must reach 3:1, got " +
    contrastRatio(dark.ring, dark.surface).toFixed(2));
  await chart.evaluate((node, open) => { node.open = open; }, wasOpen);

  await page.locator("#hero-title").click();
  await page.keyboard.press("/");
  const light = await page.locator("#catalog-search").evaluate(node => {
    const ring = getComputedStyle(node);
    return {
      focused: node === document.activeElement,
      style: ring.outlineStyle, pixels: parseFloat(ring.outlineWidth),
      ring: ring.outlineColor,
      surface: getComputedStyle(node.closest(".catalog-tools")).backgroundColor,
    };
  });
  assert.equal(light.focused, true, label + ": shortcut focuses catalogue search");
  assert.equal(light.style, "solid", label + ": light focus ring is visible");
  assert.ok(light.pixels >= 3, label + ": light focus ring thickness");
  assert.ok(contrastRatio(light.ring, light.surface) >= 3,
    label + ": light focus ring must reach 3:1, got " +
    contrastRatio(light.ring, light.surface).toFixed(2));
}

async function checkCurrentVoiceLink(page, origin, destination) {
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.locator('a[href="current.html"]').click();
  assert.equal(new URL(page.url()).pathname, new URL(origin + "/voice/current.html").pathname);
  assert.match(await page.title(), /Scriptorium.*v4/);
  assert.equal(await page.locator("tbody th[scope=row]").count(), 32);
  assert.equal(await page.locator("details").count(), 6);
  assert.match(await page.locator(".notice").innerText(), /M2: 0\/5/);
  const dims = await page.evaluate(() => ({width:document.documentElement.scrollWidth, viewport:innerWidth}));
  assert.ok(dims.width <= dims.viewport + 2, JSON.stringify(dims));
  await page.screenshot({path:destination, fullPage:true, animations:"disabled"});
}

function staticServer() {
  return http.createServer((req, res) => {
    try {
      const request = new URL(req.url, "http://127.0.0.1");
      if (req.method !== "GET" || request.pathname.includes("\0")) {
        res.writeHead(405).end(); return;
      }
      const name = decodeURIComponent(request.pathname);
      const relative = name.endsWith("/") ? name + "index.html" : name;
      const filename = path.resolve(root, "." + relative);
      if (!filename.startsWith(root + path.sep) || !fs.statSync(filename).isFile()) {
        res.writeHead(404).end(); return;
      }
      res.writeHead(200, {
        "Content-Type": types[path.extname(filename)] || "application/octet-stream",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      fs.createReadStream(filename).pipe(res);
    } catch (_) {
      res.writeHead(404).end();
    }
  });
}

// Keep the introduction at the top even as the measured chart grows.
async function checkHeroAlignment(page, label) {
  const geometry = await page.evaluate(() => {
    const copy = document.querySelector(".hero-copy").getBoundingClientRect();
    const chart = document.querySelector(".hero-visual").getBoundingClientRect();
    return {
      stacked: matchMedia("(max-width: 1000px)").matches,
      copyTop: copy.top, copyBottom: copy.bottom, copyRight: copy.right,
      chartTop: chart.top, chartLeft: chart.left,
    };
  });
  if (geometry.stacked) {
    assert.ok(geometry.chartTop >= geometry.copyBottom - 1,
      label + ": chart follows the introduction on narrow screens");
  } else {
    assert.ok(Math.abs(geometry.copyTop - geometry.chartTop) <= 1,
      label + ": introduction and chart must start together; got " + JSON.stringify(geometry));
    assert.ok(geometry.copyRight <= geometry.chartLeft + 1,
      label + ": desktop introduction must not overlap the chart");
  }
}

// Keep hidden keyboard shortcuts out of tall screenshots and normal reading.
async function checkSkipNavigation(page, origin, label) {
  await page.goto(origin + "/", { waitUntil: "networkidle" });
  const state = () => page.locator(".skip-links").evaluate(nav => {
    const css = getComputedStyle(nav);
    const rect = nav.getBoundingClientRect();
    const header = document.querySelector(".site-top").getBoundingClientRect();
    return { position: css.position, clip: css.clipPath, overflow: css.overflow,
      bottom: rect.bottom, headerTop: header.top,
      linksFit: [...nav.querySelectorAll("a")].every(link => {
        const r = link.getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth + 1 && r.height >= 44;
      }) };
  });
  const hidden = await state();
  assert.equal(hidden.position, "absolute", label + ": no fixed screenshot overlay");
  assert.equal(hidden.clip, "inset(50%)", label + ": unfocused shortcuts clipped");
  assert.equal(hidden.overflow, "hidden");
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").getAttribute("href"), "#main");
  const shown = await state();
  assert.equal(shown.position, "static", label + ": focused shortcuts participate in layout");
  assert.equal(shown.clip, "none");
  assert.ok(shown.bottom <= shown.headerTop + 1, label + ": no header overlap");
  assert.ok(shown.linksFit, label + ": all shortcut targets fit viewport");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").getAttribute("href"), "#pairs");
  await page.keyboard.press("Enter");
  assert.equal(await page.locator(":focus").getAttribute("id"), "pairs");
  const after = await state();
  assert.equal(after.position, "absolute");
  assert.equal(after.clip, "inset(50%)", label + ": shortcuts hidden after native jump");
  assert.equal(new URL(page.url()).hash, "#pairs");
  await page.emulateMedia({ media: "print" });
  assert.equal(await page.locator(".skip-links").evaluate(n => getComputedStyle(n).display), "none");
  await page.emulateMedia({ media: "screen" });
}

async function inspectHome(page, origin, tag, evidenceDir = output) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const response = await page.goto(origin + "/", { waitUntil: "networkidle" });
  assert.equal(response.status(), 200, tag + ": homepage HTTP");
  assert.match(await page.title(), /Scriptorium/);
  await page.waitForFunction(() => !document.querySelector("#export-button").disabled,
    null, { timeout: 20000 });
  assert.equal(await page.locator("#reader-data-status").getAttribute("data-state"),
    "ready", tag + ": verified snapshot enables controls");
  assert.match(await page.locator("#reader-data-status").innerText(), /11 измеренных редакций/);
  await checkHeroAlignment(page, tag);
  for (const id of ["pair-historical-profile-warning", "measurement-historical-profile-warning"]) {
    const warning = page.locator("#" + id);
    assert.ok(await warning.isVisible(), tag + ": historical profile warning visible");
    assert.match(await warning.innerText(), /metrics-v3 \/ punctuation-v1/);
    assert.match(await warning.innerText(), /v4 \/ v2/);
  }
  assert.equal(await page.locator("#pair-historical-profile-warning a").getAttribute("href"),
    "./dash-comparison.html");
  // The actual Reader table, not a reimplemented filter: unordered words,
  // honest zero-result feedback, and restoration of all frozen Anna rows.
  const metricSearch=page.locator("#search-metric");
  await metricSearch.fill("1000   ЗАПЯТЫЕ");
  assert.equal(await page.locator("#measurement-rows tr").count(),1,tag+": metric multi-term result");
  assert.match(await page.locator("#measurement-rows tr").innerText(),
    /fantlab\.punctuation\.comma\.per_1000_words/);
  await metricSearch.fill("запятые несуществующее");
  assert.match(await page.locator("#measurement-rows").innerText(),/Ничего не найдено/);
  await metricSearch.fill("");
  assert.equal(await page.locator("#measurement-rows tr").count(),28,tag+": metric clear");
  await checkChartStripeContrast(page, tag + " screen");
  await checkKeyboardFocusContrast(page, tag + " keyboard");
  // Exercise the real slash-to-search and Escape-to-clear flow on both viewports.
  await page.locator("#hero-title").click();
  await page.keyboard.press("/");
  assert.equal(await page.locator("#catalog-search").evaluate(node =>
    node === document.activeElement), true, tag + ": slash focuses catalogue search");
  await page.locator("#catalog-search").fill("Дефо");
  assert.match(await page.locator("#catalog-filter-status").innerText(), /1 из 13/);
  await page.keyboard.press("/");
  assert.equal(await page.locator("#catalog-search").inputValue(), "Дефо/",
    tag + ": typing slash inside search is not hijacked");
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("#catalog-search").inputValue(), "",
    tag + ": Escape clears only catalogue query");
  assert.match(await page.locator("#catalog-filter-status").innerText(), /13 из 13/);
  // Exercise the shipped handler with a deterministic browser clipboard spy.
  await page.locator("#catalog-filter").selectOption("translated");
  await page.locator("#catalog-search").fill("Шишмарёва");
  await page.evaluate(() => {
    Object.defineProperty(navigator,"clipboard",{configurable:true,value:{
      writeText:async url=>{window.__scriptoriumCatalogCopied=url;}
    }});
  });
  assert.equal(await page.locator("#copy-catalog-link").isEnabled(),true);
  await page.locator("#copy-catalog-link").click();
  const copiedCatalog=await page.evaluate(()=>window.__scriptoriumCatalogCopied);
  assert.match(copiedCatalog,/catalog=translated/);
  assert.match(copiedCatalog,/#books$/);
  assert.equal(new URL(copiedCatalog).searchParams.get("q"),"Шишмарёва");
  assert.match(await page.locator("#copy-catalog-feedback").innerText(),/скопирована/);
  await page.locator("#catalog-search").fill("Верн");
  assert.equal(await page.locator("#copy-catalog-feedback").innerText(),"");
  await page.locator("#catalog-clear").click();
  assert.match(await page.locator("#catalog-filter-status").innerText(), /13 из 13/);
  assert.match(await page.locator("#table-status").innerText(), /M2 0\/5/);
  assert.equal(await page.locator("#choose-book option").count(), 11);
  const excerpt = page.locator("#trusov-excerpt");
  assert.equal(await excerpt.getAttribute("data-coverage"), "incomplete");
  // The historical coverage disclosure embeds a separate three-row table:
  // count only metric rows, not all nested table descendants.
  assert.equal(await excerpt.locator('tr[data-excerpt-metric]').count(), 8);
  const coverage = page.locator("#trusov-coverage");
  assert.equal(await coverage.count(), 1, tag + ": historical Page coverage disclosure");
  assert.equal(await coverage.evaluate(node => node.open), false);
  // Native details must be operable by keyboard on both desktop and mobile.
  await coverage.locator("summary").focus();
  await page.keyboard.press("Enter");
  assert.equal(await coverage.evaluate(node => node.open), true,
    tag + ": keyboard opens no-JS Page coverage details");
  assert.deepEqual(await coverage.locator("tbody tr[data-trusov-range]").evaluateAll(rows =>
    rows.map(row => [
      row.dataset.trusovRange, Number(row.dataset.pageFirst),
      Number(row.dataset.pageLast), Number(row.dataset.pageCount),
      row.dataset.coverageStatus,
    ])), [
      ["opening", 2, 2, 1, "not-run"],
      ["interior", 3, 147, 145, "incomplete-excerpt"],
      ["ending", 148, 151, 4, "not-run"],
    ], tag + ": historical Page intervals and evidence statuses");
  assert.match(await coverage.innerText(), /не доля полного текста по символам/);
  assert.equal(await coverage.locator('a[href$=".page-graph.json"]').count(), 1);
  await coverage.screenshot({ path: path.join(evidenceDir, tag + "-trusov-coverage.png"),
    animations: "disabled" });
  // The excerpt's visible download must work on the real staged AND public
  // Reader; a valid panel with a broken CSV route is not functional delivery.
  const excerptExport = excerpt.locator('a[download][href="./assets/trusov-1775-interior-metrics.csv"]');
  assert.equal(await excerptExport.count(), 1, tag + ": source-bound CSV download link");
  const downloadReady = page.waitForEvent("download");
  await excerptExport.click();
  const downloaded = await downloadReady;
  assert.equal(downloaded.suggestedFilename(), "trusov-1775-interior-metrics.csv",
    tag + ": actual CSV download action");
  const csvResponse = await page.context().request.get(
    origin + "/assets/trusov-1775-interior-metrics.csv");
  assert.equal(csvResponse.status(), 200, tag + ": Trusov CSV route");
  const csvLines = (await csvResponse.text()).trimEnd().split("\n");
  assert.equal(csvLines.length, 30, tag + ": header plus 29 metrics");
  assert.match(csvLines[0], /^metric_id,actual,unit,/);
  assert.ok(csvLines.some(line => line.startsWith("fantlab.general.characters,303882,")));
  assert.ok(csvLines.some(line => line.startsWith("fantlab.vocabulary.active_dictionary,,")));
  assert.match(await excerpt.innerText(), /303 882/);
  assert.match(await excerpt.innerText(), /не полный перевод/);
  assert.match(await excerpt.innerText(), /M2: 0\/5/);
  assert.equal(await page.locator('[data-translation-witness="trusov"]').getAttribute("data-analysis-status"), "unmeasured");
  await page.locator("#choose-book").selectOption("shishmareva");
  assert.match(await page.locator("#table-caption").innerText(), /Робинзон/);
  await page.locator("#choose-book").selectOption("anna");
  await page.locator("#pair-left").selectOption("anna");
  await page.locator("#pair-right").selectOption("beketova");
  assert.match(await page.locator("#pair-status").innerText(), /7 из 9/);
  assert.match(await page.locator("#pair-status").innerText(), /слева 0, справа 2/);
  // Primary selection precedes secondary share/preset actions in DOM and keyboard order.
  assert.equal(await page.locator("#pair-left").evaluate(node => {
    const after = selector => Boolean(node.compareDocumentPosition(document.querySelector(selector))
      & Node.DOCUMENT_POSITION_FOLLOWING);
    return after("#paired-graphic") && after("#share-pair") && after(".pair-starters");
  }), true, tag + ": action-first comparison");
  // The corrected v2 panel has its own nested controls. Keep the v1 screenshot exact.
  const historicalControls=page.locator("#pairs > .controls");
  const correctedControls=page.locator("#profile-pair-v2 > .controls");
  assert.equal(await historicalControls.count(),1);
  assert.equal(await historicalControls.locator("#pair-left").count(),1);
  assert.equal(await historicalControls.locator("#pair-right").count(),1);
  assert.equal(await correctedControls.count(),1);
  assert.equal(await correctedControls.locator("#profile-pair-v2-left").count(),1);
  assert.equal(await correctedControls.locator("#profile-pair-v2-right").count(),1);
  await historicalControls.screenshot({
    path: path.join(evidenceDir, tag + "-pair-controls.png"), animations: "disabled" });
  const fullPair=page.locator("#complete-pair");
  await fullPair.locator("summary").click();
  assert.equal(await fullPair.locator("#complete-pair-json").evaluate(node =>
    Boolean(node.compareDocumentPosition(document.querySelector("#complete-pair-rows"))
      & Node.DOCUMENT_POSITION_FOLLOWING)), true, tag + ": full downloads precede rows");
  assert.equal(await fullPair.locator("tbody tr").count(),29);
  assert.equal(await fullPair.locator('[data-complete-metric="fantlab.general.mean_word_length_chars"] td').first().innerText(),"4.9825511029930425");
  assert.match(await fullPair.locator("tbody").innerText(),/ABSENT/);
  assert.match(await fullPair.locator("tbody").innerText(),/NOT_RUN/);
  assert.equal(await fullPair.locator('[data-complete-metric="fantlab.general.characters"] td').nth(2).innerText(),"—");
  assert.equal(await fullPair.locator("tbody th a").count(),29);
  // Search only the complete table; shared-only, charts, URL and full downloads remain independent.
  const fullSearch=fullPair.locator("#complete-pair-search");
  const pairAvailabilityText="10 из 29 совместно измерены; только слева 13, только справа 1, ни в одной книге 5. Разность рассчитана для 7 показателей";
  assert.ok((await fullPair.locator("#complete-pair-status").innerText()).includes(pairAvailabilityText));
  await fullPair.locator("#complete-pair-status").screenshot({
    path:path.join(evidenceDir,tag+"-complete-pair-availability.png"),animations:"disabled"});
  const beforeSearchUrl=page.url();
  const beforeSearchChart=await page.locator("#paired-graphic").innerText();
  await fullSearch.fill("1000 ЗАПЯТЫЕ");
  assert.equal(await fullPair.locator("[data-complete-metric]").count(),1);
  assert.equal(await fullPair.locator("[data-complete-metric]").getAttribute("data-complete-metric"),"fantlab.punctuation.comma.per_1000_words");
  assert.match(await fullPair.locator("#complete-pair-status").innerText(),/Показано 1 из 29/);
  assert.ok((await fullPair.locator("#complete-pair-status").innerText()).includes(pairAvailabilityText));
  assert.equal(await page.locator("#pair-rows tr").count(),9);
  assert.equal(await page.locator("#paired-graphic").innerText(),beforeSearchChart);
  assert.equal(page.url(),beforeSearchUrl);
  await fullSearch.fill("fantlab.vocabulary.uasz_3000");
  assert.equal(await fullPair.locator("[data-complete-metric]").count(),1);
  await page.locator("#pair-only-shared").check();
  assert.equal(await fullPair.locator("[data-complete-metric]").count(),0);
  assert.match(await fullPair.locator("tbody").innerText(),/Ничего не найдено/);
  assert.ok((await fullPair.locator("#complete-pair-status").innerText()).includes(pairAvailabilityText));
  await fullSearch.fill("запятые 1000");
  assert.equal(await fullPair.locator("[data-complete-metric]").count(),1);
  let exactReport;
  for(const format of ["json","csv","md"]) {
    const pending=page.waitForEvent("download");
    await fullPair.locator("#complete-pair-"+format).click();
    const downloaded=await pending;
    assert.equal(downloaded.suggestedFilename(),"scriptorium-complete-pair-anna-beketova."+format);
    const content=fs.readFileSync(await downloaded.path(),"utf8");
    if(format==="json") {
      const report=JSON.parse(content);
      exactReport=report;
      assert.equal(report.schema,"scriptorium-ru-complete-pair-v1");
      assert.equal(report.metrics.length,29);
      assert.equal(report.selection_scope,"all_definitions");
      assert.equal(report.metrics.find(m=>m.id==="fantlab.general.mean_word_length_chars").left_actual,"4.9825511029930425");
      assert.ok(report.metrics.some(m=>m.right_status==="ABSENT"&&m.right_actual===null));
      assert.equal(report.metrics.find(m=>m.id==="fantlab.general.characters").delta_right_minus_left,null);
    } else if(format==="csv") {
      assert.equal(content.trimEnd().split("\r\n").length,30);
      assert.ok(content.includes("4.9825511029930425"));
      assert.ok(content.includes('"ABSENT"'));
    } else {
      const rows=content.split("| Метрика (ID) |")[1].trimEnd().split("\n").slice(2);
      assert.equal(rows.length,29);
      exactReport.metrics.forEach((m,i)=>{
        const cells=rows[i].slice(2,-2).split(" | ");
        assert.equal(cells[1].replace(/\\_/g,"_"),m.left_actual??m.left_status);
        assert.equal(cells[2].replace(/\\_/g,"_"),m.right_actual??m.right_status);
        assert.equal(cells[3],m.delta_right_minus_left??(m.delta_unit?"— (нет совместного измерения)":"— (не предусмотрена)"));
      });
      assert.ok(content.includes(exactReport.left.source_sha256));
      assert.ok(content.includes(exactReport.right.source_sha256));
      assert.ok(content.includes("**M2: 0/5**"));
    }
  }
  await fullPair.locator(".complete-pair-search").screenshot({path:path.join(evidenceDir,tag+"-complete-pair-search.png"),animations:"disabled"});
  await fullSearch.fill("");
  await fullPair.locator(".evidence-actions").screenshot({
    path: path.join(evidenceDir, tag + "-complete-pair-downloads.png"), animations: "disabled" });

  // Expansion is optional and fail-closed; an altered response never replaces the historical view.
  await fullSearch.fill("");
  await page.locator("#pair-only-shared").uncheck();
  const expanded=fullPair.locator("#complete-pair-expanded");
  const expansionStatus=fullPair.locator("#complete-pair-expanded-status");
  const receiptRoute="**/assets/beketova-complete-diagnostic.json";
  await page.route(receiptRoute, route=>route.fulfill({status:200,contentType:"application/json",body:"{}"}));
  await expanded.click();
  await page.waitForFunction(()=>document.querySelector("#complete-pair-expanded-status").textContent.includes("не прошли проверку"));
  assert.equal(await expanded.getAttribute("aria-pressed"),"false");
  assert.ok((await fullPair.locator("#complete-pair-status").innerText()).includes(pairAvailabilityText));
  await page.unroute(receiptRoute);
  await expanded.click();
  await page.waitForFunction(()=>document.querySelector("#complete-pair-expanded").getAttribute("aria-pressed")==="true");
  assert.equal(await fullPair.locator("[data-complete-metric]").count(),29);
  assert.match(await fullPair.locator("#complete-pair-status").innerText(),/23 из 29 совместно измерены/);
  const expandedRow=id=>fullPair.locator('[data-complete-metric="'+id+'"] td').nth(1);
  assert.equal(await expandedRow("fantlab.dialogue.mean_dialogue_sentence_length_chars").innerText(),"54.084061972695196");
  assert.match(await expandedRow("fantlab.punctuation.triple_exclamation.per_1000_words").innerText(),/^0(?:\.0+)?$/);
  assert.equal(await expandedRow("fantlab.vocabulary.uasz_3000").innerText(),"NOT_RUN");
  assert.equal(await page.locator("#paired-graphic").innerText(),beforeSearchChart);
  assert.equal(page.url(),beforeSearchUrl);
  const [newDownload]=await Promise.all([page.waitForEvent("download"),fullPair.locator("#complete-pair-json").click()]);
  assert.equal(newDownload.suggestedFilename(),"scriptorium-complete-pair-anna-beketova-expanded.json");
  const expandedReport=JSON.parse(fs.readFileSync(await newDownload.path(),"utf8"));
  assert.equal(expandedReport.right.evidence_blob_sha1,"b6ed3092ebcb217b1aefcfaa5725ce930a82c1ac");
  assert.equal(expandedReport.metrics.filter(m=>m.right_status==="MEASURED").length,24);
  assert.equal(expandedReport.metrics.filter(m=>m.right_status==="NOT_RUN").length,5);
  assert.equal(expandedReport.metrics.filter(m=>m.right_status==="ABSENT").length,0);
  for(const [i,m] of expandedReport.metrics.entries()) {
    assert.equal(m.left_actual,exactReport.metrics[i].left_actual);
    assert.equal(m.left_status,exactReport.metrics[i].left_status);
  }
  for (const format of ["csv","md"]) {
    const [download]=await Promise.all([page.waitForEvent("download"),fullPair.locator("#complete-pair-"+format).click()]);
    assert.equal(download.suggestedFilename(),"scriptorium-complete-pair-anna-beketova-expanded."+format);
    const content=fs.readFileSync(await download.path(),"utf8");
    assert.ok(content.includes("54.084061972695196"));
    assert.ok(content.includes("b6ed3092ebcb217b1aefcfaa5725ce930a82c1ac"));
    if(format==="csv") {
      assert.equal(content.trimEnd().split("\r\n").length,30);
      assert.ok(content.includes('"NOT_RUN"'));
    } else {
      const rows=content.split("| Метрика (ID) |")[1].trimEnd().split("\n").slice(2);
      assert.equal(rows.length,29);
      expandedReport.metrics.forEach((m,i)=>{
        const cells=rows[i].slice(2,-2).split(" | ");
        assert.equal(cells[1].replace(/\\_/g,"_"),m.left_actual??m.left_status);
        assert.equal(cells[2].replace(/\\_/g,"_"),m.right_actual??m.right_status);
        assert.equal(cells[3],m.delta_right_minus_left??(m.delta_unit?"— (нет совместного измерения)":"— (не предусмотрена)"));
      });
    }
  }
  assert.ok(await expanded.evaluate(node=>node.getBoundingClientRect().height>=44));
  await expansionStatus.screenshot({path:path.join(evidenceDir,tag+"-expanded-pair-status.png"),animations:"disabled"});
  await expanded.click();
  assert.equal(await expanded.getAttribute("aria-pressed"),"false");
  assert.ok((await fullPair.locator("#complete-pair-status").innerText()).includes(pairAvailabilityText));
  await page.locator("#pair-only-shared").check();
  await fullPair.locator("summary").click();
  assert.equal(await page.locator("#pair-rows tr").count(), 7);
  assert.equal(await fullPair.locator("tbody tr").count(),10);
  // The actual public reader shows all three rhythm metrics without switching.
  const overview=page.locator("#paired-graphic .pair-overview");
  const pairMetricMenu=page.locator("#pair-metric");
  const previousMetric=await pairMetricMenu.inputValue();
  await pairMetricMenu.selectOption("fantlab.dialogue.share_percent");
  assert.equal(await overview.locator("[data-pair-overview-metric]").count(),2);
  assert.equal(await overview.locator(".pair-row").count(),4);
  assert.match(await overview.innerText(),/Александра Андреевна Бекетова/);
  assert.match(await overview.innerText(),/Длина слова/);
  assert.match(await overview.innerText(),/Длина предложения/);
  await pairMetricMenu.selectOption("fantlab.punctuation.comma.per_1000_words");
  assert.equal(await overview.locator("[data-pair-overview-metric]").count(),3);
  assert.equal(await overview.locator(".pair-row").count(),6);
  assert.match(await overview.innerText(),/Доля диалогов/);
  await pairMetricMenu.selectOption(previousMetric);
  await page.locator('[data-chart="fantlab.punctuation.question.per_1000_words"]').click();
  assert.equal(await page.locator('[data-chart="fantlab.punctuation.question.per_1000_words"]')
    .getAttribute("aria-pressed"), "true");
  // Native <details> hides table rows from Chromium innerText until opened.
  // Open it as a reader would, inspect the visible exact-value evidence,
  // then return the disclosure to its original closed state.
  const chartDetails = page.locator(".chart-table");
  await chartDetails.locator("summary").click();
  assert.equal(await chartDetails.evaluate(node => node.open), true,
    tag + ": chart exact-value disclosure opens");
  // Both additional punctuation charts use the actual ten observed editions,
  // not a fictitious zero for Beketova; exact-value table and CSV stay complete.
  for (const metric of ["fantlab.punctuation.colon.per_1000_words",
                        "fantlab.punctuation.semicolon.per_1000_words"]) {
    const button=page.locator(`[data-chart="${metric}"]`);
    await button.click();
    assert.equal(await button.getAttribute("aria-pressed"),"true");
    assert.match(await page.locator("#chart-unit").innerText(),/10 из 11/);
    assert.equal(await page.locator("#chart-table-rows tr").count(),11);
    assert.match(await page.locator("#chart-table-rows tr:nth-child(6)").innerText(),/нет данных/);
    assert.equal(await page.locator("#chart-series .chart-missing").count(),1);
  }
  await chartDetails.locator("summary").click();
  assert.equal(await chartDetails.evaluate(node => node.open), false,
    tag + ": chart disclosure closes after inspecting values");
  // Real browser: a deep-linked ranked catalogue with zero results must
  // reset the actual DOM/keyboard sequence and retain unrelated pair links.
  const query = new URLSearchParams({
    left: "anna", right: "beketova", catalog: "pending",
    catalog_order: "length", q: "Бекетова",
  });
  await page.goto(origin + "/?" + query + "#books", { waitUntil: "networkidle" });
  await page.waitForFunction(() => !document.querySelector("#catalog-reset").disabled,
    null, { timeout: 20000 });
  assert.equal(await page.locator("#catalog-order").inputValue(), "length");
  assert.equal(await page.locator("#books .book:visible").count(), 0);
  assert.equal(await page.locator("#catalog-jump").isVisible(),false,
    tag + ": no result jump for an empty catalogue intersection");
  await page.locator("#catalog-reset").click();
  assert.equal(await page.locator("#catalog-order").inputValue(), "catalog");
  assert.equal(await page.locator("#books .book:visible").count(), 13);
  const sourceOrder = [
    "anna", "waves", "silver", "karamazov", "hyperboloid", "beketova",
    "resurrection", "road", "oblomov", "humiliated", "shishmareva", "petersburg", "darwin"
  ];
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey)), sourceOrder,
    tag + ": reset must restore DOM and keyboard order");
  const cleaned = new URL(page.url());
  for (const key of ["catalog", "original", "author", "q", "catalog_order"])
    assert.equal(cleaned.searchParams.has(key), false, tag + ": stale catalogue " + key);
  assert.equal(cleaned.searchParams.get("left"), "anna");
  assert.equal(cleaned.searchParams.get("right"), "beketova");
  // Nonempty intersections also need an immediate, keyboard-accessible all-filter reset.
  const activeQuery = new URLSearchParams({
    left: "anna", right: "beketova", catalog: "measured",
    original: "en", catalog_order: "title", q: "Дефо",
  });
  await page.goto(origin + "/?" + activeQuery + "#books", { waitUntil: "networkidle" });
  await page.waitForFunction(() => !document.querySelector("#catalog-clear").disabled,
    null, { timeout: 20000 });
  assert.equal(await page.locator("#books .book:visible").count(), 1,
    tag + ": nonempty combined facets must narrow to one measured translation");
  await page.locator("#catalog-clear").click();
  assert.equal(await page.locator("#books .book:visible").count(), 13);
  assert.equal(await page.locator("#catalog-order").inputValue(), "catalog");
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey)), sourceOrder);
  assert.equal(await page.locator("#catalog-search").evaluate(el => el===document.activeElement),
    true, tag + ": focus must move to search after clear");
  const afterClear=new URL(page.url());
  for(const key of ["catalog","original","q","catalog_order"])
    assert.equal(afterClear.searchParams.has(key),false,tag + ": clear must remove " + key);
  assert.equal(afterClear.searchParams.get("left"),"anna");
  assert.equal(afterClear.searchParams.get("right"),"beketova");
  // Real desktop/mobile browser: metric-coverage order, deep link and reset.
  await page.locator("#catalog-order").selectOption("coverage");
  const coverageOrder = await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey));
  assert.deepEqual(coverageOrder.slice(0,8), [
    "silver","karamazov","hyperboloid","resurrection",
    "road","oblomov","humiliated","shishmareva"
  ], tag + ": measured-field order is stable");
  assert.deepEqual(coverageOrder.slice(-2), ["petersburg","darwin"],
    tag + ": unmeasured leads remain last");
  assert.match(await page.locator("#catalog-sort-status").innerText(), /числу измеренных полей/);
  const coverageHref = await page.locator("#share-catalog").getAttribute("href");
  assert.match(coverageHref, /catalog_order=coverage/);
  await page.goto(origin + "/" + coverageHref, { waitUntil: "networkidle" });
  await page.waitForFunction(() => !document.querySelector("#catalog-order").disabled,
    null, { timeout: 20000 });
  assert.equal(await page.locator("#catalog-order").inputValue(), "coverage");
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey)), coverageOrder);
  await page.locator("#catalog-clear").click();
  assert.equal(await page.locator("#catalog-order").inputValue(), "catalog");
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey)), sourceOrder);
  // Exact observed metric ranking: real desktop/mobile DOM, share-link and reset.
  const metricId="fantlab.dialogue.mean_dialogue_sentence_length_chars";
  const rankOption=page.locator('#catalog-order option[value="metric_desc"]');
  assert.equal(await rankOption.isDisabled(),true,
    tag + ": no value ranking without a selected metric");
  await page.locator("#catalog-metric").selectOption(metricId);
  assert.equal(await rankOption.isEnabled(),true);
  await page.locator("#catalog-order").selectOption("metric_desc");
  const verifiedSnapshot=JSON.parse(fs.readFileSync(
    path.join(root,"assets/evidence-snapshot.json"),"utf8"));
  const expectedObserved=verifiedSnapshot.books.map((book,i)=>({book,i,
    value:book.text_status==="measured"
      ? book.metrics.find(row=>row.id===metricId)?.actual??null : null
  })).filter(row=>row.value!==null).sort((a,b)=>b.value-a.value||a.i-b.i)
    .map(row=>row.book.key);
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards=>
    cards.map(card=>card.dataset.catalogKey)),expectedObserved,
    tag + ": exact metric sorting cannot rank NOT_RUN or pending");
  assert.match(await page.locator("#catalog-metric-range").innerText(),/Диапазон/);
  assert.match(await page.locator("#catalog-sort-status").innerText(),/по убыванию точного измерения/);
  await page.locator("#books").screenshot({path:path.join(output,tag+"-metric-ranked.png")});
  await page.locator("#catalog-order").selectOption("metric_asc");
  const expectedAsc=verifiedSnapshot.books.map((book,i)=>({book,i,
    value:book.text_status==="measured"
      ? book.metrics.find(row=>row.id===metricId)?.actual??null : null
  })).filter(row=>row.value!==null).sort((a,b)=>a.value-b.value||a.i-b.i)
    .map(row=>row.book.key);
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards=>
    cards.map(card=>card.dataset.catalogKey)),expectedAsc);
  const metricHref=await page.locator("#share-catalog").getAttribute("href");
  assert.match(metricHref,/catalog_order=metric_asc/);
  await page.goto(origin+"/"+metricHref,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled,
    null,{timeout:20000});
  assert.equal(await page.locator("#catalog-order").inputValue(),"metric_asc");
  assert.equal(await page.locator("#catalog-metric").inputValue(),metricId);
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards=>
    cards.map(card=>card.dataset.catalogKey)),expectedAsc);
  // Exercise the real source-backed chart route, not an in-memory mockup:
  // selection is highlighted but the global 11-edition plot remains intact.
  await page.locator("#catalog-author").selectOption("Лев Толстой");
  assert.equal(await page.locator("#books .book:visible").count(),2);
  const scopedChartHref=await page.locator("#catalog-chart-link").getAttribute("href");
  assert.match(scopedChartHref,/&metric=/);
  await page.goto(origin+"/"+scopedChartHref,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#chart-sort").disabled,
    null,{timeout:20000});
  assert.equal(await page.locator("#chart-series .chart-row").count(),11);
  assert.equal(await page.locator("#chart-table-rows tr").count(),11);
  assert.equal(await page.locator("#chart-series .chart-selected").count(),2);
  assert.equal(await page.locator("#chart-table-rows tr.chart-selected").count(),2);
  const globalSummary=await page.locator("#chart-summary").innerText();
  const scopedSummary=await page.locator("#chart-selection-summary").innerText();
  assert.doesNotMatch(globalSummary,/В текущем отборе/);
  const availableOnChart=await page.locator("#chart-series .chart-row:not(.chart-missing)").count();
  assert.match(globalSummary,new RegExp("По "+availableOnChart+" измеренным редакциям: минимум"),
    "global summary counts available values, not missing measurements");
  assert.equal(await page.locator("#chart-selection-panel").isVisible(),true);
  assert.equal(await page.locator("#chart-export-selected-csv").isVisible(),true);
  assert.equal(await page.locator("#chart-export-selected-csv").isEnabled(),true);
  const downloadEvent=page.waitForEvent("download");
  await page.locator("#chart-export-selected-csv").click();
  const download=await downloadEvent;
  assert.match(download.suggestedFilename(),/chart-.*-subset\.csv$/);
  const downloadedCsv=fs.readFileSync(await download.path(),"utf8");
  assert.ok(downloadedCsv.startsWith("\uFEFFschema,selection_scope,"));
  assert.match(downloadedCsv,/scriptorium-ru-chart-subset-csv-v1/);
  assert.match(downloadedCsv,/catalog_highlight/);
  assert.equal(downloadedCsv.trimEnd().split("\r\n").length,3,
    tag+": selected CSV has two source-backed editions, not eleven");
  assert.match(scopedSummary,/В текущем отборе выделено 2 из 11/);
  assert.match(scopedSummary,/Для выделенных редакций \(2 из 2 со значением\): минимум/);
  assert.match(scopedSummary,/медиана .* максимум/);
  const statPanels=await page.locator(".chart-stat-panel:visible").evaluateAll(cards=>cards.map(card=>({
    left:card.getBoundingClientRect().left,right:card.getBoundingClientRect().right,
    top:card.getBoundingClientRect().top,bottom:card.getBoundingClientRect().bottom
  })));
  assert.equal(statPanels.length,2,"global and selected statistics have distinct cards");
  assert.ok(statPanels.every(rect=>rect.right<=page.viewportSize().width+1),"summary cards do not overflow viewport");
  if(tag.includes("mobile"))
    assert.ok(statPanels[1].top>=statPanels[0].bottom,"mobile statistics stack vertically");
  assert.deepEqual(await page.locator("#chart-series .chart-selected").evaluateAll(rows=>
    rows.map(row=>row.querySelector("span").textContent)),
    ["Анна Каренина · в выборке","Воскресение · в выборке"]);
  await page.locator("#charts").screenshot({
    path:path.join(output,tag+"-catalog-chart-highlight.png"),animations:"disabled"});
  await page.locator("#catalog-clear").click();
  assert.equal(await page.locator("#chart-series .chart-selected").count(),0,
    tag+": reset clears highlight without removing books from chart");
  assert.equal(await page.locator("#chart-series .chart-row").count(),11);
  assert.equal(await page.locator("#chart-selection-panel").isHidden(),true);
  assert.equal(await page.locator("#chart-export-selected-csv").isHidden(),true);
  assert.equal(await page.locator("#chart-selection-summary").innerText(),"");
  await page.locator("#catalog-metric").selectOption("all");
  assert.equal(await page.locator("#catalog-order").inputValue(),"catalog");
  assert.equal(await rankOption.isDisabled(),true);
  assert.equal(await page.locator("#books .book:visible").count(),13);
  await page.locator("#catalog-clear").click();
  // A real author-first view groups source-backed names without upgrading pending leads.
  await page.locator("#catalog-order").selectOption("author");
  const authorOrder = await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card => card.dataset.catalogKey));
  assert.deepEqual(authorOrder, ["waves","road","hyperboloid","petersburg","silver","shishmareva","beketova","oblomov","anna","resurrection","karamazov","humiliated","darwin"],
    tag + ": author grouping follows source-backed Russian names and titles");
  assert.match(await page.locator("#catalog-sort-status").innerText(), /По имени автора/);
  const authorHref=await page.locator("#share-catalog").getAttribute("href");
  assert.match(authorHref,/catalog_order=author/);
  await page.goto(origin + "/" + authorHref, { waitUntil: "networkidle" });
  await page.waitForFunction(() => !document.querySelector("#catalog-order").disabled,
    null, { timeout: 20000 });
  assert.equal(await page.locator("#catalog-order").inputValue(),"author");
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card=>card.dataset.catalogKey)), authorOrder);
  await page.locator("#catalog-clear").click();
  assert.deepEqual(await page.locator("#books .book").evaluateAll(cards =>
    cards.map(card=>card.dataset.catalogKey)), sourceOrder);
  // A source-derived author facet retains a pending edition without counting it as analyzed.
  await page.locator("#catalog-author").selectOption("Андрей Белый");
  assert.equal(await page.locator("#catalog-jump").isEnabled(),true);
  await page.locator("#catalog-jump").click();
  assert.equal(await page.locator("#books .book:visible").first().evaluate(card =>
    card === document.activeElement && card.tabIndex === -1),true,
    tag + ": jump must focus first visible source-backed book");
  await page.keyboard.press("Tab");
  assert.equal(await page.locator("#books .book:visible").first().locator("a").evaluate(link =>
    link === document.activeElement),true,
    tag + ": Tab after jump must reach its evidence link");
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards =>
    cards.map(card=>card.dataset.catalogKey)), ["silver","petersburg"]);
  assert.match(await page.locator("#catalog-filter-status").innerText(), /1 измерено, 1 в подготовке/);
  const authorFacetHref=await page.locator("#share-catalog").getAttribute("href");
  assert.equal(new URL(authorFacetHref,origin).searchParams.get("author"),"Андрей Белый");
  await page.goto(origin + "/" + authorFacetHref,{waitUntil:"networkidle"});
  await page.waitForFunction(() => !document.querySelector("#catalog-author").disabled,
    null,{timeout:20000});
  assert.equal(await page.locator("#catalog-author").inputValue(),"Андрей Белый");
  assert.equal(await page.locator("#books .book:visible").count(),2);
  await page.locator("#catalog-clear").click();
  assert.equal(await page.locator("#catalog-author").inputValue(),"all");
  assert.equal(await page.locator("#books .book:visible").count(),13);
  assert.equal(await page.locator("#catalog-pair-prompt").isVisible(),false,
    tag + ": full catalogue must not invent a comparison shortcut");
  // Real desktop/mobile: contextual comparison follows a sorted two-book
  // source-backed catalogue and survives restoration from its shared URL.
  await page.locator("#catalog-author").selectOption("Александр Грин");
  await page.locator("#catalog-order").selectOption("length");
  const sortedGrin=["road","waves"];
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards =>
    cards.map(card=>card.dataset.catalogKey)),sortedGrin);
  assert.equal(await page.locator("#catalog-pair-link").getAttribute("href"),
    "?left=road&right=waves&pair_metric=fantlab.dialogue.share_percent#pairs");
  const grinListUrl=await page.locator("#share-catalog").getAttribute("href");
  await page.goto(origin + "/" + grinListUrl,{waitUntil:"networkidle"});
  await page.waitForFunction(() => !document.querySelector("#catalog-order").disabled,
    null,{timeout:20000});
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards =>
    cards.map(card=>card.dataset.catalogKey)),sortedGrin);
  assert.equal(await page.locator("#catalog-pair-link").getAttribute("href"),
    "?left=road&right=waves&pair_metric=fantlab.dialogue.share_percent#pairs");
  await page.locator("#catalog-clear").click();
  await page.locator("#catalog-author").selectOption("Лев Толстой");
  assert.equal(await page.locator("#catalog-pair-prompt").isVisible(),true,
    tag + ": two source-verified measured editions enable a comparison");
  const contextualHref=await page.locator("#catalog-pair-link").getAttribute("href");
  assert.equal(contextualHref,
    "?left=anna&right=resurrection&pair_metric=fantlab.dialogue.share_percent#pairs");
  await page.locator("#catalog-pair-link").click();
  await page.waitForFunction(() => !document.querySelector("#pair-export").disabled,
    null, {timeout:20000});
  assert.equal(await page.locator("#pair-left").inputValue(),"anna");
  assert.equal(await page.locator("#pair-right").inputValue(),"resurrection");
  assert.match(await page.locator("#pair-status").innerText(),/измерен|диагност|доступн/i);
  await page.locator("#catalog-author").selectOption("Андрей Белый");
  assert.equal(await page.locator("#catalog-pair-prompt").isVisible(),false,
    tag + ": pending Petersburg is not a comparable measured edition");
  await page.locator("#catalog-clear").click();
  await page.screenshot({ path: path.join(evidenceDir, tag + "-reader.png"),
    fullPage: true, animations: "disabled" });
  const colon="fantlab.punctuation.colon.per_1000_words";
  await page.locator("#catalog-search").fill("Бекетова");
  await page.locator("#catalog-metric").selectOption(colon);
  assert.equal(await page.locator("#books .book:visible").count(),0);
  await page.locator("#catalog-mode-link").click();
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  assert.match(await page.locator("#catalog-mode-status").innerText(),/316 полей/);
  assert.equal(await page.locator("#catalog-metric").inputValue(),colon);
  assert.deepEqual(await page.locator("#books .book:visible").evaluateAll(cards=>cards.map(c=>c.dataset.catalogKey)),["beketova"]);
  assert.match(await page.locator('[data-catalog-key="beketova"] .availability').innerText(),/24 из 29.*5 NOT_RUN/);
  const expandedLink=await page.locator("#share-catalog").getAttribute("href");
  assert.match(expandedLink,/catalog_expanded=1/);
  const [expandedCatalogDownload]=await Promise.all([page.waitForEvent("download"),page.locator("#catalog-export-csv").click()]);
  assert.equal(expandedCatalogDownload.suggestedFilename(),"scriptorium-ru-filtered-metrics-expanded.csv");
  const expandedCatalogText=fs.readFileSync(await expandedCatalogDownload.path(),"utf8");
  const expectedCatalogText=fs.readFileSync(path.join(root,"assets/scriptorium-ru-expanded-metrics.csv"),"utf8").split("\r\n");
  assert.deepEqual(expandedCatalogText.trimEnd().split("\r\n"),[expectedCatalogText[0],...expectedCatalogText.filter(line=>line.includes('"beketova"'))]);
  await page.locator("#catalog-chart-link").click();
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  assert.match(await page.locator("#chart-unit").innerText(),/Расширенный снимок/);
  assert.equal(await page.locator("#chart-series .chart-selected").count(),1);
  assert.match(await page.locator("#chart-series .chart-selected").innerText(),/Дети капитана Гранта/);
  assert.match(await page.locator("#share-chart").getAttribute("href"),/catalog_expanded=1/);
  assert.equal(await page.locator("#chart-series .chart-selected").evaluate(n=>n.classList.contains("chart-missing")),false);
  await page.locator("#books").screenshot({path:path.join(evidenceDir,tag+"-expanded-catalog.png"),animations:"disabled"});
  await page.locator("#charts").screenshot({path:path.join(evidenceDir,tag+"-expanded-chart.png"),animations:"disabled"});
  // Catalogue-to-book navigation shares the verified receipt, including exact exports.
  await page.locator('[data-book="beketova"]').click();
  assert.match(await page.locator("#table-status").innerText(),/29 полей; 24 измерены, 5 недоступны/);
  assert.match(await page.locator("#neighbor-snapshot-note").innerText(),/исторический снимок из 298 полей/);
  const neighborLinks=await page.locator("#neighbor-list a").evaluateAll(links=>links.map(a=>a.getAttribute("href")));
  assert.ok(neighborLinks.length>0,tag+": historical neighbors remain usable");
  assert.ok(neighborLinks.every(href=>!new URL(href,"https://example.invalid/").searchParams.has("catalog_expanded")),tag+": neighbor links deliberately open historical comparisons");
  assert.match(await page.locator("#share-work").getAttribute("href"),/book=beketova&catalog_expanded=1/);
  assert.match(await page.locator("#evidence-source").getAttribute("href"),/e84d7cc0896f7bc990a967c7b10ab2da83f94b94\/assets\/beketova-complete-diagnostic.json$/);
  const singleReceipt=JSON.parse(fs.readFileSync(path.join(root,"assets/beketova-complete-diagnostic.json"),"utf8"));
  const [bookJson]=await Promise.all([page.waitForEvent("download"),page.locator("#export-button").click()]);
  assert.equal(bookJson.suggestedFilename(),"scriptorium-beketova-derived-expanded.json");
  const singleReport=JSON.parse(fs.readFileSync(await bookJson.path(),"utf8"));
  assert.equal(singleReport.evidence_blob_sha1,"b6ed3092ebcb217b1aefcfaa5725ce930a82c1ac");
  assert.equal(singleReport.metrics.length,29);
  for(const row of singleReceipt.metrics) {
    const actual=singleReport.metrics.find(m=>m.id===row.metric_id);
    assert.equal(actual.actual,row.value);
    assert.equal(actual.status,row.measurement_status.toLowerCase());
    assert.equal(actual.exactActual===null?null:Number(actual.exactActual),row.value);
  }
  const [bookMd]=await Promise.all([page.waitForEvent("download"),page.locator("#export-markdown-button").click()]);
  assert.equal(bookMd.suggestedFilename(),"scriptorium-beketova-derived-expanded.md");
  assert.match(fs.readFileSync(await bookMd.path(),"utf8"),/24 измерено; 5 недоступно/);
  const singleLink=await page.locator("#share-work").getAttribute("href");
  await page.goto(origin+"/"+singleLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#choose-book").disabled);
  assert.match(await page.locator("#table-status").innerText(),/29 полей; 24 измерены/);
  await page.locator("#table-status").screenshot({path:path.join(evidenceDir,tag+"-expanded-single-status.png"),animations:"disabled"});
  // Expanded compact chart, table, provenance and downloads use one snapshot.
  const dialogueLength="fantlab.dialogue.mean_dialogue_sentence_length_chars";
  const expandedPairLink="?left=anna&right=beketova&pair_metric="+dialogueLength+"&catalog_expanded=1#pairs";
  await page.goto(origin+"/"+expandedPairLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#pair-export").disabled);
  assert.match(await page.locator("#pair-status").innerText(),/9 из 9.*расширенный снимок/i);
  assert.match(await page.locator("#share-pair").getAttribute("href"),/catalog_expanded=1#pairs$/);
  await page.locator("#complete-pair > summary").click();
  assert.equal(await page.locator("#complete-pair-expanded").getAttribute("aria-pressed"),"false");
  assert.match(await page.locator("#complete-pair-expanded-status").innerText(),/Историческая таблица: 11 измерений/);
  assert.match(await page.locator("#complete-pair .control-note").first().innerText(),/даже при включённом расширенном каталоге/);
  const beforeIndependentToggle=await page.locator("#paired-graphic").innerText();
  const beforeIndependentUrl=page.url();
  await page.locator("#complete-pair-expanded").click();
  await page.waitForFunction(()=>document.querySelector("#complete-pair-expanded").getAttribute("aria-pressed")==="true");
  assert.match(await page.locator("#complete-pair-status").innerText(),/23 из 29 совместно измерены/);
  assert.equal(await page.locator("#paired-graphic").innerText(),beforeIndependentToggle);
  assert.equal(page.url(),beforeIndependentUrl);
  await page.locator("#complete-pair-expanded").click();
  assert.equal(await page.locator("#complete-pair-expanded").getAttribute("aria-pressed"),"false");
  const [compactJson]=await Promise.all([page.waitForEvent("download"),page.locator("#pair-export").click()]);
  assert.equal(compactJson.suggestedFilename(),"scriptorium-pair-anna-beketova-expanded.json");
  const compact=JSON.parse(fs.readFileSync(await compactJson.path(),"utf8"));
  assert.equal(compact.metrics.length,9);
  assert.equal(compact.right.evidence_url,singleReport.source_evidence_url);
  assert.equal(compact.metrics.find(m=>m.id===dialogueLength).right_actual,singleReceipt.metrics.find(m=>m.metric_id===dialogueLength).value);
  const [compactCsv]=await Promise.all([page.waitForEvent("download"),page.locator("#pair-export-csv").click()]);
  assert.equal(compactCsv.suggestedFilename(),"scriptorium-pair-anna-beketova-expanded.csv");
  const compactCsvText=fs.readFileSync(await compactCsv.path(),"utf8");
  assert.equal(compactCsvText.trimEnd().split("\r\n").length,10);
  assert.ok(compactCsvText.includes(compact.right.evidence_url));
  const [compactMd]=await Promise.all([page.waitForEvent("download"),page.locator("#pair-export-markdown").click()]);
  assert.equal(compactMd.suggestedFilename(),"scriptorium-pair-anna-beketova-expanded.md");
  assert.match(fs.readFileSync(await compactMd.path(),"utf8"),/9 из 9/);
  await page.locator("#pair-swap").click();
  assert.match(await page.locator("#share-pair").getAttribute("href"),/left=beketova&right=anna.*catalog_expanded=1/);
  await page.locator("#paired-graphic").screenshot({path:path.join(evidenceDir,tag+"-expanded-compact-pair.png"),animations:"disabled"});
    const catalogueReceipt="**/assets/beketova-complete-diagnostic.json";
  await page.route(catalogueReceipt,route=>route.fulfill({status:200,contentType:"application/json",body:"{}"}));
  await page.goto(origin+"/"+expandedLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  assert.match(await page.locator("#catalog-mode-status").innerText(),/не прошёл проверку/);
  assert.equal(await page.locator("#books .book:visible").count(),0);
  assert.doesNotMatch(await page.locator("#share-catalog").getAttribute("href"),/catalog_expanded/);
  await page.goto(origin+"/"+singleLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#choose-book").disabled);
  assert.match(await page.locator("#table-status").innerText(),/11 полей; 11 измерены/);
  assert.doesNotMatch(await page.locator("#share-work").getAttribute("href"),/catalog_expanded/);
  await page.goto(origin+"/"+expandedLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  await page.goto(origin+"/"+expandedPairLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#pair-export").disabled);
  assert.match(await page.locator("#pair-status").innerText(),/7 из 9/);
  assert.doesNotMatch(await page.locator("#share-pair").getAttribute("href"),/catalog_expanded/);
  await page.goto(origin+"/"+expandedLink,{waitUntil:"networkidle"});
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  await page.unroute(catalogueReceipt);
  // A real click must re-fetch even when the retry URL is identical.
  await page.locator("#catalog-mode-link").click();
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  assert.match(await page.locator("#catalog-mode-status").innerText(),/316 полей/);
  await page.locator("#catalog-mode-link").click();
  await page.waitForFunction(()=>!document.querySelector("#catalog-order").disabled);
  assert.equal(await page.locator("#books .book:visible").count(),0);
  assert.doesNotMatch(await page.locator("#share-catalog").getAttribute("href"),/catalog_expanded/);
  assert.deepEqual(errors, [], tag + ": browser JavaScript errors");
}


// This checks the actual public branch Pages route, not an Actions preview.
// JavaScript is intentionally disabled: charts, numeric table and status stand alone.
async function inspectLiveLexical(browser, origin, evidenceDir) {
  for (const [name, width, height] of [
    ["desktop", 1440, 900], ["mobile", 390, 844],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height }, javaScriptEnabled: false,
    });
    try {
      const response = await page.goto(origin + "/lexical-grin.html",
        { waitUntil: "networkidle" });
      assert.equal(response.status(), 200, name + ": public Grin lexical page");
      assert.match(await page.locator("h1").innerText(), /Грин/);
      assert.equal(await page.locator("#lex-exact-table tbody tr").count(), 5);
      assert.equal(await page.locator("#lex-type-chart span").count(), 3);
      assert.match(await page.locator(".lex-stats").innerText(), /23,19%/);
      assert.match(await page.locator(".lex-stats").innerText(), /59,84%/);
      assert.match(await page.locator(".lex-callout").innerText(), /M2: 0\/5/);
      const dimensions = await page.evaluate(() => ({
        scroll: document.documentElement.scrollWidth, width: window.innerWidth,
      }));
      assert.ok(dimensions.scroll <= dimensions.width + 2,
        name + ": public lexical Reader horizontal overflow");
      await page.screenshot({
        path: path.join(evidenceDir, "live-lexical-grin-" + name + ".png"),
        fullPage: true, animations: "disabled",
      });
      const pairsLink = page.locator('a[href="./lexical-pairs.html"]');
      assert.equal(await pairsLink.count(), 1, name + ": discover comparison from Grin");
      await pairsLink.click();
      assert.equal(page.url(), origin + "/lexical-pairs.html");
      assert.equal(await page.locator("[data-metric]").count(), 6);
      assert.equal(await page.locator("#cross-table tbody tr").count(), 5);
       assert.equal(await page.locator("#pair-aggregates tbody tr").count(), 13);
       const pairCsv = "assets/lexical-pairs.csv";
       const expectedPairCsv = fs.readFileSync(path.resolve(__dirname, "..", pairCsv));
       const pairCsvResponse = await page.request.get(origin + "/" + pairCsv);
       assert.equal(pairCsvResponse.status(), 200);
       assert.deepEqual(await pairCsvResponse.body(), expectedPairCsv);
       const pairDownloadPromise = page.waitForEvent("download");
       await page.locator('a[href="./assets/lexical-pairs.csv"][download]').click();
       const pairDownload = await pairDownloadPromise;
       assert.equal(pairDownload.suggestedFilename(), "lexical-pairs.csv");
       assert.deepEqual(fs.readFileSync(await pairDownload.path()), expectedPairCsv);
      for (const [pair, asset] of [
        ["grin", "grin-lexical-diagnostic.json"],
        ["cross", "bely-tolstoy-lexical-diagnostic.json"],
      ]) {
        const relative = "assets/" + asset;
        const expected = fs.readFileSync(path.resolve(__dirname, "..", relative));
        const resource = await page.request.get(origin + "/" + relative);
        assert.equal(resource.status(), 200);
        assert.equal(resource.url(), origin + "/" + relative);
        assert.deepEqual(await resource.body(), expected);
        const data = JSON.parse(expected.toString("utf8"));
        assert.equal(data.status, "DIAGNOSTIC_ONLY");
        assert.equal(data.source_text_included, false);
        assert.equal(data.per_form_data_included, false);
        assert.equal(data.m2_parity_admissible, false);
        for (const key of ["type_jaccard_percent", "token_distribution_overlap_percent",
          "jensen_shannon_divergence_bits"]) {
          const value = page.locator('[data-pair="' + pair + '"][data-metric="' + key + '"]');
          assert.equal(await value.count(), 1);
          assert.equal(Number(await value.getAttribute("data-value")), data.aggregate[key]);
          const decimals = key === "jensen_shannon_divergence_bits" ? 4 : 2;
          const suffix = decimals === 4 ? "" : "%";
          assert.equal((await value.innerText()).trim(),
            data.aggregate[key].toFixed(decimals).replace(".", ",") + suffix);
        }
        const link = page.locator('a[download][href="./' + relative + '"]');
        assert.equal(await link.count(), 1);
        const downloadReady = page.waitForEvent("download");
        await link.click();
        const download = await downloadReady;
        assert.equal(download.suggestedFilename(), asset);
        assert.deepEqual(fs.readFileSync(await download.path()), expected);
      }
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
        name + ": public two-pair Reader horizontal overflow");
      await require("./contiguous_richness_browser.cjs").inspectContiguous(page,origin,path.resolve(__dirname,".."));
      await page.screenshot({
        path: path.join(evidenceDir, "live-lexical-pairs-" + name + ".png"),
        fullPage: true, animations: "disabled",
      });
        await require("./pages_robinson_pair_check.cjs").inspectRobinson(page,origin,evidenceDir,name);
        await require("./pages_klim_samgin_check.cjs").inspectSamgin(page,origin,evidenceDir,name);
        await require("./pages_dash_comparison_check.cjs").inspectDash(page,origin,evidenceDir,name);
        await require("./pages_punctuation_gap_check.cjs").inspectPunctuation(browser,origin,evidenceDir,name,page.viewportSize());
        await require("./pages_cross_boundary_check.cjs").inspectCrossBoundaries(browser,origin,evidenceDir,name,page.viewportSize());
    } finally { await page.close(); }
  }
}

async function inspectLive() {
  const { BASE, verifyLiveBytes } = require("./pages_live_byte_guard.cjs");
  const evidenceDir = path.resolve(__dirname, "../build/reader-live-readback");
  const repoRoot = path.resolve(__dirname, "..");
  const revision = process.env.GITHUB_SHA || "unversioned";
  fs.mkdirSync(evidenceDir, { recursive: true });
  let browser;
  try {
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    let receipt;
    let lastError;
    // GitHub-managed branch Pages can lag the master push; never accept stale bytes.
    for (let attempt = 1; attempt <= 8; attempt++) {
      try {
        receipt = await verifyLiveBytes(context.request, repoRoot, BASE, revision);
        break;
      } catch (error) {
        lastError = error;
        console.log("LIVE_NOT_VERIFIED attempt " + attempt + "/8: " + error.message);
        if (attempt < 8) await new Promise(resolve => setTimeout(resolve, 15000));
      }
    }
    if (!receipt) throw lastError;
    const origin = BASE.slice(0, -1);
    await inspectLiveLexical(browser, origin, evidenceDir);
    const desktop = await context.newPage();
    await inspectHome(desktop, origin, "live-desktop", evidenceDir);
    await desktop.emulateMedia({ media: "print" });
    assert.equal(await desktop.locator(".hero-visual").evaluate(element =>
      getComputedStyle(element).breakInside), "auto");
    const pdf = await desktop.pdf({ path: path.join(evidenceDir, "live-reader-a4.pdf"),
      format: "A4", printBackground: true });
    assert.ok(pdf.length > 2000);

    const mobile = await browser.newPage({ viewport: { width: 390, height: 844 },
      deviceScaleFactor: 1, isMobile: true, hasTouch: true });
    await inspectHome(mobile, origin, "live-mobile", evidenceDir);
    const width = await mobile.evaluate(() => ({ page: document.documentElement.scrollWidth,
      viewport: window.innerWidth }));
    assert.ok(width.page <= width.viewport + 2, "Live mobile horizontal overflow");

    const keyboard = await context.newPage();
    await checkSkipNavigation(keyboard, origin, "Live desktop keyboard");
    const keyboardMobile = await browser.newPage({ viewport: { width: 390, height: 844 },
      isMobile: true, hasTouch: true, javaScriptEnabled: false, reducedMotion: "reduce" });
    await checkSkipNavigation(keyboardMobile, origin, "Live mobile keyboard, no JS");
    await keyboardMobile.close();
    const glossary = await context.newPage();
    const glossaryResponse = await glossary.goto(origin + "/metrics.html" +
      "#metric-fantlab.dialogue.share_percent", { waitUntil: "networkidle" });
    assert.equal(glossaryResponse.status(), 200);
    assert.equal(await glossary.locator('tr[id^="metric-"]').count(), 29);
    assert.equal(await glossary.locator(".metric-coverage").count(), 29);
    assert.ok(await glossary.locator("#metric-coverage-summary").isVisible());
    await glossary.screenshot({ path: path.join(evidenceDir, "live-metric-glossary.png"),
      fullPage: true, animations: "disabled" });
    const voice = await context.newPage();
    assert.equal((await voice.goto(origin + "/voice/", { waitUntil: "networkidle" })).status(), 200);
    assert.ok(await voice.locator("table").count() > 0);
    const csv = await context.request.get(origin + "/voice/holdout-three.csv");
    assert.equal(csv.status(), 200);
    assert.match(await csv.text(), /DIAGNOSTIC_ONLY|diagnostic_only|2\/6|Dostoevsky|Достоевск/i);

    await checkCurrentVoiceLink(voice, origin, path.join(evidenceDir, "live-voice-current.png"));

    // A successful UI test against a moving deployment is not an exact-master claim.
    receipt = await verifyLiveBytes(context.request, repoRoot, BASE, revision);
    fs.writeFileSync(path.join(evidenceDir, "status.json"), JSON.stringify({
      status: "LIVE_VERIFIED", checkout_sha: revision, exact_routes: receipt,
      checks: "desktop/mobile/lexical-Grin/two-lexical-pairs/both-JSON-downloads/no-JS/keyboard/glossary/voice/CSV/A4",
    }, null, 2) + "\n");
    console.log("LIVE_VERIFIED: exact master bytes on " + receipt.length +
      " public routes; real desktop/mobile/keyboard/print acceptance. SHA=" + revision);
  } catch (error) {
    fs.writeFileSync(path.join(evidenceDir, "status.json"), JSON.stringify({
      status: "LIVE_NOT_VERIFIED", checkout_sha: revision, error: String(error.message),
    }, null, 2) + "\n");
    throw error;
  } finally {
    if (browser) await browser.close();
  }
}

// The no-JavaScript native N page must be a real accessible route, on mobile
// and desktop, and must print the backed 9/9 control slate without false parity.
async function checkNativeNPage(browser, origin) {
  const context = await browser.newContext({ javaScriptEnabled: false });
  try {
    for (const [tag, width, height] of [
      ["desktop", 1440, 900], ["mobile", 390, 844]
    ]) {
      const page = await context.newPage();
      await page.setViewportSize({ width, height });
      const response = await page.goto(origin + "/n-uncertainty.html", {
        waitUntil: "networkidle",
      });
      assert.equal(response.status(), 200, tag + ": N-evidence page HTTP");
      assert.match(await page.title(), /Scriptorium/);
      const rows = page.locator("#n-native-control-survey-table tr[data-survey-role]");
      assert.equal(await rows.count(), 3, tag + ": exactly three native groups");
      const cells = await rows.evaluateAll(elements => elements.map(row => [
        row.dataset.surveyRole,
        ...[...row.cells].slice(1).map(cell => cell.textContent.trim())
      ]));
      assert.deepEqual(cells, [
        ["adjectives", "3", "3", "0"],
        ["adverbs", "3", "3", "0"],
        ["verbs", "3", "3", "0"],
      ], tag + ": pinned source-free 9/9 survey");
      const original = page.locator(
        '#n-native-controls-table tr[data-native-control="other_pos_controls"]'
      );
      assert.equal(await original.locator("td").first().innerText(), "0",
        tag + ": retained N-only control");
      const originalNote = await page.locator(
        '.n-panel[aria-labelledby="n-controls"]'
      ).innerText();
      assert.match(originalNote, /один из трёх/);
      assert.match(originalNote, /INCONCLUSIVE/);
      const surveyText = await page.locator(
        '.n-panel[aria-labelledby="n-survey"]'
      ).innerText();
      assert.match(surveyText, /M2: 0\/5/);
      assert.equal(await page.locator(
        '.n-panel[aria-labelledby="n-survey"] a[href*="actions/runs/44068624527"]'
      ).count(), 1, tag + ": native CI provenance link");
      const three = page.locator("#n-three-work-table tr[data-n-threework]");
       assert.equal(await three.count(), 4, tag + ": 4 native full-work receipts");
       assert.equal(await page.locator(".n-compare-track").count(), 4, tag + ": 4 accessible chart bars");
       const grinRow = await page.locator('#n-three-work-table tr[data-n-threework="grin"]').innerText();
       assert.match(grinRow, /55 778/);
       assert.match(grinRow, /12 724/);
       assert.match(grinRow, /3 754/);
       assert.match(grinRow, /29,54%/);
       const grinResource = await page.request.get(origin + "/assets/n-uncertainty-grin-summary.json");
       assert.equal(grinResource.status(), 200, tag + ": public source-free Grin receipt");
       const grinData = await grinResource.json();
       assert.equal(grinData.source_text_included, false);
       assert.equal(grinData.m2_parity_admissible, false);
       assert.equal(grinData.counts.word_count, 55778);
       assert.equal(grinData.counts.n_only, 12724);
       const roadRow = await page.locator('#n-three-work-table tr[data-n-threework="road"]').innerText();
       assert.match(roadRow, /65 072/);
       assert.match(roadRow, /17 352/);
       assert.match(roadRow, /4 469/);
       assert.match(roadRow, /33,53%/);
       const roadSource = await page.request.get(origin + "/assets/n-uncertainty-road-summary.json");
       assert.equal(roadSource.status(), 200, tag + ": fourth native public JSON");
       const roadData = await roadSource.json();
       assert.equal(roadData.source_text_included, false);
       assert.equal(roadData.m2_parity_admissible, false);
       assert.equal(roadData.evidence.artifact_json_sha256, "358134587e6981dd538c047aa8bc88d4d9ebb50c09e9f82cf45ded9292ac606a");
       assert.deepEqual([roadData.counts.word_count,roadData.counts.n_only,roadData.counts.n_mixed_excluded], [65072,17352,4469]);
       const witness = await page.request.get(origin + "/assets/n-uncertainty-anna.json");
      assert.equal(witness.status(), 200, tag + ": exact frozen witness exists");
      assert.equal((await witness.json()).m2_parity_admissible, false);
      // The skip link is visually hidden until keyboard focus, not permanently
      // exposed above the masthead on small screens.
      const skip = page.locator(".skip-links .skip-link");
      assert.equal(await skip.count(), 1, tag + ": accessible skip navigation");
      await skip.focus();
      assert.ok((await skip.boundingBox()).y >= -1,
        tag + ": keyboard focused skip link becomes visible");
      await skip.evaluate(node => node.blur());
      const dims = await page.evaluate(() => ({
        page: document.documentElement.scrollWidth, viewport: innerWidth,
      }));
      assert.ok(dims.page <= dims.viewport + 2,
        tag + ": no horizontal page overflow " + JSON.stringify(dims));
      if (tag === "mobile") {
        const lastNumber = await rows.last().locator("td").last().boundingBox();
        assert.ok(lastNumber && lastNumber.x + lastNumber.width <= width + 2,
          "Mobile N survey must show all four columns without horizontal clipping");
      }
      // Capture the natural non-focused view; test focus separately afterward.
      await page.screenshot({
        path: path.join(output, "native-n-evidence-" + tag + ".png"),
        fullPage: true, animations: "disabled",
      });
      const table = page.locator('.n-panel[aria-labelledby="n-survey"] .n-table');
      await table.focus();
      assert.equal(await table.evaluate(node => node === document.activeElement),
        true, tag + ": keyboard-scrollable table region");
      if (tag === "desktop") {
        await page.emulateMedia({ media: "print" });
        assert.equal(await rows.evaluateAll(elements => elements.every(
          row => row.checkVisibility() && row.getBoundingClientRect().width > 0)),
        true, "A4 preserves all native evidence rows");
        const pdf = await page.pdf({
          path: path.join(output, "native-n-evidence-a4.pdf"),
          format: "A4", printBackground: true,
        });
        assert.ok(pdf.length > 2000, "N evidence A4 output cannot be blank");
        await page.emulateMedia({ media: "screen" });
      }
      await page.close();
    }
  } finally {
    await context.close();
  }
}

// Corrected static reports reuse the installed renderer and must work without JS.
async function checkCorrectedExamples(browser, origin) {
  for (const width of [1440,390]) {
    const page=await browser.newPage({viewport:{width,height:900},
      javaScriptEnabled:false,reducedMotion:"reduce"});
    try {
      for (const [name,relation,meters] of [
        ["profile-pair-anna-beketova.html","MIXED_PROFILE",0],
        ["profile-pair-resurrection-oblomov.html","SAME_PROFILE",6],
      ]) {
        await page.goto(origin+"/#pairs",{waitUntil:"load"});
        const link=page.locator('#corrected-pair-examples a[href="./'+name+'"]');
        assert.equal(await link.count(),1);
        await link.click();
        assert.equal(new URL(page.url()).pathname,"/"+name);
        assert.match(await page.locator("#scientific-boundary").innerText(),/M2: 0\/5/);
        assert.ok((await page.locator("#profile-relation").innerText()).includes(relation));
        assert.equal(await page.locator("tbody tr[data-field]").count(),29);
        assert.equal(await page.locator("meter").count(),meters);
        const deltas=await page.locator('td[data-side="delta"]').evaluateAll(ns=>ns.map(n=>n.dataset.exact));
        assert.equal(deltas.length,29);
        assert.equal(deltas.every(v=>v==="—"),relation==="MIXED_PROFILE");
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await page.screenshot({path:path.join(output,name.replace(".html","-"+width+".png")),
          fullPage:true,animations:"disabled"});
        await page.getByRole("link",{name:"← К сравнению в Reader",exact:true}).click();
        assert.equal(new URL(page.url()).hash,"#pairs");
      }
    } finally { await page.close(); }
  }
}

async function main() {
  if (process.argv.includes("--live-only")) { await inspectLive(); return; }
  assert.ok(fs.existsSync(path.join(root, "index.html")), "Stage exact branch-root Reader first");
  assert.ok(fs.existsSync(path.join(root, "assets/evidence-snapshot.json")));
  fs.mkdirSync(output, { recursive: true });
  const server = staticServer();
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  let browser;
  try {
    const origin = "http://127.0.0.1:" + server.address().port;
    browser = await chromium.launch({ headless: true });
    for (const width of [1440, 390]) {
      await require("./pages_punctuation_gap_check.cjs").inspectPunctuation(browser,origin,output,`preview-${width}`,{width,height:844});
      await require("./pages_cross_boundary_check.cjs").inspectCrossBoundaries(browser,origin,output,`preview-${width}`,{width,height:844});
    }
    const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await inspectHome(desktop, origin, "desktop");
    await checkNativeNPage(browser, origin);
    await checkCorrectedExamples(browser, origin);

    // Corrected static neighbor summary is separate from historical JS rankings.
    for (const width of [1440, 390, 320]) {
      const page = await browser.newPage({javaScriptEnabled:false,
        reducedMotion:"reduce", viewport:{width,height:844}});
      try {
        await page.bringToFront();
        assert.equal((await page.goto(origin+"/", {waitUntil:"networkidle"})).status(),200);
        const panel = page.locator("#corrected-neighbor-preview");
        const summary = panel.locator("summary");
        assert.equal(await panel.evaluate(e=>e.open),false);
        await summary.focus();
        await page.keyboard.press("Enter");
        assert.equal(await panel.evaluate(e=>e.open),true);
        assert.equal(await panel.locator("[data-neighbor-anchor]").count(),11);
        assert.equal(await panel.locator("ol li").count(),30);
        assert.match(await panel.locator('[data-neighbor-anchor="anna"]').innerText(),/Нет совместимых редакций/);
        assert.deepEqual(await panel.locator('[data-neighbor-anchor="waves"] li strong').allTextContents(),
          ["0.086600","0.134011","0.186321"]);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),
          "Corrected neighbor summary must not overflow");
        await panel.locator('[data-neighbor-anchor="waves"]').screenshot({
          path:path.join(output,"corrected-neighbors-"+width+".png"),animations:"disabled"});
        await summary.focus();
        await page.keyboard.press("Enter");
        assert.equal(await panel.evaluate(e=>e.open),false);
        assert.equal(await panel.locator('[data-neighbor-anchor="waves"]').isVisible(),false);

        // Current v4 is a separate opt-in projection of the accepted Anna replay.
        const current = page.locator("#current-neighbor-preview");
        const currentSummary = current.locator(":scope > summary");
        assert.equal(await current.evaluate(e=>e.open),false);
        await currentSummary.focus();
        await page.keyboard.press("Enter");
        assert.equal(await current.evaluate(e=>e.open),true);
        assert.equal(await current.locator("[data-current-neighbor-anchor]").count(),11);
        assert.equal(await current.locator("ol li").count(),110);
        assert.equal(await current.locator("details.neighbor-more").count(),11);
        const anna = current.locator('[data-current-neighbor-anchor="anna"]');
        assert.deepEqual(await anna.locator(":scope > ol li strong").allTextContents(),
          ["0.066010","0.131704","0.143697"]);
        assert.match(await anna.innerText(),/Первое место: да; состав тройки: нет/);
        assert.equal(await current.locator('.neighbor-pool-summary').count(),11);
        assert.equal(await anna.locator('.neighbor-pool-summary').innerText(),
          'Состав каталога: смена лидера 0 из 9; без рейтинга 0; макс. сдвиг позиции 2.');
        const silver = current.locator('[data-current-neighbor-anchor="silver"] .neighbor-pool-summary');
        assert.equal(await silver.innerText(),
          'Состав каталога: смена лидера 1 из 9; без рейтинга 0; макс. сдвиг позиции 3.');
        assert.equal(await silver.isVisible(),true);
        assert.match(await current.innerText(),/7a6c6fd90f90be42465638017ab4872a54029463/);
        assert.equal(await current.locator('a[href="#corrected-neighbor-preview"]').count(),1);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),
          "Current neighbor summary must not overflow");
        await anna.screenshot({path:path.join(output,"current-neighbors-"+width+".png"),
          animations:"disabled"});
        const more = anna.locator("details.neighbor-more");
        assert.equal(await more.evaluate(e=>e.open),false);
        assert.equal(await more.locator("li").count(),7);
        assert.equal(await more.locator("li").first().isVisible(),false);
        await more.locator("summary").focus();
        await page.keyboard.press("Enter");
        assert.equal(await more.evaluate(e=>e.open),true);
        assert.equal(await more.locator("ol").getAttribute("start"),"4");
        assert.equal(await more.locator("li strong").first().textContent(),"0.152610");
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await anna.screenshot({path:path.join(output,"current-neighbors-full-"+width+".png"),animations:"disabled"});
        await more.locator("summary").focus();
        await page.keyboard.press("Enter");
        assert.equal(await more.evaluate(e=>e.open),false);
        await currentSummary.focus();
        await page.keyboard.press("Enter");
        assert.equal(await current.evaluate(e=>e.open),false);
        assert.equal(await anna.isVisible(),false);
      } finally { await page.close(); }
    }

    // A failed source-bound snapshot must explain why controls are disabled
    // while preserving the already rendered no-JS evidence and table.
    const unavailable = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    let snapshotAttempts = 0;
    await unavailable.route("**/assets/evidence-snapshot.json", route => {
      snapshotAttempts++;
      if (snapshotAttempts === 1) return route.fulfill({
        status: 503, contentType: "application/json", body: "{}",
      });
      if (snapshotAttempts === 2) return route.fulfill({
        status: 200, contentType: "application/json", body: '{"schema":"invalid"}',
      });
      return route.continue();
    });
    await unavailable.goto(origin + "/", { waitUntil: "networkidle" });
    assert.equal(await unavailable.locator("#reader-data-status").getAttribute("data-state"),
      "unavailable", "network failure must be disclosed near the chart");
    assert.match(await unavailable.locator("#reader-data-status").innerText(), /не прошли проверку/);
    assert.equal(await unavailable.locator('[data-chart="fantlab.dialogue.share_percent"]').isDisabled(), true);
    assert.equal(await unavailable.locator("#books .book").count(), 13,
      "Source links remain when interactive JSON fails");
    assert.equal(await unavailable.locator("#chart-table-rows tr").count(), 11,
      "Exact static chart observations remain on network failure");
    await unavailable.screenshot({ path: path.join(output, "reader-data-unavailable.png"),
      animations: "disabled" });
    const retry = unavailable.locator("#retry-reader-data");
    assert.equal(await retry.isVisible(), true, "Retry is available only after failed validation");
    await retry.click();
    await unavailable.waitForFunction(() =>
      document.querySelector("#reader-data-status").dataset.state === "unavailable" &&
      !document.querySelector("#retry-reader-data").hidden);
    assert.equal(snapshotAttempts, 2, "Second request exercised invalid source data");
    assert.equal(await unavailable.locator('[data-chart="fantlab.dialogue.share_percent"]').isDisabled(),
      true, "Invalid JSON must never unlock interactive controls");
    assert.equal(await unavailable.locator("#chart-table-rows tr").count(), 11,
      "Static source-backed table survives repeated validation failures");
    await retry.click();
    await unavailable.waitForFunction(() =>
      document.querySelector("#reader-data-status").dataset.state === "ready", null,
      { timeout: 20000 });
    assert.equal(snapshotAttempts, 3, "Recovery must fetch the pinned snapshot again");
    assert.equal(await retry.isHidden(), true, "Successful validation hides retry");
    assert.equal(await unavailable.locator('[data-chart="fantlab.dialogue.share_percent"]').isEnabled(),
      true, "Recovered snapshot unlocks verified charts");
    assert.equal(await unavailable.locator("#choose-book option").count(), 11,
      "Recovered snapshot enables exactly the measured editions");
    await unavailable.locator("#catalog-search").fill("Шишмарёва");
    assert.match(await unavailable.locator("#catalog-filter-status").innerText(), /1 из 13/,
      "Recovered catalogue search works without a page reload");
    await unavailable.screenshot({ path: path.join(output, "reader-data-recovered.png"),
      animations: "disabled" });
    const noJsContext = await browser.newContext({ javaScriptEnabled: false });
    const noJs = await noJsContext.newPage();
    await noJs.goto(origin + "/", { waitUntil: "networkidle" });
    assert.equal(await noJs.locator("#reader-data-status").getAttribute("data-state"),
      "static", "No-JS fallback must not claim validation");
    assert.match(await noJs.locator("#reader-data-status").innerText(), /таблица доступны сразу/);
    assert.equal(await noJs.locator("#chart-table-rows tr").count(), 11);
    assert.equal(await noJs.locator("#retry-reader-data").isHidden(), true,
      "No-JavaScript Reader must not show an inert retry control");
    await checkHeroAlignment(noJs, "no-JS screen");
    await checkChartStripeContrast(noJs, "no-JS screen");
    assert.equal(await noJs.locator('[data-chart="fantlab.dialogue.share_percent"]').isDisabled(), true);
    // The Trusov source-coverage disclosure must print all three pinned Page
    // ranges with JavaScript disabled, without opening it on screen.
    const trusovCoverage = noJs.locator("#trusov-coverage");
    await trusovCoverage.evaluate(node => { node.open = false; });
    const trusovEnding = trusovCoverage.locator('tr[data-trusov-range="ending"]');
    assert.equal(await trusovEnding.evaluate(node => node.checkVisibility()), false,
      "Closed Trusov coverage must stay collapsed on screen");
    // The closed exact-value disclosure must also print with JavaScript disabled.
    await noJs.locator(".chart-table").evaluate(node => { node.open = false; });
    await noJs.emulateMedia({ media: "print" });
    assert.equal(await noJs.locator("#chart-table-rows tr:first-child td:nth-child(2)").evaluate(node =>
      node.checkVisibility() && node.getBoundingClientRect().width > 0), true,
    "No-JS print must reveal exact-value rows while the details stays closed");
    assert.equal(await trusovEnding.evaluate(node =>
      node.checkVisibility() && node.getBoundingClientRect().width > 0), true,
      "No-JS print must reveal the excluded ending Page range, not hide closed details");
    assert.equal(await trusovCoverage.locator('tbody tr[data-trusov-range]').count(), 3,
      "Printed coverage must retain both excluded edges and the incomplete interior");
    assert.equal(await trusovCoverage.evaluate(node => node.open), false,
      "Printing must not mutate the closed Trusov disclosure");
    await noJs.emulateMedia({ media: "screen" });
    assert.equal(await trusovEnding.evaluate(node => node.checkVisibility()), false,
      "Screen mode must restore collapsed Trusov disclosure");
    await noJsContext.close();
    // Printing must expose the exact-value table even when the on-screen details is closed.
    await desktop.locator(".chart-table").evaluate(node => { node.open = false; });
    assert.equal(await desktop.locator("#chart-table-rows tr:first-child td:nth-child(2)")
      .evaluate(node => node.checkVisibility()), false,
    "Closed disclosure must remain collapsed on screen");
    // An actual print PDF exercises print CSS (distinct from a visual review).
    await desktop.emulateMedia({ media: "print" });
    const printLayout = await desktop.evaluate(() => ({
      heroBreak: getComputedStyle(document.querySelector(".hero-visual")).breakInside,
      chartLayout: getComputedStyle(document.querySelector("#chart-series")).display,
      rowsIntact: [...document.querySelectorAll("#chart-series .chart-row")]
        .every(row => getComputedStyle(row).breakInside === "avoid"),
      exactTable: getComputedStyle(document.querySelector(".chart-table")).display,
      exactRowsRendered: [...document.querySelectorAll("#chart-table-rows tr")]
        .every(row => row.checkVisibility() && row.getBoundingClientRect().width > 0),
      disclosureClosed: !document.querySelector(".chart-table").open,
    }));
    assert.equal(printLayout.heroBreak, "auto",
      "Tall evidence panel must paginate, not leave an almost empty first A4 page");
    assert.equal(printLayout.chartLayout, "block", "Print chart must allow row-level pagination");
    assert.equal(printLayout.rowsIntact, true, "Printed book observations must not split");
    assert.equal(printLayout.exactTable, "block", "Keep the exact-value table on paper");
    assert.equal(printLayout.disclosureClosed, true, "Print must not mutate details state");
    assert.equal(printLayout.exactRowsRendered, true,
      "Printed exact-value rows must be laid out, not hidden in closed details");
    await checkChartStripeContrast(desktop, "A4 print");
    const pdf = await desktop.pdf({ path: path.join(output, "reader-a4.pdf"),
      format: "A4", printBackground: true });
    assert.ok(pdf.length > 2000, "Real Chromium A4 output must not be empty");
    await desktop.emulateMedia({ media: "screen" });
    assert.equal(await desktop.locator("#chart-table-rows tr:first-child td:nth-child(2)")
      .evaluate(node => node.checkVisibility()), false,
    "Screen disclosure must remain collapsed after print mode");

    const mobile = await browser.newPage({
      viewport: { width: 390, height: 844 }, deviceScaleFactor: 1,
      isMobile: true, hasTouch: true,
    });
    await inspectHome(mobile, origin, "mobile");
    const dimensions = await mobile.evaluate(() => ({
      page: document.documentElement.scrollWidth, viewport: window.innerWidth,
    }));
    assert.ok(dimensions.page <= dimensions.viewport + 2,
      "Mobile page overflows horizontally: " + JSON.stringify(dimensions));

    // Keyboard skip-link behavior is checked with real key events.
    const keyboard = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await checkSkipNavigation(keyboard, origin, "Preview desktop keyboard");
    for (const width of [320, 390]) {
      const keyboardMobile = await browser.newPage({ viewport: { width, height: 844 },
        isMobile: true, hasTouch: true, javaScriptEnabled: false, reducedMotion: "reduce" });
      await checkSkipNavigation(keyboardMobile, origin, "Preview mobile keyboard " + width + ", no JS");
      await keyboardMobile.close();
    }

    const glossary = await browser.newPage();
    const glossaryResponse = await glossary.goto(origin + "/metrics.html" +
      "#metric-fantlab.dialogue.share_percent", { waitUntil: "networkidle" });
    assert.equal(glossaryResponse.status(), 200);
    const targets = glossary.locator('tr[id^="metric-"]');
    assert.equal(await targets.count(), 29);
    assert.equal(await glossary.locator('[id="metric-fantlab.dialogue.share_percent"]')
      .getAttribute("tabindex"), "-1");
    assert.equal(await glossary.locator(".metric-coverage").count(), 29);
    assert.ok(await glossary.locator("#metric-coverage-summary").isVisible());
    // Native fragment navigation in a fresh foreground no-JS tab, for both
    // motion preferences. Playwright's stability action can stall in no-JS
    // contexts (see the Robinson checks); measure settled browser geometry.
    const { settleGeometry } = require("./pages_robinson_pair_check.cjs");
    for (const motion of ["no-preference", "reduce"]) {
      const mobileGlossary = await browser.newPage({
        javaScriptEnabled: false, viewport: { width: 390, height: 844 },
        reducedMotion: motion,
      });
      const label = "mobile glossary no-JS " + motion;
      try {
        await mobileGlossary.bringToFront();
        assert.equal((await mobileGlossary.goto(origin + "/metrics.html#metric-fantlab.vocabulary.active_dictionary",
          { waitUntil: "networkidle" })).status(), 200, label);
        assert.equal(await mobileGlossary.locator(".metric-coverage").count(), 29, label);
        const row = mobileGlossary.locator('[id="metric-fantlab.vocabulary.active_dictionary"]');
        assert.equal(await row.evaluate(e => e.matches(":target")), true, label);
        const fragment = await settleGeometry(row, label + ": fragment",
          g => g.top < g.viewportHeight && g.top + g.height > 0);
        assert.equal(fragment.reduced, motion === "reduce", label);
        assert.equal(fragment.behavior, motion === "reduce" ? "auto" : "smooth", label);
        const dictionaryCoverage = row.locator(".metric-coverage");
        assert.ok(await dictionaryCoverage.isVisible(), label);
        assert.ok((await dictionaryCoverage.innerText()).includes("Числа: 0/"), label);
        assert.equal(await mobileGlossary.evaluate(() =>
          document.documentElement.scrollWidth <= window.innerWidth + 1), true,
          label + ": glossary scroll must stay inside table regions");
        // Like an ordinary reader scrolling to the counts, retain native CSS
        // motion; do not force a Playwright action or use a fixed sleep.
        await dictionaryCoverage.evaluate(e => e.scrollIntoView({
          block: "center", inline: "nearest", behavior: "auto",
        }));
        await settleGeometry(dictionaryCoverage, label + ": coverage", g => g.hitLink);
        const visible = await dictionaryCoverage.evaluate(e => {
          const b = e.getBoundingClientRect();
          const clip = e.closest(".table-region").getBoundingClientRect();
          return b.left >= Math.max(0, clip.left) - 1 &&
            b.right <= Math.min(innerWidth, clip.right) + 1 &&
            b.top >= Math.max(0, clip.top) - 1 &&
            b.bottom <= Math.min(innerHeight, clip.bottom) + 1;
        });
        assert.ok(visible, label + ": counts must be fully inside the viewport and table region");
        await mobileGlossary.screenshot({ path: path.join(output, "metric-glossary-mobile-coverage" +
          (motion === "reduce" ? "-reduced" : "") + ".png"), animations: "disabled" });
        console.log(label + ": native fragment and visible coverage PASS");
      } finally {
        await mobileGlossary.close();
      }
    }
    await glossary.screenshot({ path: path.join(output, "metric-glossary.png"),
      fullPage: true, animations: "disabled" });

    // Separate complete Beketova report: real no-JS navigation and exact downloads.
    for (const width of [1440, 390]) {
      const report = await browser.newPage({javaScriptEnabled:false,
        reducedMotion:"reduce", viewport:{width,height:844}, acceptDownloads:true});
      try {
        await report.bringToFront();
        assert.equal((await report.goto(origin + "/#translations", {waitUntil:"networkidle"})).status(), 200);
        const csvLink = report.locator("#library-expanded-csv");
        const [expandedDownload] = await Promise.all([report.waitForEvent("download"), csvLink.click()]);
        assert.equal(expandedDownload.suggestedFilename(), "scriptorium-ru-expanded-metrics.csv");
        assert.deepEqual(fs.readFileSync(await expandedDownload.path()),fs.readFileSync(path.join(root,"assets/scriptorium-ru-expanded-metrics.csv")));
        await csvLink.screenshot({path:path.join(output,"expanded-catalog-csv-" + width + ".png"),animations:"disabled"});
        await report.locator('a[href="./beketova-complete.html"]').click();
        assert.match(report.url(), /beketova-complete\.html$/);
        const receipt = JSON.parse(fs.readFileSync(path.join(root,"assets/beketova-complete-diagnostic.json"), "utf8"));
        assert.equal(await report.locator("tbody tr[data-metric]").count(),29);
        for (const metric of receipt.metrics) {
          const row = report.locator('tr[data-metric="' + metric.metric_id + '"]');
          assert.equal(await row.locator('[data-field="status"]').innerText(),metric.measurement_status);
          const value = await row.locator('[data-field="actual"]').innerText();
          if (metric.value === null) assert.equal(value,"—");
          else assert.equal(Number(value),metric.value);
        }
        assert.ok(await report.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
        for (const p of ["assets/beketova-complete-diagnostic.json","assets/beketova-complete-diagnostic.csv"]) {
          const [download] = await Promise.all([report.waitForEvent("download"),
            report.locator('a[href="./' + p + '"]').click()]);
          assert.equal(download.suggestedFilename(),path.basename(p));
          assert.deepEqual(fs.readFileSync(await download.path()),fs.readFileSync(path.join(root,p)));
        }
        await report.screenshot({path:path.join(output,"beketova-complete-" + width + ".png"),
          fullPage:true,animations:"disabled"});
      } finally { await report.close(); }
    }


    // Actual desktop/mobile corrected mode, independent from historical controls.
    for (const width of [1440,390]) {
      const page=await browser.newPage({viewport:{width,height:844},reducedMotion:"reduce",acceptDownloads:true});
      try {
        assert.equal((await page.goto(origin+"/#pairs",{waitUntil:"networkidle"})).status(),200);
        const panel=page.locator("#profile-pair-v2");
        await panel.locator("summary").click();
        await panel.locator("#profile-pair-v2-json").waitFor({state:"visible"});
        assert.equal(await panel.locator("#profile-pair-v2-left option").count(),11);
        assert.equal(await panel.locator("#profile-pair-v2-rows tr").count(),29);
        assert.match(await panel.locator("#profile-pair-v2-status").innerText(),/MIXED_PROFILE/);
        assert.equal(await panel.locator("#profile-pair-v2-charts .pair-row").count(),0);
        const [file]=await Promise.all([page.waitForEvent("download"),panel.locator("#profile-pair-v2-json").click()]);
        const mixed=JSON.parse(fs.readFileSync(await file.path(),"utf8"));
        assert.equal(mixed.schema,"scriptorium-ru-complete-pair-v2");
        assert.ok(mixed.metrics.every(m=>m.delta_right_minus_left===null));
        assert.equal(mixed.left.profiles.metrics,"scriptorium-metrics-v3");
        assert.equal(mixed.right.profiles.metrics,"scriptorium-metrics-v4");
        assert.equal(mixed.metrics.filter(m=>m.right_status==="MEASURED").length,24);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await panel.screenshot({path:path.join(output,"profile-pair-v2-mixed-"+width+".png"),animations:"disabled"});
        await panel.locator("#profile-pair-v2-left").selectOption("resurrection");
        await panel.locator("#profile-pair-v2-right").selectOption("oblomov");
        assert.match(await panel.locator("#profile-pair-v2-status").innerText(),/SAME_PROFILE/);
        assert.equal(await panel.locator("#profile-pair-v2-charts .pair-row").count(),6);
        const [sameFile]=await Promise.all([page.waitForEvent("download"),panel.locator("#profile-pair-v2-json").click()]);
        const same=JSON.parse(fs.readFileSync(await sameFile.path(),"utf8"));
        assert.equal(same.metrics.filter(m=>m.delta_right_minus_left!==null).length,20);
        for (const row of same.metrics) {
          const cells=await panel.locator('tr[data-profile-metric="'+row.id+'"] td').allTextContents();
          assert.deepEqual(cells.slice(0,3),[row.left_actual??row.left_status,row.right_actual??row.right_status,row.delta_right_minus_left??"—"]);
        }
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await panel.screenshot({path:path.join(output,"profile-pair-v2-same-"+width+".png"),animations:"disabled"});
        await panel.locator("#profile-pair-v2-right").selectOption("resurrection");
        assert.equal(await panel.locator("#profile-pair-v2-json").isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v2-rows tr").count(),0);
      } finally {await page.close();}
    }
    // A structurally valid but byte-different snapshot must not enable v2.
    {
      const page=await browser.newPage({reducedMotion:"reduce"});
      try {
        await page.route("**/assets/evidence-snapshot.json",route=>route.fulfill({
          contentType:"application/json",body:fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8")+"\n"}));
        assert.equal((await page.goto(origin+"/#pairs",{waitUntil:"networkidle"})).status(),200);
        const panel=page.locator("#profile-pair-v2");
        await panel.locator("summary").click();
        await page.waitForFunction(()=>document.getElementById("profile-pair-v2-status").textContent.includes("не прошли проверку"));
        assert.equal(await panel.locator("#profile-pair-v2-left").isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v2-json").isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v2-rows tr").count(),0);
      } finally {await page.close();}
    }

    // Real recommendation links must open the matching current comparison, not historical v2.
    for (const width of [1440,390,320]) {
      const page=await browser.newPage({viewport:{width,height:844},reducedMotion:"reduce",acceptDownloads:true});
      try {
        assert.equal((await page.goto(origin+"/#current-neighbor-preview",{waitUntil:"networkidle"})).status(),200);
        const neighbors=page.locator("#current-neighbor-preview");
        if (!(await neighbors.evaluate(e=>e.open))) await neighbors.locator(":scope > summary").click();
        const link=neighbors.locator('[data-current-neighbor-anchor="anna"] li a').first();
        assert.equal(await neighbors.locator("li a").count(),110);
        await link.focus();
        await page.keyboard.press("Enter");
        const panel=page.locator("#profile-pair-v3"),button=panel.locator("#profile-pair-v3-json");
        await button.waitFor({state:"visible"});
        assert.equal(await panel.locator("#profile-pair-v3-left").inputValue(),"anna");
        assert.equal(await panel.locator("#profile-pair-v3-right").inputValue(),"waves");
        assert.equal(await panel.locator("#profile-pair-v3-rows tr").count(),29);
        assert.equal(await page.locator("#profile-pair-v2").evaluate(e=>e.open),false);
        const [file]=await Promise.all([page.waitForEvent("download"),button.click()]);
        const report=JSON.parse(fs.readFileSync(await file.path(),"utf8"));
        assert.equal(report.schema,"scriptorium-ru-complete-pair-v3");
        assert.equal(report.left.key,"anna");assert.equal(report.right.key,"waves");
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await panel.screenshot({path:path.join(output,"current-neighbor-pair-"+width+".png"),animations:"disabled"});
        await page.reload({waitUntil:"networkidle"});
        await button.waitFor({state:"visible"});
        assert.equal(await panel.locator("#profile-pair-v3-right").inputValue(),"waves");
        await page.goto(origin+"/#current-neighbor-preview",{waitUntil:"networkidle"});
        if (!(await neighbors.evaluate(e=>e.open))) await neighbors.locator(":scope > summary").click();
        const extra = neighbors.locator('[data-current-neighbor-anchor="anna"] .neighbor-more');
        await extra.locator("summary").focus();
        if (!(await extra.evaluate(e=>e.open))) await page.keyboard.press("Enter");
        const fourth = extra.locator("li a").first();
        await fourth.focus();
        await page.keyboard.press("Enter");
        await button.waitFor({state:"visible"});
        assert.equal(await panel.locator("#profile-pair-v3-left").inputValue(),"anna");
        assert.equal(await panel.locator("#profile-pair-v3-right").inputValue(),"oblomov");
        const [extraFile]=await Promise.all([page.waitForEvent("download"),button.click()]);
        const extraReport=JSON.parse(fs.readFileSync(await extraFile.path(),"utf8"));
        assert.equal(extraReport.schema,"scriptorium-ru-complete-pair-v3");
        assert.equal(extraReport.left.key,"anna");assert.equal(extraReport.right.key,"oblomov");
      } finally {await page.close();}
    }
    for (const query of ["current_left=anna&current_right=anna",
      "current_left=anna&current_left=waves&current_right=road",
      "current_left=anna&current_right=petersburg",
      "current_left=anna&current_right=unknown"]) {
      const page=await browser.newPage({reducedMotion:"reduce"});
      try {
        await page.goto(origin+"/?"+query+"#profile-pair-v3",{waitUntil:"networkidle"});
        const panel=page.locator("#profile-pair-v3");
        assert.equal(await panel.locator("#profile-pair-v3-rows tr").count(),0);
        assert.equal(await panel.locator("#profile-pair-v3-json").isDisabled(),true);
      } finally {await page.close();}
    }

    // Current-profile panel is independent of historical v2, including errors.
    for (const width of [1440,390,320]) {
      const page=await browser.newPage({viewport:{width,height:844},reducedMotion:"reduce",acceptDownloads:true});
      try {
        assert.equal((await page.goto(origin+"/#pairs",{waitUntil:"networkidle"})).status(),200);
        const panel=page.locator("#profile-pair-v3");
        await panel.locator("summary").focus();
        await page.keyboard.press("Enter");
        const button=panel.locator("#profile-pair-v3-json");
        await button.waitFor({state:"visible"});
        assert.equal(await panel.locator("#profile-pair-v3-left option").count(),11);
        assert.equal(await panel.locator("#profile-pair-v3-rows tr").count(),29);
        assert.match(await panel.locator("#profile-pair-v3-status").innerText(),/SAME_PROFILE/);
        assert.equal(await panel.locator("#profile-pair-v3-charts .pair-row").count(),6);
        async function download() {
          const [file]=await Promise.all([page.waitForEvent("download"),button.click()]);
          return JSON.parse(fs.readFileSync(await file.path(),"utf8"));
        }
        const report=await download();
        assert.equal(report.schema,"scriptorium-ru-complete-pair-v3");
        assert.equal(report.anna_current_receipt_git_blob_sha1,"7a6c6fd90f90be42465638017ab4872a54029463");
        assert.equal(report.left.evidence_blob_sha1,report.anna_current_receipt_git_blob_sha1);
        assert.equal(report.left.profiles.metrics,"scriptorium-metrics-v4");
        assert.equal(report.right.profiles.metrics,"scriptorium-metrics-v4");
        assert.equal(report.m2_source_matched,0);
        assert.equal(report.text_included,false);
        const dash=report.metrics.find(m=>m.id==="fantlab.punctuation.dash.per_1000_words");
        assert.equal(dash.left_actual,"40.59281699448318");
        assert.equal(report.metrics.filter(m=>m.left_status==="MEASURED").length,23);
        assert.equal(report.metrics.filter(m=>m.right_status==="MEASURED").length,24);
        for (const row of report.metrics) {
          const cells=await panel.locator('tr[data-profile-metric="'+row.id+'"] td').allTextContents();
          assert.deepEqual(cells.slice(0,3),[row.left_actual??row.left_status,row.right_actual??row.right_status,row.delta_right_minus_left??"—"]);
        }
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
        await panel.screenshot({path:path.join(output,"profile-pair-v3-"+width+".png"),animations:"disabled"});
        await panel.locator("#profile-pair-v3-left").selectOption("beketova");
        assert.equal(await button.isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v3-rows tr").count(),0);
        await panel.locator("#profile-pair-v3-right").selectOption("anna");
        const reverse=await download();
        for (const [i,row] of report.metrics.entries()) {
          const other=reverse.metrics[i];
          assert.equal(other.left_actual,row.right_actual);
          assert.equal(other.right_actual,row.left_actual);
          const delta=row.delta_right_minus_left;
          if (delta===null) assert.equal(other.delta_right_minus_left,null);
          else {
            // Preserve the exact decimal scale and canonical unsigned zero.
            // Number() both loses decimal precision and creates -0 on reversal.
            assert.match(delta,/^-?(?:0|[1-9]\d*)(?:\.\d+)?$/);
            assert.doesNotMatch(delta,/^-0(?:\.0+)?$/);
            const expected=/^0(?:\.0+)?$/.test(delta)?delta:
              delta.startsWith("-")?delta.slice(1):"-"+delta;
            assert.equal(other.delta_right_minus_left,expected);
          }
        }
        const historic=page.locator("#profile-pair-v2");
        await historic.locator("summary").click();
        await historic.locator("#profile-pair-v2-json").waitFor({state:"visible"});
        assert.match(await historic.locator("#profile-pair-v2-status").innerText(),/MIXED_PROFILE/);
        assert.equal(await historic.locator('tr[data-profile-metric="fantlab.punctuation.dash.per_1000_words"] td').first().innerText(),"46.57370488346364");
      } finally {await page.close();}
    }
    {
      const page=await browser.newPage({reducedMotion:"reduce"});
      try {
        await page.route("**/assets/anna-current-profile-diagnostic.json",route=>route.fulfill({
          contentType:"application/json",body:fs.readFileSync(path.join(root,"assets/anna-current-profile-diagnostic.json"),"utf8")+"\n"}));
        assert.equal((await page.goto(origin+"/#pairs",{waitUntil:"networkidle"})).status(),200);
        const panel=page.locator("#profile-pair-v3");
        await panel.locator("summary").click();
        await page.waitForFunction(()=>document.getElementById("profile-pair-v3-status").textContent.includes("не прошли проверку"));
        assert.equal(await panel.locator("#profile-pair-v3-left").isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v3-json").isDisabled(),true);
        assert.equal(await panel.locator("#profile-pair-v3-rows tr").count(),0);
        const historic=page.locator("#profile-pair-v2");
        await historic.locator("summary").click();
        await historic.locator("#profile-pair-v2-json").waitFor({state:"visible"});
        assert.match(await historic.locator("#profile-pair-v2-status").innerText(),/MIXED_PROFILE/);
      } finally {await page.close();}
    }

    const voice = await browser.newPage();
    const voiceResponse = await voice.goto(origin + "/voice/", { waitUntil: "networkidle" });
    assert.equal(voiceResponse.status(), 200);
    assert.ok(await voice.locator("table").count() > 0);
    await voice.emulateMedia({reducedMotion:"reduce"});
    for (const width of [1440,390]) {
      await voice.setViewportSize({width,height:844});
      await voice.locator('.voice-actions a[href="#current-holdout"]').click();
      assert.equal(new URL(voice.url()).hash, "#current-holdout");
      const currentHoldout = voice.locator("#current-holdout");
      assert.equal(await currentHoldout.locator("tbody tr").count(), 6);
      assert.equal(await currentHoldout.locator('[data-outcome="same"]').count(), 2);
      assert.equal(await currentHoldout.locator('[data-outcome="other"]').count(), 4);
      assert.match(await currentHoldout.locator('[data-current-holdout-key="karamazov"]').innerText(), /0\.209186/);
      const currentRegion = currentHoldout.locator('[role="region"]');
      await currentRegion.focus();
      assert.equal(await currentRegion.evaluate(el => el === document.activeElement), true);
      if (width === 390) {
        assert.ok(await currentRegion.evaluate(el => {
          el.scrollLeft = el.scrollWidth;
          const ok = el.scrollLeft > 0;
          el.scrollLeft = 0;
          return ok;
        }), "Mobile current holdout table must scroll");
      }
      assert.ok(await voice.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await currentHoldout.screenshot({path:path.join(output,`voice-current-holdout-${width}.png`),animations:"disabled"});
      await voice.locator('.voice-actions a[href="#pairing-sensitivity"]').click();
      assert.equal(new URL(voice.url()).hash, "#pairing-sensitivity");
      const pairing = voice.locator("#pairing-sensitivity");
      assert.equal(await pairing.locator("tbody tr").count(), 7);
      assert.deepEqual(await pairing.locator("[data-pairing-count]").evaluateAll(
        cells => cells.map(cell => Number(cell.dataset.pairingCount))), [4,2,3,3,3,0,0]);
      assert.match(await pairing.locator('[data-pairing-hits="2"]').innerText(), /настоящие авторы/);
      const pairingRegion = pairing.locator('[role="region"]');
      await pairingRegion.focus();
      assert.equal(await pairingRegion.evaluate(el => el === document.activeElement), true);
      assert.ok(await pairingRegion.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
      assert.ok(await voice.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await pairing.screenshot({path:path.join(output,`voice-pairing-${width}.png`),animations:"disabled"});
      // The detail section intentionally links back to the original holdout.
      await pairing.locator('a[href="#current-holdout"]').click();
      assert.equal(new URL(voice.url()).hash, "#current-holdout");
      await voice.locator('.voice-actions a[href="#corrected-voice"]').click();
      assert.equal(new URL(voice.url()).hash, "#corrected-voice");
      const corrected = voice.locator("#corrected-voice");
      assert.equal(await corrected.locator("tbody tr").count(),8);
      assert.ok(await corrected.locator("#voice-profile-warning").isVisible());
      assert.ok((await corrected.innerText()).includes("группа Толстого исключена"));
      const layout = await voice.evaluate(() => ({
        viewport: innerWidth,
        document: document.documentElement.scrollWidth,
        outside: [...document.querySelectorAll("body *")].filter(el => {
          if (el.closest(".scroll-table") && !el.matches(".scroll-table")) return false;
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.right > innerWidth + 1 || r.left < -1);
        }).slice(0, 20).map(el => ({
          tag: el.tagName, id: el.id, className: String(el.className),
          right: Math.round(el.getBoundingClientRect().right)
        }))
      }));
      assert.ok(layout.document <= layout.viewport + 1, JSON.stringify(layout));
      const tableRegion = corrected.locator('[role="region"]');
      if (width === 390) {
        const scrollable = await tableRegion.evaluate(el => {
          const original = el.scrollLeft;
          el.scrollLeft = el.scrollWidth;
          const result = el.scrollWidth > el.clientWidth && el.scrollLeft > 0;
          el.scrollLeft = original;
          return result;
        });
        assert.ok(scrollable, "Mobile corrected voice table must remain horizontally scrollable");
      }
      await corrected.locator('[role="region"]').focus();
      assert.equal(await corrected.locator('[role="region"]').evaluate(el=>el===document.activeElement),true);
      await corrected.screenshot({path:path.join(output,`voice-corrected-${width}.png`),animations:"disabled"});
    }
    await voice.setViewportSize({width:1280,height:720});
    await voice.screenshot({ path: path.join(output, "voice-evidence.png"),
      fullPage: true, animations: "disabled" });

    const csvResponse = await voice.request.get(origin + "/voice/holdout-three.csv");
    assert.equal(csvResponse.status(), 200);
    assert.match(await csvResponse.text(), /DIAGNOSTIC_ONLY|diagnostic_only|2\/6|Dostoevsky|Достоевск/i);

    await checkCurrentVoiceLink(voice, origin, path.join(output, "public-voice-current.png"));
    console.log("Chromium PASS: real desktop/mobile Reader, 7/9 paired rows, " +
      "keyboard skip, 29 glossary targets, voice table, CSV and A4 PDF.");
    console.log("Evidence artifacts are branch-preview screenshots/PDF, NOT live Pages.");
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

