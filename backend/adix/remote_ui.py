"""Polished, dependency-free phone companion page served by the local API."""


def remote_ui_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#07101f">
<link rel="manifest" href="/remote-manifest.json">
<title>ADEX Phone Companion</title>
<style>
:root {
  color-scheme: dark;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: #07101f;
  color: #eef8ff;
  --muted: #91a9bb;
  --line: rgba(144, 210, 255, .16);
  --panel: rgba(13, 30, 52, .78);
  --cyan: #67e8f9;
  --violet: #9b8cff;
  --danger: #fb7185;
}
* { box-sizing: border-box; }
body {
  min-height: 100vh;
  margin: 0;
  background:
    radial-gradient(circle at 12% 0%, rgba(52, 211, 255, .19), transparent 34rem),
    radial-gradient(circle at 100% 10%, rgba(139, 92, 246, .18), transparent 30rem),
    #07101f;
}
main { width: min(720px, 100%); margin: 0 auto; padding: 18px 16px 42px; }
.topbar { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:18px; }
.brand { display:flex; align-items:center; gap:11px; }
.brand-mark { width:38px; height:38px; border-radius:14px; display:grid; place-items:center;
  color:#06111e; font-weight:900; background:linear-gradient(135deg,var(--cyan),var(--violet));
  box-shadow:0 0 30px rgba(103,232,249,.25); }
.brand-name { font-weight:800; letter-spacing:.12em; font-size:.84rem; }
.brand-sub { color:var(--muted); font-size:.74rem; margin-top:2px; }
.pill { display:inline-flex; align-items:center; gap:7px; border:1px solid var(--line); border-radius:999px;
  padding:7px 10px; color:var(--muted); font-size:.75rem; background:rgba(4,12,25,.45); }
.dot { width:8px; height:8px; border-radius:50%; background:#64748b; }
.dot.online { background:#34d399; box-shadow:0 0 12px #34d399; }
.dot.busy { background:#fbbf24; box-shadow:0 0 12px #fbbf24; }
.hero, section { border:1px solid var(--line); border-radius:24px; background:var(--panel);
  box-shadow:0 20px 60px rgba(0,0,0,.2); backdrop-filter:blur(16px); }
.hero { padding:22px; margin-bottom:14px; }
h1 { margin:0; font-size:clamp(1.7rem, 6vw, 2.45rem); letter-spacing:-.04em; }
h2 { margin:0; font-size:1rem; letter-spacing:.01em; }
p { color:var(--muted); line-height:1.5; margin:8px 0 0; }
.hero-meta { display:flex; flex-wrap:wrap; gap:8px; margin-top:15px; }
.meta { color:#b8d5e6; border:1px solid var(--line); border-radius:11px; padding:7px 9px; font-size:.76rem; }
section { padding:16px; margin-top:14px; }
.section-head { display:flex; justify-content:space-between; align-items:center; gap:10px; margin-bottom:12px; }
.section-head small { color:var(--muted); }
input, textarea, button { width:100%; border:1px solid var(--line); border-radius:13px;
  background:rgba(4,13,26,.76); color:inherit; padding:12px; font:inherit; }
textarea { min-height:76px; resize:vertical; }
button { cursor:pointer; font-weight:700; transition:transform .15s, border-color .15s, background .15s; }
button:active { transform:scale(.98); }
button:disabled { cursor:wait; opacity:.58; }
button.primary { color:#03111b; border:0; background:linear-gradient(135deg,var(--cyan),#a5f3fc); }
button.secondary { background:rgba(20,62,88,.62); border-color:rgba(103,232,249,.45); }
button.voice { min-height:49px; color:#07101f; border:0; background:linear-gradient(135deg,#a78bfa,var(--cyan)); }
button.recording { color:#fff; background:linear-gradient(135deg,#be123c,var(--danger)); }
button.danger { color:#ffe4e6; border-color:rgba(251,113,133,.48); background:rgba(127,29,53,.45); }
.composer-actions, .control-grid { display:grid; grid-template-columns:1fr 1fr; gap:9px; margin-top:9px; }
.control-grid button:first-child { grid-column:1 / -1; }
.timeline { display:grid; gap:10px; max-height:430px; overflow:auto; padding-right:2px; }
.empty { color:var(--muted); text-align:center; padding:25px 10px; }
.message { border:1px solid var(--line); border-radius:16px; padding:11px 12px; background:rgba(5,16,31,.52); }
.message.owner { border-color:rgba(103,232,249,.22); }
.message.assistant { border-color:rgba(167,139,250,.27); }
.message-head { display:flex; align-items:center; justify-content:space-between; gap:8px; color:#c4dcea; font-size:.76rem; }
.source { color:var(--cyan); text-transform:uppercase; letter-spacing:.08em; font-size:.62rem; }
.message.assistant .source { color:#c4b5fd; }
.message-text { white-space:pre-wrap; overflow-wrap:anywhere; margin-top:6px; line-height:1.45; }
.status-line { color:var(--muted); min-height:22px; font-size:.83rem; }
.notice { white-space:pre-wrap; overflow-wrap:anywhere; color:#b9d8e8; font-size:.83rem; }
.hidden { display:none !important; }
.pair-card { padding:22px; margin-top:12vh; }
.pair-card h1 { font-size:1.8rem; }
.pair-card input { margin-top:10px; }
.pair-card button { margin-top:10px; }
.error { color:#fda4af; min-height:22px; }
@media (max-width:430px) {
  main { padding-left:12px; padding-right:12px; }
  .hero { padding:18px; border-radius:20px; }
  section { border-radius:20px; padding:14px; }
}
</style>
</head>
<body>
<main>
<div id="pairing" class="pair-card">
  <div class="brand"><div class="brand-mark">A</div><div><div class="brand-name">ADEX</div><div class="brand-sub">ADEX phone companion · SECURE PHONE LINK</div></div></div>
  <h1 style="margin-top:24px">Connect your phone</h1>
  <p>Enter the one-time pairing code from ADEX Settings → System &amp; Diagnostics. The code expires quickly and can only be used once.</p>
  <input id="code" inputmode="latin" autocomplete="one-time-code" placeholder="10-character pairing code">
  <input id="device" value="ADEX phone" placeholder="Phone name">
  <button id="pair" class="primary">Pair this phone</button>
  <p id="pair-error" class="error"></p>
</div>
<div id="app" class="hidden">
  <div class="topbar">
    <div class="brand"><div class="brand-mark">A</div><div><div class="brand-name">ADEX</div><div class="brand-sub">PRIVATE PHONE LINK</div></div></div>
    <div id="connection" class="pill"><span class="dot"></span><span>Connecting</span></div>
  </div>
  <div class="hero">
    <h1 id="title">ADEX</h1>
    <p id="status-line" class="status-line">Syncing with your PC…</p>
    <div id="hero-meta" class="hero-meta"></div>
  </div>
  <section>
    <div class="section-head"><h2>Conversation</h2><small id="sync-time">Waiting for sync</small></div>
    <div id="timeline" class="timeline"><div class="empty">Your secure ADEX conversation will appear here.</div></div>
  </section>
  <section>
    <div class="section-head"><h2>Talk to ADEX</h2><small>Routine conversation only</small></div>
    <textarea id="question" maxlength="2000" placeholder="Ask a safe status or assistant question…"></textarea>
    <div class="composer-actions">
      <button id="ask" class="primary">Send message</button>
      <button id="record" class="voice">Hold nothing — tap to speak</button>
    </div>
    <p id="answer" class="notice"></p>
    <audio id="response-audio" class="hidden" controls></audio>
  </section>
  <section>
    <div class="section-head"><h2>PC controls</h2><small>Stop remains available</small></div>
    <div class="control-grid">
      <button id="refresh" class="secondary">Refresh now</button>
      <button id="mute" class="secondary">Mute PC microphone</button>
      <button id="stop" class="danger">Stop active work</button>
      <button id="stop-all" class="danger">Stop all work</button>
    </div>
  </section>
  <section>
    <div class="section-head"><h2>Updates</h2><small id="notification-count">No new alerts</small></div>
    <button id="enable-push" class="secondary">Enable phone notifications</button>
    <p id="notifications" class="notice">No updates yet.</p>
  </section>
</div>
</main>
<script>
const key = "adex-remote-token";
const $ = (id) => document.getElementById(id);
let lastNotification = "";
let recorder = null;
let recordingStream = null;
let responseAudioUrl = "";
function token() { return localStorage.getItem(key) || ""; }
async function call(path, options = {}) {
  const headers = Object.assign({"Content-Type":"application/json","X-Adix-Remote-Token":token()}, options.headers || {});
  const response = await fetch(path, Object.assign({}, options, {headers}));
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "ADEX request failed.");
  return data;
}
function showApp() {
  $("pairing").classList.add("hidden");
  $("app").classList.remove("hidden");
  void sync();
}
function setConnection(online, busy) {
  const pill = $("connection");
  pill.querySelector(".dot").className = `dot ${busy ? "busy" : online ? "online" : ""}`;
  pill.querySelector("span:last-child").textContent = busy ? "ADEX is working" : online ? "PC online" : "PC offline";
}
function renderConversation(messages) {
  const timeline = $("timeline");
  if (!messages?.length) {
    timeline.innerHTML = '<div class="empty">Your secure ADEX conversation will appear here.</div>';
    return;
  }
  timeline.innerHTML = messages.slice(-30).map((item) => {
    const owner = item.role === "owner";
    const source = item.source === "phone" ? "Phone" : "PC";
    const label = owner ? "You" : "ADEX";
    return `<article class="message ${owner ? "owner" : "assistant"}">
      <div class="message-head"><strong>${label}</strong><span class="source">${source} · ${item.language || "auto"}</span></div>
      <div class="message-text">${escapeHtml(item.text || "")}</div>
    </article>`;
  }).join("");
  timeline.scrollTop = timeline.scrollHeight;
}
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[char]));
}
function renderStatus(data) {
  const status = data.status || {};
  const activity = status.activity || {};
  const busy = Boolean(activity.active);
  setConnection(Boolean(status.online), busy);
  $("title").textContent = status.persona?.name ? `ADEX · ${status.persona.name}` : "ADEX";
  $("status-line").textContent = busy
    ? `ADEX is processing a ${activity.last_activity_kind === "phone_voice" ? "phone voice" : "phone"} request…`
    : `Live with your PC · ${status.updated_at ? "synced" : "waiting"}`;
  $("hero-meta").innerHTML = [
    `AI ${status.ai?.mode || "unknown"}`,
    `Voice ${status.voice?.state || "ready"}`,
    `${status.active_tasks || 0} active task${status.active_tasks === 1 ? "" : "s"}`,
  ].map((text) => `<span class="meta">${escapeHtml(text)}</span>`).join("");
  $("sync-time").textContent = `Synced ${new Date().toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"})}`;
}
async function sync() {
  try {
    const data = await call("/api/remote/sync");
    renderStatus(data);
    renderConversation(data.conversation);
  } catch (error) {
    $("status-line").textContent = error.message;
    setConnection(false, false);
    if (/token|paired|authorized/i.test(error.message)) {
      localStorage.removeItem(key);
      location.reload();
    }
  }
}
async function control(action) {
  try { await call("/api/remote/control", {method:"POST", body:JSON.stringify({action})}); await sync(); }
  catch (error) { $("status-line").textContent = error.message; }
}
async function askText() {
  const text = $("question").value.trim();
  if (!text) return;
  $("ask").disabled = true;
  $("answer").textContent = "ADEX is thinking…";
  try {
    const data = await call("/api/remote/ask", {method:"POST", body:JSON.stringify({text, language:"auto"})});
    $("question").value = "";
    $("answer").textContent = data.response_text || "ADEX did not return a response.";
    await playResponse(data.audio_url);
    renderConversation(data.conversation);
    await sync();
  } catch (error) { $("answer").textContent = error.message; }
  finally { $("ask").disabled = false; }
}
function decodeKey(value) {
  const padding = "=".repeat((4 - value.length % 4) % 4);
  const raw = atob((value + padding).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (char) => char.charCodeAt(0));
}
async function enablePush() {
  const button = $("enable-push");
  button.disabled = true;
  try {
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) throw new Error("This browser does not support phone notifications.");
    const config = await call("/api/remote/push/config");
    if (!config.enabled || !config.public_key) throw new Error("Web Push is not configured on the PC yet.");
    if (await Notification.requestPermission() !== "granted") throw new Error("Notification permission was not granted.");
    const registration = await navigator.serviceWorker.register("/remote/sw.js", {scope:"/remote"});
    const subscription = await registration.pushManager.subscribe({userVisibleOnly:true, applicationServerKey:decodeKey(config.public_key)});
    const json = subscription.toJSON();
    await call("/api/remote/push/subscribe", {method:"POST", body:JSON.stringify({endpoint:json.endpoint, keys:json.keys})});
    button.textContent = "Phone notifications enabled";
  } catch (error) { button.disabled = false; button.textContent = error.message; }
}
async function notifications() {
  try {
    const data = await call(`/api/remote/notifications${lastNotification ? `?after_id=${encodeURIComponent(lastNotification)}` : ""}`);
    if (data.notifications?.length) {
      lastNotification = data.notifications[data.notifications.length - 1].id;
      $("notifications").textContent = data.notifications.map((item) => `${item.title}\n${item.body}`).join("\n\n");
      $("notification-count").textContent = `${data.notifications.length} new alert${data.notifications.length === 1 ? "" : "s"}`;
      await call("/api/remote/notifications/read", {method:"POST", body:JSON.stringify({ids:data.notifications.map((item) => item.id)})});
    }
  } catch (_) {}
}
function wavBase64(buffer) {
  let binary = "";
  const bytes = new Uint8Array(buffer);
  for (let index = 0; index < bytes.length; index += 0x8000) binary += String.fromCharCode(...bytes.subarray(index, Math.min(index + 0x8000, bytes.length)));
  return btoa(binary);
}
function pcmToWav(audioBuffer) {
  const channel = audioBuffer.getChannelData(0);
  const data = new ArrayBuffer(44 + channel.length * 2);
  const view = new DataView(data);
  const write = (offset, text) => [...text].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)));
  write(0, "RIFF"); view.setUint32(4, 36 + channel.length * 2, true); write(8, "WAVE");
  write(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, audioBuffer.sampleRate, true); view.setUint32(28, audioBuffer.sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); write(36, "data"); view.setUint32(40, channel.length * 2, true);
  channel.forEach((value, index) => view.setInt16(44 + index * 2, Math.max(-1, Math.min(1, value)) * 0x7fff, true));
  return data;
}
async function recordVoice() {
  if (recorder) { recorder.stop(); return; }
  try {
    recordingStream = await navigator.mediaDevices.getUserMedia({audio:true});
    const chunks = [];
    recorder = new MediaRecorder(recordingStream);
    const recordedMimeType = recorder.mimeType || "audio/webm";
    $("record").classList.add("recording");
    $("record").textContent = "Tap again to stop recording";
    recorder.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data); };
    recorder.onstop = async () => {
      recorder = null;
      recordingStream?.getTracks().forEach((track) => track.stop());
      recordingStream = null;
      $("record").classList.remove("recording");
      $("record").disabled = true;
      $("record").textContent = "Converting voice…";
      try {
        const context = new AudioContext();
        const decoded = await context.decodeAudioData(await new Blob(chunks, {type:recordedMimeType}).arrayBuffer());
        const wav = pcmToWav(decoded);
        await context.close();
        $("answer").textContent = "ADEX is listening…";
        const data = await call("/api/remote/voice", {method:"POST", body:JSON.stringify({audio_base64:wavBase64(wav), language:"auto"})});
        $("answer").textContent = data.response_text || "ADEX did not return a response.";
        await playResponse(data.audio_url);
        renderConversation(data.conversation);
        await sync();
      } catch (error) { $("answer").textContent = error.message; }
      finally { $("record").disabled = false; $("record").textContent = "Tap to speak"; }
    };
    recorder.start();
  } catch (error) { $("answer").textContent = error.message || "Microphone permission was not granted."; }
}
async function playResponse(url) {
  if (!url) return;
  const audio = $("response-audio");
  try {
    const response = await fetch(new URL(url, location.href).href, {headers:{"X-Adix-Remote-Token":token()}});
    if (!response.ok) throw new Error("The audio response could not be loaded.");
    if (responseAudioUrl) URL.revokeObjectURL(responseAudioUrl);
    responseAudioUrl = URL.createObjectURL(await response.blob());
    audio.src = responseAudioUrl;
    audio.classList.remove("hidden");
    try { await audio.play(); } catch (_) { $("answer").textContent += " Tap play to hear the response."; }
  } catch (error) {
    $("answer").textContent += ` ${error.message}`;
  }
}
$("pair").onclick = async () => {
  $("pair-error").textContent = "";
  try {
    const result = await fetch("/api/remote/exchange", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({code:$("code").value.trim(), device_name:$("device").value.trim()})});
    const data = await result.json().catch(() => ({}));
    if (!result.ok) throw new Error(data.detail || "Pairing failed.");
    localStorage.setItem(key, data.token);
    showApp();
  } catch (error) { $("pair-error").textContent = error.message; }
};
$("refresh").onclick = sync;
$("enable-push").onclick = enablePush;
$("mute").onclick = () => control("mute");
$("stop").onclick = () => control("stop");
$("stop-all").onclick = () => control("stop_all");
$("ask").onclick = askText;
$("record").onclick = recordVoice;
if (token()) showApp();
setInterval(() => { if (token()) { void sync(); void notifications(); } }, 1800);
</script>
</body>
</html>"""
