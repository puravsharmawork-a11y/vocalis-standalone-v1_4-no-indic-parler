import json
import os
import time
import zipfile
import io
from pathlib import Path

from fastapi.testclient import TestClient

from vocalis.server import create_app

SECRET = "TOPSECRETSENTENCE about my private matter. " * 3
V = "mock:tone_en-US_f"


def _wait(c, jid):
    for _ in range(200):
        s = c.get(f"/api/jobs/{jid}").json()
        if s["status"] in ("done", "failed"):
            return s
        time.sleep(0.1)
    raise AssertionError("timeout")


def test_full_flow_and_no_content_stored():
    home = Path(os.environ["VOCALIS_HOME_DIR"])
    c = TestClient(create_app())
    assert c.get("/").status_code == 200
    r = c.post("/api/jobs", data={"voice": V, "text": SECRET, "format": "mp3"})
    jid = r.json()["job_id"]
    s = _wait(c, jid)
    assert s["status"] == "done" and s["passed"]
    audio = c.get(f"/api/jobs/{jid}/audio?download=1")
    assert audio.status_code == 200 and audio.headers["content-disposition"].startswith("attachment")
    log = (home / "metadata.jsonl").read_text(encoding="utf-8")
    row = json.loads(log.strip().splitlines()[-1])
    assert row["characters"] > 0 and row["status"] == "done" and "TOPSECRET" not in log
    allowed = {"job_id", "timestamp", "status", "error_code", "engine", "voice", "language", "speed", "input_type", "characters",
               "output_format", "profile", "parts", "audio_seconds", "queue_wait_s", "run_s", "rtf", "lufs", "rms_db",
               "true_peak_db", "verifier_passed", "translated", "tracks", "audiobook_mode", "channels", "app_version"}
    assert set(row) <= allowed
    c.delete(f"/api/jobs/{jid}")
    assert c.get(f"/api/jobs/{jid}").status_code == 404
    assert {p.name for p in home.glob("*")} <= {"metadata.jsonl", "pronunciation.txt"}


def test_audiobook_job_never_logs_titles_or_filenames():
    home = Path(os.environ["VOCALIS_HOME_DIR"])
    c = TestClient(create_app())
    text = "Chapter 1: Secret Plan\n\nTOPSECRETSENTENCE is here.\n\nChapter 2: Another\n\nMore text here."
    r = c.post("/api/jobs", data={"voice": V, "audiobook": "1", "book_title": "Hidden Title", "book_author": "Jane"},
               files={"file": ("Priya_Sharma_book.txt", text.encode())})
    s = _wait(c, r.json()["job_id"])
    assert s["status"] == "done" and len(s["files"]) >= 4
    log = (home / "metadata.jsonl").read_text(encoding="utf-8")
    assert not any(w in log for w in ("Priya", "TOPSECRET", "Hidden Title", "Secret Plan", "Jane"))
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/jobs/{r.json()['job_id']}/audio").content))
    assert "Chapter 1_ Secret Plan.mp3" in z.namelist()


def test_errors_are_friendly_and_foreign_hosts_blocked():
    c = TestClient(create_app())
    assert c.post("/api/jobs", data={"voice": V, "text": ""}).status_code == 400
    assert c.post("/api/jobs", data={"voice": "nope", "text": "hi"}).status_code == 400
    assert c.post("/api/jobs", data={"voice": V, "text": "hi", "format": "exe"}).status_code == 400
    assert c.post("/api/jobs", data={"voice": V}, files={"file": ("a.exe", b"x")}).status_code == 400
    assert c.get("/api/info", headers={"host": "evil.example.com"}).status_code == 403
    assert c.post("/api/detect", data={"text": "x"}, headers={"origin": "https://evil.example.com"}).status_code == 403


def test_verify_endpoint():
    c = TestClient(create_app())
    r = c.post("/api/jobs", data={"voice": V, "text": SECRET, "format": "wav"})
    _wait(c, r.json()["job_id"])
    wav = c.get(f"/api/jobs/{r.json()['job_id']}/audio").content
    v = c.post("/api/verify", files={"file": ("x.wav", wav)})
    assert v.status_code == 200 and v.json()["passed"]
    assert c.post("/api/verify", files={"file": ("x.wav", b"junk")}).status_code == 400
