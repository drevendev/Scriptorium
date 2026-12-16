"use strict";
/* Russian-first, source-free Scriptorium Reader. Unknown is never zero.
 * English and French are different future analyzers, not silent RU aliases.
 */
(() => {
  const file = "./assets/evidence-snapshot.json";
  const metrics = {
    "fantlab.dialogue.share_percent": ["Доля диалогов","%",2],
    "fantlab.general.mean_sentence_length_chars": ["Длина предложения","символов / предложение",2],
    "fantlab.punctuation.comma.per_1000_words": ["Запятые","на 1000 слов",2],
    "fantlab.punctuation.question.per_1000_words": ["Вопросительные знаки","на 1000 слов",2],
    "fantlab.punctuation.dash.per_1000_words": ["Тире","на 1000 слов",2],
    "fantlab.punctuation.colon.per_1000_words": ["Двоеточия","на 1000 слов",2],
    "fantlab.punctuation.semicolon.per_1000_words": ["Точки с запятой","на 1000 слов",2],
    "fantlab.general.mean_word_length_chars": ["Длина слова","символов / слово",2],
    "fantlab.dialogue.author_text_inside_dialogue_percent": ["Авторские ремарки внутри диалогов","%",2],
    "fantlab.dialogue.mean_dialogue_sentence_length_chars": ["Длина реплики","символов / предложение",2],
    "fantlab.dialogue.mean_narration_sentence_length_chars": ["Длина авторского предложения","символов / предложение",2]
  };
  const names = {
    "fantlab.general.characters":"Символы с пробелами",
    "fantlab.general.words":"Слова",
    "fantlab.punctuation.question.per_1000_words":"Вопросительные знаки",
    "fantlab.punctuation.colon.per_1000_words":"Двоеточия",
    "fantlab.punctuation.ellipsis.per_1000_words":"Многоточия",
    "fantlab.punctuation.exclamation_ellipsis.per_1000_words":"Восклицания с многоточием",
    "fantlab.punctuation.exclamation.per_1000_words":"Восклицательные знаки",
    "fantlab.punctuation.parentheses.per_1000_words":"Скобки",
    "fantlab.punctuation.period.per_1000_words":"Точки",
    "fantlab.punctuation.question_ellipsis.per_1000_words":"Вопросы с многоточием",
    "fantlab.punctuation.question_exclamation.per_1000_words":"Вопросы с восклицанием",
    "fantlab.punctuation.quote.per_1000_words":"Кавычки",
    "fantlab.punctuation.semicolon.per_1000_words":"Точки с запятой",
    "fantlab.punctuation.triple_exclamation.per_1000_words":"Тройные восклицания",
    "fantlab.vocabulary.uasz_3000":"УАСЗ · окно 3 000",
    "fantlab.vocabulary.uasz_10000":"УАСЗ · окно 10 000",
    "fantlab.vocabulary.uasz_100000":"УАСЗ · окно 100 000",
    "fantlab.vocabulary.unique_words":"Уникальные словоформы",
    "fantlab.vocabulary.active_dictionary":"Словарные формы",
    "fantlab.vocabulary.active_nondictionary":"Внесловарные формы",
    "scriptorium.general.sentences":"Количество предложений (расширение)"
  };
  const el = id => document.getElementById(id);
  const chartButtons = [...document.querySelectorAll("[data-chart]")];
  const chartSortButton = el("chart-sort");
  const chartCsvButton = el("chart-export-csv");
  const chartSelectedCsvButton = el("chart-export-selected-csv");
  const chartCopyButton = el("copy-chart-link");
  const bookLinks = [...document.querySelectorAll("[data-book]")];
  const catalogCards = [...document.querySelectorAll("#books .book[data-catalog-key]")];
  const catalogFilter = el("catalog-filter");
  const catalogOrigin = el("catalog-origin");
  const catalogAuthor = el("catalog-author");
  const catalogMetric = el("catalog-metric");
  const catalogSearch = el("catalog-search");
  const catalogOrder = el("catalog-order");
  const catalogGrid = document.querySelector("#books .book-grid");
  const catalogReset = el("catalog-reset");
  const catalogClear = el("catalog-clear");
  const catalogJump = el("catalog-jump");
  const catalogCopyButton = el("copy-catalog-link");
  const catalogCsvButton = el("catalog-export-csv");
  const one = el("choose-book");
  const search = el("search-metric");
  const status = el("table-status");
  const readerDataStatus = el("reader-data-status");
  const retryDataButton = el("retry-reader-data");
  const body = el("measurement-rows");
  const out = el("export-button");
  const singleMarkdownButton = el("export-markdown-button");
  const leftSelect = el("pair-left");
  const rightSelect = el("pair-right");
  const pairMetric = el("pair-metric");
  const pairOnlyShared = el("pair-only-shared");
  const pairSwapButton = el("pair-swap");
  const pairCopyButton = el("copy-pair-link");
  const pairExportButton = el("pair-export");
  const pairCsvButton = el("pair-export-csv");
  const pairMarkdownButton = el("pair-export-markdown");
  const libraryCsvButton = el("library-export-csv");
  let data;
  let completeSnapshot;
  let expandedCatalogDocument=null;
  const activeCatalogDocument=()=>expandedCatalogDocument||data;
  let currentBook = "anna";
  let currentChart = "fantlab.dialogue.share_percent";
  let sortChart = false;

  function isNumeric(x) {
    return typeof x === "number" && Number.isFinite(x);
  }
  function verify(doc) {
    if (!doc || doc.schema !== "scriptorium-ru-reader-v2" ||
        doc.language_module !== "ru" ||
        doc.scientific_claim !== "DIAGNOSTIC_ONLY" ||
        doc.fantlab_input_identity !== "UNKNOWN" ||
        doc.comparability?.m2_parity_admissible !== false ||
        doc.counts?.m2_source_matched !== 0 ||
        doc.counts?.work_count !== 13 ||
        doc.counts?.measured_works !== 11 ||
        doc.counts?.awaiting_measurement !== 2 ||
        doc.counts?.metrics_total !== 298 ||
        doc.counts?.numeric_total !== 249 ||
        doc.counts?.unavailable_total !== 49 ||
        doc.language_modules?.ru?.measured_work_count !== 11 ||
        doc.language_modules?.en?.state !== "planned_not_measured" ||
        doc.language_modules?.en?.measured_work_count !== 0 ||
        !Array.isArray(doc.books) || doc.books.length !== 13) {
      throw Error("Русский каталог или научный статус изменён");
    }
    const census = {anna:[28,23],waves:[27,23],silver:[29,24],
                    karamazov:[29,24],hyperboloid:[29,24],beketova:[11,11],resurrection:[29,24],road:[29,24],oblomov:[29,24],humiliated:[29,24],shishmareva:[29,24]};
    const seen = new Set();
    const editionKeys = new Set();
    let observed = 0, missing = 0;
    for (const book of doc.books) {
      if (typeof book.key !== "string" || seen.has(book.key) ||
          typeof book.candidate_id !== "string" || !book.candidate_id ||
          book.language !== "ru" ||
          !["ru","fr","en"].includes(book.original_language) ||
          typeof book.display_title !== "string" || !book.display_title ||
          typeof book.display_author !== "string" || !book.display_author ||
          typeof book.edition_id !== "string" || !book.edition_id ||
          typeof book.family_id !== "string" || !book.family_id ||
          typeof book.text_status !== "string" ||
          !Array.isArray(book.metrics)) throw Error("Некорректная идентичность книги");
      seen.add(book.key);
      const editionKey = book.family_id + ":" + book.edition_id + ":" + book.language;
      if (editionKeys.has(editionKey)) throw Error("Смешаны разные редакции");
      editionKeys.add(editionKey);
      if (book.original_language !== book.language &&
          (!book.translator || typeof book.translator.name !== "string" ||
           !book.translator.name.trim() || typeof book.translator.id !== "string")) {
        throw Error("Перевод без переводчика");
      }
      const expected = census[book.key];
      if (expected) {
        if (book.text_status !== "measured" ||
            book.measured !== expected[1] ||
            book.unavailable !== expected[0]-expected[1] ||
            book.metrics.length !== expected[0] ||
            typeof book.source_sha256 !== "string" ||
            !/^[a-f0-9]{64}$/.test(book.source_sha256) ||
            !/^https:\/\/github.com\/drevendev\/Scriptorium\/blob\/master\//.test(book.evidence_url)) {
          throw Error("Подмена измеренного источника или охвата");
        }
        if (book.key === "resurrection") {
          const characters=book.metrics.find(m=>m.id==="fantlab.general.characters");
          const words=book.metrics.find(m=>m.id==="fantlab.general.words");
          if (book.source_sha256 !== "2725a60a810d8aae4beff9dbc73ff85cf6da066b1c5272aaebf21addbe4ccaa0" ||
              characters?.actual !== 890835 || characters?.reference !== 881244 ||
              words?.actual !== 136129 || words?.reference !== 126457) {
            throw Error("Воскресение: подмена закреплённых измерений");
          }
        }
        if (book.key === "road") {
          const characters=book.metrics.find(m=>m.id==="fantlab.general.characters");
          const words=book.metrics.find(m=>m.id==="fantlab.general.words");
          if (book.source_sha256 !== "e33a28b8dcdb3ac339147c6587b27c182dd910784122b367db41bc93dfc2dbee" ||
              book.source_revision_id !== 5585836 ||
              book.edition_id !== "ru-wikisource-az-lib-oldid-5585836" ||
              characters?.actual !== 442656 || characters?.reference !== 438439 ||
              words?.actual !== 65072 || words?.reference !== 61299) {
            throw Error("Дорога в никуда: подмена закреплённой альтернативной редакции");
          }
        }
        if (book.key === "oblomov") {
          const chars=book.metrics.find(m=>m.id==="fantlab.general.characters");
          const words=book.metrics.find(m=>m.id==="fantlab.general.words");
          const sentences=book.metrics.find(m=>m.id==="scriptorium.general.sentences");
          if (book.candidate_id!=="goncharov-oblomov-azlib-ru" ||
              book.source_revision_id!==5724579 ||
              book.edition_id!=="ru-wikisource-az-lib-oldid-5724579" ||
              book.source_sha256!=="144a5ea17195e7ce10d69a5855a67781510dac51fd44237e1bc856536c3b3887" ||
              book.blob_sha1!=="98c9877658ab1dd7467e5a4b2fd0abb4103deb98" ||
              chars?.actual!==930248 || chars?.reference!==null ||
              words?.actual!==147447 || words?.reference!==null ||
              sentences?.actual!==14353 || sentences?.kind!=="extension" ||
              book.metrics.some(m=>m.reference!==null)) {
            throw Error("Обломов: подмена исходника или научного статуса");
          }
        }
        if (book.key === "humiliated") {
          const chars=book.metrics.find(m=>m.id==="fantlab.general.characters");
          const words=book.metrics.find(m=>m.id==="fantlab.general.words");
          const sentences=book.metrics.find(m=>m.id==="scriptorium.general.sentences");
          const dialogue=book.metrics.find(m=>m.id==="fantlab.dialogue.share_percent");
          if (book.candidate_id!=="dostoevsky-humiliated-and-insulted-azlib-ru" ||
              book.source_revision_id!==5611473 ||
              book.edition_id!=="ru-wikisource-az-lib-oldid-5611473" ||
              book.source_sha256!=="ffc6825db7f442c7df93136e8ddf90ce44be8801cdbaa727d5fe642db3fad8fa" ||
              book.blob_sha1!=="acfb3fb1cd0eb3713e45b062438253d19a68bcad" ||
              book.original_language!=="ru" || book.translator!==null ||
              chars?.actual!==713925 || words?.actual!==118157 ||
              sentences?.actual!==10381 || sentences?.kind!=="extension" ||
              dialogue?.actual!==56.66327827623132 ||
              book.metrics.some(m=>m.reference!==null)) {
            throw Error("Униженные и оскорбленные: подмена закреплённого источника или научного статуса");
          }
        }

        if (book.key === "shishmareva") {
          const get=id=>book.metrics.find(m=>m.id===id);
          if (book.candidate_id!=="defoe-robinson-shishmareva-1935-vol1-ru" ||
              book.source_revision_id!==5634933 ||
              book.edition_id!=="ru-shishmareva-academia-1935-vol1-oldid-5634933" ||
              book.source_sha256!=="61e63ea9ca9329808073a04044e00d98ef8ccaf5f5f38b3beaab52ffd237be2f" ||
              book.blob_sha1!=="0afd42fe5825b7eb6b07ca209aef963e006f333b" ||
              book.original_language!=="en" ||
              book.translator?.id!=="maria-shishmareva" ||
              book.translator?.name!=="Мария Шишмарёва" ||
              book.translator?.authority_trace!=="corpus/candidates/source-edition-traces/defoe-robinson-crusoe-translation-pair-ru.json" ||
              get("fantlab.general.characters")?.actual!==572587 ||
              get("fantlab.general.words")?.actual!==93704 ||
              get("scriptorium.general.sentences")?.actual!==4382 ||
              get("fantlab.vocabulary.unique_words")?.actual!==16739 ||
              get("fantlab.dialogue.share_percent")?.actual!==0.2405145502922629 ||
              book.metrics.some(m=>m.reference!==null) ||
              book.metrics.filter(m=>m.actual===null).length!==5)
            throw Error("Шишмарёва: подмена измеренной редакции, переводчика или статуса");
        }
        const fields = new Set();
        let available = 0;
        for (const m of book.metrics) {
          if (!m || typeof m.id !== "string" || fields.has(m.id) ||
              !/^(fantlab|scriptorium)\.[a-z0-9_.]+$/.test(m.id) ||
              !(m.actual === null || isNumeric(m.actual)) ||
              !(m.reference === null || isNumeric(m.reference)) ||
              !["not_run","unavailable","measured"].includes(m.status) ||
              (m.actual !== null) !== (m.status === "measured") ||
              !["candidate","extension"].includes(m.kind) ||
              (m.kind === "extension" && m.reference !== null)) {
            throw Error("Ненадёжное измерение или значение UNKNOWN");
          }
          fields.add(m.id);
          if (m.actual !== null) available++;
        }
        if (available !== expected[1]) throw Error("Изменено количество чисел");
        observed += available;
        missing += book.metrics.length-available;
      } else {
        if (book.text_status === "measured" ||
            book.metrics.length !== 0 ||
            book.measured !== 0 ||
            book.unavailable !== 0 ||
            typeof book.trace !== "string") throw Error("Нельзя считать заявку измеренной книгой");
      }
    }
    if (seen.size !== 13 || Object.keys(census).some(x=>!seen.has(x)) ||
        observed !== 249 || missing !== 49 ||
        doc.books.filter(b=>b.text_status === "measured").length !== 11 ||
        doc.books.filter(b=>b.translator).length !== 3) throw Error("Подмена итогов каталога");
    // The static cards must match the verified evidence record exactly.
    const cardKeys=catalogCards.map(card=>card.dataset.catalogKey);
    if (cardKeys.length!==doc.books.length ||
        new Set(cardKeys).size!==doc.books.length ||
        doc.books.some(book=>{
          const card=catalogCards.find(c=>c.dataset.catalogKey===book.key);
          return !card || card.dataset.status!==(
            book.text_status==="measured"?"measured":"pending");
        })) throw Error("Карточки библиотеки не соответствуют проверенным данным");
    const measured = doc.books.filter(b=>b.text_status === "measured");
    const chartProfiles=["metrics","normalization","dialogue","punctuation"];
    const baseline=measured[0]?.profiles;
    for (const book of measured) {
      if (!chartProfiles.every(k=>typeof baseline?.[k]==="string" &&
           book.profiles?.[k]===baseline[k])) {
        throw Error("Несопоставимые профили измерений");
      }
    }
    for (const book of measured) {
      const needed = Object.keys(metrics);
      if (book.key === "beketova") {
        // The distinct translated version has ten shared observed metrics but
        // not every diagnostic field in the original FantLab registry.
        if (!["fantlab.dialogue.share_percent",
               "fantlab.general.mean_sentence_length_chars",
               "fantlab.punctuation.comma.per_1000_words"].every(id=>
                 book.metrics.some(row=>row.id===id&&isNumeric(row.actual)))) {
          throw Error("Недоступна сопоставимая метрика перевода");
        }
      } else if (!needed.slice(0,3).every(id=>
                   book.metrics.some(row=>row.id===id&&isNumeric(row.actual)))) {
        throw Error("Отсутствуют проверенные значения для диаграммы");
      }
    }
  }

  function getBook(key) {
    return data.books.find(b=>b.key===key && b.text_status==="measured");
  }
  function lookup(book,id) {
    return book.metrics.find(row=>row.id===id);
  }
  function pretty(x,places=2) {
    return x === null ? "—" :
      new Intl.NumberFormat("ru-RU",{maximumFractionDigits:places}).format(x);
  }
  function exact(x) {
    return x === null ? "UNKNOWN" : String(x);
  }
  function label(id) {
    return metrics[id]?.[0] || names[id] || id.replace(/^fantlab\./,"").replaceAll("_"," ").replaceAll("."," · ");
  }
  function unit(id) {
    if (metrics[id]) return metrics[id][1];
    if (id === "scriptorium.general.sentences") return "предложения";
    if (id === "fantlab.general.characters") return "символы с пробелами";
    if (id === "fantlab.general.words") return "слова";
    if (["fantlab.vocabulary.unique_words",
         "fantlab.vocabulary.active_dictionary",
         "fantlab.vocabulary.active_nondictionary"].includes(id)) return "слова";
    if (["fantlab.vocabulary.uasz_3000",
         "fantlab.vocabulary.uasz_10000",
         "fantlab.vocabulary.uasz_100000"].includes(id))
      return "уникальные словарные формы на окно";
    if (id.includes(".punctuation.")) return "на 1000 слов";
    if (id.endsWith("_percent")) return "%";
    return "кандидатные единицы";
  }
  function insertText(parent,tag,value,cls) {
    const node = document.createElement(tag);
    node.textContent = value;
    if (cls) node.className = cls;
    parent.appendChild(node);
    return node;
  }
  // Deep-link measured metric names to the exact, source-free Russian definition.
  // DOM textContent + URI encoding keep evidence-derived IDs out of HTML markup.
  function appendMetricDefinition(parent,id,shown=label(id)) {
    const link=document.createElement("a");
    link.href="./metrics.html#metric-"+encodeURIComponent(id);
    link.className="metric-definition-link";
    link.textContent=shown;
    link.setAttribute("aria-label","Методика показателя: "+label(id));
    parent.appendChild(link);
    return link;
  }
  // Source-unmatched arithmetic only, not parity, tolerance or a pass/fail score.
  function diagnosticDelta(m) {
    if (m.kind==="extension") return "N/A";
    if (!isNumeric(m.actual)||!isNumeric(m.reference)) return "—";
    const delta=m.actual-m.reference;
    if (!Number.isFinite(delta)) return "—";
    if (delta===0) return "0";
    const whole=Number.isInteger(m.actual)&&Number.isInteger(m.reference);
    const magnitude=Math.abs(delta);
    const display=!whole&&magnitude<0.0005?"<0,001":pretty(magnitude,whole?0:3);
    return (delta>0?"+":"−")+display+(unit(m.id)==="%"?" п.п.":"");
  }
  function makeTableRow(m) {
    const tr=document.createElement("tr");
    const th=insertText(tr,"th","");
    th.scope="row";
    appendMetricDefinition(th,m.id);
    insertText(th,"code",m.id);
    insertText(tr,"td",m.actual===null?m.status.toUpperCase():(m.exactActual??exact(m.actual)));
    insertText(tr,"td",m.kind==="extension"?"N/A":exact(m.reference));
    insertText(tr,"td",diagnosticDelta(m),"benchmark-delta");
    insertText(tr,"td",unit(m.id));
    insertText(tr,"td",m.kind==="extension"?"Расширение Scriptorium":
               m.actual===null?m.status.toUpperCase():"Диагностика · несовпавший источник");
    return tr;
  }
  // Presentation-only filtering; never promote research leads to measured books.
  // Static provenance links remain visible when JS or verified data is unavailable.
  let catalogCopyAttempt=0;
  // Only permit exact source-verified author names; an arbitrary URL cannot invent a facet.
  function allowedCatalogAuthor(value) {
    return value==="all" || (typeof value==="string" && safeCatalogQuery(value) &&
      data.books.some(book=>book.display_author===value));
  }
  // Restrict the facet to verified comparison IDs. Zero is observed, NOT_RUN is not.
  function allowedCatalogMetric(value) {
    return value==="all" || (typeof value==="string" &&
      Object.prototype.hasOwnProperty.call(metrics,value));
  }
  // Share and restore metric ordering only alongside an allow-listed observation.
  function validCatalogOrder(value,availableMetric) {
    return ["catalog","title","author","dialogue","length","coverage"].includes(value) ||
      (availableMetric!=="all" && ["metric_desc","metric_asc"].includes(value));
  }
  // Descriptive median for the visible, actually observed edition subset.
  // Never impute NOT_RUN; sorting a copy preserves catalogue and DOM order.
  function observedMedian(values) {
    if (!Array.isArray(values) || !values.every(isNumeric))
      throw Error("Медиана: непроверенные наблюдения");
    if (!values.length) return null;
    const sorted=[...values].sort((a,b)=>a-b);
    const middle=Math.floor(sorted.length/2);
    return values.length%2 ? sorted[middle] :
      sorted[middle-1]/2+sorted[middle]/2;
  }
  function updateCatalog() {
    catalogCopyAttempt++;
    el("copy-catalog-feedback").textContent="";
    const mode=["all","measured","pending","translated"].includes(catalogFilter.value)
      ? catalogFilter.value : "all";
    const origin=["all","ru","en","fr"].includes(catalogOrigin.value)
      ? catalogOrigin.value : "all";
    const author=allowedCatalogAuthor(catalogAuthor.value) ? catalogAuthor.value : "all";
    const availableMetric=allowedCatalogMetric(catalogMetric.value) ? catalogMetric.value : "all";
    const query=catalogSearch.value.normalize("NFKC").toLocaleLowerCase("ru")
      .replace(/ё/g,"е").trim();
    // Allow a reader to find a translation by author AND translator in any order.
    // Match only the validated metadata; neither text nor queries leave the browser.
    const terms=query ? query.split(/\s+/u) : [];
    let shown=0, measured=0, pending=0;
    const matchingMeasured=[];
    const observedMetricValues=[];
    // Display is rounded for a five-column/mobile catalogue, never the source data.
    // Prefix approximations and distinguish small nonzero observations from zero.
    function compactMetricValue(value) {
      const places=metrics[availableMetric]?.[2] ?? 2;
      const scale=10**places;
      const rounded=Math.round(value*scale)/scale;
      const number=new Intl.NumberFormat("ru-RU",{maximumFractionDigits:places});
      if (value!==0 && rounded===0)
        return (value<0?"−":"")+"<"+number.format(1/scale);
      return (rounded===value?"":"≈")+number.format(value);
    }
    // Filter and build contextual comparison in the visible DOM order, not
    // the frozen source array order. A signed right-minus-left delta must
    // follow the books the reader actually sees after sorting.
    for (const card of catalogGrid.children) {
      if (!catalogCards.includes(card)) continue;
      const book=activeCatalogDocument().books.find(b=>b.key===card.dataset.catalogKey);
      if (!book) throw Error("Нет проверенного источника для карточки");
      const isMeasured=book.text_status==="measured";
      const isTranslation=book.original_language!==book.language;
      // Search only validated edition, author and translator metadata, never book text.
      const text=[book.display_title,book.display_author,book.translator?.name||""]
        .join(" ").normalize("NFKC").toLocaleLowerCase("ru").replace(/ё/g,"е");
      const modeMatches=mode==="all" ||
        (mode==="measured" && isMeasured) ||
        (mode==="pending" && !isMeasured) ||
        (mode==="translated" && isTranslation);
      const selectedObservation=availableMetric==="all" ? null :
        (isMeasured ? lookup(book,availableMetric) : null);
      const available=availableMetric==="all" ||
        (selectedObservation?.status==="measured" && isNumeric(selectedObservation.actual));
      const visible=modeMatches && available &&
        (origin==="all" || book.original_language===origin) &&
        (author==="all" || book.display_author===author) &&
        terms.every(term=>text.includes(term));
      card.hidden=!visible;
      // Show verified numbers on visible measured cards and preserve the
      // original static coverage text when the metric facet is cleared.
      const note=card.querySelector?.(".availability");
      if (note && isMeasured) {
        if (!Object.prototype.hasOwnProperty.call(note.dataset,"baseText"))
          note.dataset.baseText=note.textContent;
        const coverage=expandedCatalogDocument && book.key==="beketova"
          ? "24 из 29 метрик измерены · 5 NOT_RUN" : note.dataset.baseText;
        note.textContent=coverage+
          (visible && availableMetric!=="all" && available
            ? " · "+metrics[availableMetric][0]+": "+
              compactMetricValue(selectedObservation.actual)+" "+metrics[availableMetric][1]
            : "");
      }
      if (visible && availableMetric!=="all" && available)
        observedMetricValues.push(selectedObservation.actual);
      if (visible) {
        shown++;
        if (isMeasured) { measured++; matchingMeasured.push(book); } else pending++;
      }
    }
    el("catalog-empty").hidden=shown!==0;
    // Filtering never steals keyboard focus; moving to a result is explicit.
    catalogJump.hidden=shown===0;
    catalogJump.disabled=shown===0;
    el("catalog-export-csv").disabled=measured===0;
    el("catalog-filter-status").textContent=shown
      ? "Показано "+shown+" из "+catalogCards.length+" книг: "+
        measured+" измерено, "+pending+" в подготовке. Переводы — отдельные редакции."
      : "Книг не найдено. Очистите поиск или измените фильтр.";
    // Only the currently visible measured editions contribute to this
    // descriptive range; neither ranking nor source-matched FantLab parity.
    const range=el("catalog-metric-range");
    const median=observedMedian(observedMetricValues);
    range.hidden=observedMetricValues.length===0;
    range.textContent=observedMetricValues.length===0 ? "" :
      "Диапазон «"+metrics[availableMetric][0]+"» для "+
      observedMetricValues.length+" показанных измеренных редакций: от "+
      compactMetricValue(Math.min(...observedMetricValues))+" до "+
      compactMetricValue(Math.max(...observedMetricValues))+" "+
      metrics[availableMetric][1]+". Медиана "+compactMetricValue(median)+" "+
      metrics[availableMetric][1]+". Округлено для просмотра (≈ или < для малых ненулевых); исходные значения в JSON. Не рейтинг и не паритет FantLab.";
    // Bridge the filtered catalogue to the existing real all-edition chart.
    // Preserve catalogue facets in the URL while stating the chart's wider scope.
    const chartAction=el("catalog-chart-action"), chartLink=el("catalog-chart-link");
    chartAction.hidden=observedMetricValues.length===0;
    if (!chartAction.hidden) {
      const rawQuery=catalogSearch.value.trim();
      const safeQuery=safeCatalogQuery(rawQuery) ? rawQuery : "";
      const selectedOrder=validCatalogOrder(catalogOrder.value,availableMetric)
        ? catalogOrder.value : "catalog";
      chartLink.href=catalogShareHref(mode,origin,safeQuery,selectedOrder,author,availableMetric)
        .replace(/#books$/,"")+"&metric="+encodeURIComponent(availableMetric)+"#charts";
      chartLink.textContent="Открыть диаграмму «"+metrics[availableMetric][0]+"» ↗";
    } else {
      chartLink.removeAttribute("href");
      chartLink.textContent="Открыть диаграмму выбранного показателя";
    }
    // Offer a real comparison only for exactly two visible, measured, distinct
    // editions with compatible profiles and an observed shared starting metric.
    // A pending source is never promoted to an analyzed book by a filter.
    const pairPrompt=el("catalog-pair-prompt"), pairLink=el("catalog-pair-link");
    const pairProfiles=["metrics","normalization","dialogue","vocabulary","punctuation"];
    const pairStartingMetric=availableMetric==="all"
      ? "fantlab.dialogue.share_percent" : availableMetric;
    const pairReady=shown===2 && matchingMeasured.length===2 &&
      matchingMeasured[0].key!==matchingMeasured[1].key &&
      [...pairMetric.options].some(option=>option.value===pairStartingMetric) &&
      pairProfiles.every(key=>typeof matchingMeasured[0].profiles?.[key]==="string" &&
        matchingMeasured[0].profiles[key]===matchingMeasured[1].profiles?.[key]) &&
      matchingMeasured.every(book=>{
        const metric=lookup(book,pairStartingMetric);
        return metric?.status==="measured" && isNumeric(metric.actual);
      });
    pairPrompt.hidden=!pairReady;
    if (pairReady) {
      const [left,right]=matchingMeasured;
      pairLink.href="?left="+encodeURIComponent(left.key)+
        "&right="+encodeURIComponent(right.key)+
        "&pair_metric="+encodeURIComponent(pairStartingMetric)+(expandedCatalogDocument?"&catalog_expanded=1":"")+"#pairs";
      pairLink.textContent="Сравнить «"+left.display_title+"» и «"+right.display_title+"» ↗";
    } else {
      pairLink.removeAttribute("href");
      pairLink.textContent="Сравнить выбранные книги";
    }
    // A share link is explicit: typing never changes history or sends a query.
    const raw=catalogSearch.value.trim();
    const modeLink=el("catalog-mode-link");
    const modeOrder=validCatalogOrder(catalogOrder.value,availableMetric)?catalogOrder.value:"catalog";
    modeLink.href=catalogShareHref(mode,origin,safeCatalogQuery(raw)?raw:"",modeOrder,author,availableMetric,!expandedCatalogDocument);
    const share=el("share-catalog");
    share.hidden=!safeCatalogQuery(raw);
    catalogCopyButton.disabled=share.hidden;
    if (!share.hidden) {
      const order=validCatalogOrder(catalogOrder.value,availableMetric)
        ? catalogOrder.value : "catalog";
      share.href=catalogShareHref(mode,origin,raw,order,author,availableMetric);
      share.textContent=raw ? "Ссылка на этот поиск ↗" : "Ссылка на выбранный список ↗";
    } else {
      share.removeAttribute("href");
    }
    // Clear or refresh chart highlights as catalogue filters change. Values
    // and the chart's all-edition baseline are never modified by this update.
    if (typeof updateChart==="function" && el("chart-series")) updateChart();
  }

  function catalogShareHref(mode,origin,raw,order,author="all",availableMetric="all",expanded=!!expandedCatalogDocument) {
    return "?catalog="+encodeURIComponent(mode)+
      (origin==="all"?"":"&original="+encodeURIComponent(origin))+
      (author==="all"?"":"&author="+encodeURIComponent(author))+
      (availableMetric==="all"?"":"&available_metric="+encodeURIComponent(availableMetric))+
      (raw?"&q="+encodeURIComponent(raw):"")+
      (order==="catalog"?"":"&catalog_order="+encodeURIComponent(order))+
      (expanded?"&catalog_expanded=1":"")+"#books";
  }

  // Use current sorted DOM order, never the original catalogue array order.
  // Programmatic article focus does not alter normal Tab order; its next link remains tabbable.
  function jumpToFirstCatalogResult() {
    if (catalogJump.disabled) return;
    const card=[...catalogGrid.children].find(item=>catalogCards.includes(item) && !item.hidden);
    if (!card) return;
    card.tabIndex=-1;
    card.focus();
  }

  // A full empty-state reset restores DOM/keyboard order while preserving unrelated pair links.
  function resetCatalog() {
    catalogFilter.value="all";
    catalogOrigin.value="all";
    catalogAuthor.value="all";
    catalogMetric.value="all";
    catalogSearch.value="";
    catalogOrder.value="catalog";
    try {
      const url=new URL(window.location.href);
      url.searchParams.delete("catalog");
      url.searchParams.delete("original");
      url.searchParams.delete("author");
      url.searchParams.delete("available_metric");
      url.searchParams.delete("q");
      url.searchParams.delete("catalog_order");
      window.history.replaceState(null,"",url);
    } catch (_) {
      // Local file previews can disallow history changes; reset still works.
    }
    sortCatalog();
    updateCatalog();
    catalogSearch.focus();
  }

  // Keyboard navigation is enabled only after the source-free snapshot validates.
  // Never hijack typing, IME composition, modifier shortcuts or disabled controls.
  function handleCatalogSearchKeys(event) {
    if (catalogSearch.disabled || event.defaultPrevented || event.isComposing ||
        event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
    if (event.key === "Escape" && event.target === catalogSearch && catalogSearch.value) {
      event.preventDefault();
      catalogSearch.value="";
      updateCatalog();
      return;
    }
    if (event.key !== "/") return;
    const target=event.target;
    if (target && typeof target.closest === "function" &&
        target.closest("input, textarea, select, [contenteditable]")) return;
    event.preventDefault();
    catalogSearch.focus();
  }

  // Reject invisible direction overrides in shareable catalogue queries.
  // This protects link/readout integrity without altering Cyrillic search terms.
  function safeCatalogQuery(raw) {
    return typeof raw==="string" && raw.length<=120 &&
      !/[\u0000-\u001f\u007f-\u009f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u.test(raw);
  }

  // Reject foreign/oversized URL input, preserve all static cards on failed JSON.
  function catalogFromUrl() {
    const params=new URLSearchParams(window.location.search);
    const requested=params.get("catalog");
    const mode=["all","measured","pending","translated"].includes(requested)
      ? requested : "all";
    const requestedOrigin=params.get("original");
    const origin=["ru","en","fr"].includes(requestedOrigin)
      ? requestedOrigin : "all";
    const requestedAuthor=params.get("author");
    const author=allowedCatalogAuthor(requestedAuthor) ? requestedAuthor : "all";
    const availableMetric=allowedCatalogMetric(params.get("available_metric")) ? params.get("available_metric") : "all";
    const raw=params.get("q")||"";
    const requestedOrder=params.get("catalog_order");
    const order=requestedOrder!=="catalog" &&
      validCatalogOrder(requestedOrder,availableMetric)
      ? requestedOrder : "catalog";
    return {mode,origin,author,availableMetric,query:safeCatalogQuery(raw)?raw:"",order};
  }
  function restoreCatalogFromUrl() {
    const state=catalogFromUrl();
    catalogFilter.value=state.mode;
    catalogOrigin.value=state.origin;
    catalogAuthor.value=state.author;
    catalogMetric.value=state.availableMetric;
    catalogSearch.value=state.query;
    catalogOrder.value=state.order;
    // Restore the URL order before building the contextual two-book link.
    sortCatalog();
    updateCatalog();
  }

  // Reorder actual DOM nodes, not visual CSS order: keyboard navigation
  // and screen-reader traversal must match the visible catalogue sequence.
  // The default, no-JS catalogue stays in source order.
  function sortCatalog() {
    const availableMetric=allowedCatalogMetric(catalogMetric.value) ? catalogMetric.value : "all";
    const metricActive=availableMetric!=="all";
    // Disable unavailable ranking actions until the verified metric facet is set.
    for (const option of catalogOrder.options) {
      if (option.value==="metric_desc" || option.value==="metric_asc")
        option.disabled=!metricActive;
    }
    const selected=validCatalogOrder(catalogOrder.value,availableMetric)
      ? catalogOrder.value : "catalog";
    if (catalogOrder.value!==selected) catalogOrder.value=selected;
    const collator=new Intl.Collator("ru",{sensitivity:"base",numeric:true});
    const entries=catalogCards.map((card,ordinal)=>{
      // All 13 validated catalogue entries are sortable; getBook() deliberately
      // excludes the two pending editions from measurement/comparison routes.
      const book=activeCatalogDocument().books.find(b=>b.key===card.dataset.catalogKey);
      if (!book) throw Error("Нет проверенного источника для сортировки");
      const field=book.text_status==="measured"
        ? lookup(book,"fantlab.dialogue.share_percent") : null;
      const lengthField=book.text_status==="measured"
        ? lookup(book,"fantlab.general.characters") : null;
      const selectedField=metricActive && book.text_status==="measured"
        ? lookup(book,availableMetric) : null;
      return {card,ordinal,title:book.display_title,author:book.display_author,
        selectedValue:selectedField?.status==="measured" && isNumeric(selectedField.actual)
          ? selectedField.actual : null,
        coverage:book.text_status==="measured" && Number.isSafeInteger(book.measured) && book.measured>=0
          ? book.measured : null,
        dialogue:book.text_status==="measured"&&field&&isNumeric(field.actual)
          ?field.actual:null,
        characters:lengthField?.status==="measured" &&
          Number.isSafeInteger(lengthField.actual) && lengthField.actual>=0
          ?lengthField.actual:null};
    });
    if (selected==="title") entries.sort((a,b)=>
      collator.compare(a.title,b.title)||a.ordinal-b.ordinal);
    if (selected==="author") entries.sort((a,b)=>
      collator.compare(a.author,b.author)||collator.compare(a.title,b.title)||a.ordinal-b.ordinal);
    if (selected==="dialogue") entries.sort((a,b)=>{
      if (a.dialogue===null) return b.dialogue===null?a.ordinal-b.ordinal:1;
      if (b.dialogue===null) return -1;
      return b.dialogue-a.dialogue||a.ordinal-b.ordinal;
    });
    if (selected==="length") entries.sort((a,b)=>{
      if (a.characters===null) return b.characters===null?a.ordinal-b.ordinal:1;
      if (b.characters===null) return -1;
      return b.characters-a.characters||a.ordinal-b.ordinal;
    });
    if (selected==="coverage") entries.sort((a,b)=>{
      if (a.coverage===null) return b.coverage===null?a.ordinal-b.ordinal:1;
      if (b.coverage===null) return -1;
      return b.coverage-a.coverage||a.ordinal-b.ordinal;
    });
    if (selected==="metric_desc" || selected==="metric_asc") entries.sort((a,b)=>{
      if (a.selectedValue===null) return b.selectedValue===null?a.ordinal-b.ordinal:1;
      if (b.selectedValue===null) return -1;
      return (selected==="metric_asc" ? a.selectedValue-b.selectedValue :
        b.selectedValue-a.selectedValue)||a.ordinal-b.ordinal;
    });
    for (const item of entries) catalogGrid.appendChild(item.card);
    const selectedLabel=metricActive ? metrics[availableMetric][0] : "не выбрана";
    const selectedUnit=metricActive ? metrics[availableMetric][1] : "";
    const descriptions={
      catalog:"Исходный порядок каталога.",
      title:"Книги упорядочены по русским названиям.",
      author:"По имени автора в проверенном каталоге, затем по названию книги. Переводы остаются отдельными редакциями; это навигация, не оценка языка.",
      dialogue:"По доле диалогов в измеренных текстах, от большей к меньшей; без измерений — в конце. Ноль не означает отсутствие данных.",
      length:"По измеренному объёму нормализованного текста в символах с пробелами, от большего к меньшему; без измерений — в конце. Ноль не означает отсутствие данных.",
      coverage:"По числу измеренных полей, от большего к меньшему; без измерений — в конце. Разные редакции имеют разные наборы полей: это не процент полноты, оценка качества или паритет с FantLab.",
      metric_desc:"«"+selectedLabel+"» ("+selectedUnit+"): по убыванию точного измерения; NOT_RUN после измеренных. Не рейтинг качества и не паритет FantLab.",
      metric_asc:"«"+selectedLabel+"» ("+selectedUnit+"): по возрастанию точного измерения; NOT_RUN после измеренных. Не рейтинг качества и не паритет FantLab."
    };
    el("catalog-sort-status").textContent=descriptions[selected]+
      " Порядок клавиатуры совпадает с экранным; ссылка на поиск сохраняет выбранную сортировку.";
  }

  // Copy only the currently validated same-page catalogue link, never a
  // changed/foreign anchor or a stale asynchronous clipboard result.
  function verifiedCatalogShareUrl() {
    const anchor=el("share-catalog"), href=anchor?.getAttribute("href");
    const raw=catalogSearch.value.trim();
    if (anchor?.hidden || typeof href!=="string" || !href.startsWith("?catalog=") ||
        !safeCatalogQuery(raw)) return null;
    const mode=["all","measured","pending","translated"].includes(catalogFilter.value)
      ?catalogFilter.value:"all";
    const origin=["all","ru","en","fr"].includes(catalogOrigin.value)
      ?catalogOrigin.value:"all";
    const author=allowedCatalogAuthor(catalogAuthor.value)?catalogAuthor.value:"all";
    const availableMetric=allowedCatalogMetric(catalogMetric.value)?catalogMetric.value:"all";
    const order=validCatalogOrder(catalogOrder.value,availableMetric)
      ?catalogOrder.value:"catalog";
    if (href!==catalogShareHref(mode,origin,raw,order,author,availableMetric)) return null;
    try {
      const page=new URL(window.location.href), target=new URL(href,page);
      return target.origin===page.origin && target.pathname===page.pathname &&
        target.hash==="#books" ? target.href : null;
    } catch (_) { return null; }
  }

  async function copyCatalogShareUrl() {
    if (catalogCopyButton.disabled) return;
    const sequence=++catalogCopyAttempt;
    const feedback=el("copy-catalog-feedback"), link=verifiedCatalogShareUrl();
    feedback.textContent="";
    if (!link) {
      feedback.textContent="Нет проверенной ссылки для копирования.";
      return;
    }
    if (!window.isSecureContext || typeof window.navigator?.clipboard?.writeText!=="function") {
      feedback.textContent="Копирование недоступно. Откройте ссылку рядом и скопируйте адрес.";
      return;
    }
    try {
      await window.navigator.clipboard.writeText(link);
      if (sequence!==catalogCopyAttempt || verifiedCatalogShareUrl()!==link) return;
      feedback.textContent="Ссылка на библиотеку скопирована.";
    } catch (_) {
      if (sequence!==catalogCopyAttempt || verifiedCatalogShareUrl()!==link) return;
      feedback.textContent="Не удалось скопировать. Откройте ссылку рядом и скопируйте адрес.";
    }
  }

  // Reader extension v1: a relative, source-free numeric neighborhood, NOT
  // an authorship classifier, literary-quality score, or FantLab parity.
  const neighborMetricIds = [
    "fantlab.dialogue.share_percent",
    "fantlab.general.mean_sentence_length_chars",
    "fantlab.punctuation.comma.per_1000_words"
  ];
  const neighborProfiles = ["metrics","normalization","dialogue","vocabulary","punctuation"];

  function measuredNeighborValue(book,id) {
    const row=lookup(book,id);
    return row?.status==="measured" && isNumeric(row.actual) ? row.actual : null;
  }

  function rankMetricNeighbors(anchorBook,books) {
    if (!anchorBook || anchorBook.text_status!=="measured" || !Array.isArray(books)) return [];
    // Keep all compared measurements and algorithm profiles genuinely compatible.
    const pool=books.filter(book=>
      book.text_status==="measured" &&
      neighborProfiles.every(p=>typeof anchorBook.profiles?.[p]==="string" &&
        book.profiles?.[p]===anchorBook.profiles[p]) &&
      neighborMetricIds.every(id=>measuredNeighborValue(book,id)!==null)
    );
    if (!pool.includes(anchorBook) || pool.length<2) return [];
    const spans=neighborMetricIds.map(id=>{
      const values=pool.map(book=>measuredNeighborValue(book,id));
      return Math.max(...values)-Math.min(...values);
    });
    // All three constant columns contain no ranking information.
    if (!spans.some(span=>span>0)) return [];
    return pool.filter(book=>book!==anchorBook).map(book=>({
      book,
      distance:neighborMetricIds.reduce((total,id,i)=>
        total+(spans[i]>0
          ?Math.abs(measuredNeighborValue(book,id)-measuredNeighborValue(anchorBook,id))/spans[i]
          :0),0)/neighborMetricIds.length,
      catalogIndex:books.indexOf(book)
    })).sort((a,b)=>a.distance-b.distance || a.catalogIndex-b.catalogIndex).slice(0,3);
  }

  function updateMetricNeighbors(book) {
    const list=el("neighbor-list");
    const status=el("neighbor-status");
    const ranked=rankMetricNeighbors(book,data.books);
    const fragment=document.createDocumentFragment();
    for (const item of ranked) {
      const li=document.createElement("li");
      const link=document.createElement("a");
      link.href="?left="+encodeURIComponent(book.key)+"&right="+
        encodeURIComponent(item.book.key)+
        "&pair_metric=fantlab.dialogue.share_percent#pairs";
      link.textContent=item.book.display_title+" — сравнить ↗";
      li.appendChild(link);
      insertText(li,"small","Среднее нормированное расстояние: "+
        pretty(item.distance,3)+" (0 = равенство трёх показателей)");
      fragment.appendChild(li);
    }
    if (!ranked.length) {
      const li=document.createElement("li");
      li.textContent="Нет других совместимых измеренных редакций для этого подбора.";
      fragment.appendChild(li);
    }
    list.replaceChildren(fragment);
    status.textContent=ranked.length
      ? "Показаны "+ranked.length+" ближайшие измеренные редакции. Это относительное расстояние по трём полям, а не авторский профиль, оценка качества или совпадение с FantLab."
      : "Подбор недоступен: нужны две разные редакции с тремя совместимыми измерениями и ненулевым разбросом.";
  }

  // Match only measured metric metadata, never manuscript text.
  // Words are order-independent, and Russian ё/е spelling is equivalent.
  function metricMatchesQuery(metric, query) {
    const fold=value=>value.toLocaleLowerCase("ru").replace(/ё/g,"е");
    const terms=fold(query).trim().split(/\s+/u).filter(Boolean);
    const haystack=fold(metric.id+" "+label(metric.id)+" "+unit(metric.id));
    return terms.every(term=>haystack.includes(term));
  }

  function getSingleBook(key) {
    return activeCatalogDocument().books.find(b=>b.key===key && b.text_status==="measured");
  }
  function updateSingle() {
    const book=getSingleBook(currentBook);
    if (!book) return;
    const selected=book.metrics.filter(m=>metricMatchesQuery(m,search.value));
    const nodes=document.createDocumentFragment();
    for (const m of selected) nodes.appendChild(makeTableRow(m));
    if (!selected.length) {
      const row=document.createElement("tr");
      const td=insertText(row,"td","Ничего не найдено. Очистите поиск, чтобы увидеть все метрики.");
      td.colSpan=6; nodes.appendChild(row);
    }
    body.replaceChildren(nodes);
    el("table-caption").textContent=book.display_title+" · "+book.metrics.length+
      " метрик, нет подтверждённого совпадения с FantLab";
    status.textContent=selected.length+" из "+book.metrics.length+" полей; "+
      book.measured+" измерены, "+book.unavailable+" недоступны; M2 0/5"+
      (book.key==="beketova"&&book.metrics.length===29?" · Расширенный снимок Бекетовой; подбор соседей исторический.":"");
    el("evidence-source").href=book.evidence_url;
    const fantlab=el("fantlab-reference");
    if (book.fantlab_url) {
      fantlab.hidden=false; fantlab.href=book.fantlab_url;
      fantlab.textContent="Референс FantLab ↗";
    } else {
      fantlab.hidden=true;fantlab.removeAttribute("href");
    }
  }
  // The URL identifies an allow-listed measured edition, never a data source.
  // Unknown, pending and foreign keys resolve to the honest static Anna fallback.
  function bookFromUrl() {
    const requested = new URLSearchParams(window.location.search).get("book");
    return getBook(requested) ? requested : "anna";
  }
  function selectBook(key, addHistory=false, focusHeading=false) {
    const book = getBook(key);
    if (!book) return;
    currentBook = key;
    one.value = key;
    search.value = "";
    updateSingle();
    updateMetricNeighbors(book);
    const direct = el("share-work");
    direct.href = "?book=" + encodeURIComponent(key) +
      (expandedCatalogDocument?"&catalog_expanded=1":"") + "#measurements";
    direct.textContent = "Прямая ссылка на «" + book.display_title + "» ↗";
    if (addHistory) {
      const url = new URL(window.location.href);
      url.searchParams.set("book", key);
      if (expandedCatalogDocument) url.searchParams.set("catalog_expanded","1");
      else url.searchParams.delete("catalog_expanded");
      url.hash = "measurements";
      window.history.pushState(null, "", url);
    }
    if (focusHeading) {
      el("measurements").scrollIntoView({block:"start",behavior:"auto"});
      el("measurements-title").focus({preventScroll:true});
    }
  }

  // Highlight only verified, visible catalogue editions when the original
  // catalogue-to-chart route selects the same observed metric. This is purely
  // visual context: chart values, distribution and CSV retain all 11 editions.
  function chartCatalogSelection(id,search,activeMetric,cards) {
    const params=new URLSearchParams(search);
    if (params.getAll("catalog").length!==1 ||
        params.getAll("metric").length!==1 ||
        params.getAll("available_metric").length!==1 ||
        !["all","measured","pending","translated"].includes(params.get("catalog")) ||
        params.get("metric")!==id || params.get("available_metric")!==id ||
        activeMetric!==id) return null;
    return new Set(cards.filter(card=>!card.hidden &&
      card.dataset.status==="measured").map(card=>card.dataset.catalogKey));
  }

  // The frozen editions do not share every measured field; missing is not zero.
  function updateChart() {
    const conf=metrics[currentChart];
    if (!conf) throw Error("Показатель диаграммы не разрешён");
    const selection=chartCatalogSelection(currentChart,window.location.search,
      catalogMetric.value,catalogCards);
    const rows=activeCatalogDocument().books.filter(b=>b.text_status==="measured").map((b,ordinal)=>{
      const item=lookup(b,currentChart);
      return {key:b.key,title:b.display_title,evidenceUrl:b.evidence_url,
        value:item&&isNumeric(item.actual)?item.actual:null,ordinal};
    });
    // Presentation-only ordering; ties stay in catalog order and unknown is not zero.
    if (sortChart) rows.sort((a,b)=>{
      if (a.value===null) return b.value===null ? a.ordinal-b.ordinal : 1;
      if (b.value===null) return -1;
      return b.value-a.value || a.ordinal-b.ordinal;
    });
    const known=rows.filter(row=>row.value!==null);
    const high=Math.max(0,...known.map(row=>row.value));
    // A distribution summary is descriptive, never an author score or FantLab parity.
    // Calculate over available values only; a real zero must not disappear.
    const values=known.map(row=>row.value).sort((a,b)=>a-b);
    const formatValue=n=>pretty(n,conf[2])+(conf[1]==="%"?"%":" "+conf[1]);
    const medianOf=sorted=>{
      const middle=Math.floor(sorted.length/2);
      return sorted.length%2 ? sorted[middle] :
        sorted.length ? sorted[middle-1]/2+sorted[middle]/2 : null;
    };
    const median=medianOf(values);
    el("chart-summary").textContent=values.length ?
      "По "+values.length+" измеренным редакциям: минимум "+formatValue(values[0])+
      ", медиана "+formatValue(median)+", максимум "+formatValue(values.at(-1))+
      ". Описательный диапазон этой выборки — не норма и не доказательство авторства." :
      "Для выбранного показателя нет измеренных значений: минимум, медиана и максимум не рассчитываются. «Нет данных» не равно нулю.";
    el("chart-selection-panel").hidden=selection===null;
    chartSelectedCsvButton.hidden=selection===null || selection.size===0;
    chartSelectedCsvButton.disabled=chartSelectedCsvButton.hidden;
    if (selection!==null) {
      const subset=rows.filter(row=>selection.has(row.key)&&row.value!==null)
        .map(row=>row.value).sort((a,b)=>a-b);
      el("chart-selection-summary").textContent=
        "В текущем отборе выделено "+selection.size+" из "+rows.length+
        " измеренных редакций; остальные остаются для контекста. "+
        (subset.length ?
          "Для выделенных редакций ("+subset.length+" из "+selection.size+
          " со значением): минимум "+formatValue(subset[0])+", медиана "+
          formatValue(medianOf(subset))+", максимум "+formatValue(subset.at(-1))+
          ". Это описательная статистика отбора, а не рейтинг и не изменение полного графика." :
          "Для выделенных редакций нет измеренных значений: минимум, медиана и максимум не рассчитываются.")+
        " Ссылка на диаграмму и CSV включают полный набор без выделения.";
    } else {
      el("chart-selection-summary").textContent="";
    }
    const nodes=document.createDocumentFragment();
    const tableNodes=document.createDocumentFragment();
    for (const row of rows) {
      const highlighted=selection!==null && selection.has(row.key);
      const container=document.createElement("div");
      container.className="chart-row"+(row.value===null?" chart-missing":"")+
        (highlighted?" chart-selected":"");
      insertText(container,"span",row.title+(highlighted?" · в выборке":""));
      const track=insertText(container,"div","");
      track.className="bar-track";track.setAttribute("aria-hidden","true");
      if (row.value!==null) {
        const inner=insertText(track,"span","");
        inner.style.width=(high>0?100*row.value/high:0).toFixed(2)+"%";
      }
      insertText(container,"strong",row.value===null?"нет данных":
                 pretty(row.value,conf[2])+(conf[1]==="%"?"%":""));
      nodes.appendChild(container);
      const tableRow=document.createElement("tr");
      if (highlighted) tableRow.className="chart-selected";
      const titleCell=insertText(tableRow,"th","");
      titleCell.scope="row";
      const sourceLink=insertText(titleCell,"a",row.title);
      sourceLink.href=row.evidenceUrl;
      sourceLink.setAttribute("aria-label","Свидетельство: "+row.title);
      if (highlighted) insertText(titleCell,"span"," · в выборке","chart-selection-label");
      insertText(tableRow,"td",row.value===null?"нет данных":exact(row.value));
      insertText(tableRow,"td",conf[1]);
      tableNodes.appendChild(tableRow);
    }
    el("chart-series").replaceChildren(nodes);
    el("chart-table-rows").replaceChildren(tableNodes);
    el("chart-table-caption").textContent=conf[0]+" · "+conf[1]+
      " · "+known.length+" из "+rows.length+" измеренных книг";
    el("chart-unit").textContent=conf[0]+" · "+conf[1]+
      " · доступно для "+known.length+" из "+rows.length+
      " книг; нет данных ≠ 0. Числа округлены до "+conf[2]+" знаков."+
      (expandedCatalogDocument?" Расширенный снимок Бекетовой.":"");
    for (const btn of chartButtons) {
      btn.setAttribute("aria-pressed",String(btn.dataset.chart===currentChart));
    }
    chartSortButton.setAttribute("aria-pressed",String(sortChart));
    chartSortButton.textContent=sortChart ? "Вернуть порядок каталога" : "Сортировать по значению ↓";
  }

  // Share an allow-listed chart, never an arbitrary metric or data source.
  // Ranking is an explicit, validated presentation option.
  function chartFromUrl() {
    const requested = new URLSearchParams(window.location.search).get("metric");
    return Object.prototype.hasOwnProperty.call(metrics, requested) ? requested :
      "fantlab.dialogue.share_percent";
  }
  function chartOrderFromUrl() {
    return new URLSearchParams(window.location.search).get("chart_order")==="ranked";
  }
  function restoreChartFromUrl() {
    sortChart=chartOrderFromUrl();
    selectChart(chartFromUrl());
  }
  function selectChart(id, addHistory=false) {
    if (!Object.prototype.hasOwnProperty.call(metrics, id)) return;
    chartCopyAttempt++;
    currentChart = id;
    updateChart();
    const link = el("share-chart");
    link.href = "?metric=" + encodeURIComponent(id) +
      (sortChart ? "&chart_order=ranked" : "") +
      (expandedCatalogDocument?"&catalog_expanded=1":"") + "#charts";
    link.textContent = "Прямая ссылка на диаграмму «" + metrics[id][0] + "»" +
      (sortChart ? " (по убыванию)" : "") + " ↗";
    if (addHistory) {
      const url = new URL(window.location.href);
      url.searchParams.set("metric", id);
      if (sortChart) url.searchParams.set("chart_order","ranked");
      else url.searchParams.delete("chart_order");
      url.hash = "charts";
      window.history.pushState(null, "", url);
    }
  }

  const pairedIds = [
    "fantlab.dialogue.share_percent",
    "fantlab.dialogue.author_text_inside_dialogue_percent",
    "fantlab.dialogue.mean_dialogue_sentence_length_chars",
    "fantlab.dialogue.mean_narration_sentence_length_chars",
    "fantlab.general.mean_sentence_length_chars",
    "fantlab.general.mean_word_length_chars",
    "fantlab.punctuation.comma.per_1000_words",
    "fantlab.punctuation.dash.per_1000_words",
    "fantlab.punctuation.question.per_1000_words"
  ];
  function sharedPairRows(a,b) {
    return pairedIds.flatMap(id=>{
      const av=lookup(a,id),bv=lookup(b,id);
      return (av&&bv&&isNumeric(av.actual)&&isNumeric(bv.actual))?
        [{id,left:av.actual,right:bv.actual}]:[];
    });
  }
  // The visual table includes unavailable eligible metrics. Numeric exports remain
  // restricted to fields actually measured in both independently bound editions.
  function pairCoverageRows(a,b) {
    return pairedIds.map(id=>{
      const l=lookup(a,id),r=lookup(b,id);
      return {
        id,
        left:l&&isNumeric(l.actual)?l.actual:null,
        right:r&&isNumeric(r.actual)?r.actual:null
      };
    });
  }
  // Source-free, edition-bound and deterministic. The export contains only
  // allow-listed measured fields already displayed in the comparison table.
  function buildPairExport(leftKey,rightKey) {
    const a=getSingleBook(leftKey),b=getSingleBook(rightKey);
    if (!a||!b||a.key===b.key) return null;
    const profiles=["metrics","normalization","dialogue","vocabulary","punctuation"];
    if (!profiles.every(profile=>
      typeof a.profiles?.[profile]==="string" &&
      a.profiles[profile]===b.profiles?.[profile])) return null;
    const rows=sharedPairRows(a,b);
    if (!rows.length) return null;
    const identity=book=>({
      key:book.key,candidate_id:book.candidate_id,
      title:book.display_title,author:book.display_author,
      analysis_language:book.language,original_language:book.original_language,
      translator:book.translator||null,edition_id:book.edition_id,
      source_sha256:book.source_sha256,evidence_url:book.evidence_url
    });
    return {
      schema:"scriptorium-ru-pair-comparison-v1",
      scientific_claim:"DIAGNOSTIC_ONLY",
      fantlab_input_identity:"UNKNOWN",m2_source_matched:0,
      text_included:false,comparison_direction:"right_minus_left",
      measurement_profiles:Object.fromEntries(profiles.map(p=>[p,a.profiles[p]])),
      left:identity(a),right:identity(b),
      metrics:rows.map(row=>{
        const measurementUnit=unit(row.id);
        return {
          id:row.id,unit:measurementUnit,
          delta_unit:measurementUnit==="%"?"percentage_points":measurementUnit,
          left_actual:row.left,right_actual:row.right,
          delta_right_minus_left:row.right-row.left
        };
      })
    };
  }
  function pairExportSuffix(report) {
    return [report.left,report.right].some(book=>book.key==="beketova" &&
      book.evidence_url.endsWith("/assets/beketova-complete-diagnostic.json"))?"-expanded":"";
  }
  function exportPair() {
    const result=buildPairExport(leftSelect.value,rightSelect.value);
    if (!result) {
      pairExportButton.disabled=true;
      return;
    }
    const blob=new Blob([JSON.stringify(result,null,2)+"\n"],{type:"application/json"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-pair-"+result.left.key+"-"+result.right.key+pairExportSuffix(result)+".json";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }


  // Flat CSV from the same validated evidence-bound JSON comparison.
  // Text is quoted and neutralized against spreadsheet formulas.
  function csvText(value) {
    const raw=String(value??"");
    // Keep the full original text after the apostrophe. Unicode format marks
    // and full-width operators can hide spreadsheet formulas on import.
    const unsafe=/^[\t\r\n\u0000]/u.test(raw) ||
      /^[\s\p{Cf}]*[=+@＝＋－＠-]/u.test(raw);
    const safe=unsafe?"'"+raw:raw;
    return '"'+safe.replaceAll('"','""')+'"';
  }
  function serializePairCsv(report) {
    // Keep translation identity inspectable even when JSON is not retained.
    for (const edition of [report.left,report.right]) {
      if (!["ru","fr","en"].includes(edition.original_language) ||
          edition.analysis_language !== "ru" ||
          (edition.original_language !== edition.analysis_language &&
           (!edition.translator?.id || !edition.translator?.name))) {
        throw Error("Неполное происхождение редакции для CSV");
      }
    }
    const headers=[
      "schema","csv_schema","scientific_claim","fantlab_input_identity","m2_source_matched",
      "comparison_direction","measurement_profiles",
      "left_key","left_candidate_id","left_title","left_author",
      "left_original_language","left_analysis_language","left_translator_id","left_translator",
      "left_edition_id","left_source_sha256","left_evidence_url",
      "right_key","right_candidate_id","right_title","right_author",
      "right_original_language","right_analysis_language","right_translator_id","right_translator",
      "right_edition_id","right_source_sha256","right_evidence_url",
      "metric_id","unit","delta_unit","left_actual","right_actual","delta_right_minus_left"
    ];
    const lines=report.metrics.map(metric=>{
      const fields=[
        report.schema,"scriptorium-ru-pair-csv-v2",report.scientific_claim,
        report.fantlab_input_identity,report.m2_source_matched,report.comparison_direction,
        JSON.stringify(report.measurement_profiles),
        report.left.key,report.left.candidate_id,report.left.title,report.left.author,
        report.left.original_language,report.left.analysis_language,
        report.left.translator?.id||"",report.left.translator?.name||"",
        report.left.edition_id,report.left.source_sha256,report.left.evidence_url,
        report.right.key,report.right.candidate_id,report.right.title,report.right.author,
        report.right.original_language,report.right.analysis_language,
        report.right.translator?.id||"",report.right.translator?.name||"",
        report.right.edition_id,report.right.source_sha256,report.right.evidence_url,
        metric.id,metric.unit,metric.delta_unit,
        metric.left_actual,metric.right_actual,metric.delta_right_minus_left
      ];
      if (fields.length!==headers.length) throw Error("Неполная схема CSV");
      return fields.slice(0,-3).map(csvText).concat(fields.slice(-3).map(String)).join(",");
    });
    return "\uFEFF"+[headers.join(","),...lines].join("\r\n")+"\r\n";
  }
  function exportPairCsv() {
    const result=buildPairExport(leftSelect.value,rightSelect.value);
    if (!result) {
      pairCsvButton.disabled=true;
      return;
    }
    const blob=new Blob([serializePairCsv(result)],{type:"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-pair-"+result.left.key+"-"+result.right.key+pairExportSuffix(result)+".csv";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }


  // Markdown keeps all nine eligible metric slots, including honest missing cells.
  function markdownCell(value) {
    return String(value??"")
      .replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029\u202a-\u202e\u2066-\u2069]/g," ")
      .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
      .replace(/\\/g,"\\\\").replace(/\|/g,"\\|")
      .replace(/[\x60*_\[\]]/g,"\\$&");
  }
  function serializePairMarkdown(report, coverage) {
    if (report?.schema!=="scriptorium-ru-pair-comparison-v1" ||
        report.scientific_claim!=="DIAGNOSTIC_ONLY" ||
        report.fantlab_input_identity!=="UNKNOWN" || report.m2_source_matched!==0 ||
        report.text_included!==false || report.comparison_direction!=="right_minus_left" ||
        !Array.isArray(report.metrics) || !report.metrics.length ||
        !Array.isArray(coverage) || coverage.length!==pairedIds.length)
      throw Error("Недостоверный научный статус Markdown-сравнения");
    for (const edition of [report.left,report.right]) {
      if (!edition || edition.analysis_language!=="ru" ||
          !["ru","fr","en"].includes(edition.original_language) ||
          !["title","author","candidate_id","edition_id","evidence_url"].every(k=>
            typeof edition[k]==="string" && edition[k].length>0) ||
          !/^[a-f0-9]{64}$/.test(edition.source_sha256||"") ||
          (edition.original_language!=="ru" &&
            (!edition.translator?.id || !edition.translator?.name)))
        throw Error("Неполное происхождение редакции Markdown-сравнения");
    }
    const profileKeys=["metrics","normalization","dialogue","vocabulary","punctuation"];
    if (!profileKeys.every(k=>typeof report.measurement_profiles?.[k]==="string" &&
        report.measurement_profiles[k].length>0))
      throw Error("Нет профиля Markdown-сравнения");
    const observed=new Map(report.metrics.map(m=>[m.id,m]));
    if (observed.size!==report.metrics.length ||
        report.metrics.some(m=>!pairedIds.includes(m.id)))
      throw Error("Неизвестная метрика Markdown-сравнения");
    const table=coverage.map((row,i)=>{
      if (row.id!==pairedIds[i] ||
          ![row.left,row.right].every(n=>n===null||isNumeric(n)))
        throw Error("Неполные измерения Markdown-сравнения");
      const both=row.left!==null&&row.right!==null,m=observed.get(row.id);
      if (both!==Boolean(m) || (both &&
          (m.left_actual!==row.left || m.right_actual!==row.right ||
           m.unit!==unit(row.id) ||
           m.delta_unit!==(m.unit==="%"?"percentage_points":m.unit) ||
           m.delta_right_minus_left!==row.right-row.left)))
        throw Error("Несогласованные значения Markdown-сравнения");
      return "| "+[
        label(row.id)+" ("+row.id+")",
        row.left===null?"нет данных":String(row.left),
        row.right===null?"нет данных":String(row.right),
        both?String(m.delta_right_minus_left):"нет совместного измерения",
        unit(row.id)+(unit(row.id)==="%"?" (Δ в п.п.)":"")
      ].map(markdownCell).join(" | ")+" |";
    });
    const provenance=[
      ["Произведение","title"],["Автор","author"],["Работа (ID)","candidate_id"],
      ["Редакция (ID)","edition_id"],["Язык оригинала","original_language"],
      ["Язык анализа","analysis_language"],["SHA-256","source_sha256"],
      ["Источник измерений","evidence_url"]
    ].map(([title,key])=>"| "+[title,report.left[key],report.right[key]]
      .map(markdownCell).join(" | ")+" |");
    for (const [index,title,key] of [[6,"Переводчик (ID)","id"],[7,"Переводчик","name"]])
      provenance.splice(index,0,"| "+[
        title,report.left.translator?.[key]||"не применимо",
        report.right.translator?.[key]||"не применимо"
      ].map(markdownCell).join(" | ")+" |");
    const profiles=profileKeys.map(k=>"| "+[k,report.measurement_profiles[k]]
      .map(markdownCell).join(" | ")+" |");
    return [
      "# Scriptorium · сравнение двух измеренных русскоязычных редакций","",
      "**DIAGNOSTIC_ONLY** · вход FantLab: **UNKNOWN** · **M2: 0/5**.",
      "Описательная диагностика; разница не доказывает влияние автора или переводчика.",
      "Не сравнивает иностранный оригинал с переводом. Исходные тексты не включены.","",
      "## Редакции и происхождение","","| Поле | Левая | Правая |",
      "| --- | --- | --- |",...provenance,"",
      "## Версии алгоритмов","","| Профиль | Версия |","| --- | --- |",...profiles,"",
      "## Показатели","",
      report.metrics.length+" из "+pairedIds.length+" метрик измерены с обеих сторон. «Нет данных» не ноль.",
      "Направление Δ: **правая − левая**; проценты сравниваются в процентных пунктах.","",
      "| Метрика (ID) | Левая | Правая | Δ правая − левая | Единица |",
      "| --- | ---: | ---: | ---: | --- |",...table,""
    ].join("\n");
  }
  function exportPairMarkdown() {
    const result=buildPairExport(leftSelect.value,rightSelect.value);
    if (!result) { pairMarkdownButton.disabled=true; return; }
    const text=serializePairMarkdown(result,pairCoverageRows(
      getSingleBook(result.left.key),getSingleBook(result.right.key)));
    const blob=new Blob([text],{type:"text/markdown;charset=utf-8"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-pair-"+result.left.key+"-"+result.right.key+pairExportSuffix(result)+".md";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }

  // Export every verified observed/unavailable field without admitting pending works.
  // UNKNOWN is an empty numeric cell with an explicit status, never the number zero.
  // CSV never implies FantLab source/algorithm parity and contains no source text.
  function serializeLibraryCsv(doc, orderedKeys=null) {
    // Only the validated, pinned projection can use the expanded catalogue.
    verify(doc===expandedCatalogDocument?data:doc);
    const measuredBooks=doc.books.filter(book=>book.text_status==="measured");
    let selectedBooks=measuredBooks;
    if (orderedKeys!==null) {
      if (!Array.isArray(orderedKeys) || orderedKeys.length===0 ||
          new Set(orderedKeys).size!==orderedKeys.length)
        throw Error("CSV: некорректный выбор книг");
      selectedBooks=orderedKeys.map(key=>{
        const book=measuredBooks.find(item=>item.key===key);
        if (!book) throw Error("CSV: книга не измерена или отсутствует");
        return book;
      });
    }
    const headers=[
      "export_schema","scientific_claim","fantlab_input_identity","m2_source_matched",
      "book_key","candidate_id","title","author","original_language","analysis_language",
      "translator_id","translator_name","edition_id","source_sha256","source_revision_id",
      "source_evidence_url","fantlab_reference_url","normalization_profile","metrics_profile",
      "dialogue_profile","vocabulary_profile","punctuation_profile",
      "metric_id","unit","actual","actual_status","fantlab_reference_display",
      "reference_status","metric_kind","comparison_class"
    ];
    const lines=[];
    for (const book of selectedBooks) {
      for (const metric of book.metrics) {
        const fields=[
          "scriptorium-ru-metric-catalog-csv-v1","DIAGNOSTIC_ONLY","UNKNOWN",0,
          book.key,book.candidate_id,book.display_title,book.display_author,
          book.original_language,book.language,book.translator?.id||"",
          book.translator?.name||"",book.edition_id,book.source_sha256,
          book.source_revision_id??"",book.evidence_url,book.fantlab_url||"",
          book.profiles.normalization,book.profiles.metrics,book.profiles.dialogue,
          book.profiles.vocabulary,book.profiles.punctuation,
          metric.id,unit(metric.id),metric.actual===null?"":
            (doc===expandedCatalogDocument && book.key==="beketova"?metric.exactActual:metric.actual),
          metric.status,metric.reference===null?"":metric.reference,
          metric.kind==="extension"?"NOT_APPLICABLE":
            metric.reference===null?"UNKNOWN":"DISPLAY_REFERENCE_ONLY",
          metric.kind,metric.kind==="extension"?"EXTENSION_ONLY":"DIAGNOSTIC_UNMATCHED_SOURCE"
        ];
        if (fields.length!==headers.length) throw Error("Некорректная структура CSV");
        lines.push(fields.map(csvText).join(","));
      }
    }
    const expected=orderedKeys===null?doc.counts.metrics_total:
      selectedBooks.reduce((total,book)=>total+book.metrics.length,0);
    if (lines.length!==expected) throw Error("Неполная таблица измерений");
    return "\uFEFF"+[headers.join(","),...lines].join("\r\n")+"\r\n";
  }
  function exportLibraryCsv() {
    downloadLibraryCsv(serializeLibraryCsv(data),"scriptorium-ru-measured-metrics.csv");
  }
  // The DOM order is the keyboard order after sorting. Pending cards never
  // contribute rows, and unverified snapshots cannot be exported.
  function exportCatalogCsv() {
    const orderedKeys=[...catalogGrid.children]
      .filter(card=>!card.hidden && card.dataset.status==="measured")
      .map(card=>card.dataset.catalogKey);
    downloadLibraryCsv(serializeLibraryCsv(activeCatalogDocument(),orderedKeys),
      "scriptorium-ru-filtered-metrics"+(expandedCatalogDocument?"-expanded":"")+".csv");
  }
  function downloadLibraryCsv(payload,filename) {
    const blob=new Blob([payload],{type:"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download=filename;
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }


  // Exact values behind a chart; absent field != NOT_RUN != numeric zero.
  function serializeChartCsv(doc, id, sorted, selectedKeys=null) {
    if (!Object.prototype.hasOwnProperty.call(metrics,id))
      throw Error("Показатель CSV не разрешён");
    if (!doc || doc.schema!=="scriptorium-ru-reader-v2" ||
        doc.scientific_claim!=="DIAGNOSTIC_ONLY" ||
        doc.fantlab_input_identity!=="UNKNOWN" ||
        doc.counts?.m2_source_matched!==0 ||
        doc.counts?.measured_works!==11 || !Array.isArray(doc.books))
      throw Error("Не подтверждён научный статус диаграммы");
    const measured=doc.books.filter(book=>book.text_status==="measured");
    if (measured.length!==11) throw Error("Неполный измеренный каталог");
    // Contextual exports accept only verified, measured edition keys.
    // The existing unscoped chart CSV must remain byte-identical.
    const subsetMode=selectedKeys!==null;
    if (subsetMode && (!(selectedKeys instanceof Set) || selectedKeys.size===0 ||
        [...selectedKeys].some(key=>!measured.some(book=>book.key===key))))
      throw Error("CSV: неподтверждённый выбор книг");
    const profiles=["metrics","normalization","dialogue","punctuation"];
    const baseline=measured[0].profiles;
    const rows=measured.map((book,ordinal)=>{
      if (!/^[a-f0-9]{64}$/.test(book.source_sha256||"") ||
          book.language!=="ru" || !["ru","fr","en"].includes(book.original_language) ||
          !book.edition_id || !book.evidence_url ||
          !profiles.every(k=>typeof book.profiles?.[k]==="string" &&
             book.profiles[k]===baseline[k]) ||
          (book.original_language!==book.language &&
             (!book.translator?.id || !book.translator?.name)))
        throw Error("CSV: неподтверждённая редакция или профиль");
      const field=lookup(book,id);
      if (field && (!["measured","not_run","unavailable"].includes(field.status) ||
                    (field.status==="measured")!==isNumeric(field.actual)))
        throw Error("CSV: неверный статус измерения");
      return {book,ordinal,value:field&&isNumeric(field.actual)?field.actual:null,
              status:field?.status||"not_recorded"};
    });
    if(sorted) rows.sort((a,b)=>{
      if(a.value===null)return b.value===null?a.ordinal-b.ordinal:1;
      if(b.value===null)return -1;
      return b.value-a.value||a.ordinal-b.ordinal;
    });
    const header=["schema","scientific_claim","fantlab_input_identity","m2_source_matched",
      "metric_id","metric_label","unit","sort_order","position","book_key",
      "title","author","original_language","analysis_language","translator_id",
      "translator","edition_id","source_sha256","evidence_url","actual","status",
      "metrics_profile","normalization_profile","dialogue_profile","punctuation_profile"];
    if (subsetMode) header.splice(1,0,"selection_scope");
    const exportRows=subsetMode ? rows.filter(row=>selectedKeys.has(row.book.key)) : rows;
    const lines=exportRows.map(({book,value,status},i)=>{
      const cells=[subsetMode?"scriptorium-ru-chart-subset-csv-v1":"scriptorium-ru-chart-csv-v1",
        ...(subsetMode?["catalog_highlight"]:[]),doc.scientific_claim,
        doc.fantlab_input_identity,doc.counts.m2_source_matched,id,
        metrics[id][0],metrics[id][1],sorted?"value_desc":"catalog",i+1,
        book.key,book.display_title,book.display_author,
        book.original_language,book.language,book.translator?.id||"",
        book.translator?.name||"",book.edition_id,book.source_sha256,
        book.evidence_url,value===null?"":String(value),status,
        ...profiles.map(k=>book.profiles[k])];
      if (cells.length!==header.length) throw Error("CSV: неполная строка");
      return cells.map(csvText).join(",");
    });
    return "\uFEFF"+[header.join(","),...lines].join("\r\n")+"\r\n";
  }
  function exportChartCsv() {
    const payload=serializeChartCsv(activeCatalogDocument(),currentChart,sortChart);
    const blob=new Blob([payload],{type:"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-chart-"+currentChart+(sortChart?"-ranked":"")+(expandedCatalogDocument?"-expanded":"")+".csv";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }

  function exportSelectedChartCsv() {
    // Re-read the validated visible selection at download time.
    const selected=chartCatalogSelection(currentChart,window.location.search,
      catalogMetric.value,catalogCards);
    if (!selected || !selected.size) return;
    downloadLibraryCsv(serializeChartCsv(activeCatalogDocument(),currentChart,sortChart,selected),
      "scriptorium-chart-"+currentChart+(sortChart?"-ranked":"")+"-subset"+(expandedCatalogDocument?"-expanded":"")+".csv");
  }

  function pairEditionDescription(book, side) {
    const translated=book.original_language!==book.language;
    const origin={fr:"французского",en:"английского",ru:"русского"};
    const type=translated
      ? "русский перевод с "+(origin[book.original_language]||book.original_language)+
        "; переводчик: "+book.translator.name
      : "русский оригинал";
    return side+" · "+book.display_title+" — "+type+
      ". Редакция: "+book.edition_id+
      " · SHA-256: "+book.source_sha256.slice(0,12)+"…";
  }
  function updatePairEditionContext(left,right) {
    el("pair-left-edition").textContent=pairEditionDescription(left,"Слева");
    el("pair-right-edition").textContent=pairEditionDescription(right,"Справа");
    const translated=left.original_language!==left.language ||
      right.original_language!==right.language;
    el("pair-edition-caveat").textContent=translated
      ? "Сопоставляются две измеренные русскоязычные редакции, НЕ французский/английский оригинал с переводом. Разница не доказывает вклад переводчика или автора; FantLab parity неизвестна."
      : "Сопоставляются две отдельные русскоязычные редакции. Разница не доказывает влияние автора или совпадение с входом FantLab.";
  }


  // Full-table contract is cross-checked against the installed metric catalog.
  // The legacy nine-field comparison/export schema is deliberately unchanged.
  const completeMetricDefinitions = [
    {
      "id": "fantlab.dialogue.author_text_inside_dialogue_percent",
      "label": "Авторские ремарки внутри диалогов",
      "unit": "percent"
    },
    {
      "id": "fantlab.dialogue.mean_dialogue_sentence_length_chars",
      "label": "Длина реплики",
      "unit": "characters/sentence"
    },
    {
      "id": "fantlab.dialogue.mean_narration_sentence_length_chars",
      "label": "Авторская фраза",
      "unit": "characters/sentence"
    },
    {
      "id": "fantlab.dialogue.share_percent",
      "label": "Доля диалогов",
      "unit": "percent"
    },
    {
      "id": "fantlab.general.characters",
      "label": "Символы с пробелами",
      "unit": "characters"
    },
    {
      "id": "fantlab.general.mean_sentence_length_chars",
      "label": "Средняя длина предложения",
      "unit": "characters/sentence"
    },
    {
      "id": "fantlab.general.mean_word_length_chars",
      "label": "Средняя длина слова",
      "unit": "characters/word"
    },
    {
      "id": "fantlab.general.words",
      "label": "Слова",
      "unit": "words"
    },
    {
      "id": "fantlab.punctuation.colon.per_1000_words",
      "label": "Двоеточия",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.comma.per_1000_words",
      "label": "Запятые",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.dash.per_1000_words",
      "label": "Тире и дефисы",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.ellipsis.per_1000_words",
      "label": "Многоточия",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.exclamation.per_1000_words",
      "label": "Восклицания",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.exclamation_ellipsis.per_1000_words",
      "label": "Восклицание + многоточие",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.parentheses.per_1000_words",
      "label": "Скобки",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.period.per_1000_words",
      "label": "Точки",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.question.per_1000_words",
      "label": "Вопросы",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.question_ellipsis.per_1000_words",
      "label": "Вопрос + многоточие",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.question_exclamation.per_1000_words",
      "label": "Вопрос + восклицание",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.quote.per_1000_words",
      "label": "Кавычки",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.semicolon.per_1000_words",
      "label": "Точки с запятой",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.punctuation.triple_exclamation.per_1000_words",
      "label": "Тройное восклицание",
      "unit": "occurrences/1000_words"
    },
    {
      "id": "fantlab.vocabulary.active_dictionary",
      "label": "Словарные формы",
      "unit": "words"
    },
    {
      "id": "fantlab.vocabulary.active_nondictionary",
      "label": "Внесловарные формы",
      "unit": "words"
    },
    {
      "id": "fantlab.vocabulary.uasz_10000",
      "label": "УАСЗ · окно 10 000",
      "unit": "unique_dictionary_words/window"
    },
    {
      "id": "fantlab.vocabulary.uasz_100000",
      "label": "УАСЗ · окно 100 000",
      "unit": "unique_dictionary_words/window"
    },
    {
      "id": "fantlab.vocabulary.uasz_3000",
      "label": "УАСЗ · окно 3 000",
      "unit": "unique_dictionary_words/window"
    },
    {
      "id": "fantlab.vocabulary.unique_words",
      "label": "Уникальные словоформы",
      "unit": "words"
    },
    {
      "id": "scriptorium.general.sentences",
      "label": "Предложения Scriptorium",
      "unit": "sentences"
    }
  ];
  const completeDeltaUnits = {
    "percent":"п.п.", "characters/word":"симв./слово",
    "characters/sentence":"симв./предл.", "occurrences/1000_words":"на 1000 слов"
  };
  const completeUnitLabels = {
    "characters":"символы с пробелами","words":"слова","sentences":"предложения",
    "characters/word":"симв./слово","characters/sentence":"симв./предл.",
    "percent":"%","occurrences/1000_words":"на 1000 слов",
    "unique_dictionary_words/window":"уникальные словарные формы / окно"
  };
  function completeDecimalParts(value) {
    // Bounds exceed every retained observation; reject rather than round drift.
    const match=typeof value==="string" && value.length<=80 &&
      /^(0|[1-9]\d*)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/.exec(value);
    if (!match) throw Error("Некорректное точное измерение");
    const exponent=Number(match[3]||0);
    if (!Number.isSafeInteger(exponent)||Math.abs(exponent)>60)
      throw Error("Недопустимый масштаб измерения");
    const fraction=match[2]||"";
    let coefficient=BigInt(match[1]+fraction),scale=fraction.length-exponent;
    if (scale<0) { coefficient*=10n**BigInt(-scale);scale=0; }
    if (scale>80 || coefficient.toString().length>80)
      throw Error("Недопустимая точность измерения");
    return {coefficient,scale};
  }
  function completeDecimalText(coefficient,scale) {
    const sign=coefficient<0n?"-":"";
    const digits=(coefficient<0n?-coefficient:coefficient).toString().padStart(scale+1,"0");
    return sign+(scale?digits.slice(0,-scale)+"."+digits.slice(-scale):digits);
  }
  function completeDelta(left,right) {
    const a=completeDecimalParts(left),b=completeDecimalParts(right);
    const scale=Math.max(a.scale,b.scale);
    const difference=b.coefficient*10n**BigInt(scale-b.scale)-
      a.coefficient*10n**BigInt(scale-a.scale);
    return completeDecimalText(difference,scale);
  }
  function parseCompleteSnapshot(raw,validated) {
    // JSON was already parsed and verified. Preserve numeric lexemes from those
    // same bytes, skipping escaped JSON strings rather than rounding via Number.
    const literal=JSON.parse(raw.replace(/("(?:\\.|[^"\\])*")|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
      (token,stringToken)=>stringToken===undefined?JSON.stringify(token):token));
    const definitions=new Set(completeMetricDefinitions.map(m=>m.id));
    const result=new Map();
    for (const book of validated.books.filter(b=>b.text_status==="measured")) {
      const exact=literal.books.find(b=>b.key===book.key);
      if (!exact || exact.metrics.length!==book.metrics.length)
        throw Error("Несовместимый снимок точных измерений");
      const observations=new Map();
      for (const m of book.metrics) {
        const original=exact.metrics.find(row=>row.id===m.id);
        if (!definitions.has(m.id)||!original||original.status!==m.status)
          throw Error("Неизвестный показатель точной таблицы");
        if (m.actual===null) {
          if (original.actual!==null||!["not_run","unavailable"].includes(m.status))
            throw Error("Некорректный пропуск измерения");
          observations.set(m.id,{status:m.status.toUpperCase(),value:null});
        } else {
          if (typeof m.actual!=="number"||!Number.isFinite(m.actual)||
              m.actual<0||m.status!=="measured"||Number(original.actual)!==m.actual)
            throw Error("Некорректное измерение");
          const {coefficient,scale}=completeDecimalParts(original.actual);
          observations.set(m.id,{status:"MEASURED",value:completeDecimalText(coefficient,scale)});
        }
      }
      result.set(book.key,observations);
    }
    return result;
  }

  // The expanded receipt supports the opt-in catalogue and the separate full
  // table. Historical exports and voice/tag snapshots stay unchanged. Validate the exact
  // reviewed receipt before exposing any new observation.
  function expandedCompletePairProjection(raw, legacy, book) {
    const receipt=JSON.parse(raw);
    const literal=JSON.parse(raw.replace(/("(?:\\.|[^"\\])*")|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
      (token,stringToken)=>stringToken===undefined?JSON.stringify(token):token));
    if (!book || book.key!=="beketova" || receipt.candidate_id!==book.candidate_id ||
        receipt.body_identity?.raw_sha256!==book.source_sha256 ||
        receipt.source_revision?.revision_id!==5304880 ||
        book.edition_id!=="ru-beketova-wikisource-oldid-5304880" ||
        !["metrics","normalization","dialogue","vocabulary","punctuation"].every(
          p=>receipt.scriptorium?.profiles?.[p]===book.profiles?.[p]) ||
        !Array.isArray(receipt.metrics) || receipt.metrics.length!==29)
      throw Error("Несовместимая редакция или профиль");
    const observations=new Map();
    const definitions=new Map(completeMetricDefinitions.map(m=>[m.id,m]));
    for (const [i,row] of receipt.metrics.entries()) {
      const id=row.metric_id, def=definitions.get(id), source=literal.metrics[i];
      if (!def || observations.has(id) || row.unit!==def.unit ||
          row.compatibility_status!==(id==="scriptorium.general.sentences"?"extension":"inferred"))
        throw Error("Несовместимая метрика");
      if (row.measurement_status==="NOT_RUN" && row.value===null && source.value===null) {
        observations.set(id,{status:"NOT_RUN",value:null});
      } else if (row.measurement_status==="measured" && isNumeric(row.value) &&
                 row.value>=0 && Number(source.value)===row.value) {
        const {coefficient,scale}=completeDecimalParts(source.value);
        observations.set(id,{status:"MEASURED",value:completeDecimalText(coefficient,scale)});
      } else throw Error("Некорректное наблюдение");
    }
    const previous=legacy.get("beketova");
    if (!previous || previous.size!==11 || observations.size!==29 ||
        [...observations.values()].filter(x=>x.status==="MEASURED").length!==24 ||
        [...previous].some(([id,old])=>{
          const fresh=observations.get(id);
          return !fresh || fresh.status!==old.status ||
            completeDelta(old.value,fresh.value).replace(/^0(?:\.0+)?$/,"0")!=="0";
        }))
      throw Error("Подмена исходных измерений");
    const snapshot=new Map(legacy);
    snapshot.set("beketova",observations);
    return {snapshot,book:{...book,source_revision_id:5304880,
      blob_sha1:"b6ed3092ebcb217b1aefcfaa5725ce930a82c1ac",
      evidence_url:"https://github.com/drevendev/Scriptorium/blob/e84d7cc0896f7bc990a967c7b10ab2da83f94b94/assets/beketova-complete-diagnostic.json"}};
  }

  let expandedCompletePair=null, useExpandedCompletePair=false;
  async function loadExpandedCompletePair() {
    if (!expandedCompletePair) {
      const response=await fetch("./assets/beketova-complete-diagnostic.json",
        {cache:"no-store",credentials:"omit"});
      if (!response.ok) throw Error("HTTP");
      const bytes=await response.arrayBuffer();
      const digest=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))]
        .map(x=>x.toString(16).padStart(2,"0")).join("");
      if (digest!=="c1d0a9905d34ecd27714ae2aa3d2c439714e80f8d33ce278ded3070505d2eb69")
        throw Error("Digest mismatch");
      expandedCompletePair=expandedCompletePairProjection(
        new TextDecoder("utf-8",{fatal:true}).decode(bytes),completeSnapshot,getBook("beketova"));
    }
    return expandedCompletePair;
  }

  function projectExpandedCatalog(legacy, expansion) {
    const old=legacy.books.find(b=>b.key==="beketova");
    const observations=expansion.snapshot.get(old.key);
    // Retain exact decimals for CSV; charts and sorting use finite Numbers.
    const projectedMetrics=[...observations].map(([id,row])=>({id,
      actual:row.value===null?null:Number(row.value),exactActual:row.value,
      reference:null,status:row.status.toLowerCase(),
      kind:id==="scriptorium.general.sentences"?"extension":"candidate"}));
    const book={...expansion.book,metrics:projectedMetrics,measured:24,unavailable:5};
    const books=legacy.books.map(b=>b===old?book:b);
    const numeric=books.reduce((n,b)=>n+b.metrics.filter(m=>isNumeric(m.actual)).length,0);
    const total=books.reduce((n,b)=>n+b.metrics.length,0);
    if (total!==316||numeric!==262||total-numeric!==54)
      throw Error("Несовместимый расширенный каталог");
    return {...legacy,books,counts:{...legacy.counts,metrics_total:total,
      numeric_total:numeric,unavailable_total:total-numeric}};
  }

  async function initializeCatalogMode() {
    const mode=el("catalog-mode-status"), link=el("catalog-mode-link");
    const params=new URLSearchParams(window.location.search);
    if (params.getAll("catalog_expanded").length===1 && params.get("catalog_expanded")==="1") {
      try {
        expandedCatalogDocument=projectExpandedCatalog(data,await loadExpandedCompletePair());
      } catch (_) {
        mode.textContent="Расширенный снимок не прошёл проверку. Показан исторический каталог; повторите попытку.";
        link.textContent="Повторить загрузку расширенного каталога";
        // A same-URL anchor would only scroll, not re-fetch the receipt.
        link.addEventListener("click",event=>{
          if (event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey) return;
          const target=new URL(link.href,window.location.href);
          if (target.origin===window.location.origin && target.pathname===window.location.pathname &&
              target.search===window.location.search) {
            event.preventDefault();
            window.history.replaceState(null,"",target.href);
            window.location.reload();
          }
        });
        return;
      }
      const bar=catalogCards.find(card=>card.dataset.catalogKey==="beketova")?.querySelector(".book-bar span");
      if (bar) bar.style.width=(100*24/29).toFixed(2)+"%";
      mode.textContent="Расширенный каталог: 316 полей, 262 числа, 54 пропуска. Фильтры, графики и CSV отбора используют этот снимок. Отдельный реестр и краткое сравнение используют тот же снимок. Полная таблица переключается отдельно; подбор соседей и профили остаются историческими.";
      link.textContent="Вернуть исторический каталог";
    }
  }
  async function toggleExpandedCompletePair() {
    const button=el("complete-pair-expanded"), status=el("complete-pair-expanded-status");
    if (button.disabled) return;
    if (useExpandedCompletePair) {
      useExpandedCompletePair=false;
    } else {
      button.disabled=true;
      status.textContent="Проверяем расширенные измерения…";
      try {
        await loadExpandedCompletePair();
        useExpandedCompletePair=true;
      } catch (_) {
        status.textContent="Расширенные данные недоступны или не прошли проверку. Историческая таблица сохранена; повторите попытку.";
        button.disabled=false;
        return;
      }
      button.disabled=false;
    }
    button.setAttribute("aria-pressed",String(useExpandedCompletePair));
    status.textContent=useExpandedCompletePair?
      "Расширенная таблица: 24 измерения Бекетовой, 5 NOT_RUN. Краткие графики и ссылки используют режим каталога.":
      "Историческая таблица: 11 измерений Бекетовой.";
    updatePair();
  }
  function activeCompleteSnapshot() {
    return useExpandedCompletePair?expandedCompletePair.snapshot:completeSnapshot;
  }
  function activeCompleteBook(key) {
    return useExpandedCompletePair&&key==="beketova"?expandedCompletePair.book:getBook(key);
  }

  function completePairRows(snapshot,left,right) {
    const a=snapshot.get(left),b=snapshot.get(right);
    if (!a||!b||left===right) throw Error("Выберите две разные измеренные редакции");
    const absent={status:"ABSENT",value:null};
    return completeMetricDefinitions.map(definition=>{
      const l=a.get(definition.id)||absent,r=b.get(definition.id)||absent;
      const deltaUnit=completeDeltaUnits[definition.unit]||null;
      return {...definition,left:l,right:r,deltaUnit,
        delta:l.value!==null&&r.value!==null&&deltaUnit?completeDelta(l.value,r.value):null};
    });
  }
  // Separate exact-format exports: the legacy nine-field contracts stay unchanged.
  function buildCompletePairExport(snapshot,a,b) {
    const profiles=["metrics","normalization","dialogue","vocabulary","punctuation"];
    if (!a||!b||a.key===b.key||a.text_status!=="measured"||b.text_status!=="measured"||
        !snapshot?.has(a.key)||!snapshot.has(b.key)||
        !profiles.every(p=>typeof a.profiles?.[p]==="string"&&a.profiles[p]===b.profiles?.[p]))
      return null;
    const identity=book=>({
      key:book.key,candidate_id:book.candidate_id,title:book.display_title,
      author:book.display_author,analysis_language:book.language,
      original_language:book.original_language,translator:book.translator||null,
      edition_id:book.edition_id,source_sha256:book.source_sha256,
      evidence_blob_sha1:book.blob_sha1,evidence_url:book.evidence_url
    });
    return {
      schema:"scriptorium-ru-complete-pair-v1",scientific_claim:"DIAGNOSTIC_ONLY",
      fantlab_input_identity:"UNKNOWN",m2_source_matched:0,text_included:false,
      comparison_direction:"right_minus_left",selection_scope:"all_definitions",
      numeric_encoding:"exact_decimal_string",
      measurement_profiles:Object.fromEntries(profiles.map(p=>[p,a.profiles[p]])),
      left:identity(a),right:identity(b),
      metrics:completePairRows(snapshot,a.key,b.key).map(m=>({
        id:m.id,label:m.label,unit:m.unit,
        kind:m.id==="scriptorium.general.sentences"?"extension":"inferred",
        left_status:m.left.status,left_actual:m.left.value,
        right_status:m.right.status,right_actual:m.right.value,
        delta_unit:m.deltaUnit?(m.unit==="percent"?"percentage_points":m.unit):null,
        delta_right_minus_left:m.delta
      }))
    };
  }
  function serializeCompletePairCsv(report) {
    const identityFields=["key","candidate_id","title","author","analysis_language",
      "original_language","translator_id","translator_name","edition_id",
      "source_sha256","evidence_blob_sha1","evidence_url"];
    const identity=book=>identityFields.map(k=>k==="translator_id"?book.translator?.id:
      k==="translator_name"?book.translator?.name:book[k]);
    const metadata=["schema","scientific_claim","fantlab_input_identity","m2_source_matched",
      "text_included","comparison_direction","selection_scope","numeric_encoding","measurement_profiles"];
    const header=[...metadata,...["left","right"].flatMap(side=>identityFields.map(k=>side+"_"+k)),
      "metric_id","label","unit","kind","left_status","right_status","delta_unit",
      "left_actual","right_actual","delta_right_minus_left"];
    const prefix=metadata.map(k=>k==="measurement_profiles"?JSON.stringify(report[k]):report[k])
      .concat(identity(report.left),identity(report.right));
    const lines=report.metrics.map(m=>prefix.concat(m.id,m.label,m.unit,m.kind,m.left_status,
      m.right_status,m.delta_unit).map(csvText).concat(
        [m.left_actual,m.right_actual,m.delta_right_minus_left].map(value=>{
          if(value===null)return "";
          if(typeof value!=="string"||! /^-?(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value))
            throw Error("Некорректное точное число CSV");
          return value;
        })).join(","));
    return "\uFEFF"+[header.join(","),...lines].join("\r\n")+"\r\n";
  }
  // Portable rendering of the same validated, complete exact report.
  function serializeCompletePairMarkdown(report) {
    if (report?.schema!=="scriptorium-ru-complete-pair-v1" ||
        report.scientific_claim!=="DIAGNOSTIC_ONLY" ||
        report.fantlab_input_identity!=="UNKNOWN" || report.m2_source_matched!==0 ||
        report.text_included!==false || report.comparison_direction!=="right_minus_left" ||
        report.selection_scope!=="all_definitions" || report.numeric_encoding!=="exact_decimal_string" ||
        !Array.isArray(report.metrics) || report.metrics.length!==completeMetricDefinitions.length)
      throw Error("Недостоверный полный Markdown-отчёт");
    const line=cells=>"| "+cells.map(markdownCell).join(" | ")+" |";
    const observation=(status,value)=>{
      if(status==="MEASURED" && typeof value==="string" && /^(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value))
        return value;
      if(["ABSENT","NOT_RUN","UNAVAILABLE"].includes(status)&&value===null)return status;
      throw Error("Некорректное наблюдение Markdown");
    };
    const table=report.metrics.map((m,i)=>{
      const def=completeMetricDefinitions[i];
      const deltaUnit=completeDeltaUnits[def.unit]?(def.unit==="percent"?"percentage_points":def.unit):null;
      const kind=def.id==="scriptorium.general.sentences"?"extension":"inferred";
      if(m.id!==def.id||m.label!==def.label||m.unit!==def.unit||m.kind!==kind||m.delta_unit!==deltaUnit)
        throw Error("Несовместимое определение Markdown");
      const left=observation(m.left_status,m.left_actual),right=observation(m.right_status,m.right_actual);
      const expected=deltaUnit&&m.left_actual!==null&&m.right_actual!==null?
        completeDelta(m.left_actual,m.right_actual):null;
      if(m.delta_right_minus_left!==expected)throw Error("Несогласованная разница Markdown");
      return line([m.label+" ("+m.id+")",left,right,
        expected===null?(deltaUnit?"— (нет совместного измерения)":"— (не предусмотрена)"):expected,
        completeUnitLabels[m.unit]+(m.unit==="percent"?" · Δ в п.п.":""),kind]);
    });
    const fields=[
      ["Произведение","title"],["Автор","author"],["Ключ","key"],["Работа (ID)","candidate_id"],
      ["Редакция (ID)","edition_id"],["Язык оригинала","original_language"],
      ["Язык анализа","analysis_language"],["SHA-256","source_sha256"],
      ["Git blob SHA-1","evidence_blob_sha1"],["Источник измерений","evidence_url"]
    ];
    const provenance=fields.map(([label,key])=>line([label,report.left[key],report.right[key]]));
    for(const [label,key] of [["Переводчик (ID)","id"],["Переводчик","name"]])
      provenance.push(line([label,report.left.translator?.[key]??"не применимо",
        report.right.translator?.[key]??"не применимо"]));
    const profiles=["metrics","normalization","dialogue","vocabulary","punctuation"]
      .map(key=>line([key,report.measurement_profiles[key]]));
    const shared=report.metrics.filter(m=>m.left_status==="MEASURED"&&m.right_status==="MEASURED").length;
    return [
      "# Scriptorium · полное сравнение двух измеренных русскоязычных редакций","",
      "**DIAGNOSTIC_ONLY** · вход FantLab: **UNKNOWN** · **M2: 0/5**.",
      "Описательная диагностика; разница не доказывает влияние автора или переводчика.",
      "Не сравнивает иностранный оригинал с переводом. Исходные тексты не включены.",
      "Схема: "+markdownCell(report.schema)+". Все 29 определений независимо от фильтров.","",
      "## Редакции и происхождение","","| Поле | Левая | Правая |",
      "| --- | --- | --- |",...provenance,"",
      "## Версии алгоритмов","","| Профиль | Версия |","| --- | --- |",...profiles,"",
      "## Показатели","",shared+" из 29 метрик измерены с обеих сторон.",
      "Числа — точные десятичные измерения (MEASURED); ABSENT, NOT_RUN и UNAVAILABLE — пропуски, не ноль.",
      "Δ = правая − левая; проценты — в процентных пунктах. Для абсолютных объёмов и словарных окон Δ не предусмотрена.","",
      "| Метрика (ID) | Левая | Правая | Δ правая − левая | Единица | Статус метода |",
      "| --- | ---: | ---: | ---: | --- | --- |",...table,""
    ].join("\n");
  }
  function downloadCompletePair(format) {
    const report=buildCompletePairExport(activeCompleteSnapshot(),activeCompleteBook(leftSelect.value),activeCompleteBook(rightSelect.value));
    if(!report)return;
    if(!["csv","json","md"].includes(format))throw Error("Неизвестный формат сравнения");
    const csv=format==="csv",markdown=format==="md";
    const payload=csv?serializeCompletePairCsv(report):markdown?serializeCompletePairMarkdown(report):JSON.stringify(report,null,2)+"\n";
    const blob=new Blob([payload],{type:csv?"text/csv;charset=utf-8":markdown?"text/markdown;charset=utf-8":"application/json"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-complete-pair-"+report.left.key+"-"+report.right.key+
      (useExpandedCompletePair&&(report.left.key==="beketova"||report.right.key==="beketova")?"-expanded":"")+"."+format;
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }


  // Separate versioned browser projection; historical v1 controls stay unchanged.
  const profilePairSourceBlob="a84986fd72ad616006b8ce179d1653e5ecf13729";
  const profilePairReceipt="c1d0a9905d34ecd27714ae2aa3d2c439714e80f8d33ce278ded3070505d2eb69";
  const profilePairEvidence="https://github.com/drevendev/Scriptorium/blob/9ba8f36440b15fc41374209437048ae2e486d579/scriptorium/metrics.py";
  const currentAnnaBlob="7a6c6fd90f90be42465638017ab4872a54029463";
  const currentAnnaUrl="https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json";
  const currentAnnaDash="fantlab.punctuation.dash.per_1000_words";

  // The exact receipt is an additive projection, never a mutation of the v1/v2 maps.
  async function loadCurrentPairExpansion(expansion,book) {
    const response=await fetch("./assets/anna-current-profile-diagnostic.json",
      {cache:"no-store",credentials:"omit"});
    if (!response.ok) throw Error("HTTP");
    const bytes=new Uint8Array(await response.arrayBuffer());
    const header=new TextEncoder().encode("blob "+bytes.length+"\0");
    const input=new Uint8Array(header.length+bytes.length);
    input.set(header);input.set(bytes,header.length);
    const digest=[...new Uint8Array(await crypto.subtle.digest("SHA-1",input))]
      .map(x=>x.toString(16).padStart(2,"0")).join("");
    if (digest!==currentAnnaBlob) throw Error("Current receipt digest mismatch");
    const raw=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
    return projectCurrentPairExpansion(expansion,book,raw);
  }
  function projectCurrentPairExpansion(expansion,book,raw) {
    const receipt=JSON.parse(raw);
    const exact=JSON.parse(raw.replace(/("(?:\\.|[^"\\])*")|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
      (token,stringToken)=>stringToken===undefined?JSON.stringify(token):token));
    const previous=expansion.snapshot.get("anna");
    if (book?.key!=="anna" || receipt.candidate_id!==book.candidate_id ||
        receipt.source_text?.raw_sha256!==book.source_sha256 ||
        receipt.source_text?.normalized_sha256!==book.source_sha256 ||
        receipt.source_text?.edition_match!=="unknown" ||
        receipt.diagnostic_boundary?.m2_parity_admissible!==false ||
        receipt.evidence?.historical_receipt_git_blob!==book.blob_sha1 ||
        !["metrics","punctuation","normalization"].every(p=>receipt.profiles?.[p]===book.profiles?.[p]) ||
        previous?.size!==28 || Object.keys(receipt.metrics||{}).length!==28)
      throw Error("Current Anna identity mismatch");
    const observations=new Map();
    for (const [id,old] of previous) {
      const row=receipt.metrics[id], literal=exact.metrics[id];
      if (!row || !literal || (row.actual===null)!==(old.value===null))
        throw Error("Current Anna missingness mismatch");
      if (row.actual===null) { observations.set(id,old);continue; }
      if (!isNumeric(row.actual)||row.actual<0||Number(literal.actual)!==row.actual||
          old.status!=="MEASURED") throw Error("Current Anna observation mismatch");
      const {coefficient,scale}=completeDecimalParts(literal.actual);
      const value=completeDecimalText(coefficient,scale);
      if (id===currentAnnaDash) {
        if (old.value!=="46.57370488346364"||value!=="40.59281699448318")
          throw Error("Unexpected dash replay");
        observations.set(id,{status:old.status,value});
      } else {
        if (!/^0(?:\.0+)?$/.test(completeDelta(old.value,value)))
          throw Error("Unrelated Anna observation changed");
        observations.set(id,old);
      }
    }
    const snapshot=new Map(expansion.snapshot);
    snapshot.set("anna",observations);
    return {...expansion,snapshot,anna:{...book,blob_sha1:currentAnnaBlob,evidence_url:currentAnnaUrl}};
  }

  function buildProfilePairV2(snapshot,a,b,expanded=false,current=false) {
    const report=buildCompletePairExport(snapshot,a,b);
    if (!report) return null;
    const expected={metrics:"scriptorium-metrics-v4",normalization:"scriptorium-text-v1",
      dialogue:"scriptorium-dialogue-v1",vocabulary:"scriptorium-vocabulary-v1",
      punctuation:"scriptorium-punctuation-v2"};
    const corrected=book=>{
      if (Object.keys(book.profiles||{}).length!==5 ||
          !Object.keys(expected).every(p=>book.profiles[p]===expected[p]))
        throw Error("Unknown historical profile");
      if (book.key!=="anna") return {...expected};
      if (book.candidate_id!=="tolstoy-anna-karenina-ru" ||
          book.source_sha256!=="1dcf2af815f6288099f77a038d873690fb0dc72edf81d2094fd29f3d5a30c205" ||
          snapshot.get(book.key).size!==28) throw Error("Anna identity mismatch");
      if (current) {
        if (book.blob_sha1!==currentAnnaBlob||book.evidence_url!==currentAnnaUrl)
          throw Error("Unverified current Anna");
        return {...expected};
      }
      return {...expected,metrics:"scriptorium-metrics-v3",punctuation:"scriptorium-punctuation-v1"};
    };
    report.schema=current?"scriptorium-ru-complete-pair-v3":"scriptorium-ru-complete-pair-v2";
    delete report.measurement_profiles;
    report.left.profiles=corrected(a);
    report.right.profiles=corrected(b);
    const same=Object.keys(expected).every(p=>report.left.profiles[p]===report.right.profiles[p]);
    report.profile_relation=same?"SAME_PROFILE":"MIXED_PROFILE";
    report.delta_policy="same complete profile only; descriptive, not parity";
    report.source_snapshot_git_blob_sha1=profilePairSourceBlob;
    report.expanded_beketova_receipt_sha256=expanded?profilePairReceipt:null;
    report.profile_correction_evidence_url=profilePairEvidence;
    if (current) {
      report.anna_current_receipt_git_blob_sha1=currentAnnaBlob;
      report.anna_current_receipt_url=currentAnnaUrl;
    }
    if (!same) for (const row of report.metrics) row.delta_right_minus_left=null;
    return report;
  }

  // Current links are separate from the historical pair and catalogue URL state.
  function requestedCurrentPair(keys,search,hash) {
    if (hash!=="#profile-pair-v3") return null;
    const params=new URLSearchParams(search);
    const left=params.getAll("current_left"),right=params.getAll("current_right");
    if (left.length!==1||right.length!==1||left[0]===right[0]||
        !keys.includes(left[0])||!keys.includes(right[0])) return null;
    return [left[0],right[0]];
  }

  function installProfilePairV2(raw,current=false) {
    const prefix=current?"profile-pair-v3":"profile-pair-v2";
    const panel=el(prefix),left=el(prefix+"-left"),
      right=el(prefix+"-right"),status=el(prefix+"-status"),
      download=el(prefix+"-json"),result=el(prefix+"-result"),
      tbody=el(prefix+"-rows"),charts=el(prefix+"-charts");
    let expansion=null,loading=false,report=null;
    const requested=current?requestedCurrentPair(data.books.filter(b=>b.text_status==="measured").map(b=>b.key),
      window.location.search,window.location.hash):null;
    const selected=key=>key==="beketova"?expansion.book:(current&&key==="anna"?expansion.anna:getBook(key));
    function render() {
      report=null;download.disabled=true;result.hidden=true;
      tbody.replaceChildren();charts.replaceChildren();
      if (!expansion) return;
      if (left.value===right.value) {
        status.textContent="Выберите две разные редакции.";return;
      }
      try {
        report=buildProfilePairV2(expansion.snapshot,selected(left.value),selected(right.value),true,current);
        if (!report) throw Error("Unknown pair");
        const mixed=report.profile_relation==="MIXED_PROFILE";
        for (const [side,caption] of [["left","Слева"],["right","Справа"]]) {
          const book=report[side],target=el(prefix+"-"+side+"-identity");
          target.replaceChildren();
          insertText(target,"strong",caption+" · "+book.title);
          insertText(target,"p",book.author+" · "+(book.translator?"перевод: "+book.translator.name:"оригинал")+" · "+book.edition_id);
          for (const [key,value] of Object.entries(book.profiles)) insertText(target,"p",key+": "+value);
          const link=insertText(target,"a","Источник измерений ↗");link.href=book.evidence_url;
        }
        let count=0;
        for (const row of report.metrics) {
          const tr=document.createElement("tr");tr.dataset.profileMetric=row.id;
          const th=insertText(tr,"th",row.label);th.scope="row";
          insertText(tr,"td",row.left_actual??row.left_status);
          insertText(tr,"td",row.right_actual??row.right_status);
          insertText(tr,"td",row.delta_right_minus_left??"—");
          insertText(tr,"td",completeUnitLabels[row.unit]+(row.unit==="percent"?" · Δ в п.п.":""));
          tbody.appendChild(tr);
          if (row.delta_right_minus_left!==null) count++;
        }
        if (!mixed) for (const id of ["fantlab.general.mean_word_length_chars",
          "fantlab.general.mean_sentence_length_chars","fantlab.dialogue.share_percent"]) {
          const row=report.metrics.find(m=>m.id===id);
          if (row.left_actual===null||row.right_actual===null) continue;
          const card=insertText(charts,"section","","pair-overview-metric");
          insertText(card,"h4",row.label+" · "+completeUnitLabels[row.unit]);
          const max=row.unit==="percent"?100:Math.max(1,Math.ceil(Number(row.left_actual)),Math.ceil(Number(row.right_actual)));
          insertText(card,"p","Шкала: 0–"+max+" · "+completeUnitLabels[row.unit],"graph-caption");
          for (const [side,tone] of [["left","a"],["right","b"]]) {
            const item=insertText(card,"div","","pair-row"),value=row[side+"_actual"];
            insertText(item,"span",report[side].title);
            const track=insertText(item,"div","","pair-track");track.setAttribute("aria-hidden","true");
            const fill=insertText(track,"span","","pair-fill-"+tone);
            fill.style.width=(100*Number(value)/max).toFixed(2)+"%";
            insertText(item,"strong",pretty(Number(value),2));
          }
        }
        status.textContent=(mixed?"MIXED_PROFILE · Разные методики: разности и общие графики отключены. ":
          "SAME_PROFILE · Методики совпадают; разности описательные. ")+
          "29 показателей, числовых разностей: "+count+". M2: 0/5.";
        result.hidden=false;download.disabled=false;
      } catch (_) {
        report=null;tbody.replaceChildren();charts.replaceChildren();
        status.textContent="Сравнение не прошло проверку. Числа не показаны.";
      }
    }
    async function open() {
      if (!panel.open||loading||expansion) return;
      loading=true;status.textContent="Проверяем точные версии измерений…";
      try {
        const bytes=new TextEncoder().encode(raw);
        const header=new TextEncoder().encode("blob "+bytes.length+"\0");
        const input=new Uint8Array(header.length+bytes.length);
        input.set(header);input.set(bytes,header.length);
        const digest=[...new Uint8Array(await crypto.subtle.digest("SHA-1",input))]
          .map(x=>x.toString(16).padStart(2,"0")).join("");
        if (digest!==profilePairSourceBlob) throw Error("Historical snapshot digest mismatch");
        const expanded=await loadExpandedCompletePair();
        expansion=current?await loadCurrentPairExpansion(expanded,getBook("anna")):expanded;
        for (const select of [left,right]) {
          select.replaceChildren();
          for (const book of data.books.filter(b=>b.text_status==="measured")) {
            const option=document.createElement("option");option.value=book.key;
            option.textContent=book.display_title;select.appendChild(option);
          }
          select.disabled=false;
        }
        [left.value,right.value]=requested??["anna","beketova"];render();
      } catch (_) {
        expansion=null;left.disabled=true;right.disabled=true;result.hidden=true;
        status.textContent="Данные "+(current?"v3":"v2")+" недоступны или не прошли проверку. Закройте и откройте этот раздел для повтора.";
      } finally {loading=false;}
    }
    panel.addEventListener("toggle",open);
    left.addEventListener("change",render);right.addEventListener("change",render);
    download.addEventListener("click",()=>{
      if (!report||download.disabled) return;
      const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+"\n"],{type:"application/json"}));
      const link=document.createElement("a");link.href=url;
      link.download="scriptorium-"+prefix+"-"+report.left.key+"-"+report.right.key+".json";
      document.body.appendChild(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
    if (requested) panel.open=true;
    if (panel.open) void open();
  }

  // View-only search across the complete registry, including absent definitions.
  function completePairMatchesQuery(metric,query) {
    const fold=value=>value.toLocaleLowerCase("ru").replace(/ё/g,"е");
    const terms=fold(query).trim().split(/\s+/u).filter(Boolean);
    const haystack=fold(metric.id+" "+metric.label+" "+metric.unit+" "+completeUnitLabels[metric.unit]);
    return terms.every(term=>haystack.includes(term));
  }
  // Partition all registered fields once; a measured zero is not missing.
  function completePairAvailability(rows) {
    const counts={both:0,leftOnly:0,rightOnly:0,neither:0,deltas:0};
    for (const row of rows) {
      const left=row.left.value!==null,right=row.right.value!==null;
      if (left&&right) counts.both++;
      else if (left) counts.leftOnly++;
      else if (right) counts.rightOnly++;
      else counts.neither++;
      if (row.delta!==null) counts.deltas++;
    }
    return counts;
  }
  function renderCompletePair(a,b) {
    const details=el("complete-pair"),body=el("complete-pair-rows");
    for(const id of ["complete-pair-json","complete-pair-csv","complete-pair-md"]) el(id).disabled=!a||!b;
    if (!a||!b) {details.hidden=true;body.replaceChildren();return;}
    const rows=completePairRows(activeCompleteSnapshot(),a.key,b.key);
    const availability=completePairAvailability(rows);
    const query=el("complete-pair-search").value;
    const visible=rows.filter(m=>completePairMatchesQuery(m,query)&&
      (!pairOnlyShared.checked||(m.left.value!==null&&m.right.value!==null)));
    const fragment=document.createDocumentFragment();
    for (const m of visible) {
      const tr=document.createElement("tr");
      tr.setAttribute("data-complete-metric",m.id);
      const th=insertText(tr,"th","");th.scope="row";
      appendMetricDefinition(th,m.id,m.label);
      if (m.id==="scriptorium.general.sentences") insertText(th,"small","Расширение Scriptorium");
      for (const observation of [m.left,m.right])
        insertText(tr,"td",observation.value===null?observation.status:observation.value);
      insertText(tr,"td",m.delta===null?"—":(m.delta.startsWith("-")||/^0(?:\.0+)?$/.test(m.delta)?"":"+")+m.delta);
      insertText(tr,"td",completeUnitLabels[m.unit]+(m.unit==="percent"?" · Δ в п.п.":""));
      fragment.appendChild(tr);
    }
    if (!visible.length) {
      const tr=document.createElement("tr");
      const td=insertText(tr,"td","Ничего не найдено. Очистите поиск или снимите фильтр совместных измерений.");
      td.colSpan=5; fragment.appendChild(tr);
    }
    body.replaceChildren(fragment);
    el("complete-pair-caption").textContent=a.display_title+" → "+b.display_title+" · реестр 29 определений";
    el("complete-pair-status").textContent=availability.both+" из 29 совместно измерены; только слева "+
      availability.leftOnly+", только справа "+availability.rightOnly+
      ", ни в одной книге "+availability.neither+". Разность рассчитана для "+
      availability.deltas+" показателей; для абсолютных количеств и оконных показателей разность не предусмотрена. "+
      "Показано "+visible.length+" из 29."+
      (pairOnlyShared.checked?" Неполные строки скрыты.":"")+
      (query.trim()?" Поиск влияет только на эту таблицу.":"");
    details.hidden=false;
  }

  // Rounded presentation must never turn a real small pair difference into zero.
  // Exact source observations and unrounded machine-readable exports stay unchanged.
  function pairTableDeltaText(difference) {
    if (!Number.isFinite(difference)) throw Error("Неизвестная разница сравнения");
    if (difference === 0) return "0";
    if (Math.abs(difference) < 0.001)
      return (difference > 0 ? "+" : "−") + "<0,001";
    return (difference > 0 ? "+" : "") + pretty(difference,3);
  }

  // Only paired measured values receive a signed, unit-aware chart delta.
  // Tiny nonzero differences must never be displayed as exact zero.
  function pairDeltaDescription(row) {
    const difference=row.right-row.left;
    const magnitude=Math.abs(difference);
    const signedValue=magnitude>0 && magnitude<0.001
      ? (difference>0?"положительная":"отрицательная")+" (менее 0,001)"
      : (difference>0?"+":difference<0?"−":"")+pretty(magnitude,3);
    const differenceUnit=unit(row.id)==="%"?"п.п.":unit(row.id);
    return "Δ (правая − левая): "+signedValue+" "+differenceUnit+
      " — диагностическая разница редакций, не эффект автора или переводчика.";
  }

  function updatePair() {
    pairExportButton.disabled=true;
    pairCsvButton.disabled=true;
    pairMarkdownButton.disabled=true;
    const a=getSingleBook(leftSelect.value),b=getSingleBook(rightSelect.value);
    if (!a||!b) throw Error("Книга отсутствует в измеренном корпусе");
    updatePairEditionContext(a,b);
    const matchingProfiles=["metrics","normalization","dialogue","vocabulary","punctuation"];
    if (!matchingProfiles.every(profile=>
      typeof a.profiles?.[profile]==="string" &&
      a.profiles[profile]===b.profiles?.[profile])) {
      renderCompletePair(null,null);
      el("pair-status").textContent="Профили алгоритмов несовместимы — сравнение отключено.";
      el("pair-rows").replaceChildren();
      el("paired-graphic").replaceChildren();
      return;
    }
    if (a.key===b.key) {
      renderCompletePair(null,null);
      el("pair-status").textContent="Выберите две разные книги.";
      el("pair-rows").replaceChildren();
      el("paired-graphic").replaceChildren();
      return;
    }
    const rows=sharedPairRows(a,b);
    const coverage=pairCoverageRows(a,b);
    renderCompletePair(a,b);
    // Missingness is counted independently for each edition; a true zero is measured.
    // Counts may overlap if the same field is unavailable on both sides.
    const missingLeft=coverage.filter(row=>row.left===null).length;
    const missingRight=coverage.filter(row=>row.right===null).length;
    const fragment=document.createDocumentFragment();
    for (const m of coverage) {
      if (pairOnlyShared.checked && (m.left===null || m.right===null)) continue;
      const tr=document.createElement("tr");
      const th=insertText(tr,"th","");
      th.scope="row";
      appendMetricDefinition(th,m.id);
      insertText(tr,"td",m.left===null?"нет данных":exact(m.left));
      insertText(tr,"td",m.right===null?"нет данных":exact(m.right));
      const comparable=m.left!==null&&m.right!==null;
      const d=comparable?m.right-m.left:null;
      insertText(tr,"td",d===null?"— (нет совместного измерения)":
        pairTableDeltaText(d));
      insertText(tr,"td",unit(m.id)+(unit(m.id)==="%"?" · Δ в п.п.":""));
      fragment.appendChild(tr);
    }
    el("pair-rows").replaceChildren(fragment);
    pairExportButton.disabled=rows.length===0;
    pairCsvButton.disabled=rows.length===0;
    pairMarkdownButton.disabled=rows.length===0;
    el("pair-caption").textContent=a.display_title+" → "+b.display_title+" · правая минус левая";
    el("pair-status").textContent=rows.length+" из "+pairedIds.length+
      " показателей измерены в обеих книгах; отсутствуют значения: слева "+
      missingLeft+", справа "+missingRight+" (поля могут отсутствовать с обеих сторон); "+
      (pairOnlyShared.checked ? "неполные строки скрыты только в таблице. " :
        "остальные отмечены «нет данных». ")+
      (a.translator||b.translator?"Одна из версий — русский перевод. ":"")+
      "Описательная диагностика, не FantLab parity. "+
      (expandedCatalogDocument?"Краткое сравнение: расширенный снимок каталога. ":"")+
      "Полная таблица имеет отдельный переключатель.";
    const id=pairMetric.value;
    const graph=document.createDocumentFragment();
    const editionLabel=book=>book.display_title+
      (book.translator ? " · перевод: "+book.translator.name : "");
    // One renderer for the chosen chart and the compact rhythm overview.
    // Each metric has its own zero-based scale; the table keeps observations.
    function renderChart(target,metricId,headingTag="h3") {
      const curr=rows.find(m=>m.id===metricId);
      if (curr || headingTag==="h4") {
        const metricTitle=insertText(target,headingTag,label(metricId)+" · "+unit(metricId));
        insertText(metricTitle,"span"," · ");
        appendMetricDefinition(metricTitle,metricId,"Как считается ↗");
      }
      if (!curr) {
        insertText(target,"p","Эта метрика недоступна хотя бы для одного текста. Подмена нулём запрещена.");
        return;
      }
      insertText(target,"p",pairDeltaDescription(curr),"pair-delta");
      const max=Math.max(curr.left,curr.right);
      const items=[
        {label:editionLabel(a),value:curr.left,tone:"a"},
        {label:editionLabel(b),value:curr.right,tone:"b"}
      ];
      for (const item of items) {
        const group=insertText(target,"div","","pair-row");
        insertText(group,"span",item.label);
        const track=insertText(group,"div","","pair-track");
        track.setAttribute("aria-hidden","true");
        const fill=insertText(track,"span","","pair-fill-"+item.tone);
        fill.style.width=(max>0?100*item.value/max:0).toFixed(2)+"%";
        insertText(group,"strong",pretty(item.value,2)+(unit(curr.id)==="%"?"%":""));
      }
      insertText(target,"p","Точные значения и разницы доступны в таблице ниже.","graph-caption");
    }
    renderChart(graph,id);
    // Keep the selected chart first and do not duplicate it in the overview.
    const overviewIds=[
      "fantlab.general.mean_word_length_chars",
      "fantlab.general.mean_sentence_length_chars",
      "fantlab.dialogue.share_percent"
    ].filter(metricId=>metricId!==id);
    const overview=insertText(graph,"section","","pair-overview");
    overview.setAttribute("aria-label","Базовые показатели выбранной пары");
    insertText(overview,"h3","Ритм текста: другие базовые показатели");
    insertText(overview,"p","У каждой диаграммы своя шкала от нуля. Сравнивайте полосы только внутри одного показателя; это не баллы и не рейтинг.","graph-caption");
    for (const metricId of overviewIds) {
      const card=insertText(overview,"section","","pair-overview-metric");
      card.setAttribute("data-pair-overview-metric",metricId);
      renderChart(card,metricId,"h4");
    }
    el("paired-graphic").replaceChildren(graph);
  }
  // Paired links carry only selected chart options, never arbitrary input paths.
  function pairMetricFromUrl() {
    const requested = new URLSearchParams(window.location.search).get("pair_metric");
    return [...pairMetric.options].some(option=>option.value===requested)
      ? requested : "fantlab.dialogue.share_percent";
  }
  // An allow-listed measured edition is a UI key, never a network path.
  // Invalid, missing, pending and duplicate URL pairs resolve to honest defaults.
  function pairFromUrl() {
    const params = new URLSearchParams(window.location.search);
    const left = params.get("left"), right = params.get("right");
    return getBook(left) && getBook(right) && left !== right ?
      [left, right] : ["anna", "karamazov"];
  }
  function selectPair(left, right, addHistory=false) {
    if (!getBook(left) || !getBook(right)) return;
    pairCopyAttempt++;
    leftSelect.value = left;
    rightSelect.value = right;
    pairSwapButton.disabled = left === right;
    updatePair();
    const share = el("share-pair");
    el("copy-pair-feedback").textContent="";
    pairCopyButton.disabled = left === right;
    if (left === right) {
      share.hidden = true;
      share.removeAttribute("href");
      return;
    }
    share.hidden = false;
    share.href = "?left=" + encodeURIComponent(left) +
                 "&right=" + encodeURIComponent(right) +
                 "&pair_metric=" + encodeURIComponent(pairMetric.value) +
                 (expandedCatalogDocument?"&catalog_expanded=1":"") + "#pairs";
    share.textContent = "Прямая ссылка: «" + getBook(left).display_title +
                        "» и «" + getBook(right).display_title + "» ↗";
    if (addHistory) {
      const url = new URL(window.location.href);
      url.searchParams.set("left", left);
      url.searchParams.set("right", right);
      url.searchParams.set("pair_metric", pairMetric.value);
      if (expandedCatalogDocument) url.searchParams.set("catalog_expanded","1");
      else url.searchParams.delete("catalog_expanded");
      url.hash = "pairs";
      window.history.pushState(null, "", url);
    }
  }

  function swapPair() {
    // Keep signed deltas, provenance, chart and permalink in the canonical renderer.
    if (pairSwapButton.disabled || leftSelect.value === rightSelect.value) return;
    selectPair(rightSelect.value, leftSelect.value, true);
  }

  // Progressive enhancement: shortcuts exist only after pinned JSON is verified.
  // Original static source links remain the no-JavaScript/error fallback.
  function compareFromCatalog(key) {
    const book=getSingleBook(key);
    if (!book) return;
    const previousLeft=getSingleBook(leftSelect.value);
    const previousRight=getSingleBook(rightSelect.value);
    const counterpart=previousRight?.key!==key ? previousRight :
      previousLeft?.key!==key ? previousLeft :
      data.books.find(item=>item.text_status==="measured" && item.key!==key);
    if (!counterpart) return;
    // Every successful card action must show a real measured chart.
    if (!sharedPairRows(book,counterpart).some(row=>row.id===pairMetric.value))
      pairMetric.value="fantlab.dialogue.share_percent";
    selectPair(key,counterpart.key,true);
    const target=el("pairs");
    target.focus({preventScroll:true});
    target.scrollIntoView({block:"start"});
  }

  function installCatalogComparisonActions() {
    for (const card of catalogCards) {
      const book=getBook(card.dataset.catalogKey);
      if (!book) continue;
      const button=document.createElement("button");
      button.type="button";
      button.className="book-compare";
      button.textContent="Сравнить с другой книгой ↗";
      button.setAttribute("aria-label","Сравнить «"+book.display_title+"» с другой книгой");
      button.addEventListener("click",()=>compareFromCatalog(book.key));
      card.appendChild(button);
    }
  }

  function exportSelected() {
    const book=getSingleBook(currentBook);
    if (!book) return;
    const result={
      schema:"scriptorium-ru-derived-export-v1",
      scientific_claim:"DIAGNOSTIC_ONLY",
      fantlab_input_identity:"UNKNOWN",m2_source_matched:0,
      candidate_id:book.candidate_id,
      original_language:book.original_language,analysis_language:book.language,
      edition_id:book.edition_id,translator:book.translator,
      source_sha256:book.source_sha256,
      source_evidence_url:book.evidence_url,
      ...(book.key==="beketova"&&book.metrics.length===29?{evidence_blob_sha1:book.blob_sha1}:{}),
      measurement_profiles:book.profiles,
      metrics:book.metrics
    };
    const blob=new Blob([JSON.stringify(result,null,2)+"\n"],{type:"application/json"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;link.download="scriptorium-"+book.key+"-derived"+
      (book.key==="beketova"&&book.metrics.length===29?"-expanded":"")+".json";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  // Human-readable one-edition report. Never serialize book prose or promote
  // unmatched FantLab display numbers to a passed benchmark.
  function serializeBookMarkdown(book) {
    const expanded=book?.key==="beketova" && book?.blob_sha1==="b6ed3092ebcb217b1aefcfaa5725ce930a82c1ac" &&
      book?.evidence_url==="https://github.com/drevendev/Scriptorium/blob/e84d7cc0896f7bc990a967c7b10ab2da83f94b94/assets/beketova-complete-diagnostic.json" &&
      book?.metrics?.length===29;
    const required=["key","candidate_id","display_title","display_author","edition_id","evidence_url"];
    const profileKeys=["normalization","metrics","dialogue","vocabulary","punctuation"];
    if (!book || book.text_status!=="measured" || book.language!=="ru" ||
        !["ru","fr","en"].includes(book.original_language) ||
        !required.every(k=>typeof book[k]==="string" && book[k].trim()) ||
        !/^[a-f0-9]{64}$/.test(book.source_sha256||"") ||
        (!expanded && !/^https:\/\/github.com\/drevendev\/Scriptorium\/blob\/master\//.test(book.evidence_url)) ||
        (book.original_language!=="ru" &&
          (!book.translator?.id || !book.translator?.name)) ||
        !profileKeys.every(k=>typeof book.profiles?.[k]==="string" && book.profiles[k]) ||
        !Number.isInteger(book.measured) || !Number.isInteger(book.unavailable) ||
        !Array.isArray(book.metrics) || !book.metrics.length ||
        book.metrics.length!==book.measured+book.unavailable) {
      throw Error("Неполный проверенный источник Markdown-отчёта");
    }
    const seen=new Set();
    let measured=0;
    const rows=book.metrics.map(m=>{
      if (!m || typeof m.id!=="string" || seen.has(m.id) ||
          !/^(fantlab|scriptorium)\.[a-z0-9_.]+$/.test(m.id) ||
          !(m.actual===null || isNumeric(m.actual)) ||
          !(m.reference===null || isNumeric(m.reference)) ||
          !["measured","not_run","unavailable"].includes(m.status) ||
          (m.actual!==null)!==(m.status==="measured") ||
          !["candidate","extension"].includes(m.kind) ||
          (m.kind==="extension" && m.reference!==null)) {
        throw Error("Непроверенное значение Markdown-отчёта");
      }
      seen.add(m.id);
      if (expanded && (m.actual===null?m.exactActual!==null:
          typeof m.exactActual!=="string" || !/^\d+(?:\.\d+)?$/.test(m.exactActual) || Number(m.exactActual)!==m.actual))
        throw Error("Несовместимое точное измерение Markdown-отчёта");
      if (m.actual!==null) measured++;
      const fields=[
        label(m.id),m.id,m.actual===null?m.status.toUpperCase():(expanded?m.exactActual:String(m.actual)),
        m.kind==="extension"?"N/A":m.reference===null?"UNKNOWN":String(m.reference),
        diagnosticDelta(m),unit(m.id),
        m.kind==="extension"?"EXTENSION_ONLY":"DIAGNOSTIC_UNMATCHED_SOURCE"
      ];
      return "| "+fields.map(markdownCell).join(" | ")+" |";
    });
    if (measured!==book.measured || (expanded && (measured!==24 || book.unavailable!==5)))
      throw Error("Подмена числа измерений Markdown-отчёта");
    const metadata=[
      ["Название",book.display_title],["Автор",book.display_author],
      ["Кандидат (ID)",book.candidate_id],["Редакция (ID)",book.edition_id],
      ["Язык оригинала",book.original_language],["Язык анализа",book.language],
      ["Переводчик",book.translator?.name||"не применимо"],
      ["Переводчик (ID)",book.translator?.id||"не применимо"],
      ["SHA-256 источника",book.source_sha256],
      ["Свидетельство анализа",book.evidence_url],
      ...(expanded?[["Git blob SHA-1",book.blob_sha1]]:[]),
      ["Референс FantLab",book.fantlab_url||"UNKNOWN"]
    ].map(([name,value])=>"| "+[name,value].map(markdownCell).join(" | ")+" |");
    const profiles=profileKeys.map(key=>"| "+[key,book.profiles[key]]
      .map(markdownCell).join(" | ")+" |");
    return [
      "# Scriptorium · измерения русскоязычной редакции","",
      "**DIAGNOSTIC_ONLY** · вход FantLab: **UNKNOWN** · **M2: 0/5**.",
      "Это производные результаты, не подтверждённое совпадение с FantLab.",
      "Δ S−F — диагностическая разница Scriptorium минус опубликованное значение FantLab",
      "для неустановленного соответствия редакций; для процентов — в процентных пунктах.",
      "Неизвестное значение и NOT_RUN — не ноль. Литературный текст не включён.","",
      "## Редакция и происхождение","","| Поле | Значение |","| --- | --- |",
      ...metadata,"",
      "## Профили измерений","","| Профиль | Версия |","| --- | --- |",
      ...profiles,"",
      "## Полный реестр измерений","",
      book.metrics.length+" полей: "+book.measured+" измерено; "+
        book.unavailable+" недоступно. N/A — расширение Scriptorium.","",
      "| Метрика | ID | Scriptorium | FantLab | Δ S−F | Единица | Статус |",
      "| --- | --- | ---: | ---: | ---: | --- | --- |",...rows,""
    ].join("\n");
  }
  function exportSelectedMarkdown() {
    verify(data);
    const book=getSingleBook(currentBook);
    if (!book) { singleMarkdownButton.disabled=true; return; }
    const report=serializeBookMarkdown(book);
    const blob=new Blob([report],{type:"text/markdown;charset=utf-8"});
    const url=URL.createObjectURL(blob);
    const link=document.createElement("a");
    link.href=url;
    link.download="scriptorium-"+book.key+"-derived"+
      (book.key==="beketova"&&book.metrics.length===29?"-expanded":"")+".md";
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  // Print the selected metric's exact, source-backed table, even when collapsed.
  // Restore the user's disclosure state after the browser closes print preview.
  const chartPrintTable = document.querySelector(".chart-table");
  let chartPrintWasOpen = null;
  function openChartTableForPrint() {
    if (!chartPrintTable) return;
    if (chartPrintWasOpen === null) chartPrintWasOpen = chartPrintTable.open;
    chartPrintTable.open = true;
  }
  function restoreChartTableAfterPrint() {
    if (!chartPrintTable || chartPrintWasOpen === null) return;
    chartPrintTable.open = chartPrintWasOpen;
    chartPrintWasOpen = null;
  }
  window.addEventListener("beforeprint", openChartTableForPrint);
  window.addEventListener("afterprint", restoreChartTableAfterPrint);

  // Ignore late clipboard results after the reader selection has moved.
  let pairCopyAttempt=0;
  // Copy only same-page, distinct measured-edition links after data verification.
  function verifiedPairShareUrl() {
    const anchor=el("share-pair");
    const href=anchor?.getAttribute("href");
    if (anchor.hidden || typeof href!=="string" || !href.startsWith("?left=")) return null;
    try {
      const page=new URL(window.location.href), target=new URL(href,page);
      const params=target.searchParams;
      if (target.origin!==page.origin || target.pathname!==page.pathname ||
          target.hash!=="#pairs" ||
          [...params.keys()].some(key=>!["left","right","pair_metric","catalog_expanded"].includes(key)) ||
          ["left","right","pair_metric"].some(key=>params.getAll(key).length!==1) ||
          (expandedCatalogDocument ? params.getAll("catalog_expanded").length!==1 || params.get("catalog_expanded")!=="1" : params.has("catalog_expanded"))) return null;
      const left=params.get("left"), right=params.get("right"), metric=params.get("pair_metric");
      if (!getBook(left) || !getBook(right) || left===right ||
          ![...pairMetric.options].some(option=>option.value===metric)) return null;
      return target.href;
    } catch (_) { return null; }
  }

  async function copyPairShareUrl() {
    if (pairCopyButton.disabled) return;
    const sequence=++pairCopyAttempt;
    const feedback=el("copy-pair-feedback"), link=verifiedPairShareUrl();
    feedback.textContent="";
    if (!link) {
      feedback.textContent="Нет проверенной ссылки для копирования.";
      return;
    }
    if (!window.isSecureContext || typeof window.navigator?.clipboard?.writeText!=="function") {
      feedback.textContent="Копирование недоступно. Откройте ссылку рядом и скопируйте адрес.";
      return;
    }
    try {
      await window.navigator.clipboard.writeText(link);
      if (sequence!==pairCopyAttempt || verifiedPairShareUrl()!==link) return;
      feedback.textContent="Ссылка на сравнение скопирована.";
    } catch (_) {
      if (sequence!==pairCopyAttempt || verifiedPairShareUrl()!==link) return;
      feedback.textContent="Не удалось скопировать. Откройте ссылку рядом и скопируйте адрес.";
    }
  }

  let chartCopyAttempt=0;
  // Only a validated same-page chart permalink may enter the clipboard.
  function verifiedChartShareUrl() {
    const anchor=el("share-chart");
    const href=anchor?.getAttribute("href");
    if (anchor.hidden || typeof href!=="string" || !href.startsWith("?metric=")) return null;
    try {
      const page=new URL(window.location.href), target=new URL(href,page);
      const params=target.searchParams;
      if (target.origin!==page.origin || target.pathname!==page.pathname ||
          target.hash!=="#charts" || params.getAll("metric").length!==1 ||
          !Object.prototype.hasOwnProperty.call(metrics,params.get("metric")) ||
          [...params.keys()].some(key=>key!=="metric" && key!=="chart_order" && key!=="catalog_expanded") ||
          (expandedCatalogDocument ? params.getAll("catalog_expanded").length!==1 || params.get("catalog_expanded")!=="1" : params.has("catalog_expanded")) ||
          (params.has("chart_order") && (params.getAll("chart_order").length!==1 ||
                                        params.get("chart_order")!=="ranked"))) return null;
      return target.href;
    } catch (_) { return null; }
  }

  async function copyChartShareUrl() {
    if (chartCopyButton.disabled) return;
    const sequence=++chartCopyAttempt;
    const feedback=el("copy-chart-feedback"), link=verifiedChartShareUrl();
    feedback.textContent="";
    if (!link) {
      feedback.textContent="Нет проверенной ссылки для копирования.";
      return;
    }
    if (!window.isSecureContext || typeof window.navigator?.clipboard?.writeText!=="function") {
      feedback.textContent="Копирование недоступно. Откройте ссылку рядом и скопируйте адрес.";
      return;
    }
    try {
      await window.navigator.clipboard.writeText(link);
      if (sequence!==chartCopyAttempt || verifiedChartShareUrl()!==link) return;
      feedback.textContent="Ссылка на диаграмму скопирована.";
    } catch (_) {
      if (sequence!==chartCopyAttempt || verifiedChartShareUrl()!==link) return;
      feedback.textContent="Не удалось скопировать. Откройте ссылку рядом и скопируйте адрес.";
    }
  }

  let loadingSnapshot = false;
  let controlsInitialized = false;
  async function initialize() {
    if (loadingSnapshot || controlsInitialized) return;
    loadingSnapshot = true;
    retryDataButton.hidden = true;
    readerDataStatus.dataset.state="loading";
    readerDataStatus.textContent="Проверяем измерения. Статическая диаграмма и точная таблица доступны.";
    let incoming,raw;
    try {
      const res=await fetch(file,{cache:"no-store",credentials:"omit"});
      if (!res.ok) throw Error("HTTP "+res.status);
      raw=await res.text();
      incoming=JSON.parse(raw);
      verify(incoming);
      completeSnapshot=parseCompleteSnapshot(raw,incoming);
    } catch (_) {
      readerDataStatus.dataset.state="unavailable";
      readerDataStatus.textContent="Интерактивные данные недоступны или не прошли проверку. Переключатели выключены; статический график и точная таблица ниже остаются доступны.";
      status.textContent="Интерактивные данные недоступны. Откройте источник через ссылку на карточке книги; никаких выдуманных значений не подставлено.";
      el("pair-status").textContent="Сравнение недоступно без проверенного JSON. Статическая таблица остаётся для чтения.";
      retryDataButton.hidden=false;
      loadingSnapshot=false;
      return;
    }
    // Install handlers once, and only after the entire pinned snapshot validates.
    // An activation error is a real JS bug, never a reason to bind duplicate handlers.
    data=incoming;
    await initializeCatalogMode();
      // Build navigation choices from validated edition metadata, never a static guess.
      const authorNames=[...new Set(data.books.map(book=>book.display_author))]
        .sort(new Intl.Collator("ru",{sensitivity:"base",numeric:true}).compare);
      for (const name of authorNames) {
        const option=document.createElement("option");
        option.value=name;
        option.textContent=name+" ("+data.books.filter(book=>book.display_author===name).length+")";
        catalogAuthor.appendChild(option);
      }
      // Catalogue availability covers every chart metric, not just the compact
      // pair selector. Keep the existing menu order, then append chart-only IDs.
      const catalogueMetricIds=new Set([...Array.from(pairMetric.options,entry=>entry.value),...Object.keys(metrics)]);
      for (const id of catalogueMetricIds) {
        if (!allowedCatalogMetric(id) || id==="all") continue;
        const option=document.createElement("option");
        option.value=id;
        option.textContent=label(option.value)+" · "+unit(option.value);
        catalogMetric.appendChild(option);
      }
      const inputs=[catalogFilter,catalogOrigin,catalogAuthor,catalogMetric,catalogSearch,catalogOrder,catalogReset,catalogClear,catalogJump,one,search,out,singleMarkdownButton,leftSelect,rightSelect,pairSwapButton,pairMetric,pairOnlyShared,pairExportButton,pairCsvButton,pairMarkdownButton,libraryCsvButton,chartSortButton,chartCsvButton,chartSelectedCsvButton,catalogCsvButton,...chartButtons];
      for(const input of inputs)input.disabled=false;
      for(const btn of chartButtons) {
        btn.addEventListener("click",()=>selectChart(btn.dataset.chart,true));
      }
      chartSortButton.addEventListener("click",()=>{sortChart=!sortChart;selectChart(currentChart,true);});
      chartCsvButton.addEventListener("click",exportChartCsv);
      chartSelectedCsvButton.addEventListener("click",exportSelectedChartCsv);
      for(const anchor of bookLinks) {
        anchor.addEventListener("click",event=>{
          // Modified click still opens the source JSON, even without site JS.
          if (event.defaultPrevented || event.button !== 0 ||
              event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
              !getBook(anchor.dataset.book)) return;
          event.preventDefault();
          selectBook(anchor.dataset.book,true,true);
        });
      }
      catalogFilter.addEventListener("change",updateCatalog);
      catalogOrigin.addEventListener("change",updateCatalog);
      catalogAuthor.addEventListener("change",updateCatalog);
      catalogMetric.addEventListener("change",()=>{sortCatalog();updateCatalog();});
      catalogSearch.addEventListener("input",updateCatalog);
      catalogOrder.addEventListener("change",()=>{sortCatalog();updateCatalog();});
      catalogReset.addEventListener("click",resetCatalog);
      catalogClear.addEventListener("click",resetCatalog);
      catalogJump.addEventListener("click",jumpToFirstCatalogResult);
      restoreCatalogFromUrl();
      el("catalog-tools").hidden=false;
      catalogCopyButton.hidden=false;
      catalogCopyButton.addEventListener("click",copyCatalogShareUrl);
      document.addEventListener("keydown",handleCatalogSearchKeys);
      el("pair-view-controls").hidden=false;
      one.addEventListener("change",()=>selectBook(one.value,true));
      window.addEventListener("popstate",()=>{
        restoreCatalogFromUrl();
        restoreChartFromUrl();
        selectBook(bookFromUrl());
        const [left,right] = pairFromUrl();
        pairMetric.value=pairMetricFromUrl();
        selectPair(left,right);
      });
      search.addEventListener("input",updateSingle);
      out.addEventListener("click",exportSelected);
      singleMarkdownButton.addEventListener("click",exportSelectedMarkdown);
      pairExportButton.addEventListener("click",exportPair);
      pairCsvButton.addEventListener("click",exportPairCsv);
      pairMarkdownButton.addEventListener("click",exportPairMarkdown);
      el("complete-pair-expanded").disabled=false;
      el("complete-pair-expanded").addEventListener("click",toggleExpandedCompletePair);
      el("complete-pair-search").disabled=false;
      el("complete-pair-search").addEventListener("input",updatePair);
      el("complete-pair-json").addEventListener("click",()=>downloadCompletePair("json"));
      el("complete-pair-csv").addEventListener("click",()=>downloadCompletePair("csv"));
      el("complete-pair-md").addEventListener("click",()=>downloadCompletePair("md"));
       libraryCsvButton.addEventListener("click",exportLibraryCsv);
      catalogCsvButton.addEventListener("click",exportCatalogCsv);
      leftSelect.addEventListener("change",()=>selectPair(leftSelect.value,rightSelect.value,true));
      rightSelect.addEventListener("change",()=>selectPair(leftSelect.value,rightSelect.value,true));
      pairMetric.addEventListener("change",()=>selectPair(leftSelect.value,rightSelect.value,true));
      pairOnlyShared.addEventListener("change",updatePair);
      pairSwapButton.addEventListener("click",swapPair);
      pairCopyButton.hidden=false;
      pairCopyButton.addEventListener("click",copyPairShareUrl);
      restoreChartFromUrl();
      chartCopyButton.hidden=false;
      chartCopyButton.disabled=false;
      chartCopyButton.addEventListener("click",copyChartShareUrl);
      for (const control of [...chartButtons,chartSortButton])
        control.addEventListener("click",()=>{el("copy-chart-feedback").textContent="";});
      window.addEventListener("popstate",()=>{el("copy-chart-feedback").textContent="";});
      const [left,right] = pairFromUrl();
      pairMetric.value=pairMetricFromUrl();
      selectPair(left,right);
      selectBook(bookFromUrl());
      installCatalogComparisonActions();
      installProfilePairV2(raw);
      installProfilePairV2(raw,true);
      readerDataStatus.dataset.state="ready";
      readerDataStatus.textContent="Данные 11 измеренных редакций проверены. Переключатели графика, поиск и сравнения доступны.";
    controlsInitialized = true;
    loadingSnapshot = false;
  }
  retryDataButton.addEventListener("click", initialize);
  initialize();
})();

