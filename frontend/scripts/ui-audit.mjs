/* Real-browser checks with the installed Microsoft Edge (no browser download).
   Build first: npm run build && npm run audit:ui
   Screenshots go to docs/screenshots/frontend.
   AUDIT_URL=http://127.0.0.1:5173 checks a running dev server instead, where
   React also prints its development warnings; no screenshots are taken then. */
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { preview } from "vite";

const EDGE = [process.env.EDGE_PATH,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find((p) => p && existsSync(p));
const WIDTHS = [320, 390, 768, 1024, 1280, 1440];
const THEMES = ["light", "dark"];
const ROUTES = { overview: "/", studio: "/studio", lab: "/lab", robot: "/robot",
  performance: "/performance", guide: "/guide", gesture: "/guide/peace", settings: "/settings" };
const SHOTS = fileURLToPath(new URL("../../docs/screenshots/frontend/", import.meta.url));
const axeSource = readFileSync(fileURLToPath(import.meta.resolve("axe-core/axe.min.js")), "utf8");

if (!EDGE) throw new Error("Microsoft Edge was not found; set EDGE_PATH");
mkdirSync(SHOTS, { recursive: true });
const devUrl = process.env.AUDIT_URL;
const server = devUrl ? null
  : await preview({ root: fileURLToPath(new URL("..", import.meta.url)), logLevel: "error" });
const base = devUrl ?? "http://127.0.0.1:4173";
const profile = mkdtempSync(join(tmpdir(), "gestro-edge-"));
const edge = spawn(EDGE, ["--headless=new", "--remote-debugging-port=9333", `--user-data-dir=${profile}`,
  "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync",
  "--disable-component-update", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });

async function target() {
  for (let i = 0; i < 80; i++) {
    try {
      const list = await (await fetch("http://127.0.0.1:9333/json/list")).json();
      const page = list.find((t) => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(250);
  }
  throw new Error("Edge did not start");
}

const socket = new WebSocket(await target());
await new Promise((resolve) => socket.addEventListener("open", resolve));
let id = 0;
const waiting = new Map();
const problems = { console: new Set(), external: new Set(), overflow: [], targets: new Set(), axe: new Map(), flow: [] };
socket.addEventListener("message", ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const { resolve, reject } = waiting.get(message.id);
    waiting.delete(message.id);
    if (message.error) reject(new Error(message.error.message));
    else resolve(message.result);
  } else if (message.method === "Runtime.exceptionThrown") {
    problems.console.add(message.params.exceptionDetails.exception?.description ?? "exception");
  } else if (message.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(message.params.type)) {
    problems.console.add(message.params.args.map((a) => a.value ?? a.description).join(" "));
  } else if (message.method === "Log.entryAdded" && ["error", "warning"].includes(message.params.entry.level)) {
    problems.console.add(message.params.entry.text);
  } else if (message.method === "Network.requestWillBeSent") {
    const url = message.params.request.url;
    if (!url.startsWith(base) && !url.startsWith("data:") && url !== "about:blank") problems.external.add(url);
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  waiting.set(++id, { resolve, reject });
  socket.send(JSON.stringify({ id, method, params }));
});
async function run(expression) {
  const { result, exceptionDetails } = await send("Runtime.evaluate",
    { expression, returnByValue: true, awaitPromise: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? expression);
  return result.value;
}
async function waitFor(expression) {
  for (let i = 0; i < 100; i++) {
    if (await run(expression)) return;
    await sleep(50);
  }
  throw new Error(`timed out: ${expression}`);
}
for (const domain of ["Page", "Runtime", "Log", "Network"]) await send(`${domain}.enable`);

const viewport = (width) => send("Emulation.setDeviceMetricsOverride",
  { width, height: width < 768 ? 800 : 900, deviceScaleFactor: 1, mobile: width < 768 });
async function open(path) {
  await send("Page.navigate", { url: base + path });
  await sleep(120);
  await waitFor("document.readyState === 'complete' && !!document.querySelector('main h2, main [role=tablist]')");
  await sleep(250); // fade-in
}
const setTheme = (theme) => run(
  `localStorage.setItem('gestro.preferences', JSON.stringify({theme:'${theme}'}))`);
const click = (text) => run(`(() => { const el = [...document.querySelectorAll('button')]
  .find(b => b.textContent.trim() === ${JSON.stringify(text)} && !b.disabled && b.offsetParent);
  if (!el) return false; el.click(); return true; })()`);
async function expectClick(text) {
  if (!(await click(text))) problems.flow.push(`button not usable: ${text}`);
  await sleep(80);
}

/* Give the screens something to show, using only visible controls. */
async function populate(name) {
  if (name === "studio") {
    await click("Start simulation");
    await sleep(80);
    await run(`(() => { const s = document.querySelectorAll('select')[0];
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, 'peace');
      s.dispatchEvent(new Event('change', {bubbles:true})); })()`);
    await expectClick("Send gesture");
  }
  if (name === "robot") await expectClick("Go forward");
  if (name === "lab") await expectClick("Run trial");
}

const overflowCheck = `(() => {
  const root = document.documentElement, limit = root.clientWidth;
  const wide = [...document.querySelectorAll('body *')].filter(el => {
    const box = el.getBoundingClientRect();
    return box.width > 1 && box.right > limit + 1 && !el.closest('[role=region],.sr-only');
  }).slice(0, 3).map(el => el.tagName + '.' + String(el.className).slice(0, 40));
  return root.scrollWidth > limit + 1 || wide.length ? { by: root.scrollWidth - limit, wide } : null;
})()`;

/* Layout rules from the design that the other checks cannot see. */
const layoutCheck = `(() => {
  const shown = (el) => el.getClientRects().length > 0;
  const faults = [];
  const link = document.querySelector('aside nav a');
  if (link && shown(link) && getComputedStyle(link).display !== 'flex') faults.push('sidebar links are unstyled');
  const stops = [...document.querySelectorAll('header button')].filter((b) => shown(b) && b.textContent.includes('Stop robot'));
  if (stops.length !== (innerWidth < 768 ? 0 : 1)) faults.push('header stop buttons: ' + stops.length);
  const title = document.querySelector('h1');
  if (title.getBoundingClientRect().height > 2 * parseFloat(getComputedStyle(title).lineHeight)) faults.push('title is crushed');
  for (const svg of document.querySelectorAll('.bg-well svg[role=img]')) {
    const a = svg.getBoundingClientRect(), b = svg.closest('.bg-well').getBoundingClientRect();
    if (a.bottom > b.bottom + 1 || a.top < b.top - 1) faults.push('drawing leaves the camera well');
  }
  return faults;
})()`;

/* WCAG 2.5.8: at least 24 x 24 CSS px. Radio buttons are judged by their label. */
const targetCheck = `[...document.querySelectorAll('a[href],button,input,select,[role=tab],[role=switch]')]
  .filter(el => !el.closest('.sr-only') && !el.classList.contains('sr-only'))
  .map(el => el.type === 'radio' ? el.closest('label') : el)
  .map(el => [el, el.getBoundingClientRect()])
  .filter(([, r]) => r.width > 0 && (r.width < 24 || r.height < 24))
  .map(([el, r]) => (el.getAttribute('aria-label') || el.textContent.trim() || el.type).slice(0, 30)
    + ' ' + Math.round(r.width) + 'x' + Math.round(r.height))`;

async function axe(where) {
  await run(`${axeSource}; true`);
  const found = await run(`axe.run(document, { runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice'] })
    .then(r => r.violations.map(v => ({ id: v.id, help: v.help, node: v.nodes[0].target.join(' ') })))`);
  for (const v of found) if (!problems.axe.has(v.id)) problems.axe.set(v.id, `${v.help} [${where}: ${v.node}]`);
}

/* The window is made as tall as the page, so fixed bars sit where they belong. */
async function shot(name) {
  if (devUrl) return;
  const { cssContentSize, cssLayoutViewport } = await send("Page.getLayoutMetrics");
  const width = cssLayoutViewport.clientWidth;
  await send("Emulation.setDeviceMetricsOverride", { width, deviceScaleFactor: 1, mobile: width < 768,
    height: Math.round(Math.min(Math.max(cssContentSize.height, cssLayoutViewport.clientHeight), 2600)) });
  await sleep(200);
  const { data } = await send("Page.captureScreenshot");
  writeFileSync(join(SHOTS, `${name}.png`), Buffer.from(data, "base64"));
  await viewport(width);
}

let checked = 0;
try {
  await viewport(1280);
  await open("/");
  for (const theme of THEMES) {
    await setTheme(theme);
    for (const width of WIDTHS) {
      await viewport(width);
      for (const [name, path] of Object.entries(ROUTES)) {
        await open(path);
        await populate(name);
        await sleep(150);
        checked++;
        const where = `${name} ${width} ${theme}`;
        const over = await run(overflowCheck);
        if (over) problems.overflow.push(`${where}: ${JSON.stringify(over)}`);
        for (const fault of await run(layoutCheck)) problems.flow.push(`${where}: ${fault}`);
        for (const small of await run(targetCheck)) problems.targets.add(`${name}: ${small}`);
        if ([320, 1024, 1440].includes(width)) await axe(where);
        if ((width === 1440) || (width === 390 && theme === "light") || (width === 768 && name === "studio")) {
          await shot(`${name}-${theme}-${width}`);
        }
      }
    }
  }

  /* Text at 200% and wider text spacing (WCAG 1.4.4, 1.4.12). */
  await setTheme("light");
  for (const [label, width, css] of [
    ["200% text", 1280, "html{font-size:200%!important}"],
    ["text spacing", 390, "*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}"]]) {
    await viewport(width);
    for (const [name, path] of Object.entries(ROUTES)) {
      await open(path);
      await run(`document.head.insertAdjacentHTML('beforeend', ${JSON.stringify(`<style>${css}</style>`)})`);
      await sleep(150);
      const over = await run(overflowCheck);
      if (over) problems.overflow.push(`${name} ${label}: ${JSON.stringify(over)}`);
    }
  }

  /* Phone: the menu opens, traps focus, closes with Escape; stop is in the bottom bar. */
  const key = async (name, code, modifiers = 0, vk = 0) => {
    for (const type of ["keyDown", "keyUp"]) {
      await send("Input.dispatchKeyEvent", { type, key: name, code, modifiers, windowsVirtualKeyCode: vk,
        ...(name === "Enter" && type === "keyDown" ? { text: "\r" } : {}) });
    }
    await sleep(120);
  };
  await viewport(390);
  await open("/");
  await run("document.querySelector('[aria-label=\"Open navigation\"]').focus()");
  await key("Enter", "Enter", 0, 13);
  if (!(await run("!!document.querySelector('[role=dialog] nav')"))) problems.flow.push("menu did not open by keyboard");
  await shot("menu-light-390");
  await axe("phone menu");
  for (let i = 0; i < 14; i++) await key("Tab", "Tab", 0, 9);
  if (!(await run("!!document.activeElement.closest('[role=dialog]')"))) problems.flow.push("focus left the open menu");
  await key("Escape", "Escape", 0, 27);
  if (await run("document.activeElement.getAttribute('aria-label') !== 'Open navigation'")) {
    problems.flow.push("focus not returned to the menu button");
  }

  /* Keyboard: every Tab stop is visible, not under the bottom bar, and has a focus outline. */
  for (const [width, name] of [[390, "studio"], [1280, "studio"], [1280, "robot"], [390, "settings"]]) {
    await viewport(width);
    await open(ROUTES[name]);
    await populate(name);
    for (let i = 0; i < 40; i++) {
      await key("Tab", "Tab", 0, 9);
      const bad = await run(`(() => { const el = document.activeElement;
        if (!el || el === document.body) return null;
        const r = el.getBoundingClientRect(), s = getComputedStyle(el);
        const bar = [...document.querySelectorAll('div.fixed.bottom-0')].find(b => b.offsetParent !== null || getComputedStyle(b).display !== 'none');
        const covered = bar && !bar.contains(el) && getComputedStyle(bar).display !== 'none' && r.bottom > bar.getBoundingClientRect().top + 1;
        const name = (el.getAttribute('aria-label') || el.textContent.trim() || el.tagName).slice(0, 30);
        if (covered) return name + ' is under the bottom bar';
        return s.outlineStyle === 'none' ? name + ' has no focus outline' : null; })()`);
      if (bad) problems.flow.push(`${name} ${width}: ${bad}`);
    }
  }

  /* Stop by keyboard, then release. */
  await viewport(1280);
  await open("/robot");
  await expectClick("Go forward");
  await key(".", "Period", 2, 190);
  const state = () => run("document.querySelector('[data-testid=robot-state]').textContent");
  if ((await state()) !== "Stopped") problems.flow.push("Ctrl+. did not stop");
  await shot("robot-stopped-light-1280");
  await expectClick("Resume robot");
  if ((await state()) !== "Idle") problems.flow.push("Resume did not release");

  /* Every behaviour of Joint, and that it really moves across the stage. */
  const INTERACTION = fileURLToPath(new URL("../../docs/screenshots/interaction/", import.meta.url));
  mkdirSync(INTERACTION, { recursive: true });
  const robotBox = () => run(`(() => { const r = document.querySelector('[data-testid=robot-position] svg')
    .getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width }; })()`);
  async function panelShot(name) {
    if (devUrl) return;
    const clip = await run(`(() => { const r = document.querySelector('.bg-stage').closest('section')
      .getBoundingClientRect(); return { x: r.x, y: r.y + scrollY, width: r.width, height: r.height }; })()`);
    const { data } = await send("Page.captureScreenshot", { clip: { ...clip, scale: 1 }, captureBeyondViewport: true });
    writeFileSync(join(INTERACTION, `${name}.png`), Buffer.from(data, "base64"));
  }
  await setTheme("light");
  for (const [name, buttons, wait] of [["moving", ["Go forward"], 700], ["rotating", ["Turn right"], 450], ["hello", ["Say hello"], 300],
    ["happy", ["Happy"], 300], ["sad", ["Sad"], 600], ["celebrating", ["Celebrate"], 300],
    ["dancing", ["Dance"], 400], ["attention", ["Pay attention"], 350], ["nod", ["Nod yes"], 150],
    ["muted", ["Mute"], 200], ["paused", ["Dance", "Pause"], 200]]) {
    await viewport(1280);
    await open("/robot");
    const before = await robotBox();
    for (const button of buttons) await expectClick(button);
    await sleep(wait);
    await panelShot(name);
    if (name === "moving") {
      await sleep(1500);
      const after = await robotBox();
      if (!(after.x > before.x + 20)) problems.flow.push(`Joint did not move: ${before.x} to ${after.x}`);
    }
  }
  /* The far edge must still show the whole robot, on a phone too. */
  for (const width of [320, 1280]) {
    await viewport(width);
    await open("/robot");
    for (let i = 0; i < 2; i++) { await expectClick("Go forward"); await sleep(1750); }
    const inside = await run(`(() => { const a = document.querySelector('.robot .shell').getBoundingClientRect(),
      b = document.querySelector('.bg-stage').getBoundingClientRect(); return a.right <= b.right + 1; })()`);
    if (!inside) problems.flow.push(`robot leaves the stage at ${width}`);
    await panelShot(`edge-${width}`);
  }

  /* Reduced motion from the system setting. */
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  await open("/robot");
  if (await run("getComputedStyle(document.querySelector('.robot .figure')).animationName !== 'none'")) {
    problems.flow.push("robot still animates with reduced motion");
  }
} finally {
  socket.close();
  edge.kill();
  await server?.close();
  await sleep(800);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* Edge may still hold a file */ }
}

const report = {
  pagesChecked: checked,
  consoleMessages: [...problems.console],
  externalRequests: [...problems.external],
  horizontalOverflow: problems.overflow,
  smallTargets: [...problems.targets],
  axeViolations: [...problems.axe].map(([rule, text]) => `${rule}: ${text}`),
  keyboardAndFlow: [...new Set(problems.flow)],
};
console.log(JSON.stringify(report, null, 2));
process.exitCode = Object.values(report).some((v) => Array.isArray(v) && v.length) ? 1 : 0;
