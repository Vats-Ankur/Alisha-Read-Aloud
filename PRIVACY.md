# Privacy policy

Alisha Read Aloud reads text aloud on your own PC. It has no account, no analytics and no telemetry,
and it never sends the text you read to anyone.

## Network connections

Alisha connects to the internet only when you ask it to:

| When | Where | What is sent |
|---|---|---|
| You agree to download the voice model (first start, or *Settings*) | `huggingface.co` (the Kokoro-82M model files) | An ordinary file download request. No text, no personal data. |
| You click *Download* for the smart-punctuation model | Your local Ollama program, which downloads the model from `ollama.com` | Ollama's own download request. No text. |

Everything else stays on your PC:

- The local bridge used by the browser extension and Office add-ins listens only on `127.0.0.1`
  and is not reachable from other computers.
- Smart punctuation talks only to Ollama on your own PC (`127.0.0.1:11434`).
- Logs stay on your PC and record text lengths, never the text itself.

## Removing Alisha

Uninstall it from *Settings > Apps > Installed apps*. The uninstaller removes the File Explorer menu
entry and the Word/Outlook add-in registration as well.

Questions: open an issue at https://github.com/Vats-Ankur/Alisha-Read-Aloud/issues.
