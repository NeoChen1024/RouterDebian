// Take a picture of the whole page through the DevTools protocol of a headless Chromium.
// usage: node shot.mjs DEBUG_PORT URL WIDTH COLOR_SCHEME OUT.png
// The page keeps an event stream open, so "chromium --screenshot" does not finish. This script waits for the samples
// instead, then sets the height of the viewport to the height of the page.
import { writeFileSync } from "node:fs";

const [port, url, width, scheme, out] = process.argv.slice(2);
const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0;
const waiting = new Map();
ws.addEventListener("message", (m) => {
  const d = JSON.parse(m.data);
  if (d.id && waiting.has(d.id)) {
    waiting.get(d.id)(d);
    waiting.delete(d.id);
  }
});
const send = (method, params = {}) =>
  new Promise((r) => {
    waiting.set(++id, r);
    ws.send(JSON.stringify({ id, method, params }));
  });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const evaluate = async (e) => (await send("Runtime.evaluate", { expression: e, returnByValue: true })).result.result.value;
const viewport = (height) => send("Emulation.setDeviceMetricsOverride", { width: +width, height, deviceScaleFactor: 1, mobile: false });

await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
await viewport(900);
await send("Page.navigate", { url });
await sleep(5000);
await viewport(await evaluate("document.documentElement.scrollHeight"));
await sleep(2500);
// A check of the result: the status, and sections that are hidden or wider than their box.
const check = await evaluate(`JSON.stringify({
  status: document.getElementById("status").textContent,
  height: document.documentElement.scrollHeight,
  hidden: [...document.querySelectorAll("main section")].filter((s) => s.hidden).map((s) => s.id),
  overflow: [...document.querySelectorAll("main section")].filter((s) => s.scrollWidth > s.clientWidth + 1).map((s) => s.id + " " + s.scrollWidth + ">" + s.clientWidth),
})`);
const shot = await send("Page.captureScreenshot", { format: "png" });
writeFileSync(out, Buffer.from(shot.result.data, "base64"));
console.error(check);
ws.close();
