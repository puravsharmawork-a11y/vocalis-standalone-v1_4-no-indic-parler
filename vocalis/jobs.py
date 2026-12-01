"""In-memory job manager. Audio lives in RAM only and is deleted after a short window."""
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import __version__, metadata, pipeline
from .config import get_settings
from .engines import get_registry


@dataclass
class Job:
    id: str
    status: str = "queued"            # queued | processing | done | failed
    progress: int = 0
    stage: str = "Waiting"
    error: str = ""
    output: pipeline.Output | None = None
    created: float = field(default_factory=time.time)
    expires: float = 0.0


class JobManager:
    def __init__(self):
        s = get_settings()
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=s.workers)
        threading.Thread(target=self._reaper, daemon=True).start()

    def submit(self, spec: pipeline.JobSpec, input_type: str, characters: int) -> str:
        job = Job(id=secrets.token_hex(8))
        with self.lock:
            self.jobs[job.id] = job
        self.pool.submit(self._run, job, spec, input_type, characters)
        return job.id

    def _run(self, job: Job, spec: pipeline.JobSpec, input_type: str, characters: int):
        t_start = time.time()
        o = spec.opts
        voice = get_registry().voice(o.voice)
        meta = dict(job_id=job.id, engine=voice.engine, voice=voice.id, language=voice.language, speed=o.speed,
                    input_type=input_type, characters=characters, output_format=o.fmt, profile=o.profile,
                    channels=2 if o.channels == "stereo" else 1, audiobook_mode=spec.audiobook,
                    queue_wait_s=round(t_start - job.created, 2), app_version=__version__)
        try:
            job.status = "processing"

            def prog(p, msg):
                job.progress, job.stage = p, msg

            out = pipeline.run(spec, prog)
            spec.tracks = []   # drop our reference to the content as soon as we are done with it
            job.output, job.progress, job.stage, job.status = out, 100, "Done", "done"
            job.expires = time.time() + get_settings().retention_seconds
            metadata.record(**meta, status="done", parts=out.parts, tracks=out.parts, audio_seconds=out.audio_seconds,
                            run_s=out.run_s, rtf=round(out.run_s / max(out.audio_seconds, 0.1), 3),
                            verifier_passed=out.passed, translated=out.translated, **out.metrics)
        except ValueError as e:
            job.status, job.error = "failed", str(e)
            metadata.record(**meta, status="failed", error_code="invalid_input")
        except Exception:
            job.status, job.error = "failed", "Audio generation failed. Please try again; if it keeps happening, try a different voice."
            metadata.record(**meta, status="failed", error_code="engine_error")
        finally:
            spec.tracks = []

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def clear(self, job_id: str) -> None:
        with self.lock:
            self.jobs.pop(job_id, None)

    def clear_all(self) -> None:
        with self.lock:
            self.jobs.clear()

    def _reaper(self):
        while True:
            time.sleep(15)
            now = time.time()
            with self.lock:
                for jid in [j.id for j in self.jobs.values()
                            if (j.expires and now > j.expires) or now - j.created > 6 * 3600]:
                    self.jobs.pop(jid, None)
