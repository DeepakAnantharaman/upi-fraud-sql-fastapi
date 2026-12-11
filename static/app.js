const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (x) => Number(x).toLocaleString("en-IN");
let page = 1;

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  ["dash", "pay", "sql"].forEach((t) => ($("#" + t).hidden = t !== b.dataset.tab));
}));

async function dashboard() {
  const d = await (await fetch("/api/summary")).json(), k = d.kpi, m = d.cm;
  const prec = (100 * m.tp / (m.tp + m.fp)).toFixed(1), rec = (100 * m.tp / (m.tp + m.fn)).toFixed(1), fa = (100 * m.fp / (m.fp + m.tn)).toFixed(2);
  const max = Math.max(...d.hours.map((h) => h.txns));
  $("#dash").innerHTML = `<h2>Dashboard</h2><p class="sub">Every number comes from SQL views over fraud.db (synthetic data).</p>
  <div class="grid"><div class="card"><div class="mut">Payments</div><div class="k">${num(k.payments)}</div></div>
   <div class="card"><div class="mut">Fraud payments</div><div class="k">${num(k.fraud)}</div></div>
   <div class="card"><div class="mut">Flagged by rules</div><div class="k">${num(k.flagged)}</div></div>
   <div class="card"><div class="mut">Total value</div><div class="k">₹${num(k.value)}</div></div></div>
  <div class="grid"><div class="card"><div class="mut">Precision</div><div class="k">${prec}%</div></div>
   <div class="card"><div class="mut">Recall</div><div class="k">${rec}%</div></div>
   <div class="card"><div class="mut">False-alarm rate</div><div class="k">${fa}%</div></div>
   <div class="card"><div class="mut">Missed fraud</div><div class="k">${num(m.fn)}</div></div></div>
  <div class="two"><div class="card"><b>Decisions vs the answer key</b><table><tr><th>Decision</th><th class="num">Payments</th><th class="num">Fraud</th><th class="num">Genuine</th></tr>
   ${d.decisions.map((r) => `<tr><td><span class="b ${r.decision}">${r.decision}</span></td><td class="num">${num(r.payments)}</td><td class="num">${num(r.fraud)}</td><td class="num">${num(r.genuine)}</td></tr>`).join("")}</table></div>
   <div class="card"><b>What each rule catches</b><table><tr><th>Rule</th><th class="num">Hits</th><th class="num">Fraud hits</th></tr>
   ${d.rules.map((r) => `<tr><td>${esc(r.rule)}</td><td class="num">${num(r.hits)}</td><td class="num">${num(r.fraud_hits)}</td></tr>`).join("")}</table></div></div>
  <div class="card"><b>Payments by hour (grey) with the fraud part in red</b><div class="chart">${d.hours.map((h) => `<div class="col" title="${h.hour}:00 - ${h.txns} payments, ${h.fraud} fraud"><div class="tot" style="height:${(h.txns / max) * 100}%"><i style="height:${h.txns ? (h.fraud / h.txns) * 100 : 0}%"></i></div>${h.hour}</div>`).join("")}</div>
   <p class="mut">Grey bar = all payments in that hour, red part = share that is fraud. Fraud is a much larger share of payments at night (0 to 4).</p></div>`;
}

async function payments() {
  const p = new URLSearchParams({ page, decision: $("#f-decision").value, q: $("#f-q").value, missed: $("#f-missed").checked ? 1 : 0 });
  const d = await (await fetch("/api/payments?" + p)).json();
  $("#pay-table").innerHTML = `<tr><th>ID</th><th>Time</th><th>Customer</th><th>Receiver</th><th class="num">Amount</th><th class="num">Score</th><th>Decision</th><th>Why</th><th>Truth</th></tr>` +
    (d.rows.map((r) => `<tr><td>${r.txn_id}</td><td>${esc(r.txn_ts)}</td><td>${r.customer_id}</td><td>${esc(r.upi_id)}</td><td class="num">₹${num(r.amount)}</td><td class="num">${r.risk_score}</td>
      <td><span class="b ${r.decision}">${r.decision}</span></td><td>${r.why.map((w) => `<span class="b">${esc(w)}</span>`).join("")}</td><td>${r.is_fraud ? '<span class="b fraud">Fraud</span>' : "Genuine"}</td></tr>`).join("") || '<tr><td colspan="9">No payments match.</td></tr>');
  const pages = Math.max(1, Math.ceil(d.total / 20));
  $("#page-info").textContent = `Page ${d.page} of ${pages} (${num(d.total)} payments)`;
  $("#prev").disabled = page <= 1; $("#next").disabled = page >= pages;
}

async function runSql() {
  const r = await fetch("/api/sql", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sql: $("#sql-box").value }) });
  const d = await r.json();
  $("#sql-out").hidden = !!d.error;
  if (d.error) { $("#sql-msg").innerHTML = `<p class="err">${esc(d.error)}</p>`; return; }
  $("#sql-msg").innerHTML = `<p class="mut">${d.rows.length} rows${d.truncated ? " (showing the first 200)" : ""}</p>`;
  $("#sql-table").innerHTML = `<tr>${d.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>` + d.rows.map((row) => `<tr>${row.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("");
}

$("#f-go").addEventListener("click", () => { page = 1; payments(); });
$("#prev").addEventListener("click", () => { page--; payments(); });
$("#next").addEventListener("click", () => { page++; payments(); });
$("#sql-run").addEventListener("click", runSql);
document.querySelectorAll(".ex").forEach((b) => b.addEventListener("click", () => { $("#sql-box").value = b.dataset.q; runSql(); }));
$("#sql-box").value = "SELECT decision, COUNT(*) AS payments FROM v_decisions GROUP BY decision";
dashboard(); payments();
