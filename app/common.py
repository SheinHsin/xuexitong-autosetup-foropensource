"""Private, atomic one-job mailbox shared by Dot and the browser worker."""

import hashlib
import json
import os
import re
import secrets
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".runtime"
PORTAL = "https://i.chaoxing.com/"
SCRIPT = (ROOT / "screen.js").read_text(encoding="utf-8")


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(dump(data).encode()).hexdigest()[:16]


def trusted(url):
    try:
        if not isinstance(url, str) or re.search(r"[\x00-\x20\\\x7f]", url):
            return False
        u = urlsplit(url)
        return (
            u.scheme == "https"
            and u.port in (None, 443)
            and u.username is None
            and u.hostname is not None
            and bool(re.fullmatch(r"(?:[a-z0-9-]+\.)*(?:chaoxing|xuexitong)\.com", u.hostname))
            and not any(c in u.netloc for c in "\\% \n\r\t")
        )
    except ValueError:
        return False


def route_kind(url):
    """Classify without requesting the link. Never include query data in the result."""
    if not trusted(url):
        return None
    path = urlsplit(url).path.lower().rstrip("/")
    m = re.fullmatch(r"/(?:mooc[12]-ans/)?mycourse/(stu|studentstudy(?:new)?)(?:\.html)?", path)
    if not m:
        return None
    # Reject ambiguous identities, including duplicate classId and clazzId aliases.
    ids = {}
    for key, val in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        key = key.lower()
        if key in ("courseid", "classid", "clazzid"):
            key = "classid" if key == "clazzid" else key
            if not val or (key in ids and val != ids[key]):
                return None
            ids[key] = val
    return "catalog" if m[1] == "stu" else "study"


def study(url):
    return route_kind(url) == "study"


def scope(url):
    fields = params(url)
    return fields.get("courseid"), fields.get("classid") or fields.get("clazzid")


def fits(expected, url):
    return all(not x or x == y for x, y in zip(expected, scope(url)))


def resume_record(url):
    # A signed URL belongs in the browser, not in the worker's resume metadata.
    allowed = {"courseid", "classid", "clazzid", "chapterid", "knowledgeid", "card", "num"}
    u = urlsplit(url)
    if not u.fragment and all(
        k.lower() in allowed and v.isdecimal()
        for k, v in parse_qsl(u.query, keep_blank_values=True)
    ):
        return {"url": url}
    return {"manual": True}


def params(url):
    return {
        k.lower(): v
        for k, v in parse_qsl(urlsplit(url).query)
        if k.lower()
        in ("courseid", "classid", "clazzid", "chapterid", "knowledgeid", "card", "num")
    }


def private_dir(path):
    if path.is_symlink():
        raise ValueError("运行目录不能是符号链接")
    path.mkdir(exist_ok=True, parents=True, mode=0o700)
    if os.name == "posix":
        path.chmod(0o700)


def save(path, value):
    tmp = path.with_name("." + path.name + "-" + secrets.token_hex(5))
    try:
        tmp.write_bytes(value if isinstance(value, bytes) else dump(value).encode())
        for n in range(12):
            try:
                tmp.replace(path)
                break
            except PermissionError:
                if os.name != "nt" or n == 11:
                    raise
                time.sleep(0.02)
    finally:
        tmp.unlink(missing_ok=True)


def load(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


class Mailbox:
    def __init__(self, path=STATE):
        self.path = path
        private_dir(path)
        self.run = secrets.token_hex(5)
        self.last = None
        self.last_write = 0
        self.info = {"switches": 0, "ended": 0, "filled": 0, "submit_clicks": 0, "receipts": 0}

    def clear_question(self):
        for pattern in (
            "q-*.png",
            "questions.json",
            "reading.json",
            "answers.json",
            "approved.json",
        ):
            for f in self.path.glob(pattern):
                f.unlink(missing_ok=True)

    def clear(self):
        self.clear_question()
        for f in ("login.png", "control.json", "screen.png", "catalog.json", "open.json"):
            (self.path / f).unlink(missing_ok=True)

    def status(self, state, message, **kw):
        current = {"run": self.run, "state": state, "message": message, **self.info, **kw}
        now = time.time()
        if current != self.last or now - self.last_write >= 8:
            save(self.path / "status.json", dict(current, updated=int(now)))
            if self.last is None or self.last["state"] != state or self.last["message"] != message:
                print(time.strftime("%H:%M:%S"), state, message, flush=True)
            self.last = current
            self.last_write = now

    def command(self):
        f = self.path / "control.json"
        cmd = load(f)
        if cmd:
            f.unlink(missing_ok=True)
            if cmd.get("run") == self.run:
                return cmd["action"]
        return None


def browser_opts(pw, headless=True):
    # Prefer an installed Chrome with H.264 support. A user override wins.
    opt = {"headless": headless}
    exe = os.environ.get("XXT_BROWSER")
    if not exe and sys.platform == "win32" and not Path(pw.chromium.executable_path).exists():
        for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            for rel in (
                "Google/Chrome/Application/chrome.exe",
                "Microsoft/Edge/Application/msedge.exe",
            ):
                if os.getenv(name) and (Path(os.environ[name]) / rel).is_file():
                    exe = str(Path(os.environ[name]) / rel)
                    break
            if exe:
                break
    if not exe and sys.platform.startswith("linux"):
        exe = shutil.which("google-chrome-stable") or shutil.which("google-chrome")
        if not exe and not Path(pw.chromium.executable_path).exists():
            exe = shutil.which("chromium") or shutil.which("chromium-browser")
    if exe:
        opt["executable_path"] = exe
    return opt
