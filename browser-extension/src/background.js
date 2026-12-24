// Read Aloud browser extension: adds "Read Aloud" to the right-click menu
// and sends the selected text to the Read Aloud app running on this PC (127.0.0.1 only).

const api = globalThis.browser ?? globalThis.chrome;
const DEFAULT_PORT = 47821;

async function bridgeUrl(path) {
  const { port } = await api.storage.local.get({ port: DEFAULT_PORT });
  return `http://127.0.0.1:${port}${path}`;
}

async function post(path, body) {
  const response = await fetch(await bridgeUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.status === 503) throw new Error("Read Aloud is still loading its voice. Try again in a moment.");
  if (!response.ok) throw new Error(`Read Aloud refused the request (HTTP ${response.status}).`);
  return response.json();
}

// Runs inside the web page: a message in the corner that closes by itself.
function pageMessage(text) {
  const id = "read-aloud-extension-message";
  document.getElementById(id)?.remove();
  const host = document.createElement("div");
  host.id = id;
  host.style.cssText = "all:initial;position:fixed;top:16px;right:16px;z-index:2147483647";
  const box = document.createElement("div");
  box.setAttribute("role", "alert");
  box.style.cssText = "box-sizing:border-box;width:320px;max-width:calc(100vw - 32px);padding:12px 14px;" +
    "border-left:5px solid #ff8fb1;border-radius:10px;background:#1f1d2b;color:#fff;" +
    "box-shadow:0 6px 24px rgba(0,0,0,.4);font:14px/1.45 'Segoe UI',system-ui,sans-serif;cursor:pointer";
  const title = document.createElement("div");
  title.textContent = "Read Aloud";
  title.style.cssText = "font-weight:700;margin-bottom:2px";
  const body = document.createElement("div");
  body.textContent = text;
  box.append(title, body);
  box.title = "Click to close";
  box.addEventListener("click", () => host.remove());
  host.attachShadow({ mode: "closed" }).append(box);   // the page's own styles can't change it
  document.documentElement.append(host);
  setTimeout(() => host.remove(), 10000);
}

async function showProblem(tabId, message) {
  try {
    await api.scripting.executeScript({ target: { tabId }, func: pageMessage, args: [message] });
  } catch (_) {
    // PDF viewers and browser pages do not allow scripts: use a small window instead.
    const url = api.runtime.getURL(`popup.html?message=${encodeURIComponent(message)}`);
    await api.windows.create({ url, type: "popup", width: 320, height: 380 }).catch(() => {});
  }
  await api.action.setBadgeBackgroundColor({ color: "#d93025" });
  await api.action.setBadgeText({ text: "!", tabId });
  await api.action.setTitle({ title: `Read Aloud: ${message}`, tabId });
}

async function clearProblem(tabId) {
  await api.action.setBadgeText({ text: "", tabId });
  await api.action.setTitle({ title: "Read Aloud", tabId });
}

// Selected text with its line breaks kept (info.selectionText flattens paragraphs).
async function selectedText(tab, info) {
  try {
    const [result] = await api.scripting.executeScript({
      target: { tabId: tab.id, frameIds: [info.frameId ?? 0] },
      func: () => String(globalThis.getSelection?.() ?? ""),
    });
    if (result?.result?.trim()) return result.result;
  } catch (_) {
    // Built-in PDF viewers and browser pages do not allow scripts: use the menu's copy instead.
  }
  return info.selectionText ?? "";
}

async function pageText(tab) {
  const [result] = await api.scripting.executeScript({
    target: { tabId: tab.id },
    func: () => {
      const main = document.querySelector("article, main, [role=main]") ?? document.body;
      return main.innerText;
    },
  });
  return result?.result ?? "";
}

async function speak(tab, text, source) {
  if (!text.trim()) {
    await showProblem(tab?.id, "There is no text to read.");
    return;
  }
  try {
    await post("/speak", { text, source });
    await clearProblem(tab?.id);
  } catch (error) {
    const message = error instanceof TypeError
      ? "The Read Aloud app is not running. Start it on this PC, then try again."
      : error.message;
    await showProblem(tab?.id, message);
  }
}

function createMenus() {
  api.contextMenus.removeAll(() => {
    api.contextMenus.create({ id: "read-aloud-selection", title: "Read Aloud", contexts: ["selection"] });
    api.contextMenus.create({ id: "read-aloud-page", title: "Read Aloud: read this page", contexts: ["page"] });
    api.contextMenus.create({ id: "read-aloud-stop", title: "Read Aloud: stop reading", contexts: ["page", "selection"] });
  });
}

api.runtime.onInstalled.addListener(createMenus);
api.runtime.onStartup?.addListener(createMenus);

api.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === "read-aloud-selection") {
    await speak(tab, await selectedText(tab, info), "browser");
  } else if (info.menuItemId === "read-aloud-page") {
    try {
      await speak(tab, await pageText(tab), "browser-page");
    } catch (_) {
      await showProblem(tab?.id, "This page cannot be read by extensions.");
    }
  } else if (info.menuItemId === "read-aloud-stop") {
    post("/control", { action: "stop" }).catch(() => {});
  }
});

// Messages from the toolbar popup.
api.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    try {
      if (message.type === "status") {
        const response = await fetch(await bridgeUrl("/status"));
        sendResponse({ ok: true, status: await response.json() });
      } else if (message.type === "control") {
        await post("/control", { action: message.action });
        sendResponse({ ok: true });
      }
    } catch (error) {
      sendResponse({ ok: false, error: String(error.message ?? error) });
    }
  })();
  return true; // keep the channel open for the async reply
});
