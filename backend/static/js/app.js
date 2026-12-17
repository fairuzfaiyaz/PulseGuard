// PulseGuard dashboard - plain JavaScript + Chart.js (no build tools needed).
// It polls the Flask server twice per second (HTTP), which is simple and is
// fast enough because the ESP32 sends one window every 4 seconds.
"use strict";

const $ = (id) => document.getElementById(id);
const POLL_MS = 500;
const VIEW_S = 8;                        // seconds shown in the live charts
const CONDITIONS = {
  M1: ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"],
  M2: ["RESTED", "NOT_RESTED"],
};
const NICE = {
  ACCEPT_READING: "Good signal - reading accepted",
  KEEP_STILL: "Keep still",
  REPOSITION_SENSOR: "Reposition the sensor",
  REPEAT_MEASUREMENT: "Repeat the measurement",
};

let lastSeq = 0;
let lastSid = "";
let lastData = null;
let shownResultId = null;

// ---------------------------------------------------------------- tabs
document.querySelectorAll("#tabs button").forEach((b) => {
  b.addEventListener("click", () => showTab(b.dataset.tab));
});
function showTab(name) {
  document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("active", x.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === "tab-" + name));
  if (name === "history") loadUsers();
  if (name === "collect") loadRecordings();
}

// ---------------------------------------------------------------- charts
function lineChart(canvas, color, fill) {
  return new Chart(canvas, {
    type: "line",
    data: { datasets: [{ data: [], borderColor: color, borderWidth: 1.6, pointRadius: 0, tension: 0.15,
      fill: fill ? { target: "origin", above: color + "22" } : false }] },
    options: {
      animation: false, responsive: true, maintainAspectRatio: false, parsing: false, normalized: true,
      plugins: { legend: { display: false }, tooltip: { enabled: false } },
      scales: {
        x: { type: "linear", display: false },
        y: { ticks: { color: "#8b96ad", maxTicksLimit: 4 }, grid: { color: "rgba(255,255,255,0.05)" } },
      },
    },
  });
}
const ecgChart = lineChart($("ecgChart"), "#f43f5e", false);
const ppgChart = lineChart($("ppgChart"), "#14b8a6", true);
const motionChart = lineChart($("motionChart"), "#60a5fa", false);

// Each stream: samples waiting to be "played" + samples on screen.
function makeStream(fs) { return { fs, queue: [], shown: [], t: 0 }; }
const streams = { ecg: makeStream(250), ppg: makeStream(100), motion: makeStream(50) };

function enqueueWindow(w) {
  streams.ecg.fs = w.fs.ecg; streams.ppg.fs = w.fs.ppg; streams.motion.fs = w.fs.imu;
  streams.ecg.queue.push(...w.ecg);
  const ir = w.ppg_ir;
  const mean = ir.length ? ir.reduce((a, b) => a + b, 0) / ir.length : 0;
  streams.ppg.queue.push(...ir.map((v) => mean - v));   // inverted: beats point up
  streams.motion.queue.push(...w.acc_mag);
  // never fall far behind: keep at most 2 windows waiting
  for (const s of Object.values(streams)) {
    const max = Math.round(s.fs * 8);
    if (s.queue.length > max) s.queue.splice(0, s.queue.length - max);
  }
}

let lastFrame = performance.now();
function playFrame(now) {
  const dt = Math.min(0.25, (now - lastFrame) / 1000);
  lastFrame = now;
  for (const s of Object.values(streams)) {
    let n = Math.round(dt * s.fs * (s.queue.length > s.fs * 6 ? 1.3 : 1));   // catch up a bit if behind
    while (n-- > 0 && s.queue.length) {
      s.t += 1 / s.fs;
      s.shown.push({ x: s.t, y: s.queue.shift() });
    }
    const keep = Math.round(VIEW_S * s.fs);
    if (s.shown.length > keep) s.shown.splice(0, s.shown.length - keep);
  }
  requestAnimationFrame(playFrame);
}
requestAnimationFrame(playFrame);

setInterval(() => {
  for (const [s, c] of [[streams.ecg, ecgChart], [streams.ppg, ppgChart], [streams.motion, motionChart]]) {
    c.data.datasets[0].data = s.shown;
    if (s.shown.length) { c.options.scales.x.min = s.shown[0].x; c.options.scales.x.max = s.shown[0].x + VIEW_S; }
    c.update("none");
  }
}, 66);   // ~15 chart updates per second

// ---------------------------------------------------------------- polling
async function poll() {
  try {
    const r = await fetch(`/api/live?since=${lastSeq}&sid=${encodeURIComponent(lastSid)}`);
    const d = await r.json();
    lastData = d;
    for (const w of d.waves) {
      if (w.session_id !== lastSid || w.seq > lastSeq) { enqueueWindow(w); lastSeq = w.seq; lastSid = w.session_id; }
    }
    renderLive(d);
    renderHealth(d.health);
    renderRecording(d.recording);
    renderDevice(d);
  } catch (e) {
    setConn("off", "Server not reachable");
  }
  setTimeout(poll, POLL_MS);
}

function setConn(cls, text) {
  const p = $("connPill");
  p.className = "conn " + cls;
  $("connText").textContent = text;
}

function fmt(v, nd = 0) { return v === null || v === undefined ? "--" : Number(v).toFixed(nd); }

function renderLive(d) {
  const L = d.latest, dev = d.device || {};
  $("replayBanner").classList.toggle("hidden", !d.replay);
  const synthetic = (dev.session_id || "").startsWith("SYNTHETIC") || d.models.model1_synthetic || d.models.model2_synthetic;
  $("syntheticBanner").classList.toggle("hidden", !synthetic);

  if (!L) { setConn("off", "Waiting for ESP32"); return; }
  const age = d.now - L.at;
  if (d.stale) setConn("stale", `No new data for ${Math.round(age)} s`);
  else setConn("ok", d.replay ? "REPLAY running" : `Live - window #${L.seq}`);

  // heart rate + beating heart speed
  const hr = d.stale ? null : L.hr_bpm;
  $("hrValue").textContent = fmt(hr);
  $("beatHeart").style.setProperty("--beat", hr ? (60 / hr).toFixed(2) + "s" : "1s");
  $("hrSub").textContent = `ECG ${fmt(L.ecg_hr_bpm)} | PPG ${fmt(L.ppg_hr_bpm)} bpm (last 12 s)`;
  $("spo2Sub").firstChild.textContent = `SpO2 ${fmt(d.stale ? null : L.spo2_pct)} % `;

  // quality ring + recommendation (never show an old one as current)
  const q = d.stale ? 0 : L.quality;
  const ring = $("qualityRing");
  ring.style.strokeDashoffset = 314 - (314 * Math.max(0, Math.min(100, q))) / 100;
  ring.style.stroke = q >= 70 ? "#22c55e" : q >= 40 ? "#f59e0b" : "#ef4444";
  $("qualityValue").textContent = d.stale ? "--" : q;
  const key = d.stale ? "STALE" : L.prediction;
  const lab = $("recoLabel");
  lab.className = "reco-label reco-" + key;
  lab.textContent = d.stale ? "Stale - waiting for new data" : (NICE[L.prediction] || L.prediction);
  const srcText = { model: "Model 1 (Decision Tree)", rule: "Clear rule (not ML)", rule_baseline: "Rule baseline - model not trained yet",
    model_SYNTHETIC: "Model trained on SYNTHETIC data - not a result" }[L.source] || L.source;
  $("recoSrc").textContent = srcText;

  // device status
  const s = dev.sensors || {};
  setStatus("stRssi", dev.rssi ? `${dev.rssi} dBm` : "--", dev.rssi > -70 ? "ok" : "warn");
  setStatus("stMax", s.max30102 ? "OK" : "missing", s.max30102 ? "ok" : "bad");
  setStatus("stMpu", s.mpu6050 ? "OK" : "missing", s.mpu6050 ? "ok" : "bad");
  const off = dev.leads_off_fraction;
  setStatus("stPads", off === undefined ? "--" : off > 0.6 ? "NO ECG (PPG only)" : "OK", off > 0.6 ? "warn" : "ok");
  setStatus("stFinger", dev.finger_present ? "present" : "not detected", dev.finger_present ? "ok" : "warn");
  setStatus("stLast", `${Math.round(d.now - (dev.last_packet_at || d.now))} s ago`, d.stale ? "warn" : "ok");
  setStatus("stRtt", dev.rtt_ms ? `${dev.rtt_ms} ms` : "--", "");
  setStatus("stProc", L.timing_ms ? `${fmt(L.timing_ms.features, 1)} + ${fmt(L.timing_ms.inference, 2)} ms` : "--", "");
}
function setStatus(id, text, cls) { const el = $(id); el.textContent = text; el.className = cls || ""; }

// ---------------------------------------------------------------- health check flow
$("healthForm").stress_level.addEventListener("input", (e) => ($("stressOut").textContent = e.target.value));

$("healthForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = {};
  for (const [k, v] of f.entries()) {
    if (k === "known_conditions" || k === "symptoms") (body[k] = body[k] || []).push(v);
    else body[k] = ["user_id", "smoking"].includes(k) ? v : Number(v);
  }
  body.known_conditions = body.known_conditions || [];
  body.symptoms = body.symptoms || [];
  const danger = body.symptoms.some((s) => ["chest_pain", "fainting", "severe_breathing_difficulty"].includes(s));
  $("emergencyCard").classList.toggle("hidden", !danger);
  if (danger) { $("emergencyCard").scrollIntoView({ behavior: "smooth" }); return; }   // no measurement
  const r = await fetch("/api/health/form", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  $("formErrors").textContent = d.ok ? "" : (d.errors || []).join(" ");
});

$("btnStartCheck").onclick = () => fetch("/api/health/start", { method: "POST" });
for (const id of ["btnCancelCheck", "btnCancelRun", "btnRetry", "btnNewCheck"]) {
  $(id).onclick = async () => { await fetch("/api/health/cancel", { method: "POST" }); showTab("check"); };
}

function setStep(n) {
  document.querySelectorAll("#stepper .step").forEach((s) => {
    const k = Number(s.dataset.step);
    s.classList.toggle("active", k === n);
    s.classList.toggle("done", k < n);
  });
}

function renderHealth(h) {
  const phase = h.phase;
  $("step1").classList.toggle("hidden", phase !== "IDLE");
  $("step2").classList.toggle("hidden", phase !== "HEALTH_WAIT");
  $("step3").classList.toggle("hidden", phase !== "HEALTH_RUNNING");
  $("stepFailed").classList.toggle("hidden", phase !== "HEALTH_FAILED");
  setStep({ IDLE: 1, HEALTH_WAIT: 2, HEALTH_RUNNING: 3, HEALTH_DONE: 4, HEALTH_FAILED: 3 }[phase] || 1);
  if (phase === "HEALTH_RUNNING") {
    const left = (h.required_windows - h.good_windows) * 4;
    $("countNum").textContent = left;
    $("progressBar").style.width = `${(100 * h.good_windows) / h.required_windows}%`;
    const L = lastData && lastData.latest;
    $("checkHint").textContent = L && L.prediction !== "ACCEPT_READING" && !lastData.stale
      ? `Paused: ${NICE[L.prediction] || L.prediction}` : "Only good-quality seconds count. Breathe normally.";
  }
  if (phase === "HEALTH_FAILED") $("failedText").textContent = h.error || "";
  if (phase === "HEALTH_DONE" && h.result && h.result.session_id !== shownResultId) {
    shownResultId = h.result.session_id;
    renderResults(h.result);
    showTab("results");
  }
}

function renderResults(s) {
  const m = s.measurements, a = s.advice;
  $("resultsEmpty").classList.add("hidden");
  $("resultsBody").classList.remove("hidden");
  $("resEmergency").classList.toggle("hidden", !a.emergency);
  if (a.emergency) $("resEmergencyText").textContent = a.emergency.text;
  $("mHr").textContent = fmt(m.ecg_hr_bpm);
  $("mPpg").textContent = fmt(m.ppg_hr_bpm);
  $("mRmssd").textContent = fmt(m.rmssd_ms);
  $("mRested").textContent = m.rested ? m.rested.replace("_", " ") : "not available";
  $("mSpo2").textContent = fmt(m.spo2_pct);
  $("mQuality").textContent = fmt(m.quality);
  $("mQualitySub").textContent = `% of windows accepted (${m.good_windows}/${m.windows_seen})`;
  const list = $("adviceList");
  list.innerHTML = "";
  a.items.forEach((it, i) => {
    const div = document.createElement("div");
    div.className = "advice " + it.priority;
    div.style.animationDelay = `${i * 0.08}s`;
    div.innerHTML = `<span class="prio">${it.priority.toUpperCase()}</span><h3></h3><p></p>
      <div class="why"></div><a target="_blank" rel="noopener"></a>`;
    div.querySelector("h3").textContent = it.title;
    div.querySelector("p").textContent = it.text;
    div.querySelector(".why").textContent = "Why am I seeing this? " + it.why;
    const link = div.querySelector("a");
    link.textContent = "Source: " + it.source_name;
    link.href = it.source_url;
    list.appendChild(div);
  });
  $("pdfLink").href = `/api/report/${encodeURIComponent(s.user_id)}/${s.session_id}.pdf`;
}

// ---------------------------------------------------------------- history
let histChart = null;
async function loadUsers() {
  const users = await (await fetch("/api/users")).json();
  const sel = $("histUser");
  const cur = sel.value;
  sel.innerHTML = users.map((u) => `<option>${u}</option>`).join("");
  if (users.includes(cur)) sel.value = cur;
  if (users.length) loadHistory(sel.value);
}
$("histUser").addEventListener("change", (e) => loadHistory(e.target.value));

async function loadHistory(user) {
  const hist = await (await fetch(`/api/history/${encodeURIComponent(user)}`)).json();
  $("histCsv").href = `/api/export/history/${encodeURIComponent(user)}.csv`;
  const labels = hist.map((h) => h.date.slice(0, 16).replace("T", " "));
  const hr = hist.map((h) => h.measurements.ecg_hr_bpm);
  const rm = hist.map((h) => h.measurements.rmssd_ms);
  if (histChart) histChart.destroy();
  histChart = new Chart($("histChart"), {
    type: "line",
    data: { labels, datasets: [
      { label: "Resting HR (bpm)", data: hr, borderColor: "#f43f5e", yAxisID: "y", tension: 0.3 },
      { label: "RMSSD (ms)", data: rm, borderColor: "#818cf8", yAxisID: "y1", tension: 0.3, borderDash: [5, 4] },
    ] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: "#cbd5e1" } } },
      scales: { x: { ticks: { color: "#8b96ad" } }, y: { ticks: { color: "#8b96ad" } },
        y1: { position: "right", ticks: { color: "#8b96ad" }, grid: { display: false } } } },
  });
  const tb = $("histTable").querySelector("tbody");
  tb.innerHTML = "";
  hist.slice().reverse().forEach((h) => {
    const m = h.measurements;
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${h.date.slice(0, 16).replace("T", " ")}</td><td>${fmt(m.ecg_hr_bpm)}</td><td>${fmt(m.rmssd_ms)}</td>
      <td>${m.rested || "--"}</td><td>${fmt(m.quality)}%</td>
      <td><a href="/api/report/${encodeURIComponent(user)}/${h.session_id}.pdf">PDF</a></td>`;
    tb.appendChild(tr);
  });
}

// ---------------------------------------------------------------- data collection
function fillConditions() {
  $("recCondition").innerHTML = CONDITIONS[$("recProtocol").value].map((c) => `<option>${c}</option>`).join("");
}
$("recProtocol").addEventListener("change", fillConditions);
fillConditions();

$("recForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target).entries());
  body.repetition = Number(body.repetition);
  const d = await (await fetch("/api/record/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();
  $("recErrors").textContent = d.ok ? "" : d.error;
});
$("btnRecStop").onclick = async () => { await fetch("/api/record/stop", { method: "POST" }); loadRecordings(); };

function renderRecording(r) {
  const el = $("recStatus");
  el.classList.toggle("on", !!r);
  el.textContent = r ? `RECORDING ${r.participant_id} / ${r.condition} / rep ${r.repetition} - ${r.n_windows} windows, ${Math.round(r.elapsed_s)} s`
    : "Not recording";
}

async function loadRecordings() {
  const recs = await (await fetch("/api/recordings")).json();
  $("replaySelect").innerHTML = recs.map((r) => `<option value="${r.path}">${r.recording_id}</option>`).join("");
  $("recTable").querySelector("tbody").innerHTML = recs.slice(-30).reverse()
    .map((r) => `<tr><td>${r.recording_id}</td><td>${r.condition}</td><td>${r.n_windows}</td></tr>`).join("");
}
$("btnReplay").onclick = () => fetch("/api/replay/start", { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ path: $("replaySelect").value }) });
$("btnReplayStop").onclick = () => fetch("/api/replay/stop", { method: "POST" });

// ---------------------------------------------------------------- device tab
function renderDevice(d) {
  if (!$("tab-device").classList.contains("active")) return;
  $("devJson").textContent = JSON.stringify(d.device, null, 2);
  $("srvJson").textContent = JSON.stringify({ models: d.models, counters: d.counters, latest_timing_ms: d.latest && d.latest.timing_ms,
    latest_features: d.latest && d.latest.features }, null, 2);
}

poll();
