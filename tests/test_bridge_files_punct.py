import json
import time
import urllib.error
import urllib.request
import zipfile

import pytest

from read_aloud import bridge, files, smart_punct


# --- bridge ---------------------------------------------------------------------
@pytest.fixture()
def server():
    calls = {"speak": [], "control": []}
    state = {"value": "idle"}
    handlers = bridge.Handlers(
        speak=lambda text, source: calls["speak"].append((text, source)),
        control=lambda action: calls["control"].append(action),
        state=lambda: state["value"],
    )
    srv = bridge.BridgeServer(handlers, port=47899, office_origins=("https://example.github.io",))
    srv.start()
    time.sleep(0.1)
    yield calls, state
    srv.stop()


def post(path, body, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:47899{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=3) as resp:
        return resp.status, json.load(resp)


def test_status(server):
    with urllib.request.urlopen("http://127.0.0.1:47899/status", timeout=3) as resp:
        assert json.load(resp)["app"] == "read_aloud"


def test_speak_from_local_program_and_extension(server):
    calls, _ = server
    assert post("/speak", {"text": "Hello there.", "source": "test"})[0] == 200
    assert post("/speak", {"text": "From Chrome."}, {"Origin": "chrome-extension://abcdef"})[0] == 200
    assert post("/speak", {"text": "From Office."}, {"Origin": "https://example.github.io"})[0] == 200
    assert [t for t, _ in calls["speak"]] == ["Hello there.", "From Chrome.", "From Office."]


def test_web_page_origin_is_refused(server):
    calls, _ = server
    with pytest.raises(urllib.error.HTTPError) as err:
        post("/speak", {"text": "evil"}, {"Origin": "https://evil.example"})
    assert err.value.code == 403 and not calls["speak"]


def test_dns_rebinding_host_is_refused(server):
    with pytest.raises(urllib.error.HTTPError) as err:
        post("/speak", {"text": "x"}, {"Host": "evil.example:47899"})
    assert err.value.code == 403


def test_loading_returns_503_and_control_works(server):
    calls, state = server
    state["value"] = "loading"
    with pytest.raises(urllib.error.HTTPError) as err:
        post("/speak", {"text": "too early"})
    assert err.value.code == 503
    assert post("/control", {"action": "stop"})[0] == 200
    assert calls["control"] == ["stop"]


def test_bad_requests(server):
    for body in ({"text": ""}, {"nope": 1}):
        with pytest.raises(urllib.error.HTTPError) as err:
            post("/speak", body)
        assert err.value.code == 400
    with pytest.raises(urllib.error.HTTPError):
        post("/control", {"action": "format-disk"})


# --- files ----------------------------------------------------------------------
def test_extract_txt_encodings(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("Héllo wörld.", encoding="utf-16")
    assert files.extract_text(p) == "Héllo wörld."
    p.write_bytes("Café.".encode("cp1252"))
    assert files.extract_text(p) == "Café."


def test_extract_docx(tmp_path):
    p = tmp_path / "a.docx"
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    xml = (f'<w:document {ns}><w:body><w:p><w:r><w:t>First </w:t></w:r><w:r><w:t>paragraph.</w:t></w:r></w:p>'
           '<w:p></w:p><w:p><w:r><w:t>Second</w:t><w:tab/><w:t>one.</w:t></w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", xml)
    assert files.extract_text(p) == "First paragraph.\n\nSecond one."


def test_unsupported_file(tmp_path):
    with pytest.raises(ValueError):
        files.extract_text(tmp_path / "a.exe")


# --- smart punctuation (no Ollama needed) -----------------------------------------
def test_needs_punctuation():
    assert smart_punct.needs_punctuation("hi team the deployment failed last night we need to check the logs before ten")
    assert not smart_punct.needs_punctuation("Hi team. The deployment failed. We need to check the logs.")
    assert not smart_punct.needs_punctuation("short text")


def test_pick_model():
    models = [{"name": "nomic-embed-text:latest", "size": 1}, {"name": "hermes-fast:latest", "size": 2},
              {"name": "qwen3.5:9b-q4_K_M", "size": 7e9}, {"name": "gemma4:12b", "size": 8e9},
              {"name": "qwen3.6:latest", "size": 23e9}]
    assert smart_punct.pick_model(models) == "qwen3.5:9b-q4_K_M"
    assert smart_punct.pick_model(models + [{"name": "qwen2.5:3b", "size": 2e9}]) == "qwen2.5:3b"
    assert smart_punct.pick_model(models, "gemma4:12b") == "gemma4:12b"
    assert smart_punct.pick_model(models, "missing:1b") is None
    assert smart_punct.pick_model([]) is None


def test_punctuate_rejects_changed_words(monkeypatch):
    monkeypatch.setattr(smart_punct, "_ask", lambda *a: "Hello, team. We shipped it!")
    assert smart_punct.punctuate("hello team we shipped it", "x", "m") == "Hello, team. We shipped it!"
    monkeypatch.setattr(smart_punct, "_ask", lambda *a: "Hello, team. We totally shipped it!")
    assert smart_punct.punctuate("hello team we shipped it", "x", "m") == "hello team we shipped it"
