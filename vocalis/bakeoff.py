"""Bake-off: the same sentences, every installed voice for one language, blind-labelled, with a score sheet for native listeners.

    python -m vocalis bakeoff --lang hi-IN --out bakeoff_hindi

Opens nothing and uploads nothing. It writes WAV files and one index.html (open it in a browser). Listeners rate each sample 1-5 for
naturalness, emotion and pronunciation; "Show results" averages the scores per voice (the engine names stay hidden until then)."""
import html
import json
import random
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from . import normalize
from .engines import get_registry
from .engines.registry import SAMPLES

TEXTS = {   # label -> (emotion, text)
    "hi": {"calm": ("calm", "सुबह की हल्की धूप खिड़की से भीतर आ रही थी, और पूरा घर शांत था।"),
           "happy": ("happy", "आज मेरे बेटे का परिणाम आया है, और वह पूरे विद्यालय में प्रथम आया है!"),
           "sad": ("sad", "उसने चुपचाप पुरानी तस्वीर को देखा, और आँखों में आँसू भर आए।"),
           "angry": ("angry", "तुमने मुझसे झूठ क्यों बोला? मैं तुम पर इतना भरोसा करता था!"),
           "story": ("storytelling", "बहुत समय पहले की बात है, एक घने जंगल के किनारे एक छोटा सा गाँव बसा हुआ था।"),
           "numbers": ("neutral", "कुल 1,250 रुपये जमा हुए, और 12 मार्च को 3.5% अतिरिक्त छूट मिलेगी।")},
    "en": {"calm": ("calm", "The morning light slipped quietly through the window, and the whole house was still."),
           "happy": ("happy", "I just heard the news, and we got it, we actually got it!"),
           "sad": ("sad", "She looked at the old photograph for a long time, and her eyes slowly filled with tears."),
           "angry": ("angry", "You lied to me! After everything I did for you, how could you?"),
           "story": ("storytelling", "Long ago, at the edge of a deep forest, there lived a small village of woodcutters."),
           "numbers": ("neutral", "We collected 1,250 dollars, and on 12 March there will be a 3.5% extra discount.")},
}


def pick_voices(reg, language: str, per_engine: int = 2):
    pool = [v for v in reg.voices.values() if v.language == language and not v.cloud and (v.engine != "mock" or set(reg.engines) == {"mock"})]
    out, seen = [], {}
    for v in pool:
        n = seen.setdefault(v.engine, [])
        genders = {x.gender for x in n}
        if len(n) < per_engine and v.gender not in genders:
            n.append(v)
            out.append(v)
    return out


def _peak_normalise(x: np.ndarray, dbfs: float = -3.0) -> np.ndarray:
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    return x if peak < 1e-6 else (x * (10 ** (dbfs / 20) / peak)).astype("float32")


def run(language: str, out_dir: str, per_engine: int = 2, log=print) -> Path:
    reg = get_registry()
    voices = pick_voices(reg, language, per_engine)
    if not voices:
        raise ValueError(f"No installed voice speaks {language}. See: python -m vocalis voices")
    base = language.split("-")[0]
    texts = TEXTS.get(base) or {k: (e, SAMPLES.get(base) or SAMPLES["en"]) for k, (e, _) in TEXTS["en"].items()}
    out = Path(out_dir)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    items = []
    for v in voices:
        eng = reg.engine_for(v)
        for label, (emotion, text) in texts.items():
            spoken = normalize.normalize(text, language)
            try:
                with reg.lock:
                    audio, sr = eng.synthesize(spoken, v, 1.0, "", emotion)
            except Exception as e:                                   # one failing sample must not stop the run
                log(f"  FAILED {v.key} / {label}: {e}")
                items.append({"voice": v.key, "engine": v.engine, "label": label, "emotion": emotion, "text": text, "file": None})
                continue
            fn = f"{re.sub(r'[^A-Za-z0-9_-]', '_', v.key)}_{label}.wav"
            sf.write(out / "audio" / fn, _peak_normalise(np.asarray(audio, dtype="float32")), sr, subtype="PCM_16")
            items.append({"voice": v.key, "engine": v.engine, "label": label, "emotion": emotion, "text": text, "file": fn})
            log(f"  done {v.key} / {label}")
    ok = [i for i in items if i["file"]]
    random.Random(7).shuffle(ok)
    for n, it in enumerate(ok, 1):                                   # blind: files are renamed to the sample id too
        it["id"] = f"S{n:02d}"
        new = f"{it['id']}.wav"
        (out / "audio" / it["file"]).replace(out / "audio" / new)
        it["file"] = new
    (out / "KEY.json").write_text(json.dumps(ok, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "index.html").write_text(_page(language, ok, [i for i in items if not i["file"]]), encoding="utf-8")
    return out / "index.html"


def _page(language: str, items: list[dict], failed: list[dict]) -> str:
    e = html.escape
    rows = "".join(
        f"<tr data-id='{it['id']}'><td><b>{it['id']}</b><br><small>{e(it['label'])}</small></td><td>{e(it['text'])}<br>"
        f"<audio controls preload='none' src='audio/{e(it['file'])}'></audio></td>"
        + "".join(f"<td><select data-k='{k}'><option value=''>-</option>{''.join(f'<option>{n}</option>' for n in range(1, 6))}</select></td>"
                  for k in ("nat", "emo", "pro")) + "</tr>" for it in items)
    key = json.dumps({it["id"]: {"voice": it["voice"], "engine": it["engine"]} for it in items})
    miss = "".join(f"<li>{e(i['voice'])} / {e(i['label'])}</li>" for i in failed)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Vocalis bake-off {e(language)}</title><style>
body{{font:15px system-ui,sans-serif;margin:24px;color:#1d1d1b}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ddd;padding:8px;vertical-align:top}}
th{{background:#f3f2ee}}button{{padding:8px 14px;margin:8px 6px 8px 0}}pre{{background:#f6f6f2;padding:12px}}</style></head><body>
<h1>Voice bake-off: {e(language)}</h1>
<p>Listen to every sample (engine names are hidden) and score 1 to 5: <b>nat</b> = sounds like a real person, <b>emo</b> = the feeling fits the sentence,
<b>pro</b> = pronunciation is correct. Native speakers only, please. Nothing is uploaded: scores stay on this page.</p>
<table><tr><th>Sample</th><th>Text and audio</th><th>nat</th><th>emo</th><th>pro</th></tr>{rows}</table>
<button onclick="show()">Show results</button><pre id="out"></pre>{'<p>Failed samples:</p><ul>' + miss + '</ul>' if miss else ''}
<script>const KEY={key};
function show(){{const t={{}};document.querySelectorAll('tr[data-id]').forEach(tr=>{{const k=KEY[tr.dataset.id];const s=t[k.voice]=t[k.voice]||{{nat:[],emo:[],pro:[]}};
tr.querySelectorAll('select').forEach(x=>{{if(x.value)s[x.dataset.k].push(+x.value)}})}});
const avg=a=>a.length?(a.reduce((p,c)=>p+c,0)/a.length).toFixed(2):'n/a';
document.getElementById('out').textContent=Object.entries(t).map(([v,s])=>v+'   nat '+avg(s.nat)+'   emo '+avg(s.emo)+'   pro '+avg(s.pro)).join('\\n')||'No scores yet.'}}</script></body></html>"""
