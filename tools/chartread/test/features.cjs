// Adds the call model's inputs to every evaluated chart, computed by the engine's own modelFeatures (no second copy in Python).
//   node test/features.cjs IN.jsonl OUT.jsonl
const fs = require("fs"), CR = require("../ext/engine.js"), [, , IN, OUT] = process.argv;
const out = fs.readFileSync(IN, "utf8").trim().split("\n").map(l => {
  const r = JSON.parse(l), x = { ctx: r.ctx, votes: r.votes, hsum: r.hsum, htfN: Math.max(1, r.htfN), locPts: r.locPts, score: r.score, rsi: r.rsi, macdDir: r.macdDir };
  r.fL = CR.modelFeatures(x, "LONG"); r.fS = CR.modelFeatures(x, "SHORT"); return JSON.stringify(r);
});
fs.writeFileSync(OUT, out.join("\n") + "\n"); console.log(out.length, "charts with features");
