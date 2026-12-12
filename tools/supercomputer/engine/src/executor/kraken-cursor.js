// Node-side placeholder. The real in-page cursor executor is built in tools/supercomputer/cursor/src/page/pilot.js
// (it runs inside Kraken's page, so it cannot be called from Node). Every method throws so nothing can be mistaken for a working trade path.
// When built, the selectors for Kraken's own buttons must come from the real page (opened live), never guessed (rule 15).
const notYet = (m) => async () => { throw new Error(`kraken-cursor executor: ${m} is not built yet`); };

export function krakenCursorExecutor({ symbols = {} } = {}) {
  return {
    name: "kraken-cursor",
    balance: notYet("balance"), positions: notYet("positions"), placeOrder: notYet("placeOrder"),
    cancel: notYet("cancel"), closeAll: notYet("closeAll"),
    halt: async () => ({ halted: true }), // the kill switch must always answer, even in the stub
    symbolFor: (asset) => symbols[asset] || null,
  };
}
