// BOJIO 杰哥网站的全部互动。每一段只在有对应区块的页面运行；没有 JavaScript 时基本内容和外链照样能用。
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const rm = (n) => "RM" + n.toLocaleString("en-MY");
  const ORDER = "以下机型排名不分先后，按品牌及型号字母顺序展示，方便查找。";

  // 统计接口：只在本页记录，不会送出去。以后要接统计服务，监听 bojio:event 就可以
  const track = (name, data = {}) => {
    const event = { name, ...data, page: location.pathname };
    (window.bojioEvents ??= []).push(event);
    dispatchEvent(new CustomEvent("bojio:event", { detail: event }));
  };
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-ev]");
    if (a) track(a.dataset.ev, { id: a.dataset.id, to: a.dataset.to });
  });

  // 本机保存。浏览器不给存的时候，改成只记住这一页
  const memory = {};
  const read = (k) => { try { return JSON.parse(localStorage.getItem(k)) ?? memory[k] ?? []; } catch { return memory[k] ?? []; } };
  const keep = (k, v) => { memory[k] = v; try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 只留在本页 */ } };
  const PICKED = "bojio.compare", SAVED = "bojio.saved", MAX = 4;

  // 首页头条：每 5 秒向左滑到下一条，走完接回第一条。手指滑、鼠标停在上面、切去别的分页时先停
  const leads = $("[data-leads]"), row = leads && $(".slides", leads);
  if (row && row.children.length > 1) {
    const total = row.children.length, twin = row.firstElementChild.cloneNode(true);
    twin.inert = true; twin.setAttribute("aria-hidden", "true");
    row.append(twin); // 最后面放一份第一条，滑到它再悄悄跳回开头，看起来就是一直向左
    const nav = document.createElement("div");
    nav.className = "lead-nav";
    nav.innerHTML = Array.from({ length: total }, (_, n) => `<button type="button" data-go="${n}" aria-label="第 ${n + 1} 条头条"><i></i></button>`).join("")
      + '<button type="button" class="hold"></button>';
    leads.append(nav);
    const hold = $(".hold", nav), dots = $$("[data-go]", nav);
    let clock, held = still, over = false, seen = true, rest;
    const step = () => twin.offsetLeft / total;
    const at = () => Math.round(row.scrollLeft / step());
    const move = (n, soft = true) => row.scrollTo({ left: n * step(), behavior: soft && !still ? "smooth" : "instant" });
    const mark = () => dots.forEach((d, n) => d.toggleAttribute("aria-current", n === at() % total));
    const run = () => {
      clearTimeout(clock);
      if (!held && !over && seen && !document.hidden && !row.contains(document.activeElement)) clock = setTimeout(() => move(at() + 1), 5000);
    };
    const face = () => {
      hold.setAttribute("aria-label", held ? "继续自动播放头条" : "暂停自动播放头条");
      hold.innerHTML = `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${held ? "M4 2l10 6-10 6z" : "M3 2h3.5v12H3zM9.5 2H13v12H9.5z"}"/></svg>`;
    };
    row.addEventListener("scroll", () => {
      mark(); clearTimeout(clock); clearTimeout(rest);
      rest = setTimeout(() => { if (at() >= total) move(0, false); run(); }, 160);
    }, { passive: true });
    nav.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b === hold) { held = !held; face(); run(); } else move(+b.dataset.go);
    });
    leads.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") { over = true; run(); } });
    leads.addEventListener("pointerleave", () => { over = false; run(); });
    row.addEventListener("touchstart", () => clearTimeout(clock), { passive: true });
    row.addEventListener("touchend", run, { passive: true });
    for (const n of ["focusin", "focusout"]) row.addEventListener(n, () => setTimeout(run));
    document.addEventListener("visibilitychange", run);
    addEventListener("resize", () => { if (at() >= total) move(0, false); });
    new IntersectionObserver(([x]) => { seen = x.isIntersecting; run(); }).observe(leads);
    const ready = () => $$("img", row).forEach((x) => { x.loading = "eager"; }); // 先把后面几张图准备好，滑过去才不会空白
    if (document.readyState === "complete") ready(); else addEventListener("load", ready);
    face(); mark(); run();
  }

  // 提示
  let timer;
  const say = (text, link) => { // link：文字后面可以按的部分 [文字, 网址, 后面的字]
    let box = $("#notice");
    if (!box) { box = document.createElement("p"); box.id = "notice"; box.setAttribute("role", "status"); document.body.append(box); }
    box.textContent = text;
    if (link) {
      const a = document.createElement("a");
      a.href = link[1]; a.textContent = link[0];
      box.append(a, link[2]);
    }
    box.classList.add("on");
    clearTimeout(timer);
    timer = setTimeout(() => box.classList.remove("on"), link ? 4000 : 2800);
  };
  const copy = async (text, done) => {
    try { await navigator.clipboard.writeText(text); } catch {
      const t = document.createElement("textarea");
      t.value = text; t.className = "sr"; document.body.append(t); t.select();
      const ok = document.execCommand?.("copy");
      t.remove();
      if (!ok) return say("复制不到，请手动选取：" + text);
    }
    say(done);
  };
  const go = (url) => { try { history.replaceState(history.state, "", url); } catch { /* 网址改不了也能继续用 */ } };

  // 返回时恢复位置
  const back = performance.getEntriesByType("navigation")[0]?.type;
  const restore = () => {
    if (back !== "back_forward" && back !== "reload") return;
    try { const y = sessionStorage.getItem("bojio.y:" + location.pathname + location.search); if (y) scrollTo({ top: +y, behavior: "instant" }); } catch { /* 没有记录 */ }
  };
  // 这几页的内容由程序排出来，所以只由上面的 restore 负责，浏览器不要再插手
  if (document.querySelector("[data-search], [data-phones], [data-compare-page]")) history.scrollRestoration = "manual";
  addEventListener("pagehide", () => { try { sessionStorage.setItem("bojio.y:" + location.pathname + location.search, scrollY); } catch { /* 略过 */ } });

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-copy], [data-copy-page], [data-share-page], [data-open], [data-close], [data-back-list]");
    if (!t) return;
    if (t.dataset.copy) copy(t.dataset.copy, document.documentElement.lang === "en" ? "Copied" : "复制好了");
    else if (t.matches("[data-copy-page]")) copy(location.href, "链接复制好了，可以贴给朋友");
    else if (t.matches("[data-share-page]")) {
      if (navigator.share) navigator.share({ title: document.title, url: location.href }).catch(() => {});
      else copy(location.href, "链接复制好了");
    } else if (t.dataset.open) document.getElementById(t.dataset.open).showModal();
    else if (t.matches("[data-close]")) t.closest("dialog")?.close();
    else if (document.referrer.startsWith(location.origin + "/phones/?") || document.referrer === location.origin + "/phones/") { e.preventDefault(); history.back(); }
  });
  // 选单里按了链接就收起来
  $("#menu")?.addEventListener("click", (e) => { if (e.target.closest("a")) try { e.currentTarget.hidePopover(); } catch { /* 电脑版没有弹出 */ } });
  $("[data-search-link]")?.addEventListener("click", (e) => { const q = $("#q"); if (q) { e.preventDefault(); q.focus(); } });
  $$("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d && d.open) d.close(); }));

  // 图片读不到：留下说明，不影响标题和链接。头像读不到就只留站名
  const fail = (i) => { if (i.closest(".logo")) i.style.visibility = "hidden"; else i.parentElement.classList.add("broken"); };
  document.addEventListener("error", (e) => { if (e.target.tagName === "IMG") fail(e.target); }, true);
  $$("img").forEach((i) => { if (i.complete && !i.naturalWidth && i.loading !== "lazy") fail(i); });

  // 相关产品：只开关按到的这张卡，不动别张、不滚动页面，焦点留在按钮上
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-drawer]");
    if (!b) return;
    const box = document.getElementById(b.getAttribute("aria-controls")), open = b.getAttribute("aria-expanded") !== "true";
    const from = box.hidden ? 0 : box.getBoundingClientRect().height;
    box.move?.cancel();
    b.setAttribute("aria-expanded", open);
    box.hidden = false;
    box.inert = !open;
    if (open) track("goods_open", { id: b.closest(".c-card").querySelector("[data-id]").dataset.id });
    const end = () => { box.move = null; box.hidden = !open; };
    if (still) return end();
    const to = open ? box.scrollHeight : 0;
    box.move = box.animate([{ height: from + "px" }, { height: to + "px" }], { duration: 180, easing: "ease-out" });
    box.move.onfinish = end;
  });

  // ---------- 对比和收藏 ----------
  let bar;
  const marks = () => {
    const picked = read(PICKED), saved = read(SAVED);
    for (const b of $$("[data-compare]")) {
      const on = picked.some((x) => x.id === b.dataset.id);
      b.setAttribute("aria-pressed", on);
      b.textContent = on ? "已加入对比" : "加入对比";
    }
    for (const b of $$("[data-save]")) {
      const on = saved.includes(b.dataset.id);
      b.setAttribute("aria-pressed", on);
      const word = $("i", b); // 手机库的爱心按钮只换颜色和文字，图案不动
      if (word) word.textContent = on ? "已收藏" : "收藏"; else if (!$("svg", b)) b.textContent = on ? "已收藏" : "收藏";
    }
    if ($("[data-compare-page]") || $("[data-pick]")) return;
    if (picked.length && !bar) {
      bar = document.createElement("aside");
      bar.className = "tray"; bar.setAttribute("aria-label", "已选的对比机型");
      document.body.append(bar);
      bar.addEventListener("click", (e) => { if (e.target.closest("button")) { keep(PICKED, []); marks(); say("已清空对比"); } });
    }
    if (!bar) return;
    bar.hidden = !picked.length;
    document.body.classList.toggle("has-tray", picked.length > 0);
    bar.innerHTML = `<div class="wrap"><p><b>已选 ${picked.length} / ${MAX} 款</b><span>${esc(picked.map((x) => x.name).join("、"))}</span></p>
      <button type="button" class="link">清空</button><a class="btn main" href="/compare/?ids=${picked.map((x) => x.id).join(",")}">${picked.length < 2 ? "去对比页" : "开始对比"}</a></div>`;
  };
  document.addEventListener("click", (e) => {
    const c = e.target.closest("[data-compare]"), s = e.target.closest("[data-save]");
    if (c) {
      const list = read(PICKED), on = list.some((x) => x.id === c.dataset.id);
      if (!on && list.length >= MAX) return say(`最多对比 ${MAX} 款，先拿掉一款再加`);
      keep(PICKED, on ? list.filter((x) => x.id !== c.dataset.id) : [...list, { id: c.dataset.id, name: c.dataset.name }]);
      if (!on) track("compare_add", { id: c.dataset.id });
      marks();
    } else if (s) {
      const list = read(SAVED), on = list.includes(s.dataset.id);
      keep(SAVED, on ? list.filter((x) => x !== s.dataset.id) : [...list, s.dataset.id]);
      marks();
      if (on) say("已取消收藏"); else say("已成功收藏，可到", ["我的收藏", "/library/?fav=1", "查看"]);
      dispatchEvent(new Event("bojio:saved"));
    }
  });
  addEventListener("storage", marks);

  // ---------- 手机筛选 ----------
  const island = $("#phone-data");
  const DB = island && JSON.parse(island.textContent);

  const parse = (q) => {
    const num = (k) => { const v = (q.get(k) ?? "").trim(); return v !== "" && isFinite(v) && +v >= 0 ? +v : null; };
    const s = { budget: q.get("budget") ?? "", min: num("min"), max: num("max"), use: [...new Set(q.getAll("use"))].filter((u) => DB.uses[u]),
      any: q.get("mode") === "any", brand: q.getAll("brand"), film: q.has("film"), fav: q.has("fav"), sort: ["up", "down"].includes(q.get("sort")) ? q.get("sort") : "" };
    if (!/^\d+-\d*$/.test(s.budget)) s.budget = "";
    if (s.min !== null || s.max !== null) s.budget = "";
    return s;
  };
  // 快捷区间：含下限、不含上限。自己填的最高价：包含那个数字。没有价格的机型不会放进任何预算
  const range = (s) => {
    if (s.budget) { const [a, b] = s.budget.split("-"); return { low: +a, high: b ? +b : Infinity, full: false, on: true }; }
    return { low: s.min ?? 0, high: s.max ?? Infinity, full: true, on: s.min !== null || s.max !== null };
  };
  const wrong = (s) => s.min !== null && s.max !== null && s.min > s.max;
  const rest = (p, s) => (!s.brand.length || s.brand.includes(p.brand)) && (!s.film || p.film) && (!s.fav || read(SAVED).includes(p.id))
    && (!s.use.length || (s.any ? s.use.some((u) => p.uses[u]) : s.use.every((u) => p.uses[u])));
  const fits = (p, s) => {
    const r = range(s);
    if (r.on && (p.price === null || p.price < r.low || (r.full ? p.price > r.high : p.price >= r.high))) return false;
    return rest(p, s);
  };
  const budgetText = (s) => {
    const r = range(s);
    if (!r.on) return "";
    if (r.high === Infinity) return `${rm(r.low)} 以上`;
    if (r.full) return r.low ? `${rm(r.low)}–${r.high.toLocaleString("en-MY")}` : `${rm(r.high)} 以内`;
    return r.low ? `${rm(r.low)}–${(r.high - 1).toLocaleString("en-MY")}` : `${rm(r.high)} 以下`;
  };
  const title = (s) => [budgetText(s), s.use.map((u) => DB.uses[u]).join(s.any ? "或" : "与"), s.brand.join("、"), s.film ? "有影片" : "", s.fav ? "我的收藏" : ""].filter(Boolean).join("｜");
  const query = (s) => {
    const q = new URLSearchParams();
    if (s.budget) q.set("budget", s.budget);
    if (s.min !== null) q.set("min", s.min);
    if (s.max !== null) q.set("max", s.max);
    s.use.forEach((u) => q.append("use", u));
    if (s.any) q.set("mode", "any");
    s.brand.forEach((b) => q.append("brand", b));
    if (s.film) q.set("film", 1);
    if (s.fav) q.set("fav", 1);
    if (s.sort) q.set("sort", s.sort);
    return q.toString();
  };
  const fill = (form, s) => {
    for (const x of form.elements) {
      if (x.name === "budget") x.checked = !(s.min !== null || s.max !== null) && x.value === s.budget;
      else if (x.name === "min" || x.name === "max") x.value = s[x.name] ?? "";
      else if (x.name === "use" || x.name === "brand") x.checked = s[x.name].includes(x.value);
      else if (x.name === "mode") x.checked = (x.value === "any") === s.any;
      else if (x.name === "film" || x.name === "fav") x.checked = s[x.name];
    }
  };
  // 选了快捷区间就清掉自己填的金额，反过来也一样
  const tidy = (form, target) => {
    if (target.name === "budget") { form.elements.min.value = ""; form.elements.max.value = ""; }
    else if ((target.name === "min" || target.name === "max")) for (const x of form.elements.budget) x.checked = false;
    if (target.name === "min" || target.name === "max") if (!form.elements.min.value && !form.elements.max.value) form.elements.budget[0].checked = true;
  };
  const complain = (form, s) => {
    const bad = $("[data-bad]", form);
    bad.hidden = !wrong(s);
    bad.textContent = wrong(s) ? "最低价比最高价还高，请改一下" : "";
    return wrong(s);
  };

  // 没有结果时可以放宽的做法。结果是同一批手机的只留一个；不会自己放宽预算
  const relax = (s) => {
    const r = range(s), tries = [], drop = (u) => ({ ...s, any: false, use: s.use.filter((x) => x !== u) });
    if (s.use.length === 2) for (const u of s.use) tries.push([`只看「${DB.uses[u]}」`, { ...s, any: false, use: [u] }]);
    if (s.use.length > 2) for (const u of s.use) tries.push([`不看「${DB.uses[u]}」`, drop(u)]);
    if (s.use.length > 1 && !s.any) tries.push(["符合任一用途就好", { ...s, any: true }]);
    if (s.brand.length) tries.push(["不限品牌", { ...s, brand: [] }]);
    if (s.film) tries.push(["没有影片的也看", { ...s, film: false }]);
    if (s.fav) tries.push(["不限收藏", { ...s, fav: false }]);
    if (s.use.length === 1) tries.push(["不限用途", { ...s, use: [] }]);
    if (r.on) {
      const above = DB.phones.filter((p) => p.price !== null && p.price >= r.high && rest(p, s)).map((p) => p.price);
      if (above.length) { const up = Math.min(...above); tries.push([`预算加到 ${rm(up)}`, { ...s, budget: "", min: r.low || null, max: up }]); }
      const under = DB.phones.filter((p) => p.price !== null && p.price < r.low && rest(p, s)).map((p) => p.price);
      if (under.length) tries.push([`最低价降到 ${rm(Math.max(...under))}`, { ...s, budget: "", min: Math.max(...under), max: r.high === Infinity ? null : r.high }]);
    }
    const seen = new Set();
    return tries.map(([name, next]) => ({ name, next, ids: DB.phones.filter((p) => fits(p, next)).map((p) => p.id) }))
      .filter((x) => { const key = [...x.ids].sort().join(); if (!key || seen.has(key)) return false; seen.add(key); return true; });
  };
  // 例如「预算内有 3 款符合续航，暂无同时符合摄影的机型」
  const why = (s) => {
    const base = { ...s, use: [], any: false }, all = DB.phones.filter((p) => fits(p, base)), inside = range(s).on ? "预算内" : "目前";
    if (!all.length) return `${inside}没有${s.brand.length || s.film || s.fav ? "符合其他条件的" : ""}机型。`;
    const n = s.use.map((u) => [DB.uses[u], all.filter((p) => p.uses[u]).length]), yes = n.filter((x) => x[1]), no = n.filter((x) => !x[1]);
    if (!yes.length) return `${inside}有 ${all.length} 款机型，暂无符合${no.map((x) => x[0]).join("或")}的。`;
    return `${inside}有 ${yes.map((x) => `${x[1]} 款符合${x[0]}`).join("、")}，暂无同时符合${no.length ? no.map((x) => x[0]).join("、") : "全部用途"}的机型。`;
  };

  const list = $("[data-phones]");
  if (list) {
    const form = $("[data-filters]"), grid = $("[data-list]"), sort = $("[data-sort]"), cards = new Map($$(".p-card", grid).map((c) => [c.id, c]));
    let s = parse(new URLSearchParams(location.search)), first = true;
    const show = () => {
      const bad = complain(form, s), found = bad ? [] : DB.phones.filter((p) => fits(p, s)), ids = new Set(found.map((p) => p.id));
      const on = title(s), before = new Set([...cards.values()].filter((c) => !c.hidden)), order = [...DB.phones];
      if (s.sort) order.sort((a, b) => (a.price === null) - (b.price === null) || (s.sort === "up" ? a.price - b.price : b.price - a.price));
      const now = $$(".p-card", grid).map((c) => c.id);
      if (order.some((p, i) => p.id !== now[i])) for (const p of order) grid.append(cards.get(p.id));
      const fresh = [];
      for (const p of DB.phones) {
        const c = cards.get(p.id), box = $("[data-match]", c);
        c.classList.remove("pre");
        c.hidden = !ids.has(p.id);
        if (!c.hidden && !before.has(c)) fresh.push(c);
        const hit = s.use.filter((u) => p.uses[u]);
        box.hidden = !s.use.length;
        box.innerHTML = s.use.length ? `<p><strong>符合：</strong>${hit.map((u) => `${DB.uses[u]}（${esc(p.uses[u])}）`).join("；")}</p>` : "";
      }
      if (!first && !still) fresh.slice(0, 9).forEach((c) => c.animate([{ opacity: 0 }, { opacity: 1 }], 220));
      const active = [s.budget || s.min !== null || s.max !== null, ...s.use, ...s.brand, s.film, s.fav].filter(Boolean).length;
      $("#found").textContent = bad ? "请先改好预算" : !on ? `共 ${found.length} 款` : found.length === 1 ? `${on}：有 1 款符合你选择的条件` : `${on}：${found.length} 款`;
      $("[data-order]").textContent = s.sort ? "按你选择的价格顺序展示，排名不分先后。" : ORDER;
      $("[data-order]").hidden = !found.length;
      const lost = range(s).on && !bad ? DB.phones.filter((p) => p.price === null && rest(p, s)) : [];
      $("[data-unknown]").hidden = !lost.length;
      $("[data-unknown]").innerHTML = lost.length ? `没有列入：${lost.map((p) => `<a href="/phones/${p.id}/">${esc(p.name)}</a>`).join("、")}，因为价格待更新。` : "";
      $("[data-active]").textContent = active ? `（${active}）` : "";
      $("[data-share]").hidden = !on || bad;
      $("[data-edit]").href = "/pick/?" + query(s);
      $("[data-close]").textContent = `看 ${found.length} 款`;
      $("[data-clear-saved]").hidden = !read(SAVED).length;
      for (const a of $$("[data-tier]")) a.toggleAttribute("aria-current", a.dataset.tier === s.budget);
      const none = $("[data-none]"), ways = found.length || bad ? [] : relax(s);
      none.hidden = found.length > 0 || bad;
      if (!none.hidden) {
        none.innerHTML = `<p>${s.fav && !read(SAVED).length ? "你还没有收藏手机。按卡片上的「收藏」就会放到这里。" : why(s)}${ways.length ? "可以试试放宽一项：" : ""}</p>
          <div class="chips">${ways.map((w, i) => `<button type="button" class="btn line" data-way="${i}">${w.name}（${w.ids.length} 款）</button>`).join("")}<button type="button" class="btn line" data-reset>清空全部</button></div>`;
        none.onclick = (e) => { const b = e.target.closest("[data-way]"); if (b) set(ways[b.dataset.way].next); };
        if (!first) track("no_result", { kind: "phone" });
      }
      const q = query(s);
      if (!bad) go(location.pathname + (q ? "?" + q : ""));
      sort.value = s.sort;
      first = false;
    };
    const set = (next) => { s = next; fill(form, s); show(); };
    form.addEventListener("input", (e) => {
      tidy(form, e.target);
      const q = new URLSearchParams(new FormData(form));
      s = { ...parse(q), sort: s.sort };
      show();
      if (e.type === "input") clearTimeout(form.t), form.t = setTimeout(() => track("filter", { budget: budgetText(s), use: s.use.join(","), brand: s.brand.join(",") }), 800);
    });
    form.addEventListener("submit", (e) => { e.preventDefault(); $("#filters").open && $("#filters").close(); });
    sort.addEventListener("change", () => { s.sort = sort.value; show(); });
    list.addEventListener("click", (e) => {
      if (e.target.closest("[data-reset]")) set(parse(new URLSearchParams()));
      const tier = e.target.closest("[data-tier]");
      if (tier && !e.metaKey && !e.ctrlKey) { e.preventDefault(); set({ ...s, budget: tier.dataset.tier === s.budget ? "" : tier.dataset.tier, min: null, max: null }); }
      if (e.target.closest("[data-clear-saved]")) { keep(SAVED, []); marks(); show(); say("收藏已清除"); }
    });
    addEventListener("bojio:saved", () => { if (s.fav) show(); else $("[data-clear-saved]").hidden = !read(SAVED).length; });
    fill(form, s);
    show();
    restore();
  }

  // ---------- 三步选机 ----------
  const pick = $("[data-pick]");
  if (pick) {
    const steps = $$("[data-step]", pick), state = () => parse(new URLSearchParams(new FormData(pick)));
    const at = (n) => { steps.forEach((x, i) => { x.hidden = i !== n; }); $("legend", steps[n]).scrollIntoView({ block: "center", behavior: "instant" }); const l = $("legend", steps[n]); l.tabIndex = -1; l.focus({ preventScroll: true }); };
    let ways = [], none = false;
    const go2 = (next) => { track("pick_done", { budget: budgetText(next), use: next.use.join(",") }); location.href = "/phones/?" + query(next); };
    const live = () => {
      const s = state(), n = DB.phones.filter((p) => fits(p, s)).length, box = $("[data-ways]");
      if (complain(pick, s)) return;
      none = !n;
      ways = none ? relax(s) : [];
      $("[data-live]").textContent = n ? `目前有 ${n} 款符合` : why(s);
      $("[data-go]").textContent = n ? `看符合的 ${n} 款` : ways.length ? `${ways[0].name}，看 ${ways[0].ids.length} 款` : "清空用途";
      box.hidden = ways.length < 2;
      $(".chips", box).innerHTML = ways.slice(1).map((w, i) => `<button type="button" class="btn line" data-way="${i + 1}">${w.name}（${w.ids.length} 款）</button>`).join("");
    };
    fill(pick, parse(new URLSearchParams(location.search)));
    steps.forEach((x, i) => { x.hidden = i > 0; });
    live();
    pick.addEventListener("input", (e) => { tidy(pick, e.target); live(); });
    pick.addEventListener("click", (e) => {
      if (e.target.closest("[data-next]")) { if (!complain(pick, state())) at(1); }
      if (e.target.closest("[data-back]")) at(0);
      const way = e.target.closest("[data-way]");
      if (way) go2(ways[way.dataset.way].next);
    });
    pick.addEventListener("submit", (e) => {
      e.preventDefault();
      if (complain(pick, state())) return at(0);
      if (!none) return go2(state());
      if (ways.length) return go2(ways[0].next);
      for (const x of pick.elements) if (x.name === "use") x.checked = false;
      live();
    });
  }

  // ---------- 对比 ----------
  const versus = $("[data-compare-page]");
  if (versus) {
    const table = $("[data-table]"), only = $("[data-only]"), add = $("[data-add]"), ask = new URLSearchParams(location.search);
    const known = (ids) => [...new Set(ids)].filter((i) => DB.phones.some((p) => p.id === i));
    let ids = known(ask.has("ids") ? ask.get("ids").split(",") : read(PICKED).map((x) => x.id));
    if (ids.length > MAX) say(`最多对比 ${MAX} 款，只显示前 ${MAX} 款`);
    ids = ids.slice(0, MAX);
    only.checked = ask.has("diff");
    let blank = false;
    const draw = () => {
      const ps = ids.map((i) => DB.phones.find((p) => p.id === i));
      keep(PICKED, ps.map((p) => ({ id: p.id, name: p.name })));
      go(location.pathname + (ids.length ? `?ids=${ids.join(",")}${only.checked ? "&diff=1" : ""}` : ""));
      $("[data-none]").hidden = ids.length > 0;
      table.hidden = !ids.length;
      $("[data-chosen]").textContent = `已选 ${ids.length} / ${MAX} 款`;
      const lines = [["官方价", (p) => (p.price === null ? "价格待更新" : rm(p.price))], ["内存和容量", (p) => `${p.ram}GB + ${p.storage}GB`],
        ...DB.rows.map((n, i) => [n, (p) => p.rows[i]]), ...DB.tests.map((n, i) => [n, (p) => p.tests[i], true]),
        ["适合", (p) => Object.keys(p.uses).map((u) => DB.uses[u]).join("、")], ["主打", (p) => p.pitch], ["选购注意", (p) => p.note || "没有特别注明"]]
        .map(([n, f, test]) => [n, ps.map((p) => f(p) || "暂无数据"), test]);
      // 全部机型都没有资料的项目先收起来
      const empty = lines.filter(([, v, test]) => !test && v.every((x) => x === "暂无数据"));
      const rows = lines.filter((l) => l[1].some((x) => x !== "暂无数据") && (!only.checked || new Set(l[1]).size > 1)).concat(blank && !only.checked ? empty : []);
      const fold = $("[data-blank]");
      fold.hidden = !empty.length || !ids.length || only.checked;
      fold.textContent = blank ? "收起暂无资料的项目" : `展开暂无资料的项目（${empty.map((x) => x[0]).join("、")}）`;
      fold.setAttribute("aria-expanded", blank);
      const swap = (id) => `<select id="s-${id}" data-swap="${id}" aria-label="换成另一款" hidden>${DB.phones.map((p) => `<option value="${p.id}"${p.id === id ? " selected" : ""}${p.id !== id && ids.includes(p.id) ? " disabled" : ""}>${esc(p.name)}</option>`).join("")}</select>`;
      table.innerHTML = ids.length ? `<table class="vs" style="--n:${ps.length}"><thead><tr><th scope="col">项目</th>${ps.map((p) => `<th scope="col"><img src="${p.image}" alt="" width="720" height="340"><a href="/phones/${p.id}/">${esc(p.name)}</a><span class="vs-do"><button type="button" class="link" data-change="${p.id}" aria-expanded="false" aria-label="更换 ${esc(p.name)}">更换</button><button type="button" class="link" data-drop="${p.id}" aria-label="移除 ${esc(p.name)}">移除</button></span>${swap(p.id)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(([n, v]) => `<tr><th scope="row">${n}</th>${v.map((x) => `<td${x === "暂无数据" ? ' class="unknown"' : ""}>${esc(x)}</td>`).join("")}</tr>`).join("")}
        <tr><th scope="row">链接</th>${ps.map((p) => `<td>${p.buy ? `<a href="${esc(p.buy)}" target="_blank" rel="noopener sponsored" data-ev="shop" data-id="${p.id}" data-to="Shopee">去 Shopee 查价</a>` : "暂无链接"}${p.film ? `<br><a href="${esc(p.film)}" target="_blank" rel="noopener" data-ev="watch" data-id="${p.id}" data-to="Facebook">看影片</a>` : ""}</td>`).join("")}</tr></tbody></table>${ids.length === 1 ? '<p class="order">再加一款就可以对比。</p>' : ""}` : "";
    };
    add.addEventListener("change", () => {
      const id = add.value;
      add.value = "";
      if (!id) return;
      if (ids.includes(id)) return say("这款已经在对比里");
      if (ids.length >= MAX) return say(`最多对比 ${MAX} 款，先移除一款再加`);
      ids.push(id); track("compare_add", { id }); draw();
    });
    only.addEventListener("change", draw);
    versus.addEventListener("change", (e) => { const x = e.target.closest("[data-swap]"); if (x) { ids[ids.indexOf(x.dataset.swap)] = x.value; draw(); $(`[data-change="${x.value}"]`)?.focus(); } });
    versus.addEventListener("click", (e) => {
      const x = e.target.closest("[data-drop]");
      if (x) { ids = ids.filter((i) => i !== x.dataset.drop); draw(); add.focus(); }
      if (e.target.closest("[data-empty]")) { ids = []; draw(); add.focus(); }
      if (e.target.closest("[data-blank]")) { blank = !blank; draw(); }
      const c = e.target.closest("[data-change]");
      if (c) { const box = $(`#s-${c.dataset.change}`); box.hidden = !box.hidden; c.setAttribute("aria-expanded", !box.hidden); if (!box.hidden) { box.focus(); try { box.showPicker(); } catch { /* 旧浏览器要自己点开 */ } } }
    });
    draw();
    if (ids.length > 1) track("compare_view", { ids: ids.join(",") });
    restore();
  }

  // ---------- 搜索 ----------
  const search = $("[data-search]");
  if (search) {
    const form = $("[data-search-form]"), out = $("[data-results]"), info = $("[data-count-text]"), none = $("[data-none]"), more = $("[data-more]"), f = form.elements;
    const plain = (t) => t.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
    // 中英文都当同一个牌子
    const same = ["apple 苹果 蘋果", "honor 荣耀 榮耀", "huawei 华为 華為", "xiaomi 小米", "redmi 红米 紅米", "samsung 三星", "oneplus 一加", "realme 真我", "redmagic 红魔 紅魔", "ugreen 绿联 綠聯", "dji 大疆", "sony 索尼", "tesla 特斯拉", "nubia 努比亚"].map((x) => x.split(" "));
    const words = (q) => q.split(/\s+/).map(plain).filter(Boolean).map((w) => same.find((g) => g.includes(w)) ?? [w]);
    const STEP = 24;
    let db, bodies, s, run = 0;
    const get = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(r.status); return r.json(); };
    const load = async () => {
      if (db) return;
      const raw = await get("/search-index.json");
      const goods = new Map();
      raw.items.forEach((x, n) => {
        Object.assign(x, { n, s: x.s ?? "", g: x.g ?? [], b: x.b ?? [], c: x.c ?? "" });
        x.kt = plain(x.t); x.kg = plain(x.g.map((g) => g[0]).join(" ")); x.kb = plain(x.b.join(" ") + x.a + x.s);
        for (const [name, store, url] of x.g) {
          const key = plain(name), g = goods.get(key) ?? { name, links: new Map(), d: x.d, from: x, b: x.b, a: x.a, key };
          if (!g.links.has(store)) g.links.set(store, url);
          goods.set(key, g);
        }
      });
      db = { ...raw, goods: [...goods.values()].sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase(), "en", { numeric: true })) };
      const put = (sel, all, tail = "") => { sel.innerHTML = sel.options[0].outerHTML + all.map((x) => `<option value="${esc(x)}">${esc(x)}${tail}</option>`).join(""); };
      const count = (k) => { const m = {}; raw.items.forEach((x) => [x[k]].flat().forEach((v) => { m[v] = (m[v] ?? 0) + 1; })); return m; };
      put(f.brand, Object.keys(count("b")).sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase())));
      const cats = count("a");
      put(f.cat, ["手机", "平板", "电脑", "耳机与手表", "相机", "配件", "汽车", "其他"].filter((c) => cats[c]));
      put(f.year, [...new Set(raw.items.map((x) => x.d.slice(0, 4)))].sort().reverse(), " 年");
    };
    const date = (d) => { const [y, m, n] = d.split("-").map(Number); return `${y}年${m}月${n}日`; };
    const shop = (name, store, url, id) => `<a href="${esc(url)}" target="_blank" rel="noopener sponsored" data-ev="shop" data-id="${id}" data-to="${esc(store)}" aria-label="${esc(name)}，去 ${esc(store)}">${esc(store)}</a>`;
    // 要跟 pages.py 的 news_card 一样
    const card = (x) => {
      const film = x.k === "v", url = "https://www.facebook.com/" + x.l, word = film ? "观看影片" : "看完整贴文", go = '<span aria-hidden="true"> ↗</span>';
      const ev = `href="${esc(url)}" target="_blank" rel="noopener" data-ev="${film ? "watch" : "post"}" data-id="${x.i}" data-to="Facebook"`;
      // 因为相关产品才搜到的，写明是哪一件，并把它排在最前面
      const w = words(s.q), about = (t) => w.some((g) => g.some((k) => plain(t).includes(k)));
      const via = w.length && !w.every((g) => g.some((k) => x.kt.includes(k))) ? x.g.find((g) => about(g[0])) : null;
      const by = new Map();
      for (const g of via ? [...x.g].sort((a, b) => about(b[0]) - about(a[0])) : x.g) if (g[2].startsWith("https://")) by.set(g[0], [...(by.get(g[0]) ?? []), g]);
      const box = "goods-" + x.i.replace(/\W/g, "-"), old = /券|跌到|早鸟|特价|优惠/.test(x.t) && /\d|千|百/.test(x.t);
      const rows = [...by.values()].flat().map(([name, store, link]) => `<li><a href="${esc(link)}" target="_blank" rel="noopener sponsored" data-ev="shop" data-id="${x.i}" data-to="${esc(store)}"><span><b>${esc(name)}</b><i>${esc(store)}${go}</i></span></a></li>`).join("");
      return `<article class="c-card"><div class="c-main">${x.c ? `<a ${ev} class="c-pic${x.c.includes("-v.") ? " tall" : ""}${film ? " film" : ""}" tabindex="-1" aria-hidden="true"><img src="${x.c.startsWith("assets/") ? "/" + x.c : "/assets/small/" + x.c}" alt="" width="104" height="80" loading="lazy" decoding="async"></a>` : ""}
        <div class="c-body"><p class="meta"><time datetime="${x.d}">${date(x.d)}</time><b>${x.a === "其他" ? "科技" : esc(x.a)}</b>${film ? "<span>影片</span>" : ""}${old ? "<span>发布时价格</span>" : ""}</p>
        <h2><a ${ev}>${esc(x.t)}</a></h2>${x.s ? `<p class="c-text">${esc(x.s)}</p>` : ""}${via ? `<p class="via">相关产品：${esc(via[0])}</p>` : ""}</div></div>
        <div class="c-foot"><a ${ev} aria-label="${word}：${esc(x.t)}">${word}${go}</a>${by.size ? `<button type="button" class="c-more" data-drawer aria-expanded="false" aria-controls="${box}"><span>相关产品（${by.size}）</span></button>` : ""}</div>
        ${by.size ? `<div class="drawer" id="${box}" hidden><ul>${rows}</ul></div>` : ""}</article>`;
    };
    const phone = ([id, name, , ver, price, image]) => `<li><a href="/phones/${id}/"><img src="/assets/phones/${image}.webp" alt="" width="720" height="340" loading="lazy"><b>${esc(name)}</b><span>${ver}</span><span>${price === null ? "价格待更新" : "官方价 " + rm(price)}</span></a></li>`;
    const good = (g) => `<li><b>${esc(g.name)}</b><span class="shop-to">${[...g.links].map(([a, b]) => shop(g.name, a, b, g.from.i)).join("")}</span><small>链接来自 ${date(g.d)}的<a href="https://www.facebook.com/${esc(g.from.l)}" target="_blank" rel="noopener">${g.from.k === "v" ? "影片" : "贴文"}</a></small></li>`;
    const lists = { news: (a) => `<div class="c-grid">${a.map(card).join("")}</div>`, video: (a) => `<div class="c-grid">${a.map(card).join("")}</div>`, post: (a) => `<div class="c-grid">${a.map(card).join("")}</div>`, phone: (a) => `<ul class="strip wide">${a.map(phone).join("")}</ul>`, product: (a) => `<ul class="goods">${a.map(good).join("")}</ul>` };
    const names = { video: "影片", post: "贴文", phone: "手机", product: "产品" }, unit = { video: "个", post: "篇", phone: "款", product: "件", news: "条" };
    const heads = { all: "全站搜索", news: "科技快讯", video: "实测影片", post: "贴文", phone: "手机", product: "产品" }, label = { ...names, news: "快讯" };
    const siteName = document.title.split("｜").pop();
    const head = () => {
      $("[data-title]").textContent = heads[s.type];
      document.title = `${s.q ? `「${s.q}」` : ""}${heads[s.type]}｜${siteName}`;
      for (const a of $$("#menu a")) { const h = a.getAttribute("href"); if (h.startsWith("/search/")) a.toggleAttribute("aria-current", h === (s.type === "news" ? "/search/?type=news" : s.type === "video" ? "/search/" : "")); }
      for (const a of $$("#menu a[aria-current]")) a.setAttribute("aria-current", "page");
    };

    const find = () => {
      const w = words(s.q), hit = (hay) => w.every((g) => g.some((t) => hay.includes(t)));
      const has = (x) => (!s.brand || x.b.includes(s.brand)) && (!s.cat || x.a === s.cat) && (!s.year || x.d.startsWith(s.year));
      const items = [];
      for (const x of db.items) {
        if (!has(x)) continue;
        let score = 0;
        if (w.length) {
          if (!hit(x.kt + "\n" + x.kg + "\n" + x.kb + "\n" + (bodies?.[x.n] ?? ""))) continue;
          for (const g of w) score += g.some((t) => x.kt.includes(t)) ? 6 : g.some((t) => x.kg.includes(t)) ? 4 : g.some((t) => x.kb.includes(t)) ? 2 : 1;
        }
        items.push([score, x]);
      }
      const rel = s.sort === "rel" || (s.sort === "" && s.type === "all" && w.length);
      if (rel) items.sort((a, b) => b[0] - a[0] || (a[1].d < b[1].d ? 1 : a[1].d > b[1].d ? -1 : 0));
      return {
        news: items.map((x) => x[1]),
        video: items.filter((x) => x[1].k === "v").map((x) => x[1]), post: items.filter((x) => x[1].k === "p").map((x) => x[1]),
        phone: s.year || (s.cat && s.cat !== "手机") ? [] : db.phones.filter((p) => (!s.brand || p[2] === s.brand) && hit(plain(p[1] + p[2] + p[6]) + "\n" + (same.find((g) => g.includes(plain(p[2]))) ?? []).join("\n"))),
        product: db.goods.filter((g) => has({ b: g.b, a: g.a, d: g.d }) && hit(g.key + "\n" + (same.filter((x) => x.some((t) => g.key.includes(t))).flat().join("\n")))),
      };
    };
    const show = () => {
      const r = find(), total = Object.keys(names).reduce((n, k) => n + r[k].length, 0), all = s.type === "all", mine = all ? total : r[s.type].length;
      const tag = [s.q && `「${s.q}」`, s.brand, s.cat, s.year && s.year + " 年"].filter(Boolean).join("、");
      info.textContent = all ? `${tag || "全部内容"}：共 ${total.toLocaleString()} 项` : `${tag ? tag + "：" : "共 "}${mine.toLocaleString()} ${unit[s.type]}${label[s.type]}`;
      for (const l of $$(".tabs label")) { const t = $("input", l).value; $("span", l).textContent = (t === "all" ? "全部" : label[t]) + (s.q || s.brand || s.cat || s.year ? ` ${(t === "all" ? total : r[t].length).toLocaleString()}` : ""); }
      $("[data-order]").hidden = !(mine && (s.type === "phone" || (all && r.phone.length)));
      out.innerHTML = all ? Object.keys(names).filter((t) => r[t].length).map((t) => `<section class="kind"><h2>${names[t]}</h2>${lists[t](r[t].slice(0, t === "phone" || t === "product" ? 6 : 3))}${r[t].length > (t === "phone" || t === "product" ? 6 : 3) ? `<button type="button" class="btn line more" data-tab="${t}">看全部 ${r[t].length.toLocaleString()} ${unit[t]}${names[t]}</button>` : ""}</section>`).join("")
        : mine ? lists[s.type](r[s.type].slice(0, s.n)) : "";
      if (all) $$(".kind .c-card h2", out).forEach((h) => { const x = document.createElement("h3"); x.innerHTML = h.innerHTML; h.replaceWith(x); });
      more.hidden = all || mine <= s.n;
      none.hidden = mine > 0;
      if (!mine) {
        const other = all ? [] : Object.keys(names).filter((t) => r[t].length);
        none.innerHTML = `<p>没有找到${tag ? esc(tag) + "的" : ""}${all ? "内容" : label[s.type]}。${other.length ? "其他类型有：" : "可以换个型号或品牌，或清空条件再试。"}</p><div class="chips">${other.map((t) => `<button type="button" class="btn line" data-tab="${t}">${names[t]}（${r[t].length}）</button>`).join("")}<button type="button" class="btn line" data-reset>清空条件</button></div>`;
      }
      return mine;
    };
    const url = () => {
      const q = new URLSearchParams();
      for (const k of ["q", "brand", "cat", "year", "sort"]) if (s[k]) q.set(k, s[k]);
      if (s.type !== "video") q.set("type", s.type);
      if (s.n > STEP) q.set("n", s.n);
      go(location.pathname + (q.size ? "?" + q : ""));
    };
    const update = async (note = true) => {
      const id = ++run;
      url();
      head();
      $("[data-reset]").hidden = !(s.q || s.brand || s.cat || s.year);
      f.sort.hidden = !["news", "video", "post"].includes(s.type);
      const on = [s.brand, s.cat, s.year].filter(Boolean).length;
      $("[data-active]").textContent = on ? `（${on}）` : "";
      if (!db) info.textContent = "正在读取资料…";
      search.setAttribute("aria-busy", "true");
      try {
        await load();
        if (id !== run) return;
        f.brand.value = s.brand; f.cat.value = s.cat; f.year.value = s.year;
        let n = show();
        if (s.q && !bodies) {
          if (!n) { none.hidden = true; info.textContent = "正在找影片说明和贴文正文…"; }
          bodies = await get("/search-text.json");
          if (id !== run) return;
          n = show();
        }
        if (note && s.q) track(n ? "search" : "no_result", { kind: s.type, length: s.q.length, found: n });
      } catch {
        if (id !== run) return;
        if (db) { info.textContent += "（影片说明和贴文正文读取失败，只找了标题和产品）"; if (!out.innerHTML) none.hidden = false; none.insertAdjacentHTML("beforeend", '<button type="button" class="btn line" data-again>重试</button>'); none.hidden = false; }
        else { out.innerHTML = ""; more.hidden = true; info.textContent = "搜索资料读取失败"; none.hidden = false; none.innerHTML = '<p>可能是网络不稳定，不是没有内容。</p><button type="button" class="btn main" data-again>重试</button>'; }
      } finally { if (id === run) search.removeAttribute("aria-busy"); }
    };
    const take = () => { const d = new FormData(form); s = { q: (d.get("q") ?? "").trim().slice(0, 80), type: d.get("type") ?? "video", brand: d.get("brand") ?? "", cat: d.get("cat") ?? "", year: d.get("year") ?? "", sort: d.get("sort") ?? "", n: STEP }; };
    const q = new URLSearchParams(location.search);
    s = { q: (q.get("q") ?? "").trim().slice(0, 80), type: q.get("type") === "all" || label[q.get("type")] ? q.get("type") : "video", brand: q.get("brand") ?? "", cat: q.get("cat") ?? "", year: q.get("year") ?? "", sort: q.get("sort") === "rel" ? "rel" : "", n: Math.min(Math.max(Math.trunc(+q.get("n")) || STEP, STEP), 1500) };
    f.q.value = s.q; f.sort.value = s.sort;
    for (const x of f.type) x.checked = x.value === s.type;
    if (q.has("focus")) f.q.focus();
    // 没有条件时，网页本来就有最新 24 个影片，不用等资料
    update().then(restore);
    form.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(form.t); take(); update(); f.q.blur(); });
    form.addEventListener("input", (e) => { clearTimeout(form.t); form.t = setTimeout(() => { take(); update(); }, e.target === f.q ? 280 : 0); });
    $("[data-picks]").addEventListener("click", (e) => { const open = $("#picks").classList.toggle("open"); e.currentTarget.setAttribute("aria-expanded", open); });
    search.addEventListener("click", (e) => {
      const t = e.target.closest("[data-tab]"), big = e.target.closest("[data-more]");
      if (t) { for (const x of f.type) x.checked = x.value === t.dataset.tab; take(); update(false); search.scrollIntoView({ block: "start", behavior: "instant" }); }
      else if (e.target.closest("[data-again]")) update();
      else if (e.target.closest("[data-reset]")) { const keepType = s.type; form.reset(); for (const x of f.type) x.checked = x.value === keepType; take(); s.q = f.q.value = ""; update(false); f.q.focus(); }
      else if (big) {
        const from = s.n, r = find()[s.type];
        s.n += STEP; url();
        const box = out.firstElementChild, add = document.createElement("template");
        add.innerHTML = lists[s.type](r.slice(from, s.n));
        const fresh = [...add.content.firstElementChild.children];
        box.append(...fresh);
        more.hidden = r.length <= s.n;
          if (!still) fresh.slice(0, 9).forEach((c, i) => c.animate([{ opacity: 0, translate: "0 1rem" }, { opacity: 1, translate: "0 0" }], { duration: 320, delay: i * 40, easing: "ease-out", fill: "backwards" }));
        fresh[0]?.querySelector("a:not([tabindex])")?.focus({ preventScroll: true });
      }
    });
  }

  // ---------- 优惠：过期就收起来 ----------
  const expire = () => {
    for (const box of $$("[data-deals]")) {
      for (const d of $$("[data-until]", box)) if (new Date(d.dataset.until) <= new Date()) d.remove();
      if (box.children.length) continue;
      const none = $("[data-none]", box.parentNode);
      if (none) none.hidden = false; else box.closest("section").hidden = true;
    }
  };
  if ($("[data-deals]")) { expire(); setInterval(expire, 60000); }

  marks();
  addEventListener("pageshow", (e) => { if (e.persisted) marks(); });

  // ---------- 动态效果 ----------
  // 图片提早下载，滑到时已经准备好
  const near = new IntersectionObserver((l) => {
    for (const x of l) if (x.isIntersecting) { near.unobserve(x.target); $$("img", x.target).forEach((i) => { i.loading = "eager"; }); }
  }, { rootMargin: "0px 0px 1400px" });
  $$(".c-card, .p-card, .shorts").forEach((x) => near.observe(x));
  if (still) return;
  // 往下或往上滑进画面时浮出来
  const count = (el) => {
    const [, n, tail] = el.textContent.match(/^(\d+)(.*)$/s) ?? [], from = performance.now();
    if (!n) return;
    const step = (t) => { const p = Math.min(Math.max(t - from, 0) / 1000, 1); el.textContent = Math.round(n * (1 - (1 - p) ** 3)) + tail; if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  const rise = new IntersectionObserver((l) => {
    let i = 0;
    for (const { target: el, isIntersecting: seen, boundingClientRect: box } of l) {
      if (seen) {
        if (!el.classList.contains("pre")) continue;
        el.style.transitionDelay = Math.min(i++, 4) * 60 + "ms";
        el.classList.remove("pre");
        if (el.matches("[data-count]") && !el.done) { el.done = true; count(el); }
      } else if (box.height) { el.style.transitionDelay = ""; el.classList.toggle("above", box.top < 0); el.classList.add("pre"); }
    }
  }, { rootMargin: "0px 0px 4%" });
  for (const [el, box] of $$("[data-list] .p-card, .home .c-card, [data-count], .topics li, .shorts li").map((el) => [el, el.getBoundingClientRect()])) {
    if (box.top > innerHeight) el.classList.add("pre");
    rise.observe(el);
  }

  // 杰哥亲测手机库：型号、用途、预算、品牌、年份一起筛选，条件写在网址里
  const lib = $("[data-library]");
  if (lib) {
    const form = $("form", lib), clear = $("[data-reset]", lib), box = form.elements.q;
    const picked = () => {
      const q = new URLSearchParams();
      for (const [k, v] of new FormData(form)) if (v.trim()) q.append(k, v.trim());
      return q;
    };
    const rows = $$("[data-phone]", lib).map((el) => ({
      el, text: el.dataset.phone.normalize("NFKC").toLowerCase().replace(/\s+/g, ""), brand: el.closest("[data-maker]").dataset.maker,
      save: $("[data-save]", el).dataset.id, film: el.dataset.film, years: (el.dataset.years ?? "").split(" "), uses: (el.dataset.uses ?? "").split(" "), now: "now" in el.dataset, price: +el.dataset.price || 0,
    }));
    const makers = $$("[data-maker]", lib).map((el) => ({ el, rows: rows.filter((r) => el.contains(r.el)) }));
    let opened = null; // 开始筛选之前打开了哪些品牌，清空后照旧
    const show = (save = true) => {
      const q = picked(), on = q.size > 0, uses = q.getAll("use"), year = q.get("year"), brand = q.get("brand");
      const words = (q.get("q") ?? "").normalize("NFKC").toLowerCase().split(/\s+/).filter(Boolean);
      const [low, high] = (q.get("budget") ?? "").split("-").map(Number);
      const saved = read(SAVED), fav = q.has("fav");
      const fits = (r) => (!fav || saved.includes(r.save)) && words.every((w) => r.text.includes(w)) && uses.every((u) => r.uses.includes(u)) && (!year || r.years.includes(year))
        && (!brand || r.brand === brand) && (!q.has("film") || r.film === q.get("film")) && (!q.has("now") || r.now) && (!q.has("budget") || (r.price && r.price >= low && (!high || r.price < high)));
      if (on && !opened) opened = makers.map((m) => m.el.open);
      let total = 0;
      for (const r of rows) {
        const hit = fits(r);
        r.el.hidden = !hit;
        total += hit;
        for (const w of $$("[data-why]", r.el)) w.hidden = !uses.includes(w.dataset.why);
      }
      makers.forEach((m, n) => {
        const count = m.rows.filter((r) => !r.el.hidden).length;
        m.el.hidden = !count;
        $("[data-many]", m.el).textContent = `${count} 款`;
        // 结果不多就全部打开；很多时只列品牌，免得一拉到底
        if (on) m.el.open = count > 0 && (total <= 40 || !!brand || fav); else if (opened) m.el.open = opened[n];
      });
      if (!on) opened = null;
      $("[data-count-text]", lib).textContent = on ? `找到 ${total} 款` : `共 ${total} 款`;
      clear.hidden = !on;
      $("[data-tip-use]", lib).hidden = !uses.length;
      $("[data-tip-price]", lib).hidden = !q.has("budget");
      const bare = fav && !saved.length;
      $("[data-none]", lib).hidden = total > 0 || bare;
      $("[data-none-fav]", lib).hidden = !bare;
      $("[data-lib-search]", lib).href = "/search/?type=all" + (words.length ? "&q=" + encodeURIComponent(q.get("q")) : "");
      if (save) go(location.pathname + (on ? "?" + q : ""));
    };
    const start = new URLSearchParams(location.search);
    for (const el of form.elements) {
      if (!el.name) continue;
      if (el.type === "checkbox") el.checked = start.getAll(el.name).includes(el.value);
      else { el.value = start.get(el.name) ?? ""; if (el.selectedIndex < 0) el.value = ""; }
    }
    show(false);
    form.addEventListener("input", () => show());
    form.addEventListener("submit", (e) => { e.preventDefault(); box.blur(); });
    for (const n of ["bojio:saved", "storage"]) addEventListener(n, () => { if (form.elements.fav.checked) show(false); });
    clear.addEventListener("click", () => {
      for (const el of form.elements) if (el.type === "checkbox") el.checked = false; else el.value = "";
      show();
      box.focus({ preventScroll: true });
    });
  }
})();
