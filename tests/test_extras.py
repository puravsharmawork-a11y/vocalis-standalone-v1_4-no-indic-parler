import json
import io

from fastapi.testclient import TestClient
from PIL import Image

from vocalis import pronunciation, translate as tr
from vocalis.engines import get_registry
from vocalis.server import create_app

V = "mock:tone_en-US_f"
EN = "The computer stores data in memory. Programs are written in languages such as Java. " * 3


def test_pronunciation_rules_reach_the_engine(monkeypatch):
    from vocalis import options, pipeline
    from vocalis.documents import text_to_blocks
    spoken = []
    eng = get_registry().engines["mock"]
    orig = eng.synthesize
    monkeypatch.setattr(eng, "synthesize", lambda t, v, sp, hint="", emotion="neutral": (spoken.append(t), orig(t, v, sp, hint, emotion))[1])
    o = options.from_form(dict(voice=V)); o.pronunciation = ["Dr. => Doctor", "ICSE => I C S E"]
    pipeline.run(pipeline.make_spec(text_to_blocks("Dr. Rao teaches ICSE students today."), o, None, False))
    assert any("Doctor Rao" in t and "I C S E" in t for t in spoken)


def test_translation_plan_and_flow(monkeypatch):
    from vocalis import options, pipeline
    from vocalis.documents import text_to_blocks
    monkeypatch.setattr(tr, "available", lambda: True)
    assert tr.plan(EN, "hi-IN", "auto") == "en" and tr.plan("यह हिंदी है", "hi-IN", "auto") is None
    monkeypatch.setattr(tr, "_backend", lambda t, s, g: "हिंदी अनुवाद " + str(len(t)))
    spoken = []
    eng = get_registry().engines["mock"]
    orig = eng.synthesize
    monkeypatch.setattr(eng, "synthesize", lambda t, v, sp, hint="", emotion="neutral": (spoken.append(t), orig(t, v, sp, hint, emotion))[1])
    o = options.from_form(dict(voice="mock:tone_hi-IN_f"))
    out = pipeline.run(pipeline.make_spec(text_to_blocks(EN), o, None, False))
    assert out.translated and spoken and all(t.startswith("हिंदी अनुवाद") for t in spoken)


def test_server_endpoints(monkeypatch):
    c = TestClient(create_app())
    info = c.get("/api/info").json()
    assert info["limits"]["speed"] == [0.75, 1.5] and "flac" in info["formats"] and info["voices"][0]["sample"]
    # preview returns audio directly, no job stored
    r = c.post("/api/preview", data={"voice": V, "text": "Hello there. This is a test.", "pitch": "2"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and len(r.content) > 5000
    assert c.post("/api/preview", data={"voice": V}).status_code == 200            # falls back to the sample sentence
    # pronunciation dictionary
    assert c.put("/api/pronunciation", data={"text": "a => b"}).json()["rules"] == 1
    assert c.get("/api/pronunciation").json()["text"] == "a => b"
    # cover image check
    b = io.BytesIO(); Image.new("RGB", (2400, 2400), "blue").save(b, "JPEG")
    assert c.post("/api/cover", files={"file": ("c.jpg", b.getvalue())}).json()["passed"] is True
    assert c.post("/api/cover", files={"file": ("c.jpg", b"junk")}).status_code == 400
    # untranslatable job is refused politely
    monkeypatch.setattr(tr, "available", lambda: False)
    r = c.post("/api/jobs", data={"voice": "mock:tone_hi-IN_f", "text": EN})
    assert r.status_code == 400 and "translat" in r.json()["detail"].lower()


def test_new_endpoints(monkeypatch):
    c = TestClient(create_app())
    info = c.get("/api/info").json()
    assert "ocr_available" in info and "cloning_available" in info and "happy" in info["emotions"] and len(info["emotions"]) == 11
    # speaker detection and pronunciation scan
    sp = c.post("/api/speakers", data={"text": "Anna: Hello there.\nBen: Hi Anna.\nAnna: Bye."}).json()["speakers"]
    assert {x["name"]: x["lines"] for x in sp} == {"Anna": 2, "Ben": 1}
    sc = c.post("/api/scan", data={"text": "ICSE costs $5 for H2O on 2026-01-02.", "voice": V}).json()["items"]
    assert {"acronym", "currency", "chemical formula", "date"} <= {i["kind"] for i in sc}
    # named dictionaries
    assert c.put("/api/pronunciation", data={"text": "a => b", "name": "Book One"}).json()["name"] == "Book One"
    assert "Book One" in c.get("/api/dictionaries").json()["names"]
    assert c.get("/api/pronunciation", params={"name": "Book One"}).json()["text"] == "a => b"
    assert c.delete("/api/pronunciation", params={"name": "Book One"}).json()["deleted"]
    # cloning is refused politely without the engine / consent
    assert c.post("/api/voices/clone", data={"name": "x", "consent": "1"}, files={"file": ("a.wav", b"x")}).status_code == 400
    assert c.delete("/api/checkpoints").status_code == 200


def test_job_with_dialogue_cover_and_master_through_the_api():
    import time, zipfile
    b = io.BytesIO(); Image.new("RGB", (800, 800), "red").save(b, "JPEG")
    c = TestClient(create_app())
    script = "Chapter 1: One\n\nAnna: Hello there, how are you today?\nBen: I am very well, thank you.\n\nChapter 2: Two\n\nAnna: Goodbye for now, my friend."
    r = c.post("/api/jobs", data={"voice": V, "audiobook": "1", "dialogue": "1", "master": "1", "book_title": "Talk", "book_author": "Me",
                                  "speakers": json.dumps({"Anna": {"voice": V}, "Ben": {"voice": "mock:tone_en-US_m"}})},
               files={"file": ("script.txt", script.encode()), "cover": ("c.jpg", b.getvalue())})
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    for _ in range(300):
        s = c.get(f"/api/jobs/{jid}").json()
        if s["status"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert s["status"] == "done", s
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/jobs/{jid}/audio").content))
    assert any("Master" in n for n in z.namelist()) and "QC_report.html" in z.namelist()
    mp3 = z.read("Chapter 1_ One.mp3")
    assert mp3[:3] == b"ID3" and b"APIC" in mp3[:200000]
