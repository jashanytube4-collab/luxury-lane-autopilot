"""Reply to the channel's YouTube comments on this laptop: no cloud, no Claude, no GitHub.

    python -m tools.comment_replier                 draft replies only (nothing is posted), saved to work/comment_replies/drafts.json
    python -m tools.comment_replier --post          draft and post them in Studio (hidden browser, owner's signed-in profile)
    python -m tools.comment_replier --post --max 20 --scrolls 10
    python -m tools.comment_replier --post --loop --every 30   runs for ever, no Claude involved

How it works
- Reads the Studio comments inbox, keeps only comments that have no reply yet.
- A small open-source model that runs on this laptop (Qwen, the same one the autopilot uses) writes each reply in the
  commenter's own language and script (English, Hindi, Hinglish, Arabic, Indonesian, Portuguese ...), short and natural.
- Spam, links, begging for money, abuse, sensitive or unanswerable questions are NOT answered; they are listed in
  work/comment_replies/flagged.json for the owner.
- Posts slowly (random pause between replies), never more than --max per run and DAILY_CAP per day, never the same
  wording twice, never opens any link. Every reply is logged in work/comment_replies/state.json.
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAUSE_FLAG = ROOT / "rocky" / "pause_heavy.flag"   # exists while a heavy local job runs: the loop waits
sys.path.insert(0, str(ROOT))

OUT = ROOT / "work" / "comment_replies"
STATE = OUT / "state.json"
DRAFTS = OUT / "drafts.json"
FLAGGED = OUT / "flagged.json"
DAILY_CAP = 150
MAX_LEN = 150

SYSTEM = """You write replies to YouTube comments for "The Luxury Lane", a fan channel about Prince Hamdan (Fazza), \
Crown Prince of Dubai. You are the friendly person who runs the channel, chatting with viewers.

Rules:
- Reply in the SAME language and SAME script as the comment (English -> English; Hindi in Devanagari -> Hindi in Devanagari; \
Hinglish in Roman letters -> Hinglish in Roman letters; Arabic, Indonesian, Portuguese, French, Turkish, Russian ... the same). \
If the comment is only emojis or a one-word greeting, answer in English.
- Sound like a real, warm person typing quickly on a phone: ONE short sentence (at most 15 words, 2 only if needed), simple words, always polite, relaxed tone. \
Pick up one real detail from the comment (their word, their wish, their question) instead of a generic line.
- Never sound like a company or a robot. Do not say "thank you for your valuable feedback", "we appreciate", \
"as an AI", "dear viewer", "I hope this helps". No hashtags, no links, no dashes used as punctuation, no lists. \
At most one emoji, and often none. Do not start with the same word every time.
- Vary your wording a lot. Do not use "Mashallah" or "Wa alaikum assalam" unless the commenter used such words. Never state facts about the Prince's family.
- Mostly just answer warmly with NO question. Only rarely (about one in six) add a tiny question, and never the same one twice. \
You may gently say subscribing is welcome, but only occasionally.
- Write the WHOLE reply in the commenter's language, never mixing two languages. Never invent details (dates, visits, events, videos) \
that are not in the comment. For a plain 'Hi' or 'Good evening' just greet back in a few words.
- Only if the comment itself is a greeting, greet back (Assalamualaikum -> Wa alaikum assalam; good morning -> good morning). Never say "Wa alaikum assalam" unless they said salam.
- Short or unclear comments such as "End???", "Why?", "Explain" that need the video's facts: skip.
- Never mention hearts/emojis in their comment, never repeat their words back awkwardly, never say "made my day" or "truly appreciated".
- Be truthful. Never invent facts about Prince Hamdan or his family, never confirm a rumour, never promise anything \
(no meetings, no giveaways, no replies from the Prince). You are NOT the Prince. If asked a factual question that the video \
title does not clearly answer, skip it.
- Negative or critical but polite comments: stay calm, short, respectful. Insults, hate, politics, religion arguments, \
requests for money or contact details, links, advertising, scams, anything you are unsure about: skip.

Answer ONLY with JSON: {"action": "reply" or "skip", "reason": "<few words>", "reply": "<the reply text, empty if skip>"}"""

EXAMPLES = [
    ("Beautiful photo", "One word for this photo of Fazza?",
     {"action": "reply", "reason": "praise", "reply": "Glad you like it! He really does have a great presence in this one."}),
    ("Assalamualaikum", "Respect for elders. Love for children.",
     {"action": "reply", "reason": "greeting", "reply": "Wa alaikum assalam, welcome! Hope you enjoy the video ðŸ¤"}),
    ("Bhai bahut accha video tha, next kab aayega?", "The Promise That Guides Prince Hamdan",
     {"action": "reply", "reason": "hinglish praise", "reply": "Shukriya bhai! Naya video roz aata hai, bas channel pe nazar rakhna."}),
    ("à¤¬à¤¹à¥à¤¤ à¤¸à¥à¤‚à¤¦à¤° à¤µà¥€à¤¡à¤¿à¤¯à¥‹, à¤®à¥à¤à¥‡ à¤«à¤œà¤¼à¥à¤œà¤¼à¤¾ à¤¬à¤¹à¥à¤¤ à¤ªà¤¸à¤‚à¤¦ à¤¹à¥ˆà¤‚", "When Fazza believes in something",
     {"action": "reply", "reason": "hindi praise", "reply": "à¤¬à¤¹à¥à¤¤ à¤¶à¥à¤•à¥à¤°à¤¿à¤¯à¤¾! à¤†à¤ªà¤•à¥‹ à¤¸à¤¬à¤¸à¥‡ à¤œà¤¼à¥à¤¯à¤¾à¤¦à¤¾ à¤‰à¤¨à¤•à¥€ à¤•à¥Œà¤¨ à¤¸à¥€ à¤¬à¤¾à¤¤ à¤ªà¤¸à¤‚à¤¦ à¤†à¤¤à¥€ à¤¹à¥ˆ?"}),
    ("End???", "Fazza's Brother Died at 33", {"action": "skip", "reason": "needs facts", "reply": ""}),
    ("Hello Fazza, I honor all you do in service. May Allah bless you", "Fazza",
     {"action": "reply", "reason": "blessing", "reply": "Ameen, thank you for such kind words. Take care ðŸ¤"}),
    ("Follow me on instagram @xyz for free gifts", "Fazza", {"action": "skip", "reason": "promotion", "reply": ""}),
    ("My financial condition is not good please help", "Fazza", {"action": "skip", "reason": "asks for money", "reply": ""}),
]

SCAM = re.compile(r"https?://|www\.|\.com\b|\bt\.me\b|whats\s?app|telegram|\bdm me\b|inbox me|\bcontact me\b|"
                  r"\bsub4sub\b|follow me|check my channel|my channel|promo|giveaway|\bcrypto\b|\bbitcoin\b|\bforex\b|"
                  r"\+?\d[\d\s-]{8,}", re.I)
MONEY = re.compile(r"financial|money|loan|poor|donat|\bhelp me\b|paisa|à¤ªà¥ˆà¤¸à¥‡|à¤®à¤¦à¤¦|\bsend me\b|account number|bank", re.I)
ABUSE = re.compile(r"\b(fuck|shit|bitch|bastard|idiot|stupid|gaand|madarchod|bhosd|chutiya|harami|kutta)\w*", re.I)


# ---------------------------------------------------------------------------------------------- state
def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"replied": {}, "skipped": {}}


def save_state(st: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def today_count(st: dict) -> int:
    d = date.today().isoformat()
    return sum(1 for v in st["replied"].values() if v.get("day") == d)


# ---------------------------------------------------------------------------------------------- reading
def fetch(page, scrolls: int) -> list[dict]:
    """Comments that nobody has answered yet, from the Studio comments inbox (read-only)."""
    from tools.studio_tool import _go
    _go(page, "https://studio.youtube.com/channel/UC/comments/inbox")
    for _ in range(max(1, scrolls)):
        page.evaluate("() => { const t = document.querySelectorAll('ytcp-comment-thread'); if (t.length) t[t.length - 1].scrollIntoView(); }")
        page.wait_for_timeout(2500)
    rows = page.evaluate("""() => [...document.querySelectorAll('ytcp-comment-thread')].map(t => {
        const c = t.querySelector('ytcp-comment');
        const tx = t.querySelector('#content-text');
        let text = '';
        if (tx) tx.childNodes.forEach(n => { text += n.nodeType === 3 ? n.textContent : (n.alt || n.innerText || ''); });
        const au = t.querySelector('.author-text');
        const whole = t.innerText.replace(/\\s+/g, ' ');
        const m = whole.match(/(\\d+) repl(?:y|ies)/);
        const vid = t.querySelector('a[href*="/video/"]');
        const title = whole.split(/\\d+ repl(?:y|ies)/)[1] || '';
        return {id: c ? c.getAttribute('comment-id') : '', author: au ? au.innerText.trim() : '',
                text: text.replace(/\\s+/g, ' ').trim(), replies: m ? +m[1] : 0,
                video: title.replace(/\\b(Reply|Cancel)\\b/g, '').replace(/^\\s*\\d+\\s*/, '').trim().slice(0, 90),
                mine: !!t.querySelector('.channel-owner-badge, [class*=owner-badge]'),
                member: !!t.querySelector('[class*=member], [aria-label*=ember], [title*=ember]') || /\bmember(?: \(| for|ship)/i.test(whole.slice(0, 300))};
    })""")
    seen, out = set(), []
    for r in rows:
        if r["id"] and r["id"] not in seen:
            seen.add(r["id"])
            out.append(r)
    return out


# ---------------------------------------------------------------------------------------------- writing (local model)
class Writer:
    def __init__(self) -> None:
        from lane.brain import LocalModel, MODELS_DIR, _free_port
        from lane.config import load_config
        self.cfg = load_config()["ai"]
        self.lm = LocalModel(self.cfg)
        self._free_port, self.models = _free_port, MODELS_DIR
        self.port = 0

    def start(self) -> None:
        if self.lm.proc and self.lm.proc.poll() is None:
            return
        import requests
        server = self.lm._server_binary()
        model = self.lm._model_file(self.cfg["model_file"])
        self.lm.port = self.port = self._free_port()
        cmd = [str(server), "-m", str(model), "--host", "127.0.0.1", "--port", str(self.port), "-c", "4096",
               "-t", str(max(2, (os.cpu_count() or 4) - 1)), "-np", "1", "--reasoning-budget", "0"]
        log = open(self.models / "llama-server.log", "ab")
        self.lm.proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=server.parent,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.time()
        while time.time() - t0 < 600:
            if self.lm.proc.poll() is not None:
                raise SystemExit("local AI could not start (probably low memory): close Chrome/other apps and retry; see models/llama-server.log")
            try:
                if requests.get(f"http://127.0.0.1:{self.port}/health", timeout=5).status_code == 200:
                    return
            except requests.RequestException:
                pass
            time.sleep(2)
        raise SystemExit("local AI did not start in time")

    def stop(self) -> None:
        self.lm.stop()

    def ask(self, comment: str, video: str, avoid: list[str], temperature: float = 0.8) -> dict:
        import requests
        self.start()
        msgs = [{"role": "system", "content": SYSTEM}]
        for c, v, a in EXAMPLES:
            msgs.append({"role": "user", "content": f"Video: {v}\nComment: {c}"})
            msgs.append({"role": "assistant", "content": json.dumps(a, ensure_ascii=False)})
        extra = ""
        if avoid:
            extra = "\nDo NOT reuse the wording of these recent replies: " + " | ".join(avoid[-6:])
        msgs.append({"role": "user", "content": f"Video: {video}\nComment: {comment}{extra}"})
        body = {"messages": msgs, "max_tokens": 220, "temperature": temperature, "top_p": 0.92, "repeat_penalty": 1.1,
                "chat_template_kwargs": {"enable_thinking": False},
                "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": {
                    "type": "object", "properties": {"action": {"enum": ["reply", "skip"]}, "reason": {"type": "string"},
                                                     "reply": {"type": "string"}},
                    "required": ["action", "reason", "reply"]}}}}
        for attempt in range(3):                      # the model server can die on a low-memory laptop: restart it
            try:
                r = requests.post(f"http://127.0.0.1:{self.port}/v1/chat/completions", json=body, timeout=900)
                r.raise_for_status()
                return json.loads(r.json()["choices"][0]["message"]["content"])
            except (requests.RequestException, ValueError, KeyError):
                self.lm.stop()
                time.sleep(5)
                self.start()
        return {"action": "skip", "reason": "model unavailable", "reply": ""}


SCRIPTS = {"deva": r"[à¤€-à¥¿]", "arab": r"[Ø€-Û¿]", "cyr": r"[Ð€-Ó¿]", "greek": r"[Í°-Ï¿]",
           "thai": r"[à¸€-à¹¿]", "cjk": r"[ã€-ãƒ¿ä¸€-é¿¿ê°€-íž¯]", "tamil": r"[à®€-à¯¿]",
           "bengali": r"[à¦€-à§¿]", "gurmukhi": r"[à¨€-à©¿]"}


def script_of(text: str) -> str | None:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return None
    for name, rx in SCRIPTS.items():
        if sum(1 for ch in letters if re.match(rx, ch)) / len(letters) > 0.4:
            return name
    return "latin"


def precheck(c: dict) -> str | None:
    """Reason to skip without even asking the model, else None."""
    t = c["text"]
    if c.get("mine") or c["replies"] > 0:
        return "already answered"
    if len(re.sub(r"[\W\d_]+", "", t)) < 2:
        return "emoji/number only"
    if SCAM.search(t):
        return "link/promotion/contact"
    if MONEY.search(t):
        return "asks for money/help"
    if ABUSE.search(t):
        return "abusive"
    return None


def good_reply(comment: str, reply: str, recent: list[str]) -> str | None:
    """Reason the reply is not acceptable, else None."""
    r = reply.strip()
    if not r or len(r) > MAX_LEN:
        return "empty or too long"
    if re.search(r"https?://|www\.|#\w|\bAI\b|language model|assistant|as an|valuable feedback|we appreciate|dear viewer", r, re.I):
        return "robotic/forbidden words"
    if r.count("â€”") or r.count(" - "):
        return "dash punctuation"
    if len(re.findall(r"[\U0001F300-\U0001FAFFâ˜€-âž¿]", r)) > 2:
        return "too many emojis"
    cs, rs = script_of(comment), script_of(r)
    if cs and cs not in ("latin",) and rs != cs and len(re.sub(r"[\W\d_]+", "", comment)) > 12:
        return f"wrong script ({rs} for {cs})"
    if re.search(r"assalam|salaam|salam", r, re.I) and not re.search(r"salam|salaam|Ø³Ù„Ø§Ù…|Ø³Ù„Ù…", comment, re.I):
        return "salam without salam"
    low = r.lower()
    for old in recent:
        if low == old.lower() or low.split()[:3] == old.lower().split()[:3] and len(low.split()) > 3:
            return "same as a recent reply"
    return None


def verify(w: Writer, comment: str, reply: str) -> bool:
    """Second look by the same local model: same language, answers what they said, invents nothing, polite."""
    import requests
    w.start()
    q = ("Comment: " + comment + "\nReply: " + reply + "\n\n"
         "Is the reply (1) in exactly the same language as the comment, "
         "(2) a sensible answer to what the commenter actually said, (3) free of invented facts, (4) polite and natural? "
         'Answer JSON {"ok": true or false}.')
    body = {"messages": [{"role": "user", "content": q}], "max_tokens": 30, "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "v", "schema": {
                "type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}}}}
    try:
        r = requests.post(f"http://127.0.0.1:{w.port}/v1/chat/completions", json=body, timeout=600)
        return bool(json.loads(r.json()["choices"][0]["message"]["content"])["ok"])
    except Exception:
        return False


def draft(w: Writer, c: dict, recent: list[str]) -> tuple[str, str]:
    """-> (reply or '', reason). Up to 3 tries so a bad reply is never posted."""
    why = ""
    for i in range(3):
        a = w.ask(c["text"], c["video"], recent, temperature=0.7 + 0.1 * i)
        if a["action"] == "skip" or not a["reply"].strip():
            return "", "model skipped: " + a.get("reason", "")
        why = good_reply(c["text"], a["reply"], recent)
        if not why and not verify(w, c["text"], a["reply"]):
            why = "failed self-check"
        if not why:
            return a["reply"].strip(), a.get("reason", "")
    return "", "no good reply: " + (why or "")


# ---------------------------------------------------------------------------------------------- posting
def post_reply(page, cid: str, text: str) -> bool:
    """Type the reply under that exact comment in Studio and press Reply. True only if Studio shows it was sent."""
    th = page.locator(f'ytcp-comment-thread:has(ytcp-comment[comment-id="{cid}"])').first
    if th.count() == 0:
        return False
    th.scroll_into_view_if_needed()
    th.hover()
    th.locator("#reply-button").first.click()
    page.wait_for_timeout(1200)
    box = th.locator("#reply-dialog-id textarea, #reply-dialog-id #textarea").first
    box.click()
    page.keyboard.insert_text(text)
    page.wait_for_timeout(600)
    th.locator("#reply-dialog-id #submit-button").first.click()
    page.wait_for_timeout(3500)
    still_open = th.locator("#reply-dialog-id").count() > 0 and th.locator("#reply-dialog-id textarea").count() > 0
    if still_open:
        try:
            th.locator("#reply-dialog-id #cancel-button").first.click()
        except Exception:
            pass
        return False
    return True


# ---------------------------------------------------------------------------------------------- main
def run(post: bool, max_n: int, scrolls: int) -> None:
    from playwright.sync_api import sync_playwright
    from tools.studio_tool import _open
    OUT.mkdir(parents=True, exist_ok=True)
    st = load_state()
    flagged, drafts = [], []
    recent = [v["reply"] for v in list(st["replied"].values())[-30:]]
    room = max(0, DAILY_CAP - today_count(st)) if post else max_n
    todo_cap = min(max_n, room)
    if post and todo_cap == 0:
        print(f"Daily limit of {DAILY_CAP} replies reached; nothing posted.")
        return
    with sync_playwright() as p:
        ctx, page = _open(p)
        w = Writer()
        t0 = time.time()
        try:
            comments = fetch(page, scrolls)
            fresh = [c for c in comments if c["id"] not in st["replied"] and c["id"] not in st["skipped"]]
            fresh.sort(key=lambda c: not c.get("member"))     # owner rule: channel members first, always answered
            print(f"{sum(1 for c in fresh if c.get('member'))} member comments (answered first)")
            print(f"{len(comments)} comments read, {len(fresh)} new")
            done = 0
            for c in fresh:
                if done >= todo_cap or time.time() - t0 > CYCLE_SOFT_S:
                    break
                why = precheck(c)
                reply = ""
                if not why:
                    reply, why = draft(w, c, recent)
                if not reply:
                    st["skipped"][c["id"]] = {"text": c["text"][:200], "why": why}
                    if why not in ("already answered", "emoji/number only"):
                        flagged.append({"author": c["author"], "text": c["text"][:200], "video": c["video"], "why": why})
                    continue
                item = {"id": c["id"], "author": c["author"], "comment": c["text"], "video": c["video"], "reply": reply}
                if post:
                    ok = False
                    try:
                        ok = post_reply(page, c["id"], reply)
                    except Exception as e:                      # one broken comment must not stop the run
                        print("  post failed:", str(e)[:120])
                    item["posted"] = ok
                    if ok:
                        st["replied"][c["id"]] = {"reply": reply, "day": date.today().isoformat(), "author": c["author"]}
                        recent.append(reply)
                        done += 1
                        save_state(st)
                        time.sleep(random.uniform(25, 70))
                else:
                    recent.append(reply)
                    done += 1
                drafts.append(item)
                print(f"- {c['author']}: {c['text'][:90]}\n    -> {reply}" + ("" if not post else ("   [sent]" if item.get("posted") else "   [NOT sent]")))
        finally:
            w.stop()
            ctx.close()
    save_state(st)
    DRAFTS.write_text(json.dumps(drafts, ensure_ascii=False, indent=1), encoding="utf-8")
    FLAGGED.write_text(json.dumps(flagged, ensure_ascii=False, indent=1), encoding="utf-8")
    sent = sum(1 for d in drafts if d.get("posted"))
    print(f"\n{'Posted' if post else 'Drafted'} {sent if post else len(drafts)} replies; {len(flagged)} comments left for the owner (work/comment_replies/flagged.json)")


def free_gb() -> float:
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                        ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                        ("ex", ctypes.c_ulonglong)]
        m = MS()
        m.l = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ap / 2**30
    except Exception:
        return 9.0


def _ram_guard() -> None:
    """Owner 2026-12-21: renders come first. The local AI takes 1.5-3 GB; do not start it unless >= 2.5 GB RAM is free or a pause flag is absent."""
    import ctypes
    class MS(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ex", ctypes.c_ulonglong)]
    m = MS(); m.l = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    free_mb = int(m.ap / 2**20)
    flag = Path(__file__).resolve().parent.parent / "rocky" / "PAUSE_REPLIER.flag"
    if flag.exists() or free_mb < 2500:
        print(f"comment replier waits: free RAM {free_mb} MB (<2500) or pause flag - renders first")
        raise SystemExit(0)


CYCLE_SOFT_S = 15 * 60    # stop posting and close the browser by itself
CYCLE_HARD_S = 19 * 60    # still open: the browser hangs and blocks every other Studio job (seen 12-22): exit


def guarded(fn, limit_s: float, on_expire=lambda: os._exit(3)):
    """Run fn; if it is still running after limit_s call on_expire (default: end the process, which closes its browser)."""
    t = threading.Timer(limit_s, on_expire)
    t.daemon = True
    t.start()
    try:
        return fn()
    finally:
        t.cancel()


def main() -> None:
    _ram_guard()
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        print(__doc__)
        return

    def num(flag: str, default: int) -> int:
        return int(a[a.index(flag) + 1]) if flag in a and a.index(flag) + 1 < len(a) else default

    post, mx, sc = "--post" in a, num("--max", 40), num("--scrolls", 8)
    if "--loop" in a:                      # runs by itself for ever: look every N minutes, wait while the laptop is busy
        gap = num("--every", 30)
        while True:
            try:
                if PAUSE_FLAG.exists():     # a heavy GPU/RAM job (e.g. the local presenter run) asked for quiet
                    print("paused by", PAUSE_FLAG.name)
                elif free_gb() >= 3.5:          # owner 2026-12-21: replier (local AI ~1.1 GB) only when RAM is plentiful, renders first
                    guarded(lambda: run(post, mx, sc), CYCLE_HARD_S)
                else:
                    print("low memory, waiting")
            except BaseException as e:      # never die: a broken run must not stop the next one
                if isinstance(e, KeyboardInterrupt):
                    raise
                print("run failed:", str(e)[:200])
            time.sleep(gap * 60)
    guarded(lambda: run(post, mx, sc), CYCLE_HARD_S)


if __name__ == "__main__":
    main()
