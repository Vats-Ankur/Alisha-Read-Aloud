// Ribbon and right-click commands. Each must call event.completed() when done.

/* global Office, alishaRead, wordSelectionText, mailItemText, mailNotify */

async function readSelection(event) {
  try {
    await alishaRead(wordSelectionText, "word-web");
  } catch (error) {
    console.warn("Alisha:", error.message);
  } finally {
    event.completed();
  }
}

async function readItem(event) {
  try {
    await alishaRead(mailItemText, "outlook-web");
    mailNotify("Alisha is reading this message.");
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
