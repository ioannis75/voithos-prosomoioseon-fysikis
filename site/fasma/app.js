(() => {
  const P = window.FasmaPhysics, T = window.T, $ = id => document.getElementById(id);
  const el = document.documentElement.lang === "el";
  const num = (x, d = 1) => x.toFixed(d).replace(".", el ? "," : ".").replace("-", "−");
  const say = (key, o = {}) => T[key].replace(/\{(\w+)\}/g, (_, k) => o[k]);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TOL = 0.5, SHOTS = 6;
  let level = 0, d = 20, w = 0, shots = [], live = null, anim = 0, score = 0, left = SHOTS, hint = null, plan = null, yaw = 0, pitch = 0;

  // ---------- σκηνή από το πλάι
  const cv = $("cv"), cvr = $("cvr");
  function fit(c) {
    const r = devicePixelRatio || 1, W = c.clientWidth, H = +c.getAttribute("height") / (c._r || 1);
    if (c.width !== Math.round(W * r) || c._r !== r) { c._h = c._h || H; c.width = Math.round(W * r); c.height = Math.round(c._h * r); c.style.height = c._h + "px"; c._r = r; }
    const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, W, c._h); return [g, W, c._h];
  }
  function drawSide() {
    const [g, W, H] = fit(cv), span = 34,
      top = Math.max(9, ...[...shots.slice(-6), live, ...(plan ? plan.all.map(o => P.fly(o.angle, o.v, w)) : [])].filter(Boolean).map(o => o.peak + 1)), s = Math.min((W - 30) / span, (H - 40) / top), X = x => 16 + x * s, Y = y => H - 26 - y * s;
    g.font = "13px Commissioner, system-ui, sans-serif";
    g.fillStyle = "#e6ebf1"; g.fillRect(0, Y(0), W, 26);
    g.fillStyle = "#566173"; g.textAlign = "center";
    for (let x = 0; x <= span; x += 5) { g.fillRect(X(x), Y(0), 1, 5); g.fillText(x + (x ? "" : " m"), X(x) + (x ? 0 : 6), H - 6); }
    g.fillStyle = "#c2571a"; g.fillRect(X(d - TOL), Y(0) - 7, 2 * TOL * s, 7);
    const path = (pts, color, width, upto = Infinity) => { g.strokeStyle = color; g.lineWidth = width; g.beginPath(); for (const p of pts) { if (p[2] > upto) break; g.lineTo(X(p[0]), Y(p[1])); } g.stroke(); };
    shots.slice(-6).forEach(o => path(o.pts, "#a9b8ca", 1.5));
    if (plan) plan.all.forEach(o => path(o.pts, o.goal === plan.goal ? "#2450a6" : "#c9b27f", o.goal === plan.goal ? 3 : 1.5));
    if (hint) { g.setLineDash([6, 5]); path(P.fly(hint.angle, hint.v, w).pts, "#b57712", 2); g.setLineDash([]); }
    if (live) { path(live.pts, "#2450a6", 2.5, live.t); const p = at(live); g.fillStyle = "#1b2a41"; g.beginPath(); g.arc(X(p[0]), Y(p[1]), 5, 0, 7); g.fill(); }
    // σκόπευση
    if (!live && level !== 5) { const a = $("a").value * Math.PI / 180, L = 16 + $("v").value * 1.6; g.strokeStyle = "#1b2a41"; g.lineWidth = 3; g.beginPath(); g.moveTo(X(0), Y(P.H0)); g.lineTo(X(0) + L * Math.cos(a), Y(P.H0) - L * Math.sin(a)); g.stroke(); }
    if (w) { const L = 14 * Math.abs(w), x0 = W / 2 - Math.sign(w) * L / 2, x1 = x0 + Math.sign(w) * L; g.strokeStyle = g.fillStyle = "#3b7a86"; g.lineWidth = 2; g.beginPath(); g.moveTo(x0, 18); g.lineTo(x1, 18); g.stroke(); g.beginPath(); g.moveTo(x1 + Math.sign(w) * 8, 18); g.lineTo(x1, 13); g.lineTo(x1, 23); g.fill(); }
  }
  const at = o => o.pts[Math.min(o.pts.length - 1, Math.floor(o.t / 0.01))];

  // ---------- σκηνή από τα μάτια σας, μία εικόνα για κάθε μάτι
  function drawVR() {
    const [g, W, H] = fit(cvr), half = W / 2, f = half * 0.8, cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    [-1, 1].forEach((side, i) => {
      const cx = half * i + half / 2, h0 = H / 2;
      // x μπροστά, y πάνω, z δεξιά. Ο θεατής στέκεται 2 m πίσω από τη βολή, μάτια 6,4 cm μεταξύ τους
      const proj = (x, y, z) => { const X = x + 2, Y = y - 1.7, a = X * cy + z * sy, r = -X * sy + z * cy - side * 0.032, F = a * cp + Y * sp, U = -a * sp + Y * cp; return F > 0.15 ? [cx + f * r / F, h0 - f * U / F, F] : null; };
      const line = (p, q) => { const A = proj(...p), B = proj(...q); if (A && B) { g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(B[0], B[1]); g.stroke(); } };
      g.save(); g.beginPath(); g.rect(half * i, 0, half, H); g.clip();
      const hor = h0 + f * Math.tan(pitch); g.fillStyle = "#dfeaf5"; g.fillRect(half * i, 0, half, H); g.fillStyle = "#d5dfd2"; g.fillRect(half * i, hor, half, Math.max(0, H - hor));
      g.strokeStyle = "#aebdaa"; g.lineWidth = 1;
      for (let z = -10; z <= 10; z += 2) for (let x = 0; x < 40; x += 5) line([x, 0, z], [x + 5, 0, z]);
      for (let x = 0; x <= 40; x += 5) line([x, 0, -10], [x, 0, 10]);
      g.fillStyle = "#c2571a"; g.beginPath(); let ok = true;
      for (let n = 0; n < 24; n++) { const q = proj(d + TOL * Math.cos(n * Math.PI / 12), 0.02, TOL * Math.sin(n * Math.PI / 12)); if (!q) { ok = false; break; } g.lineTo(q[0], q[1]); } if (ok) g.fill();
      g.strokeStyle = "#c2571a"; g.lineWidth = 2; line([d, 0, 0], [d, 2.5, 0]);
      const o = live || shots[shots.length - 1];
      if (o) { const m = live ? live.t : Infinity; g.strokeStyle = "#2450a6"; g.lineWidth = 2; g.beginPath(); o.pts.forEach((p, n) => { if (p[2] <= m && n % 3 === 0) { const q = proj(p[0], p[1], 0); if (q) g.lineTo(q[0], q[1]); } }); g.stroke();
        const p = live ? at(live) : o.pts[o.pts.length - 1], q = proj(p[0], p[1], 0); if (q) { g.fillStyle = "#1b2a41"; g.beginPath(); g.arc(q[0], q[1], Math.max(2.5, f * 0.12 / q[2]), 0, 7); g.fill(); } }
      g.restore();
    });
    g.fillStyle = "#1b2a41"; g.fillRect(half - 1, 0, 2, H);
  }
  const draw = () => level === 4 ? drawVR() : drawSide();

  // ---------- βολή
  function fire(angle, v, done) {
    cancelAnimationFrame(anim);
    const o = { angle, v, ...P.fly(angle, v, w), t: 0 }, end = () => { live = null; shots.push(o); done(o); buttons(false); draw(); };
    live = o; hint = null; buttons(true);
    if (calm) return end();
    const t0 = performance.now();
    const step = now => { o.t = Math.max(0, (now - t0) / 1000); if (o.t >= o.time) return end(); draw(); anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  const buttons = busy => { $("fire").disabled = $("take").disabled = busy || (level === 1 && left === 0); };
  function result(o) {
    const miss = o.range - d, hit = Math.abs(miss) <= TOL, res = hit ? say("hit", { x: num(o.range) }) : say(miss < 0 ? "short" : "long", { x: num(o.range), m: num(Math.abs(miss)) });
    if (level === 1) {
      left--; if (hit) score++;
      $("msg").textContent = res + " " + say(left ? "game" : "gameover", { s: score, l: left, n: SHOTS });
      if (hit && left) { newTarget(); shots = []; }
    } else if (level === 2 && !hit) {
      hint = P.suggest(shots, d); $("take").hidden = false;
      $("msg").textContent = res + " " + say("hint", { a: hint.angle, v: num(hint.v) });
    } else { if (level === 2) $("take").hidden = true; $("msg").textContent = hit && level === 2 ? res + " " + say("count", { n: shots.length }) : res; }
    env();
  }
  function newTarget() { const old = d; while (d === old) d = 12 + 2 * Math.floor(Math.random() * 8); w = -4 + 2 * Math.floor(Math.random() * 5); }
  const env = () => { $("env").textContent = say("env", { d }) + " " + (w ? say(w > 0 ? "tail" : "head", { w: Math.abs(w) }) : T.calm); };
  const sync = () => { $("ao").textContent = $("a").value + "°"; $("vo").textContent = num(+$("v").value) + " m/s"; draw(); };
  const set = (a, v) => { $("a").value = a; $("v").value = v; sync(); };

  // ---------- βήμα 6
  function optimise(goal) {
    const c = P.candidates(d, w);
    plan = { goal, all: ["effort", "time", "show"].map(k => { const s = P.best(c, k); return { ...s, goal: k, pts: P.fly(s.angle, s.v, w).pts }; }) };
    document.querySelectorAll("#goals button").forEach(b => { b.className = "btn" + (b.dataset.g === goal ? "" : " alt"); b.setAttribute("aria-pressed", b.dataset.g === goal); });
    $("ot").innerHTML = `<table><tr>${["th_goal", "th_a", "th_v", "th_t", "th_s"].map(k => `<th scope="col">${T[k]}</th>`).join("")}</tr>` +
      plan.all.map(s => `<tr${s.goal === goal ? ' style="font-weight:650"' : ""}><td>${T["g_" + s.goal]}</td><td>${s.angle}°</td><td>${num(s.v)} m/s</td><td>${num(s.time, 2)} s</td><td>±${num(s.slip)} m</td></tr>`).join("") + "</table>";
    $("msg").textContent = say("opt_done", { n: c.length }); draw();
  }

  // ---------- επίπεδα
  function go(n, push = true) {
    cancelAnimationFrame(anim); level = n; live = hint = plan = null; shots = []; score = 0; left = SHOTS; d = 20; w = 0; yaw = pitch = 0;
    if (n === 1) newTarget(); if (n === 2) w = -2;
    const L = T.levels[n];
    document.querySelectorAll("#levels button").forEach((b, i) => b.setAttribute("aria-pressed", i === n));
    $("lt").textContent = (n + 1) + ". " + L.name; $("ld").textContent = L.text;
    $("who").innerHTML = ["goal", "act", "check"].map(k => `<div class="${L[k][0]}"><small>${T["who_" + k]}</small>${L[k][1]}</div>`).join("");
    $("lab").hidden = n === 4 || n === 3; $("vr").hidden = n !== 4; $("idea").hidden = n !== 3; $("opt").hidden = n !== 5;
    $("ctl").hidden = $("acts").hidden = n === 3 || n === 5; $("env").hidden = n === 3; $("take").hidden = true; $("full").hidden = n !== 4;
    $("msg").textContent = ""; buttons(false); env(); set(35, 12);
    if (n === 5) optimise("effort");
    if (push) history.replaceState(null, "", "#" + (n + 1));
  }
  T.levels.forEach((L, i) => { const b = document.createElement("button"); b.type = "button"; b.innerHTML = `<b>${i + 1}</b>${L.tab}`; b.onclick = () => go(i); $("levels").append(b); });
  ["effort", "time", "show"].forEach(k => { const b = document.createElement("button"); b.type = "button"; b.dataset.g = k; b.textContent = T["g_" + k]; b.onclick = () => optimise(k); $("goals").append(b); });
  $("a").oninput = $("v").oninput = sync;
  $("fire").onclick = () => fire(+$("a").value, +$("v").value, result);
  $("take").onclick = () => { if (hint) { set(hint.angle, hint.v); fire(hint.angle, hint.v, result); } };
  $("reset").onclick = () => go(level);
  $("full").onclick = () => { const r = cvr.requestFullscreen && cvr.requestFullscreen(); if (r) r.catch(() => {}); };
  document.addEventListener("fullscreenchange", () => { cvr._h = document.fullscreenElement === cvr ? innerHeight : 320; cvr._r = 0; setTimeout(draw, 60); });
  let drag = null;
  cvr.onpointerdown = e => { drag = [e.clientX, e.clientY]; cvr.setPointerCapture(e.pointerId); };
  cvr.onpointermove = e => { if (!drag) return; yaw += (drag[0] - e.clientX) * .004; pitch = Math.max(-1, Math.min(1, pitch - (drag[1] - e.clientY) * .004)); drag = [e.clientX, e.clientY]; draw(); };
  cvr.onpointerup = cvr.onpointercancel = () => { drag = null; };
  const idea = () => $("it").value.trim() || T.idea_ph;
  $("copy").onclick = () => navigator.clipboard.writeText(say("idea_prompt", { idea: idea() })).then(() => { $("copy").textContent = T.copied; setTimeout(() => { $("copy").textContent = T.idea_copy; }, 2500); }, () => { $("it").value = say("idea_prompt", { idea: idea() }); $("it").select(); });
  $("share").onclick = () => { $("share").href = $("share").href.split("?")[0] + "?title=" + encodeURIComponent("Ideathon: " + idea().slice(0, 60)) + "&body=" + encodeURIComponent(idea()); };
  addEventListener("resize", draw);
  go(Math.min(5, Math.max(0, (parseInt(location.hash.slice(1)) || 1) - 1)), false);
  if (document.fonts) document.fonts.ready.then(draw);
})();
