import { mkdirSync, writeFileSync } from "node:fs";

const OUT = "C:/fengjunhuii/mloop/mloop/tmp/m5-browser-r1";
mkdirSync(OUT, { recursive: true });
const BASE = "http://127.0.0.1:7737";

const task = await useTaskSpace("m5 board probe");
const page = task.page("p1");

// primary console channel: CDP Runtime events (covers page load too)
let cdpState = "n/a";
try {
  await page.cdp("egoAutomated.disable");
  await page.cdp("Runtime.enable");
  cdpState = "enabled";
} catch (e) {
  cdpState = "cdp-failed: " + String(e).slice(0, 120);
}
console.log("cdp:", cdpState);

await page.goto(BASE + "/");

// secondary channel: in-page collector for interaction-time errors
await page.evaluate(() => {
  window.__mlErrors = [];
  const oe = console.error, ow = console.warn;
  console.error = (...a) => { window.__mlErrors.push(["error", a.map(String).join(" ")]); oe(...a); };
  console.warn = (...a) => { window.__mlErrors.push(["warn", a.map(String).join(" ")]); ow(...a); };
  window.onerror = (m) => { window.__mlErrors.push(["onerror", String(m)]); };
  window.addEventListener("unhandledrejection", (e) => window.__mlErrors.push(["rejection", String(e.reason)]));
});

// step 1: home render
const h1 = await page.evaluate(() => document.querySelector("h1")?.textContent ?? null);
const badge = await page.evaluate(() => document.body.textContent.includes("read-only") && document.body.textContent.includes("loopback"));
const lang = await page.evaluate(() => document.documentElement.getAttribute("lang"));
const sections = await page.evaluate(() => ({
  goals: document.body.textContent.includes("Goals"),
  ledger: document.body.textContent.includes("Ledger"),
  approvals: document.body.textContent.includes("Approval queue (pending)"),
}));
console.log("step1:", JSON.stringify({ h1, badge, lang, sections }));
await page.screenshot({ path: OUT + "/01-home.png" });

// step 2: goals table (wait for JS fetch to render rows)
await page.waitForSelector("css:#goals tbody tr", { timeout: 5000 });
const goals = await page.evaluate(() => {
  const t = document.querySelector("#goals table");
  const heads = [...t.querySelectorAll("thead th")].map(th => th.textContent.trim());
  const rows = [...t.querySelectorAll("tbody tr")].map(tr => tr.textContent.trim().slice(0, 60));
  return { heads, rowCount: rows.length, firstRow: rows[0] ?? null };
});
console.log("step2 goals:", JSON.stringify(goals));
await page.screenshot({ path: OUT + "/02-goals.png" });

// step 3: click first row -> ledger table + curve
await page.click("css:#goals tbody tr >> nth=0");
await page.waitForSelector("css:#ledger-view table", { timeout: 5000 });
const ledger = await page.evaluate(() => {
  const lv = document.querySelector("#ledger-view");
  return {
    polyCount: lv.querySelectorAll("polyline").length,
    noCurveText: lv.textContent.includes("no curve"),
    ledgerRows: lv.querySelectorAll("table tbody tr").length,
    ledgerHeads: [...lv.querySelectorAll("table thead th")].map(th => th.textContent.trim()),
    rowSelected: !!document.querySelector("#goals tr.sel"),
  };
});
console.log("step3 ledger:", JSON.stringify(ledger));
await page.screenshot({ path: OUT + "/03-ledger.png" });

// step 4: approvals
const approvals = await page.evaluate(() => {
  const a = document.querySelector("#approvals");
  const emptyRow = a.querySelector("td .empty");
  return {
    queueEmptyText: emptyRow ? emptyRow.textContent : null,
    rows: [...a.querySelectorAll("tbody tr")].filter(tr => !tr.querySelector(".empty")).length,
  };
});
console.log("step4 approvals:", JSON.stringify(approvals));
await page.screenshot({ path: OUT + "/04-approvals.png" });

// steps 5+6: healthz and /api/goals on a second page
const p2 = await task.newPage();
await p2.goto(BASE + "/healthz");
const healthz = await p2.evaluate(() => document.body.textContent);
console.log("step5 healthz:", healthz);
await p2.screenshot({ path: OUT + "/05-healthz.png" });
await p2.goto(BASE + "/api/goals");
const apiText = await p2.evaluate(() => document.body.textContent);
const api = JSON.parse(apiText);
console.log("step6 api/goals:", JSON.stringify({ rows: api.goals.length, fields: Object.keys(api.goals[0]), goal0: api.goals[0] }));
await p2.screenshot({ path: OUT + "/06-api-goals.png" });
await p2.close();

// step 7: console total check — drain CDP events + collector
let cdpEvents = null;
try {
  const ev = await page.events();
  cdpEvents = Array.isArray(ev) ? ev.length : String(typeof ev);
} catch (e) {
  cdpEvents = "events()-failed: " + String(e).slice(0, 120);
}
const errs = await page.evaluate(() => window.__mlErrors ?? null);
console.log("step7:", JSON.stringify({ cdpEvents, collectorErrors: errs }));

// stage the console readout on the page (labeled, then screenshot as 07)
await page.evaluate((txt) => {
  document.body.innerHTML = '<h1>console readout</h1><p>injected collector (console.error/warn/onerror/unhandledrejection) + CDP Runtime events; not a DevTools panel</p><pre id="out"></pre>';
  document.getElementById("out").textContent = txt;
}, JSON.stringify({ cdpEvents, collectorErrors: errs }, null, 2));
await page.screenshot({ path: OUT + "/07-console.png" });

// step 8: refresh — selection resets (expected, no persistence), data rows re-fetch
await page.reload();
await page.waitForSelector("css:#goals tbody tr", { timeout: 5000 });
const after = await page.evaluate(() => ({
  rows: document.querySelectorAll("#goals tbody tr").length,
  selReset: !document.querySelector(".sel"),
}));
console.log("step8 refresh:", JSON.stringify(after));
await page.screenshot({ path: OUT + "/08-refresh.png" });

writeFileSync(OUT + "/readings.json", JSON.stringify(
  { cdpState, h1, badge, lang, sections, goals, ledger, approvals, healthz, api, step7: { cdpEvents, collectorErrors: errs }, refresh: after },
  null, 2));
console.log("ALL STEPS DONE");
