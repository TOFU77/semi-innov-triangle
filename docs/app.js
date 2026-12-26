"use strict";
(() => {
  const D = JSON.parse(document.getElementById("data").textContent);
  const page = document.body.dataset.page;
  const Q = new URLSearchParams(location.search);
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  $(`[data-nav="${page}"]`)?.setAttribute("aria-current", "page");

  // 本編から来た人への戻り先。対応表に無い番号は黙って無視する。
  const from = Object.hasOwn(D.links || {}, Q.get("case")) ? Q.get("case") : "";
  const banner = $("#from");
  if (from) {
    const l = D.links[from];
    banner.innerHTML = `<span>${esc(l.name)}の「${esc(l.label)}」から開いています</span><a href="${esc(l.url)}" target="_blank" rel="noopener">元の項目を開く</a>` +
      (page === "detail" ? `<a href="../?case=${from}&focus=${D.id}">一覧で関連する図を見る</a>` : "");
    banner.hidden = false;
    $$("a[data-keep]").forEach(a => { if (l.ids.includes(a.dataset.keep)) a.href += `?case=${from}`; });
  }

  // 左ペイン。狭い画面では引き出しになる。
  const drawer = on => {
    document.body.classList.toggle("pane-open", on);
    $("#paneOpen").setAttribute("aria-expanded", on);
    (on ? $("#paneClose") : $("#paneOpen")).focus();
  };
  $("#paneOpen").addEventListener("click", () => drawer(true));
  ["#paneClose", "#scrim"].forEach(s => $(s).addEventListener("click", () => drawer(false)));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && document.body.classList.contains("pane-open")) drawer(false); });
  const find = $("#find"), boxes = $$("input[type=checkbox]", find), words = $("[name=q]", find);
  if (page !== "lineup") {
    // 空の条件を URL に残さない
    find.addEventListener("submit", () => $$("select,[name=q]", find).forEach(el => { el.disabled = !el.value; }));
    return;
  }
  document.body.classList.add("live");

  const MAX = 4, C = D.cases, grid = $("#lineup");
  const cards = Object.fromEntries($$(".case").map(el => [el.dataset.id, el]));
  const sort = $(".controls select"), selects = [...$$("select", find), sort];
  boxes.forEach(b => { b.checked = !b.disabled && Q.getAll(b.name).includes(b.value); });
  words.value = Q.get("q") || "";
  selects.forEach(s => { const v = Q.get(s.name); if (v && [...s.options].some(o => o.value === v)) s.value = v; });
  let picked = [...new Set((Q.get("compare") || "").split(","))].filter(i => Object.hasOwn(C, i)).slice(0, MAX);

  if (from) D.links[from].ids.forEach(i => cards[i].classList.add("linked"));
  const focus = Q.get("focus");
  if (Object.hasOwn(cards, focus || "")) cards[focus].classList.add("linked", "focus");

  function saveURL() {
    const q = [];
    if (from) q.push(`case=${from}`);
    if (Object.hasOwn(cards, focus || "")) q.push(`focus=${focus}`);
    if (picked.length > 1) q.push(`compare=${picked.join(",")}`);
    if (words.value.trim()) q.push(`q=${encodeURIComponent(words.value.trim())}`);
    boxes.forEach(b => { if (b.checked) q.push(`${b.name}=${encodeURIComponent(b.value)}`); });
    selects.forEach(s => { if (s.value) q.push(`${s.name}=${encodeURIComponent(s.value)}`); });
    history.replaceState(null, "", location.pathname + (q.length ? "?" + q.join("&") : ""));
  }

  // 同色二軸の平均は、片方でも値が無ければ出さない
  const score = (c, key) => {
    const v = (D.groups[key] || [key]).map(a => c.scores[a].value);
    return v.every(Boolean) ? v.reduce((a, b) => a + b) / v.length : null;
  };
  const plain = s => s.normalize("NFKC").toLowerCase();
  const text = Object.fromEntries(Object.entries(cards).map(([i, el]) =>
    [i, plain(C[i].short + " " + ["h2", ".org", ".summary"].map(s => $(s, el).textContent).join(" "))]));
  const years = $$("#years details");
  function arrange() {
    const on = n => boxes.filter(b => b.name === n && b.checked).map(b => b.value);
    const core = on("core"), weak = on("weak"), any = { status: on("status"), field: on("field"), kind: on("kind") };
    const terms = plain(words.value).split(/\s+/).filter(Boolean);
    const f = Object.fromEntries(selects.map(s => [s.name, s.value]));
    const ids = Object.keys(C);
    const ok = i => (!f.decade || C[i].decade === f.decade) && (!f.org || C[i].orgs.includes(f.org)) &&
      ["stage"].every(k => !f[k] || C[i][k] === f[k]) &&
      ["status", "field", "kind"].every(k => !any[k].length || any[k].includes(C[i][k])) &&
      core.every(a => C[i].scores[a].value === 5) && weak.every(a => (C[i].scores[a].value || 3) < 3) &&
      terms.every(t => text[i].includes(t));
    const val = i => f.sort === "id" ? 0 : f.sort ? score(C[i], f.sort) : C[i].year;
    const dir = f.sort ? -1 : 1;
    ids.sort((a, b) => {
      const x = val(a), y = val(b);
      if (x === null || y === null) return (x === null) - (y === null) || a.localeCompare(b);
      return dir * (x - y) || a.localeCompare(b);
    });
    let n = 0;
    ids.forEach(i => { cards[i].hidden = !ok(i); n += ok(i); grid.append(cards[i]); });
    const none = f.sort && f.sort !== "id" ? ids.filter(i => ok(i) && val(i) === null).length : 0;
    $("#count").textContent = n ? `${n}件を表示${none ? `（未評価の${none}件は末尾）` : ""}` : "条件に合う事例はありません。絞り込みを減らしてください。";
    const filtered = terms.length || boxes.some(b => b.checked) || selects.some(s => s !== sort && s.value);
    $("#reset").hidden = !filtered;
    $("#found").textContent = filtered ? `${n} / ${ids.length}件` : `全${ids.length}件`;
    years.forEach(d => {
      const li = $$("li", d);
      li.forEach(el => { el.hidden = !ok(el.dataset.id); });
      const k = li.filter(el => !el.hidden).length;
      $(".n", d).textContent = k === li.length ? k : `${k} / ${li.length}`;
      d.classList.toggle("none", !k);
    });
  }

  const source = id => `<a href="${esc(D.sources[id].url)}" target="_blank" rel="noopener">${esc(D.sources[id].title)}</a>`;
  function compare() {
    const box = $("#compare"), on = picked.length > 1;
    box.hidden = !on;
    if (!on) return;
    const open = $$("details[open]", box).map(d => d.dataset.axis);
    $("#compareBody").innerHTML =
      `<div class="columns charts" style="--n:${picked.length}">${picked.map(i => `<div><h3><a href="${i}/">${esc(C[i].short)}</a></h3>${$(".tri", cards[i]).outerHTML}<p class="period">${esc(C[i].period)}</p></div>`).join("")}</div>` +
      D.axes.map(a => `<details data-axis="${a}"${open.includes(a) || (!open.length && !box.dataset.ready && a === D.axes[5]) ? " open" : ""}><summary><b class="${D.groupOf[a]}">${a}</b><span class="soft">${D.questions[a]}</span></summary>
        <div class="columns reasons" style="--n:${picked.length}">${picked.map(i => {
          const s = C[i].scores[a];
          return `<div class="reason"><p class="who">${esc(C[i].short)}</p>` + (s.value
            ? `<p><b>${s.value} ${s.level}</b>　<span class="meta">確信度 ${s.confidence}</span></p><p>${esc(s.rationale)}</p><p class="meta">${s.sources.map(source).join("")}</p>`
            : `<p class="soft">未評価</p>`) + "</div>";
        }).join("")}</div></details>`).join("");
    box.dataset.ready = "1";
  }
  function picks() {
    Object.entries(cards).forEach(([i, el]) => {
      const b = $("input", el);
      b.checked = picked.includes(i);
      b.disabled = !b.checked && picked.length >= MAX;
    });
    $("#tray").hidden = !picked.length;
    $("#trayText").textContent = picked.length < 2 ? "もう1件選ぶと比較できます" : `${picked.length}件を選択中${picked.length === MAX ? "（4件まで）" : ""}`;
    $("#show").disabled = $("#copy").disabled = picked.length < 2;
    $("#copy").textContent = "比較のURLをコピー";
    compare();
  }

  const update = () => { arrange(); saveURL(); };
  [...selects, ...boxes].forEach(s => s.addEventListener("change", update));
  words.addEventListener("input", update);
  find.addEventListener("submit", e => e.preventDefault());
  $("#reset").addEventListener("click", () => {
    selects.forEach(s => { if (s !== sort) s.value = ""; });
    boxes.forEach(b => { b.checked = false; });
    words.value = ""; update(); words.focus();
  });
  grid.addEventListener("change", e => {
    const i = e.target.closest(".case").dataset.id;
    picked = e.target.checked ? [...picked, i] : picked.filter(x => x !== i);
    picks(); saveURL();
  });
  const show = () => $("#compare").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  $("#show").addEventListener("click", show);
  $("#clear").addEventListener("click", () => { picked = []; picks(); saveURL(); });
  $("#copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(location.href); $("#copy").textContent = "コピーしました"; }
    catch { $("#copy").textContent = "アドレス欄のURLをコピーしてください"; }
  });
  arrange(); picks();
  if (picked.length > 1) $("#compare").scrollIntoView();
})();
