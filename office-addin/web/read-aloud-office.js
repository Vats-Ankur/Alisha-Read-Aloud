// Read Aloud Office web add-in: shared code for the task pane and the ribbon/right-click commands.
// Reads text from Word or Outlook and sends it to the Read Aloud app on this PC (127.0.0.1 only).

/* global Office, Word */

const READ_ALOUD_PORT_KEY = "readAloudPort";
const READ_ALOUD_DEFAULT_PORT = 47821;

function readAloudPort() {
  const saved = Number(globalThis.localStorage?.getItem(READ_ALOUD_PORT_KEY));
  return Number.isInteger(saved) && saved > 1023 ? saved : READ_ALOUD_DEFAULT_PORT;
}

async function readAloudPost(path, body) {
  let response;
  try {
    response = await fetch(`http://127.0.0.1:${readAloudPort()}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (_) {
    throw new Error("Read Aloud is not running on this PC. Start it and try again.");
  }
  if (response.status === 503) throw new Error("Read Aloud is still loading its voice. Try again in a moment.");
  if (!response.ok) throw new Error(`Read Aloud refused the request (HTTP ${response.status}).`);
  return response.json();
}

async function readAloudStatus() {
  const response = await fetch(`http://127.0.0.1:${readAloudPort()}/status`);
  return response.json();
}

function wordText(text) {
  return (text || "").replace(/\r\u0007/g, "\n").replace(/\u0007/g, " ").replace(/\u000b/g, "\n").replace(/\r/g, "\n\n");
}

async function wordSelectionText() {
  return Word.run(async (context) => {
    const selection = context.document.getSelection();
    selection.load("text");
    await context.sync();
    if (selection.text.trim().length > 1) return wordText(selection.text);
    const paragraph = selection.paragraphs.getFirst();     // nothing selected: the paragraph at the cursor
    paragraph.load("text");
    await context.sync();
    return wordText(paragraph.text);
  });
}

async function wordDocumentText() {
  return Word.run(async (context) => {
    const body = context.document.body;
    body.load("text");
    await context.sync();
    return wordText(body.text);
  });
}

function officeAsync(fn) {
  return new Promise((resolve, reject) => fn((result) =>
    result.status === Office.AsyncResultStatus.Succeeded ? resolve(result.value) : reject(result.error)));
}

async function mailItemText() {
  const item = Office.context.mailbox.item;
  let subject = "";
  if (typeof item.subject === "string") subject = item.subject;                  // reading a message
  else if (item.subject?.getAsync) subject = await officeAsync((cb) => item.subject.getAsync(cb));
  if (item.getSelectedDataAsync) {                                              // composing: prefer the selection
    try {
      const selected = await officeAsync((cb) => item.getSelectedDataAsync(Office.CoercionType.Text, cb));
      if (selected?.data?.trim()) return selected.data;
    } catch (_) { /* no selection */ }
  }
  const body = await officeAsync((cb) => item.body.getAsync(Office.CoercionType.Text, cb));
  return subject ? `${subject}.\n\n${body}` : body;
}

function mailNotify(message) {
  const item = Office.context.mailbox?.item;
  item?.notificationMessages?.replaceAsync("read_aloud", {
    type: Office.MailboxEnums.ItemNotificationMessageType.InformationalMessage,
    message: message.slice(0, 150),
    icon: "Icon.16",
    persistent: false,
  });
}

async function readAloudText(getText, source) {
  const text = await getText();
  if (!text.trim()) throw new Error("There is no text to read.");
  await readAloudPost("/speak", { text, source });
}
