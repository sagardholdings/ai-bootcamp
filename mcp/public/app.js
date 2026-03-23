/* Financial Advisors MCP Demo — Client JS */

const statusText = document.getElementById("statusText");
const statusDot = document.getElementById("statusDot");
const output = document.getElementById("output");
const consoleLog = document.getElementById("consoleLog");
const recordId = document.getElementById("recordId");
const nameInput = document.getElementById("nameInput");
const addressInput = document.getElementById("addressInput");
const incomeInput = document.getElementById("incomeInput");
const roleSelect = document.getElementById("roleSelect");
const consumerSelect = document.getElementById("consumerSelect");
const consumerSelectLabel = document.getElementById("consumerSelectLabel");
const signInButton = document.getElementById("signInButton");
const signOutButton = document.getElementById("signOutButton");
const loginCard = document.getElementById("loginCard");
const sessionCard = document.getElementById("sessionCard");
const sessionRole = document.getElementById("sessionRole");
const sessionSub = document.getElementById("sessionSub");
const chatLog = document.getElementById("chatLog");
const chatInput = document.getElementById("chatInput");
const sendChat = document.getElementById("sendChat");
const clearChat = document.getElementById("clearChat");
const toggleChatFocus = document.getElementById("toggleChatFocus");
const roleInfo = document.getElementById("roleInfo");
const bodyEl = document.body;

let currentToken = "";
let lastScope = "fa:consumer";
let lastSub = "consumer-u1";
let chatHistory = [];

const ROLE_LABELS = {
  consumer: "Consumer",
  advisor_profile: "Advisor (Profile)",
  advisor_retirement: "Advisor (Retirement)",
  admin: "Admin",
};

const ROLE_INFO_TEXT = {
  consumer:
    "<strong>Consumer</strong> — Full read on own record, can update profile, can run retirement projection. Cannot access other records.",
  advisor_profile:
    "<strong>Advisor (Profile)</strong> — Reads name/address/income for all records. Can update profile fields. No retirement projection.",
  advisor_retirement:
    "<strong>Advisor (Retirement)</strong> — Reads financial fields for all records. Read-only. Can run retirement projections.",
  admin:
    "<strong>Admin</strong> — Full read/write access on all records. Can run all operations.",
};

/* ── Session ── */

function setSession(roleLabel, subLabel) {
  sessionRole.textContent = roleLabel;
  sessionSub.textContent = subLabel || "—";
  loginCard.classList.add("hidden");
  sessionCard.classList.remove("hidden");
}

function clearSession() {
  currentToken = "";
  sessionRole.textContent = "—";
  sessionSub.textContent = "—";
  sessionCard.classList.add("hidden");
  loginCard.classList.remove("hidden");
  output.textContent = "Signed out. Choose a role to sign in.";
  chatHistory = [];
  chatLog.innerHTML = "";
  bodyEl.classList.remove("chat-focus");
  toggleChatFocus.textContent = "Focus Chat";
  roleInfo.innerHTML = "";
}

/* ── OAuth Token Generation ── */

async function generateToken(scope, sub) {
  output.textContent = "Generating OAuth token…";
  addConsoleEntry("oauth", `Requesting scope ${scope}${sub ? ` for ${sub}` : ""}`);
  try {
    const query = new URLSearchParams();
    query.set("scope", scope);
    if (sub) query.set("sub", sub);
    const res = await fetch(`/api/oauth-demo?${query.toString()}`);
    if (!res.ok) throw new Error("OAuth demo failed.");
    const data = await res.json();
    currentToken = data.token || "";
    lastScope = data.scope || scope;
    lastSub = data.sub || sub || "";

    // Determine role from scope
    const scopeToRole = {
      "fa:consumer": "consumer",
      "fa:advisor_profile": "advisor_profile",
      "fa:advisor_retirement": "advisor_retirement",
      "fa:admin": "admin",
    };
    const role = scopeToRole[lastScope] || "unknown";
    const roleLabel = ROLE_LABELS[role] || lastScope;

    setSession(roleLabel, lastSub || null);
    if (lastScope === "fa:consumer" && lastSub.startsWith("consumer-")) {
      recordId.value = lastSub.replace("consumer-", "");
    }

    const tokenPreview = currentToken.length > 60
      ? currentToken.slice(0, 30) + "…" + currentToken.slice(-20)
      : currentToken;
    output.textContent = `OAuth Token Ready\nScope: ${lastScope}\nSubject: ${lastSub || "(none)"}\nIssuer: ${data.issuer}\n\nToken: ${tokenPreview}`;

    roleInfo.innerHTML = ROLE_INFO_TEXT[role] || "";
    addConsoleEntry("oauth", `Token issued — scope: ${lastScope}, sub: ${lastSub}`);
    autoLoadRecord();
  } catch (error) {
    output.textContent = error instanceof Error ? error.message : "OAuth demo failed.";
    addConsoleEntry("error", output.textContent);
  }
}

/* ── Tool Calls ── */

async function callTool(tool, args) {
  output.textContent = `Running ${tool}…`;
  addConsoleEntry("tool", `${tool} ${JSON.stringify(args)}`);
  try {
    const res = await fetch("/api/call", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tool, args }),
    });
    const data = await res.json();
    output.innerHTML = renderPayload(data);
    addConsoleEntry("result", `${tool} completed`);
  } catch (error) {
    output.textContent = error instanceof Error ? error.message : "Request failed.";
    addConsoleEntry("error", output.textContent);
  }
}

function autoLoadRecord() {
  const id = recordId.value.trim();
  if (!currentToken || !id) return;
  callTool("get_record", { token: currentToken, record_id: id });
}

/* ── Chat ── */

function renderChatMessage(role, text) {
  const message = document.createElement("div");
  message.className = `chat-bubble ${role}`;
  message.innerHTML = `<div class="label">${escapeHtml(role)}</div><div>${formatChatText(text)}</div>`;
  chatLog.append(message);
  chatLog.scrollTop = chatLog.scrollHeight;
}

function renderToolTrace(trace) {
  if (!Array.isArray(trace) || trace.length === 0) return;
  const wrapper = document.createElement("div");
  wrapper.className = "chat-trace";
  wrapper.innerHTML = '<div class="label">tool trace</div>';
  trace.forEach((entry) => {
    const item = document.createElement("div");
    item.className = "chat-trace-item";
    item.innerHTML = `<div class="mono">${escapeHtml(entry.tool)}</div><div class="mono">${escapeHtml(JSON.stringify(entry.args ?? {}))}</div>`;
    wrapper.append(item);
  });
  chatLog.append(wrapper);
  chatLog.scrollTop = chatLog.scrollHeight;
}

async function sendChatMessage() {
  const message = chatInput.value.trim();
  if (!message) return;
  if (!currentToken) {
    output.textContent = "Missing token. Sign in first.";
    addConsoleEntry("error", "Chat blocked: no token");
    return;
  }
  chatInput.value = "";
  renderChatMessage("user", message);
  addConsoleEntry("chat", message);
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: currentToken,
        message,
        history: chatHistory,
        record_id: recordId.value.trim(),
      }),
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      renderChatMessage("error", data.error || "Chat failed.");
      addConsoleEntry("error", data.error || "Chat failed.");
      return;
    }
    renderChatMessage("assistant", data.answer || "No response.");
    renderToolTrace(data.toolTrace);
    chatHistory.push({ role: "user", content: message });
    chatHistory.push({ role: "assistant", content: data.answer || "" });
    addConsoleEntry("chat", "Assistant responded.");
  } catch (error) {
    const err = error instanceof Error ? error.message : "Chat failed.";
    renderChatMessage("error", err);
    addConsoleEntry("error", err);
  }
}

/* ── UI Wiring ── */

function currentScope() {
  const val = roleSelect.value;
  const roleToScope = {
    consumer: "fa:consumer",
    advisor_profile: "fa:advisor_profile",
    advisor_retirement: "fa:advisor_retirement",
    admin: "fa:admin",
  };
  return roleToScope[val] || val;
}

function currentSub() {
  if (roleSelect.value === "consumer") return consumerSelect.value;
  return null;
}

function updateConsumerVisibility() {
  const show = roleSelect.value === "consumer";
  consumerSelectLabel.classList.toggle("hidden", !show);
}

signInButton.addEventListener("click", () => {
  const scope = currentScope();
  const sub = currentSub();
  lastScope = scope;
  lastSub = sub || "";
  generateToken(scope, sub);
});

signOutButton.addEventListener("click", clearSession);
roleSelect.addEventListener("change", updateConsumerVisibility);

document.getElementById("clearOutput").addEventListener("click", () => {
  output.textContent = "Waiting for a request…";
});

document.querySelectorAll("[data-tool]").forEach((button) => {
  button.addEventListener("click", () => {
    const tool = button.dataset.tool;
    if (!tool) return;
    if (!currentToken) {
      output.textContent = "Missing token. Sign in first.";
      addConsoleEntry("error", "Blocked: no token");
      return;
    }
    const baseArgs = { token: currentToken };
    const id = recordId.value.trim();

    if (tool === "list_records") {
      callTool(tool, baseArgs);
    } else if (tool === "get_record") {
      callTool(tool, { ...baseArgs, record_id: id });
    } else if (tool === "update_record") {
      if (!nameInput.value && !addressInput.value && !incomeInput.value) {
        output.textContent = "Provide at least one field to update.";
        return;
      }
      callTool(tool, {
        ...baseArgs,
        record_id: id,
        name: nameInput.value || undefined,
        address: addressInput.value || undefined,
        income: incomeInput.value ? Number(incomeInput.value) : undefined,
      });
    } else if (tool === "retirement_projection") {
      callTool(tool, { ...baseArgs, record_id: id });
    }
  });
});

if (sendChat) sendChat.addEventListener("click", sendChatMessage);
if (chatInput) {
  chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChatMessage();
    }
  });
}
if (clearChat) {
  clearChat.addEventListener("click", () => {
    chatHistory = [];
    chatLog.innerHTML = "";
    addConsoleEntry("chat", "Chat cleared.");
  });
}
if (toggleChatFocus) {
  toggleChatFocus.addEventListener("click", () => {
    const active = bodyEl.classList.toggle("chat-focus");
    toggleChatFocus.textContent = active ? "Exit Focus" : "Focus Chat";
  });
}

/* ── Rendering ── */

function renderPayload(payload) {
  const parsed = extractContentPayload(payload);
  if (parsed?.status && parsed.record_id) {
    return `<div class="card"><h4>Update Result</h4><div class="mono">Record ${escapeHtml(parsed.record_id)}: ${escapeHtml(parsed.status)}</div></div>`;
  }
  if (Array.isArray(parsed)) return renderList(parsed);
  if (parsed && typeof parsed === "object") {
    if ("projected_value" in parsed) return renderProjection(parsed);
    return renderRecord(parsed);
  }
  return `<pre class="mono">${escapeHtml(JSON.stringify(payload, null, 2))}</pre>`;
}

function extractContentPayload(payload) {
  if (!payload || !Array.isArray(payload.content)) return payload;
  const first = payload.content[0];
  if (!first || typeof first.text !== "string") return payload;
  try { return JSON.parse(first.text); } catch { return payload; }
}

function renderList(records) {
  if (records.length === 0) return `<div class="card"><h4>No records found</h4></div>`;
  const rows = records.map((r) => `<tr><td class="mono">${escapeHtml(r.id ?? "")}</td><td>${escapeHtml(r.name ?? "")}</td></tr>`).join("");
  return `<div class="card"><h4>Records</h4><table><thead><tr><th>ID</th><th>Name</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderRecord(record) {
  const rows = Object.entries(record).map(([key, value]) => {
    const display = typeof value === "object" && value !== null
      ? `<span class="mono">${escapeHtml(JSON.stringify(value))}</span>`
      : escapeHtml(String(value));
    return `<tr><td>${escapeHtml(key)}</td><td>${display}</td></tr>`;
  }).join("");
  return `<div class="card"><h4>Record Detail</h4><table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderProjection(data) {
  return `<div class="card"><h4>Retirement Projection</h4><table><tbody>
    <tr><td>Record</td><td class="mono">${escapeHtml(data.record_id ?? "")}</td></tr>
    <tr><td>Registered Total</td><td>${escapeHtml(String(data.registered_total ?? ""))}</td></tr>
    <tr><td>Projected Value</td><td>${escapeHtml(String(data.projected_value ?? ""))}</td></tr>
  </tbody></table><div class="mono">${escapeHtml(data.note ?? "")}</div></div>`;
}

function addConsoleEntry(type, message) {
  const entry = document.createElement("div");
  entry.className = "console-entry";
  entry.innerHTML = `<div class="label">${escapeHtml(type)}</div><div>${escapeHtml(message)}</div>`;
  consoleLog.prepend(entry);
}

function escapeHtml(value) {
  // Apostrophes are intentionally NOT escaped — ' is safe in HTML content and
  // escaping to &#39; breaks the digit-highlighting regex (matches the "39").
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function formatChatText(text) {
  const lines = String(text).split("\n");
  const items = [];
  let listItems = [];
  const flushList = () => {
    if (!listItems.length) return;
    items.push(`<ul class="chat-list">${listItems.map((i) => `<li>${highlightTokens(escapeHtml(i))}</li>`).join("")}</ul>`);
    listItems = [];
  };
  for (const line of lines) {
    const t = line.trim();
    if (t.startsWith("- ") || t.startsWith("* ")) {
      listItems.push(t.slice(2));
    } else {
      flushList();
      items.push(`<div>${highlightTokens(escapeHtml(line))}</div>`);
    }
  }
  flushList();
  return items.join("");
}

function highlightTokens(value) {
  return value
    .replace(/\b(u\d+)\b/gi, '<span class="highlight">$1</span>')
    .replace(/(\$?\d[\d,.]*%?)/g, '<span class="highlight">$1</span>');
}

/* ── Init ── */

async function init() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    statusText.textContent = "Connected";
    statusDot.style.background = "#2fa37c";
  } catch {
    statusText.textContent = "Disconnected";
    statusDot.style.background = "#b33a3a";
  }
}

updateConsumerVisibility();
init();
