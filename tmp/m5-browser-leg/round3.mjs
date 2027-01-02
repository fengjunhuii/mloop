const OUT = "C:/fengjunhuii/mloop/mloop/tmp/m5-browser-r1";
const task = await useTaskSpace("m5 board probe");
const page = task.page("p1");
await page.cdp("egoAutomated.disable");
await page.cdp("Runtime.enable");
await page.cdp("Network.enable");
await page.goto("http://127.0.0.1:7737/");
await page.waitForSelector("css:#goals tbody tr", { timeout: 5000 });
const ev = await page.events();
const reqs = [];
const cons = [];
const errs = [];
for (const e of Array.isArray(ev) ? ev : []) {
  const m = e.method || e.methodName || "";
  const p = e.params || {};
  if (m === "Network.requestWillBeSent") reqs.push(p.request?.url ?? "?");
  if (m === "Runtime.consoleAPICalled") cons.push(`${p.type}:${(p.args || []).map(a => String(a.value ?? a.description ?? "").slice(0, 60)).join(" ")}`);
  if (m === "Runtime.exceptionThrown") errs.push(String(p.exceptionDetails?.exception?.description ?? p.exceptionDetails?.text));
}
console.log("requests:", JSON.stringify(reqs, null, 1));
console.log("console events:", JSON.stringify(cons, null, 1));
console.log("js exceptions:", JSON.stringify(errs));
const { writeFileSync } = await import("node:fs");
writeFileSync(OUT + "/network-console-r3.json", JSON.stringify({ requests: reqs, consoleEvents: cons, exceptions: errs }, null, 2));
console.log("ROUND3 DONE");
