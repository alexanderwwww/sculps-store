// Renders the chartread icon (dark squircle, white chart line, green dot) to ext/icons/{16,32,48,128}.png
import { chromium } from "playwright"; import fs from "node:fs";
const svg = s => `<svg xmlns="http://www.w3.org/2000/svg" width="${s}" height="${s}" viewBox="0 0 128 128">
<defs><linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3c"/><stop offset="1" stop-color="#1c1c1e"/></linearGradient></defs>
<rect x="4" y="4" width="120" height="120" rx="30" fill="url(#b)"/>
<path d="M24 92 L50 60 L70 76 L104 34" fill="none" stroke="#fff" stroke-width="${s < 32 ? 13 : 10}" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="104" cy="34" r="${s < 32 ? 13 : 11}" fill="#30d158"/></svg>`;
const b = await chromium.launch(); const p = await b.newPage();
fs.mkdirSync(new URL("./ext/icons/", import.meta.url), { recursive: true });
for (const s of [16, 32, 48, 128]) {
  await p.setViewportSize({ width: s, height: s }); await p.setContent(`<body style="margin:0;background:transparent">${svg(s)}</body>`);
  await p.screenshot({ path: new URL(`./ext/icons/${s}.png`, import.meta.url).pathname, omitBackground: true });
}
await b.close(); console.log("icons ok");
