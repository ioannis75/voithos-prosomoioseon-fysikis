// Φυσική της σελίδας «Από το χέρι στην AI». Χωρίς DOM, ώστε να ελέγχεται με node.
// Μπάλα με τετραγωνική αντίσταση αέρα: a = g − k|v−w|(v−w), RK4 με σταθερό βήμα.
(root => {
  const G = 9.81, K = 0.02, H0 = 1.5, DT = 0.01, VMAX = 30;
  const acc = (vx, vy, w, k) => { const rx = vx - w, s = k * Math.hypot(rx, vy); return [-s * rx, -G - s * vy]; };
  // angle σε μοίρες, v σε m/s, w ο άνεμος σε m/s (θετικός = ούριος)
  function fly(angle, v, w = 0, k = K, h0 = H0) {
    const a = angle * Math.PI / 180;
    let x = 0, y = h0, vx = v * Math.cos(a), vy = v * Math.sin(a), t = 0, peak = h0;
    const pts = [[0, y, 0]];
    while (t < 20) {
      const a1 = acc(vx, vy, w, k), h = DT;
      const u2 = vx + h / 2 * a1[0], q2 = vy + h / 2 * a1[1], a2 = acc(u2, q2, w, k);
      const u3 = vx + h / 2 * a2[0], q3 = vy + h / 2 * a2[1], a3 = acc(u3, q3, w, k);
      const u4 = vx + h * a3[0], q4 = vy + h * a3[1], a4 = acc(u4, q4, w, k);
      const nx = x + h / 6 * (vx + 2 * u2 + 2 * u3 + u4), ny = y + h / 6 * (vy + 2 * q2 + 2 * q3 + q4);
      vx += h / 6 * (a1[0] + 2 * a2[0] + 2 * a3[0] + a4[0]);
      vy += h / 6 * (a1[1] + 2 * a2[1] + 2 * a3[1] + a4[1]);
      if (ny <= 0) { const f = y / (y - ny); x += f * (nx - x); t += f * h; pts.push([x, 0, t]); break; }
      x = nx; y = ny; t += h; peak = Math.max(peak, y); pts.push([x, y, t]);
    }
    return { range: x, time: t, peak, pts };
  }
  // Ταχύτητα που φτάνει ακριβώς στον στόχο με δεδομένη γωνία, ή null
  function speedFor(angle, d, w) {
    let lo = 1, hi = VMAX;
    if (fly(angle, hi, w).range < d || fly(angle, lo, w).range > d) return null;
    for (let i = 0; i < 26; i++) { const m = (lo + hi) / 2; fly(angle, m, w).range < d ? lo = m : hi = m; }
    return (lo + hi) / 2;
  }
  // Πόσο ξεφεύγει η βολή αν το χέρι κάνει λάθος 1° και 0,3 m/s
  function slip(angle, v, w) {
    const da = (fly(angle + 1, v, w).range - fly(angle - 1, v, w).range) / 2;
    const dv = (fly(angle, v + .3, w).range - fly(angle, v - .3, w).range) / 2;
    return Math.hypot(da, dv);
  }
  const GOALS = {
    effort: s => s.v, time: s => s.time, show: s => -s.time,
  };
  function candidates(d, w) {
    const out = [];
    for (let a = 5; a <= 75; a++) {
      const v = speedFor(a, d, w);
      if (v !== null) { const f = fly(a, v, w); out.push({ angle: a, v, time: f.time, peak: f.peak, slip: slip(a, v, w) }); }
    }
    return out;
  }
  const best = (list, goal) => list.reduce((m, s) => GOALS[goal](s) < GOALS[goal](m) ? s : m);
  // Βοηθός του βήματος 3: κρατά τη γωνία, διορθώνει την ταχύτητα από τις δικές σας βολές (μέθοδος τέμνουσας)
  function suggest(shots, d) {
    if (!shots.length) return null;
    const last = shots[shots.length - 1], prev = [...shots].reverse().find(s => s.angle === last.angle && Math.abs(s.v - last.v) > .05);
    let v = prev ? last.v + (d - last.range) * (last.v - prev.v) / (last.range - prev.range)
                 : last.v * Math.sqrt(d / Math.max(last.range, 1));
    if (!isFinite(v)) v = last.v;
    return { angle: last.angle, v: Math.round(Math.min(VMAX, Math.max(5, v)) * 10) / 10 };
  }
  const api = { G, K, H0, VMAX, fly, speedFor, slip, candidates, best, suggest };
  if (typeof module !== "undefined") module.exports = api; else root.FasmaPhysics = api;
})(typeof window === "undefined" ? globalThis : window);
