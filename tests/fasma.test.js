// node tests/fasma.test.js
const assert = require("node:assert"), P = require("../site/fasma/physics.js");
// 1. Χωρίς αέρα: συμφωνεί με τον αναλυτικό τύπο
for (const [a, v] of [[30, 12], [45, 15], [70, 20]]) {
  const r = a * Math.PI / 180, vy = v * Math.sin(r), t = (vy + Math.sqrt(vy * vy + 2 * P.G * P.H0)) / P.G;
  const f = P.fly(a, v, 0, 0);
  assert(Math.abs(f.range - v * Math.cos(r) * t) < 0.01, `βεληνεκές ${a}°, ${v}`);
  assert(Math.abs(f.time - t) < 0.001);
}
// 2. Η αντίσταση κονταίνει τη βολή, ο ούριος άνεμος τη μακραίνει
assert(P.fly(45, 20).range < P.fly(45, 20, 0, 0).range);
assert(P.fly(45, 20, 3).range > P.fly(45, 20, 0).range && P.fly(45, 20, -3).range < P.fly(45, 20, 0).range);
// 3. Για κάθε στόχο και άνεμο της σελίδας: κάθε προτεινόμενη βολή πετυχαίνει, και οι σκοποί δίνουν διαφορετική απάντηση
for (let d = 12; d <= 26; d += 2) for (let w = -4; w <= 4; w += 2) {
  const c = P.candidates(d, w), g = ["effort", "time", "show"].map(k => P.best(c, k));
  g.forEach(s => assert(Math.abs(P.fly(s.angle, s.v, w).range - d) < 0.02));
  assert(g[0].angle > g[1].angle + 10 && g[2].angle > g[0].angle + 10, `d=${d} w=${w}`);
  // 4. Ο βοηθός συγκλίνει γρήγορα από μια κακή αρχή
  const shots = []; let s = { angle: 45, v: 8 };
  for (let i = 0; i < 6; i++) { shots.push({ ...s, range: P.fly(s.angle, s.v, w).range }); if (Math.abs(shots.at(-1).range - d) < 0.5) break; s = P.suggest(shots, d); }
  assert(Math.abs(shots.at(-1).range - d) < 0.5, `βοηθός d=${d} w=${w}`);
}
const c = P.candidates(20, 0);
for (const k of ["effort", "time", "show"]) { const s = P.best(c, k); console.log(k, s.angle + "°", s.v.toFixed(1), "m/s", s.time.toFixed(2), "s, ύψος", s.peak.toFixed(1), "m, απόκλιση", s.slip.toFixed(2), "m"); }
console.log("Η φυσική του φάσματος είναι εντάξει.");
