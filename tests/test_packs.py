"""Voice packs: catalogue, states, progress, cancel, disk space, friendly errors. No real download happens:
the downloader is replaced by small fakes."""
import threading
import time

import pytest

from vocalis import packs


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    monkeypatch.setattr(packs, "is_available", lambda p: True)       # pretend the program parts are in this build
    packs._argos_cache.clear()
    return tmp_path / "hub"


def _files(repo_id, names=("config.json", "model.safetensors")):
    d = packs.repo_dir(repo_id) / "snapshots" / "abc"
    d.mkdir(parents=True, exist_ok=True)
    for n in names:
        (d / n).write_text("x")


def _fake(sizes=None, on_bytes=None):
    """list_files + snapshot fakes. The snapshot reports 100 bytes through the progress class like huggingface_hub does."""
    sizes = sizes or {}
    calls = []

    def list_files(repo):
        return [("config.json", sizes.get(repo, 40)), ("model.safetensors", sizes.get(repo, 60)), ("notes.txt", 5)]

    def snapshot(repo, allow, cls):
        calls.append((repo, tuple(allow)))
        bar = cls(total=100, unit="B", initial=0, name="x")
        for _ in range(4):
            bar.update(25)
            if on_bytes:
                on_bytes()
        _files(repo)

    return list_files, snapshot, calls


def test_catalogue_has_voice_and_per_language_translation_packs():
    c = packs.catalog()
    assert {"kokoro", "svara", "indictrans2", "translate-hi", "translate-bn", "translate-fr"} <= set(c)
    assert [l for l in c["translate-hi"].languages] == ["hi"]
    assert "ta" in c["svara"].languages and "ta" in c["indictrans2"].languages
    assert all(p.size_label for p in c.values())


def test_download_marks_installed_and_counts_bytes(cache):
    lf, snap, calls = _fake()
    m = packs.Manager(list_files=lf, snapshot=snap, background=False)
    assert m.describe(packs.get_pack("kokoro"))["state"] == "missing"
    m.start("kokoro")
    d = m.describe(packs.get_pack("kokoro"))
    assert d["state"] == "installed" and d["removable"]
    job = m._jobs["kokoro"]
    assert job.state == "done" and job.done == 100 and job.total == 105
    assert not packs._flag("kokoro").exists()
    assert calls == [("hexgrad/Kokoro-82M", ())]


def test_partial_flag_means_not_installed(cache):
    _files("hexgrad/Kokoro-82M")
    assert packs.is_installed(packs.get_pack("kokoro"))
    packs._flag("kokoro").parent.mkdir(parents=True, exist_ok=True)
    packs._flag("kokoro").write_text("1")
    assert not packs.is_installed(packs.get_pack("kokoro"))


def test_incomplete_blob_means_not_installed(cache):
    _files("hexgrad/Kokoro-82M")
    blobs = packs.repo_dir("hexgrad/Kokoro-82M") / "blobs"
    blobs.mkdir(parents=True)
    (blobs / "abc.incomplete").write_text("x")
    assert not packs.is_installed(packs.get_pack("kokoro"))


def test_local_model_folder_counts_as_present(tmp_path):
    assert packs._repo_present(str(tmp_path))


def test_already_installed_and_busy_are_refused(cache):
    _files("hexgrad/Kokoro-82M")
    m = packs.Manager(list_files=lambda r: [], snapshot=lambda *a: None, background=False)
    with pytest.raises(packs.PackError, match="already downloaded"):
        m.start("kokoro")
    with pytest.raises(packs.PackError) as e:
        m.start("nope")
    assert e.value.status == 404


def test_one_download_at_a_time_and_cancel_keeps_it_resumable(cache):
    gate = threading.Event()
    lf, snap, _ = _fake(on_bytes=lambda: gate.wait(5))
    m = packs.Manager(list_files=lf, snapshot=snap)
    m.start("kokoro")
    for _ in range(100):                                   # wait until the worker is inside the download
        if m._jobs["kokoro"].done:
            break
        time.sleep(0.02)
    with pytest.raises(packs.PackError, match="Another download") as e:
        m.start("svara")
    assert e.value.status == 409
    m.cancel("kokoro")
    gate.set()
    for _ in range(200):
        if m._jobs["kokoro"].state != "downloading":
            break
        time.sleep(0.02)
    assert m._jobs["kokoro"].state == "cancelled"
    assert packs._flag("kokoro").exists() and not packs.is_installed(packs.get_pack("kokoro"))
    assert "continue" in m.describe(packs.get_pack("kokoro"))["message"].lower()


def test_not_enough_disk_space_is_explained(cache, monkeypatch):
    monkeypatch.setattr(packs, "free_bytes", lambda: 10)
    lf, snap, calls = _fake()
    m = packs.Manager(list_files=lf, snapshot=snap, background=False)
    m.start("kokoro")
    d = m.describe(packs.get_pack("kokoro"))
    assert d["state"] == "error" and "free disk space" in d["message"] and calls == []


@pytest.mark.parametrize("exc,word", [
    (OSError("Cannot access gated repo ... 401 Client Error"), "login"),
    (ConnectionError("Max retries exceeded with url"), "internet"),
    (OSError(28, "No space left on device"), "disk space"),
    (RuntimeError("404 Client Error: Repository Not Found"), "not found"),
])
def test_friendly_errors(cache, exc, word):
    def boom(repo):
        raise exc
    m = packs.Manager(list_files=boom, snapshot=lambda *a: None, background=False)
    m.start("kokoro")
    d = m.describe(packs.get_pack("kokoro"))
    assert d["state"] == "error" and word in d["message"].lower()
    assert "Traceback" not in d["message"]


def test_a_number_inside_text_is_not_mistaken_for_an_http_code():
    assert "login" not in packs.friendly(RuntimeError("wrote 14012 bytes")).lower()


def test_translation_pack_uses_argos_and_is_indeterminate(cache, monkeypatch):
    seen = []
    installed = {"hi": False}

    def fake_argos(code):
        seen.append(code)
        installed[code] = True

    monkeypatch.setattr(packs, "_argos_has_uncached", lambda code: installed.get(code, False))
    m = packs.Manager(argos=fake_argos, background=False)
    assert m.describe(packs.get_pack("translate-hi"))["state"] == "missing"
    m.start("translate-hi")
    assert seen == ["hi"]
    d = m.describe(packs.get_pack("translate-hi"))
    assert d["state"] == "installed" and not d["removable"]
    assert m._jobs["translate-hi"].indeterminate


def test_remove_deletes_only_that_pack(cache):
    _files("hexgrad/Kokoro-82M")
    _files("kenpath/svara-tts-v1")
    m = packs.Manager(background=False)
    m.remove("kokoro")
    assert not packs.repo_dir("hexgrad/Kokoro-82M").exists()
    assert packs.repo_dir("kenpath/svara-tts-v1").exists()
    with pytest.raises(packs.PackError):
        m.remove("translate-hi")


def test_engine_pack_missing(cache):
    assert packs.engine_pack_missing("mock") is None and packs.engine_pack_missing("espeak") is None
    assert packs.engine_pack_missing("kokoro") == "kokoro"
    _files("hexgrad/Kokoro-82M")
    assert packs.engine_pack_missing("kokoro") is None


def test_unavailable_pack_says_so_and_cannot_start(cache, monkeypatch):
    monkeypatch.setattr(packs, "is_available", lambda p: False)
    m = packs.Manager(background=False)
    d = m.describe(packs.get_pack("svara"))
    assert d["state"] == "unavailable" and d["hint"]
    with pytest.raises(packs.PackError):
        m.start("svara")


def test_overview_lists_languages_for_the_filter(cache):
    o = packs.Manager(background=False).overview()
    codes = {l["code"] for l in o["languages"]}
    assert {"hi", "ta", "en"} <= codes and o["busy"] is None and "free_gb" in o


# ---- through the web server (needs fastapi, which the real test setup has) ----
def test_endpoints_and_voice_guard(cache, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from vocalis.server import create_app

    lf, snap, _ = _fake()
    monkeypatch.setattr(packs, "_manager", packs.Manager(list_files=lf, snapshot=snap, background=False))
    c = TestClient(create_app())
    r = c.get("/api/packs").json()
    assert any(p["id"] == "translate-hi" for p in r["packs"])
    assert c.post("/api/packs/nope/download").status_code == 404
    assert c.post("/api/packs/kokoro/download").status_code == 200
    assert c.post("/api/packs/kokoro/download").status_code == 409            # already downloaded
    assert c.delete("/api/packs/kokoro").status_code == 200
    assert all("needs_pack" in v for v in c.get("/api/info").json()["voices"])
    # a normal (mock) voice is never blocked by the pack guard
    r = c.post("/api/preview", data={"voice": "mock:tone_en-US_f", "text": "Hello there.", "translate": "off"})
    assert r.status_code == 200
