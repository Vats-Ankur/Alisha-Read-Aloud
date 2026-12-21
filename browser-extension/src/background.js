// ALISHA Read-a-Loud browser extension: adds "ALISHA Read-a-Loud" to the right-click menu
// and sends the selected text to the Alisha app running on this PC (127.0.0.1 only).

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
  if (response.status === 503) throw new Error("Alisha is still loading its voice. Try again in a moment.");
  if (!response.ok) throw new Error(`Alisha refused the request (HTTP ${response.status}).`);
  return response.json();
}

async function showProblem(tabId, message) {
  await api.action.setBadgeBackgroundColor({ color: "#d93025" });
  await api.action.setBadgeText({ text: "!", tabId });
  await api.action.setTitle({ title: `ALISHA Read-a-Loud: ${message}`, tabId });
}

async function clearProblem(tabId) {
  await api.action.setBadgeText({ text: "", tabId });
  await api.action.setTitle({ title: "ALISHA Read-a-Loud", tabId });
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
      ? "Alisha is not running. Start ALISHA Read-a-Loud and try again."
      : error.message;
    await showProblem(tab?.id, message);
  }
}

function createMenus() {
  api.contextMenus.removeAll(() => {
    api.contextMenus.create({ id: "alisha-selection", title: "ALISHA Read-a-Loud", contexts: ["selection"] });
    api.contextMenus.create({ id: "alisha-page", title: "Alisha: read this page", contexts: ["page"] });
    api.contextMenus.create({ id: "alisha-stop", title: "Alisha: stop reading", contexts: ["page", "selection"] });
  });
}

api.runtime.onInstalled.addListener(createMenus);
api.runtime.onStartup?.addListener(createMenus);

api.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === "alisha-selection") {
    await speak(tab, await selectedText(tab, info), "browser");
  } else if (info.menuItemId === "alisha-page") {
    try {
      await speak(tab, await pageText(tab), "browser-page");
    } catch (_) {
      await showProblem(tab?.id, "This page cannot be read by extensions.");
    }
  } else if (info.menuItemId === "alisha-stop") {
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
