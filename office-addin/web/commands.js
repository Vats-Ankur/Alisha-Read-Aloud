// Ribbon and right-click commands. Each must call event.completed() when done.

/* global Office, readAloudText, wordSelectionText, mailItemText, mailNotify */

async function readSelection(event) {
  try {
    await readAloudText(wordSelectionText, "word-web");
  } catch (error) {
    console.warn("Read Aloud:", error.message);
  } finally {
    event.completed();
  }
}

async function readItem(event) {
  try {
    await readAloudText(mailItemText, "outlook-web");
    mailNotify("Read Aloud is reading this message.");
  } catch (error) {
    mailNotify(error.message);
  } finally {
    event.completed();
  }
}

Office.onReady(() => {
  if (Office.actions?.associate) {
    Office.actions.associate("readSelection", readSelection);
    Office.actions.associate("readItem", readItem);
  }
});

// Older Office versions look the functions up by name on the page.
globalThis.readSelection = readSelection;
globalThis.readItem = readItem;
