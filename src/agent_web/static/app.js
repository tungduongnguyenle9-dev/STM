"use strict";

const STORAGE_KEY = "agent-stm.session-id";
const state = {
  sessionId: loadSessionId(),
  pending: false,
};

const elements = {
  conversation: document.querySelector("#conversation"),
  messageList: document.querySelector("#message-list"),
  welcome: document.querySelector("#welcome-state"),
  form: document.querySelector("#chat-form"),
  input: document.querySelector("#message-input"),
  send: document.querySelector("#send-button"),
  sessionId: document.querySelector("#session-id"),
  model: document.querySelector("#model-chip"),
  turnMeta: document.querySelector("#turn-meta"),
  status: document.querySelector("#server-status"),
  toast: document.querySelector("#toast"),
  newChat: document.querySelector("#new-chat"),
  mobileNewChat: document.querySelector("#mobile-new-chat"),
};

function makeSessionId() {
  const id = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
  return `web-${id.replaceAll("-", "")}`;
}

function loadSessionId() {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved && /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(saved)) {
    return saved;
  }
  const created = makeSessionId();
  localStorage.setItem(STORAGE_KEY, created);
  return created;
}

function setSessionId(sessionId) {
  state.sessionId = sessionId;
  localStorage.setItem(STORAGE_KEY, sessionId);
  elements.sessionId.textContent = sessionId;
  elements.sessionId.title = sessionId;
}

function setPending(pending) {
  state.pending = pending;
  elements.input.disabled = pending;
  elements.send.disabled = pending;
  elements.send.querySelector("span:first-child").textContent = pending
    ? "Working"
    : "Send";
}

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("visible");
  window.clearTimeout(showToast.timeoutId);
  showToast.timeoutId = window.setTimeout(() => {
    elements.toast.classList.remove("visible");
  }, 5000);
}

function scrollToLatest() {
  requestAnimationFrame(() => {
    elements.conversation.scrollTop = elements.conversation.scrollHeight;
  });
}

function syncWelcome() {
  const hasMessages = elements.messageList.children.length > 0;
  elements.welcome.classList.toggle("hidden", hasMessages);
}

function addMessage(role, content, tools = []) {
  const article = document.createElement("article");
  article.className = `message ${role}`;

  const label = document.createElement("div");
  label.className = "message-role";
  label.textContent = role === "assistant" ? "Lattice" : role;

  const body = document.createElement("div");
  const copy = document.createElement("div");
  copy.className = "message-content";
  copy.textContent = content;
  body.append(copy);

  if (tools.length) {
    const strip = document.createElement("div");
    strip.className = "tool-strip";
    for (const tool of tools) {
      const chip = document.createElement("span");
      chip.className = `tool-chip${tool.is_error ? " error" : ""}`;
      chip.textContent = tool.name;
      chip.title = tool.summary;
      strip.append(chip);
    }
    body.append(strip);
  }

  article.append(label, body);
  elements.messageList.append(article);
  syncWelcome();
  scrollToLatest();
  return article;
}

function addThinkingMessage() {
  const article = document.createElement("article");
  article.className = "message assistant thinking";

  const label = document.createElement("div");
  label.className = "message-role";
  label.textContent = "Lattice";

  const dots = document.createElement("div");
  dots.className = "message-content";
  dots.setAttribute("aria-label", "Agent is thinking");
  for (let index = 0; index < 3; index += 1) {
    const dot = document.createElement("span");
    dot.className = "thinking-dot";
    dots.append(dot);
  }

  article.append(label, dots);
  elements.messageList.append(article);
  syncWelcome();
  scrollToLatest();
  return article;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
    } catch {
      // Keep the credential-safe fallback message.
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

async function submitMessage(message) {
  const normalized = message.trim();
  if (!normalized || state.pending) return;

  addMessage("user", normalized);
  const thinking = addThinkingMessage();
  elements.input.value = "";
  resizeInput();
  setPending(true);

  try {
    const reply = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        session_id: state.sessionId,
        message: normalized,
      }),
    });
    thinking.remove();
    addMessage("assistant", reply.response, reply.tools);
    elements.model.textContent = `MODEL / ${reply.model}`;
    elements.turnMeta.textContent = `${reply.usage.total_tokens} TOKENS / REV ${reply.memory_revision}`;
  } catch (error) {
    thinking.remove();
    showToast(error instanceof Error ? error.message : "Agent request failed.");
  } finally {
    setPending(false);
    elements.input.focus();
    syncWelcome();
  }
}

async function loadHistory() {
  try {
    const session = await api(`/api/sessions/${encodeURIComponent(state.sessionId)}`);
    elements.messageList.replaceChildren();
    for (const message of session.messages) {
      if (message.role === "user" || message.role === "assistant") {
        addMessage(message.role, message.content);
      }
    }
    elements.turnMeta.textContent = `STM / REV ${session.revision}`;
  } catch (error) {
    if (!(error instanceof Error) || !error.message.includes("not found")) {
      showToast(error instanceof Error ? error.message : "Could not load history.");
    }
  } finally {
    syncWelcome();
  }
}

async function newConversation() {
  if (state.pending) return;
  const oldSessionId = state.sessionId;
  setSessionId(makeSessionId());
  elements.messageList.replaceChildren();
  elements.model.textContent = "MODEL / READY";
  elements.turnMeta.textContent = "LOCAL / PRIVATE";
  syncWelcome();
  elements.input.focus();
  try {
    await api(`/api/sessions/${encodeURIComponent(oldSessionId)}`, {
      method: "DELETE",
    });
  } catch (error) {
    showToast(error instanceof Error ? error.message : "Could not clean old session.");
  }
}

async function checkHealth() {
  const title = elements.status.querySelector("strong");
  const detail = elements.status.querySelector("small");
  try {
    const health = await api("/api/health");
    elements.status.classList.toggle("ready", health.ready);
    elements.status.classList.toggle("error", !health.ready);
    title.textContent = health.ready ? "Runtime ready" : "Runtime unavailable";
    detail.textContent = health.ready
      ? `${health.component} / ${Math.round(health.latency_ms)} ms`
      : health.detail ?? health.component;
  } catch {
    elements.status.classList.remove("ready");
    elements.status.classList.add("error");
    title.textContent = "Server unavailable";
    detail.textContent = "Check local process";
  }
}

function resizeInput() {
  elements.input.style.height = "auto";
  elements.input.style.height = `${Math.min(elements.input.scrollHeight, 160)}px`;
}

elements.form.addEventListener("submit", (event) => {
  event.preventDefault();
  void submitMessage(elements.input.value);
});

elements.input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    elements.form.requestSubmit();
  }
});

elements.input.addEventListener("input", resizeInput);
elements.newChat.addEventListener("click", () => void newConversation());
elements.mobileNewChat.addEventListener("click", () => void newConversation());

for (const prompt of document.querySelectorAll("[data-prompt]")) {
  prompt.addEventListener("click", () => {
    const text = prompt.getAttribute("data-prompt") ?? "";
    void submitMessage(text);
  });
}

setSessionId(state.sessionId);
void Promise.all([loadHistory(), checkHealth()]);
window.setInterval(() => void checkHealth(), 30_000);
