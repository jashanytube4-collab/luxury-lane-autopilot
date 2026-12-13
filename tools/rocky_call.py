"""Rocky Call: talk to Rocky like a phone call, hands-free, from the owner's phone.

    .venv\\Scripts\\pythonw.exe -m tools.rocky_call        (started hidden at sign-in)

The phone opens https://<this laptop>.<tailnet>.ts.net (Tailscale Serve: only the owner's own Tailscale devices can
reach it; nothing is open to the internet). The page listens with the phone's own speech recognition (Hindi/English),
sends each sentence here, and plays Rocky's answer sentence by sentence as soon as it is ready, then listens again.

Brain: one continuing Claude Code conversation (stream-json) with rocky/ROCKY.md + call rules, so there is no
start-up wait on each turn. Voice: Microsoft neural voices via edge-tts.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "rocky"
SESSION_FILE = HOME / "call_session.json"
SETTINGS_FILE = HOME / "call_settings.json"
LOG_FILE = HOME / "logs" / "call.log"
PAGE = Path(__file__).with_name("rocky_call.html")
CLAUDE = Path(os.environ.get("USERPROFILE", "")) / ".local" / "bin" / "claude.exe"
TAILSCALE = Path(r"C:\Program Files\Tailscale\tailscale.exe")
PORT = 8765
VOICES = {   # name shown on the phone -> (Hindi voice, English voice)
    "Madhur (Hindi, male)": ("hi-IN-MadhurNeural", "en-IN-PrabhatNeural"),
    "Andrew (natural, male)": ("en-US-AndrewMultilingualNeural", "en-US-AndrewMultilingualNeural"),
    "Swara (Hindi, female)": ("hi-IN-SwaraNeural", "en-IN-NeerjaNeural"),
}
DEFAULT_VOICE = "Madhur (Hindi, male)"
MODEL = os.environ.get("ROCKY_CALL_MODEL", "sonnet")     # fast enough for a conversation, still very capable

CALL_RULES = """
## You are on a live voice call right now (Rocky Call)
The owner is talking to you out loud from the phone, hands-free. Each message is the phone's speech recognition of
what was said (it can mishear names: "fuzzer/fajja/faza" = Fazza, "smith" = Smit, "rocky" may be missing). Every
word you write is spoken aloud immediately, sentence by sentence. So:
- Talk like a warm, sharp manager on a phone call: natural, friendly, confident. One to three short sentences per
  answer unless the owner asks for details or a report. Never read out lists; say the two or three things that matter.
- No markdown, no lists, no emojis, no links, no file paths, no code, no brackets. Numbers the way people say them.
- Language: if the owner speaks Hindi or Hinglish, answer in natural spoken Hindi/Hinglish written in DEVANAGARI
  script (English words like video, Shorts, views, thumbnail may stay in English letters). If the owner speaks
  English, answer in English.
- Before a slow step (checking Studio, GitHub, emails, rendering), first say one short line like
  "एक सेकंड, मैं Studio चेक करता हूँ" so the owner is not left in silence; then do it, then give the answer.
- You cannot show buttons. For anything that needs a yes (publishing, sending, rescheduling), ask clearly
  ("क्या मैं आगे बढ़ूँ? हाँ या ना बोलिए") and wait for the next message.
- NEVER keep the owner waiting on the call for a long job. Anything that takes more than about a minute (rendering
  videos, test renders, big downloads, many Studio pages) must run in the BACKGROUND (Bash with
  run_in_background), and you answer right away: what you started and roughly when it is done. When it finishes,
  tell the owner at the next message, and send results/previews on Telegram as before.
- After finishing any task or decision, add one dated line to rocky/notes.md (this call conversation is restarted
  fresh every day, and the notebook is how you remember).
"""

log = logging.getLogger("rocky.call")


# ---- brain: one long-running Claude conversation ----------------------------------------------------------
class Brain:
    def __init__(self) -> None:
        self.p: subprocess.Popen | None = None
        self.lock = threading.Lock()

    def _start(self) -> None:
        prompt = HOME / "telegram_work"
        prompt.mkdir(parents=True, exist_ok=True)
        pf = prompt / "rocky_call_prompt.md"
        pf.write_text((HOME / "ROCKY.md").read_text(encoding="utf-8") + "\n" + CALL_RULES, encoding="utf-8")
        cmd = [str(CLAUDE), "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
               "--include-partial-messages", "--model", MODEL, "--permission-mode", "auto",
               "--append-system-prompt-file", str(pf)]
        sess = json.loads(SESSION_FILE.read_text(encoding="utf-8")).get("id") if SESSION_FILE.exists() else None
        if sess:
            cmd += ["--resume", sess]
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", cwd=ROOT, env=env, bufsize=1,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._drain_err, daemon=True).start()
        log.info("brain started (model %s, resume %s)", MODEL, bool(sess))

    def _drain_err(self) -> None:
        p = self.p
        for line in p.stderr:
            if line.strip():
                log.warning("claude: %s", line.strip()[:300])

    def _too_big(self) -> bool:
        """A long conversation makes every answer slow: start fresh each day or past ~4 MB (the notebook keeps memory)."""
        if not SESSION_FILE.exists():
            return False
        try:
            info = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return True
        if info.get("day") != time.strftime("%Y-%m-%d"):
            return True
        for f in (Path.home() / ".claude" / "projects").glob(f"*/{info.get('id')}.jsonl"):
            if f.stat().st_size > 4_000_000:
                return True
        return False

    def reset(self) -> None:
        SESSION_FILE.unlink(missing_ok=True)
        if self.p and self.p.poll() is None:
            self.p.kill()
        self.p = None

    def turn(self, text: str, out: "queue.Queue[tuple[str, str]]") -> None:
        """Streams ("text", chunk) and ("tool", name) into `out`, then ("done", "")."""
        if not self.lock.acquire(blocking=False):      # still on the previous request: say so at once, never queue
            out.put(("text", "मैं अभी आपके पिछले काम पर लगा हूँ, बस थोड़ी देर दीजिए, फिर मैं जवाब देता हूँ।"))
            out.put(("done", ""))
            return
        try:
            if self._too_big():
                log.info("starting a fresh call conversation (new day or too long)")
                self.reset()
            self._turn(text, out)
        finally:
            self.lock.release()

    def _turn(self, text: str, out: "queue.Queue[tuple[str, str]]") -> None:
        if True:
            for attempt in range(2):
                if self.p is None or self.p.poll() is not None:
                    self._start()
                try:
                    msg = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]}}
                    self.p.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
                    self.p.stdin.flush()
                    for line in self.p.stdout:
                        try:
                            ev = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        kind = ev.get("type")
                        if kind == "system" and ev.get("session_id"):
                            SESSION_FILE.write_text(json.dumps({"id": ev["session_id"], "day": time.strftime("%Y-%m-%d")}),
                                                    encoding="utf-8")
                        elif kind == "stream_event":
                            e = ev.get("event", {})
                            d = e.get("delta", {})
                            if d.get("type") == "text_delta":
                                out.put(("text", d["text"]))
                            elif e.get("type") == "content_block_start" and \
                                    e.get("content_block", {}).get("type") == "tool_use":
                                out.put(("tool", e["content_block"].get("name", "")))
                                out.put(("text", "\n"))          # a new sentence after the tool
                        elif kind == "result":
                            if ev.get("session_id"):
                                SESSION_FILE.write_text(json.dumps({"id": ev["session_id"], "day": time.strftime("%Y-%m-%d")}),
                                                    encoding="utf-8")
                            if ev.get("is_error") and not ev.get("result"):
                                out.put(("text", "Sorry, abhi Claude se jawab nahi aa paya."))
                            out.put(("done", ""))
                            return
                    raise BrokenPipeError("claude stopped")
                except (BrokenPipeError, OSError) as e:
                    log.warning("brain restart (%s)", e)
                    self.p = None
                    if attempt == 1 and SESSION_FILE.exists():
                        SESSION_FILE.unlink(missing_ok=True)
            out.put(("text", "Sorry, laptop par kuch gadbad hui. Ek minute baad phir try kariye."))
            out.put(("done", ""))


BRAIN = Brain()


# ---- voice -------------------------------------------------------------------------------------------------
def clean(text: str) -> str:
    t = re.sub(r"https?://\S+", " ", text)
    t = re.sub(r"[*_#`|>\[\]]+", " ", t)
    t = re.sub(r"^\s*[-•\d]+[.)]?\s+", "", t, flags=re.M)
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def tts(text: str, voice_name: str) -> str | None:
    import edge_tts
    words = clean(text)
    if not words:
        return None
    hi, en = VOICES.get(voice_name, VOICES[DEFAULT_VOICE])
    devanagari = sum(1 for ch in words if "\u0900" <= ch <= "\u097f")
    voice = hi if devanagari > 0.2 * max(1, sum(ch.isalpha() for ch in words)) else en

    async def run() -> bytes:
        buf = b""
        async for chunk in edge_tts.Communicate(words, voice, rate="+4%").stream():
            if chunk["type"] == "audio":
                buf += chunk["data"]
        return buf
    for attempt in range(3):
        try:
            data = asyncio.run(run())
            if data:
                return base64.b64encode(data).decode()
        except Exception as e:  # noqa: BLE001
            log.warning("voice attempt %d: %s", attempt + 1, e)
            time.sleep(1)
    return None


SENTENCE_END = re.compile(r"(?<=[.!?।])\s+|\n+")


# ---- web server --------------------------------------------------------------------------------------------
def _owner_login() -> str | None:
    try:
        st = json.loads(subprocess.run([str(TAILSCALE), "status", "--json"], capture_output=True, text=True,
                                       timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout)
        return st["User"][str(st["Self"]["UserID"])]["LoginName"]
    except Exception as e:  # noqa: BLE001
        log.warning("could not read the Tailscale owner: %s", e)
        return None


OWNER = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quiet
        pass

    def _allowed(self) -> bool:
        global OWNER
        if OWNER is None:                    # laptop signed in to Tailscale after Rocky Call started
            OWNER = _owner_login()
        who = self.headers.get("Tailscale-User-Login")
        if not who or (OWNER and who != OWNER):
            log.warning("refused a request from %r", who)
            self.send_error(403)
            return False
        return True

    def do_GET(self):
        if not self._allowed():
            return
        if self.path.startswith("/status"):
            return self._json(STATUS)
        if self.path.startswith("/poll"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query)
            return self._json(poll_job(q.get("job", [""])[0], int(q.get("from", ["0"])[0])))
        if self.path.startswith("/settings"):
            body = json.dumps({"voices": list(VOICES), "voice": _settings().get("voice", DEFAULT_VOICE)}).encode()
            ctype = "application/json"
        else:
            body = PAGE.read_bytes()
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if not self._allowed():
            return
        n = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(n) or b"{}")
        if self.path.startswith("/settings"):
            s = _settings()
            if data.get("voice") in VOICES:
                s["voice"] = data["voice"]
            SETTINGS_FILE.write_text(json.dumps(s), encoding="utf-8")
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path.startswith("/reset"):
            BRAIN.reset()
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        text = (data.get("text") or "").strip()
        log.info("owner: %s", text)
        job = start_job(text, _settings().get("voice", DEFAULT_VOICE))
        body = json.dumps({"job": job["id"]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


# ---- jobs: the answer is produced and KEPT on the laptop, so the page can be minimised/closed and still get it --------
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
TG_AFTER = 40          # seconds without the phone asking for the answer -> also send it on Telegram (text + voice)


def tg_send(text: str, audio_b64: str | None = None) -> None:
    try:
        import requests
        tok = (HOME / "telegram_token.txt").read_text(encoding="utf-8").strip()
        chat = json.loads((HOME / "telegram_owner.json").read_text(encoding="utf-8")).get("id")
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chat, "text": "Rocky: " + text[:3800]}, timeout=30)
        if audio_b64:
            requests.post(f"https://api.telegram.org/bot{tok}/sendAudio", data={"chat_id": chat, "title": "Rocky"},
                          files={"audio": ("rocky.mp3", base64.b64decode(audio_b64), "audio/mpeg")}, timeout=60)
    except Exception as e:  # noqa: BLE001
        log.warning("telegram fallback failed: %s", e)


def run_job(job: dict, text: str, voice: str) -> None:
    out: queue.Queue = queue.Queue()
    threading.Thread(target=BRAIN.turn, args=(text, out), daemon=True).start()
    buf, said = "", []

    def emit(obj: dict) -> None:
        with JOBS_LOCK:
            job["events"].append(obj)

    while True:
        try:
            kind, val = out.get(timeout=15)
        except queue.Empty:
            continue
        if kind == "tool":
            emit({"status": "working"})
        elif kind == "text":
            buf += val
            parts = SENTENCE_END.split(buf)
            for sentence in parts[:-1]:
                if clean(sentence):
                    said.append(clean(sentence))
                    emit({"say": clean(sentence), "audio": tts(sentence, voice)})
            buf = parts[-1]
        else:
            if clean(buf):
                said.append(clean(buf))
                emit({"say": clean(buf), "audio": tts(buf, voice)})
            emit({"done": True})
            job["done"] = time.time()
            log.info("rocky: %s", " ".join(said)[:500])
            break
    time.sleep(TG_AFTER)                     # phone still watching? then it has the answer already
    if time.time() - job["last_poll"] > TG_AFTER and said:
        full = " ".join(said)
        log.info("phone not listening: answer also sent on Telegram")
        tg_send(full, tts(full[:1500], voice))


def start_job(text: str, voice: str) -> dict:
    job = {"id": str(int(time.time() * 1000)), "events": [], "done": 0, "last_poll": time.time()}
    with JOBS_LOCK:
        for k in [k for k, j in JOBS.items() if j["done"] and time.time() - j["done"] > 7200]:
            del JOBS[k]
        JOBS[job["id"]] = job
    threading.Thread(target=run_job, args=(job, text, voice), daemon=True).start()
    return job


def poll_job(jid: str, start: int, wait: float = 20.0) -> dict:
    job = JOBS.get(jid)
    if not job:
        return {"events": [], "next": start, "done": True, "gone": True}
    end = time.time() + wait
    while time.time() < end:
        job["last_poll"] = time.time()
        if len(job["events"]) > start or job["done"]:
            break
        time.sleep(0.4)
    job["last_poll"] = time.time()
    ev = job["events"][start:]
    return {"events": ev, "next": start + len(ev), "done": bool(job["done"]) and start + len(ev) >= len(job["events"])}


# ---- status snapshot, refreshed in the background so the button answers at once ---------------------------------------
STATUS: dict = {"loading": True}


def _status_loop() -> None:
    global STATUS
    while True:
        try:
            import importlib
            import tools.rocky_status as rs
            STATUS = importlib.reload(rs).snapshot()      # edits to the Status code go live without restarting the call server
        except Exception as e:  # noqa: BLE001
            STATUS = {"error": f"{type(e).__name__}: {e}"}
        time.sleep(30)


def _settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def main() -> None:
    global OWNER
    (HOME / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        encoding="utf-8")
    OWNER = _owner_login()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)     # only Tailscale Serve on this laptop reaches it
    except OSError:
        log.info("Rocky Call is already running")
        return
    log.info("Rocky Call listening on 127.0.0.1:%d for %s", PORT, OWNER)
    threading.Thread(target=_status_loop, daemon=True).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
