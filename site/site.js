// Liner's site. Small, dependency-free and optional: every page reads in full without it, and
// every picture shows its final frame until this script decides to play it.
(() => {
  const d = document, root = d.documentElement;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ANIMS = "animate,animateTransform,animateMotion,set";

  // Light / dark toggle. The inline script in <head> applied a saved choice before paint.
  const t = d.querySelector(".toggle");
  if (t) {
    const dark = () => root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const label = () => t.setAttribute("aria-pressed", String(dark()));
    label();
    t.addEventListener("click", () => {
      root.dataset.theme = dark() ? "light" : "dark";
      try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
      label();
    });
  }

  // Scenes move once, when one scrolls into view it plays, then holds its
  // final frame. Without IntersectionObserver, or with reduced motion, nothing is armed and every
  // scene simply shows that final frame.
  const still = () => root.classList.contains("still");
  const outer = el => [...el.querySelectorAll("svg")].filter(s => !s.ownerSVGElement);
  const snap = el => outer(el).forEach(s => { try { s.setCurrentTime(1e4); } catch (e) {} });
  const play = s => {
    if (reduce || still()) return;
    s.classList.remove("play");
    void s.getBoundingClientRect();
    s.classList.add("play");
    outer(s).forEach(svg => { try { svg.setCurrentTime(0); } catch (e) {} });
    s.querySelectorAll(ANIMS).forEach(a => { try { a.beginElement(); } catch (e) {} });
  };
  const scenes = [...d.querySelectorAll("[data-scene]")];
  const armed = !reduce && "IntersectionObserver" in window;
  if (armed) {
    root.classList.add("armed");
    scenes.forEach(s => {
      if (s.dataset.scene === "quiet") return;
      const c = d.createElement("div");
      c.className = "ctl";
      const b = d.createElement("button");
      b.type = "button"; b.textContent = "Replay";
      b.setAttribute("aria-label", "Replay this picture");
      b.addEventListener("click", () => play(s));
      c.appendChild(b);
      s.appendChild(c);
    });
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      io.unobserve(e.target);
      play(e.target);
      if (!reduce && !still()) e.target.dispatchEvent(new Event("scene:play"));
    }), { threshold: 0.3 });
    scenes.forEach(s => io.observe(s));
  }

  // Counters in the facts row run once.
  const count = el => {
    const end = +el.dataset.count;
    if (reduce || still() || !end) { el.textContent = end; return; }
    const t0 = performance.now(), ms = 1100;
    const step = now => {
      const k = Math.min(1, (now - t0) / ms);
      el.textContent = Math.round(end * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  if (armed) {
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { io.unobserve(e.target); count(e.target); }
    }));
    d.querySelectorAll("[data-count]").forEach(el => io.observe(el));
  }

  // Pause motion, saved for the next visit. Pausing snaps every picture to its final frame.
  const mo = d.querySelector(".motion");
  if (mo) {
    const sync = () => {
      const off = still();
      mo.setAttribute("aria-pressed", String(off));
      mo.textContent = off ? "Play motion" : "Pause motion";
    };
    sync();
    mo.addEventListener("click", () => {
      root.classList.toggle("still");
      if (still()) scenes.forEach(snap);
      try { localStorage.setItem("motion", still() ? "off" : "on"); } catch (e) {}
      sync();
    });
  }
  // Print every picture as its final frame.
  let wasStill = false;
  addEventListener("beforeprint", () => { wasStill = still(); root.classList.add("still"); scenes.forEach(snap); });
  addEventListener("afterprint", () => { if (!wasStill) root.classList.remove("still"); });

  // Screens: one PaperColor, five screens. Picking one runs the Spectra refresh flash and swaps
  // the screen while the ink bands cover the panel, as the real thing does. Arrow keys move through
  // the radiogroup. With reduced motion or motion paused, the screen just changes.
  d.querySelectorAll("[data-screens]").forEach(fig => {
    const band = fig.closest("section");
    const radios = [...band.querySelectorAll("[data-pick]")];
    const faces = [...fig.querySelectorAll("[data-face]")];
    const notes = [...band.querySelectorAll("[data-note]")];
    let swap = 0;
    const set = id => {
      faces.forEach(f => f.setAttribute("display", f.dataset.face === id ? "inline" : "none"));
      notes.forEach(n => n.classList.toggle("on", n.dataset.note === id));
    };
    const pick = (b, focus) => {
      radios.forEach(r => { r.setAttribute("aria-checked", String(r === b)); r.tabIndex = r === b ? 0 : -1; });
      if (focus) b.focus();
      clearTimeout(swap);
      if (reduce || still()) { set(b.dataset.pick); return; }
      play(fig);
      swap = setTimeout(() => set(b.dataset.pick), 600);
    };
    set("np");
    radios.forEach((b, i) => {
      b.tabIndex = i ? -1 : 0;
      b.addEventListener("click", () => pick(b));
      b.addEventListener("keydown", e => {
        const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (!step) return;
        e.preventDefault();
        pick(radios[(i + step + radios.length) % radios.length], true);
      });
    });
  });

  // Copy buttons on code blocks.
  if (navigator.clipboard) d.querySelectorAll("pre:not(.yml)").forEach(pre => {
    const b = d.createElement("button");
    b.className = "copy"; b.type = "button"; b.textContent = "Copy";
    b.addEventListener("click", () => navigator.clipboard.writeText((pre.querySelector("code") || pre).textContent).then(() => {
      b.textContent = "Copied"; setTimeout(() => { b.textContent = "Copy"; }, 1600);
    }));
    pre.appendChild(b);
  });

  // Live star count: public GitHub API, no token, cached for an hour. The number has a reserved
  // slot, so nothing moves when it arrives; if the API is unreachable the buttons just say Star.
  const starEls = d.querySelectorAll("[data-stars]");
  if (starEls.length) {
    const repo = starEls[0].dataset.stars, key = "stars:" + repo;
    const fmt = n => n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, "") + "k" : String(n);
    const show = n => starEls.forEach(el => {
      el.textContent = fmt(n);
      el.setAttribute("aria-label", `${n.toLocaleString("en-US")} stars`);
    });
    let cached = null;
    try { cached = JSON.parse(localStorage.getItem(key) || "null"); } catch (e) {}
    if (cached && typeof cached.n === "number") show(cached.n);
    if (!cached || Date.now() - cached.t > 36e5) {
      fetch("https://api.github.com/repos/" + repo, { headers: { Accept: "application/vnd.github+json" } })
        .then(r => r.ok ? r.json() : Promise.reject(r.status))
        .then(j => {
          if (typeof j.stargazers_count !== "number") return;
          show(j.stargazers_count);
          try { localStorage.setItem(key, JSON.stringify({ n: j.stargazers_count, t: Date.now() })); } catch (e) {}
        })
        .catch(() => { if (!cached) root.classList.add("nostars"); });
    }
  }

  // Share: the native share sheet where the browser has one, and copy link everywhere.
  if (navigator.share) root.classList.add("can-share");
  d.querySelectorAll(".share .native").forEach(b => b.addEventListener("click", () => {
    navigator.share({ title: d.title, url: b.dataset.url }).catch(() => {});
  }));
  d.querySelectorAll(".share .copylink").forEach(b => b.addEventListener("click", () => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(b.dataset.url).then(() => {
      b.textContent = "Link copied"; setTimeout(() => { b.textContent = "Copy link"; }, 1600);
    });
  }));
})();
