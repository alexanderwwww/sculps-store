// Strategy registry for the office's CHIEF. Each entry: the module's decide(state, choice), and the proof file that
// holds the backtest's choice (variant + markets, or variant:null = stand aside). Order = priority.
// Choices are files written by the backtests, never edited by hand: bin/backtest-orb.mjs, bin/backtest-first-candle.mjs.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as orb from "./orb.js";
import * as firstCandle from "./firstCandle.js";

const proof = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../proof");
export const STRATEGIES = [
  { id: "orb", label: "Opening range breakout", decide: orb.decide, choiceFile: "orb-choice.json", stateKeys: ["bars", "nowSec", "market", "tradedDays"] },
  { id: "firstCandle", label: "First-candle FVG rule (Alex's reel)", decide: firstCandle.decide, choiceFile: "strategy-choice.json", stateKeys: ["bars", "nowSec", "tradedAnchors"] },
];
export function loadChoice(s) { try { return JSON.parse(fs.readFileSync(path.join(proof, s.choiceFile), "utf8")); } catch { return { variant: null, reason: `${s.choiceFile} missing` }; } }
// Every strategy's answer for one market; the CHIEF takes the first "enter".
export function decideAll(state) { return STRATEGIES.map((s) => ({ id: s.id, label: s.label, ...s.decide(state, loadChoice(s)) })); }
