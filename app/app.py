"""Windows and Linux terminal controls for a dedicated browser session."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import urlsplit

from common import (
    PORTAL,
    ROOT,
    STATE,
    Mailbox,
    browser_opts,
    dump,
    load,
    private_dir,
    resume_record,
    route_kind,
    save,
    scope,
    study,
    trusted,
)


def options():
    p = argparse.ArgumentParser(description="Dot · 学习通教学实验")
    p.add_argument(
        "cmd",
        choices=[
            "doctor",
            "check",
            "report",
            "link",
            "catalog",
            "open",
            "start",
            "run",
            "status",
            "wait",
            "screen",
            "question",
            "answer",
            "approve",
            "pause",
            "resume",
            "stop",
        ],
    )
    p.add_argument("ticket", nargs="?")
    p.add_argument("--url", help="课程首页或章节页，使用 --url - 从本机私密输入")
    p.add_argument(
        "--inspect", action="store_true", help="只识别页面和目录，不进入章节、不启动学习引擎"
    )
    p.add_argument(
        "--first-unfinished", action="store_true", help="点击已明确标有未完成任务的首个可用小节"
    )
    p.add_argument("--demo", action="store_true", help="完全离线的模拟课程，不读取真实浏览器配置")
    p.add_argument("--last", action="store_true", help="重开上次的章节地址")
    p.add_argument("--headless", action="store_true", help="无图形界面，首次需扫码并提供章节链接")
    p.add_argument("--submit", action="store_true", help="在练习回填校验通过后点击提交")
    p.add_argument("--ollama", metavar="MODEL", help="使用本机已安装的 Ollama 模型")
    p.add_argument("--sound", action="store_true", help="保留播放器音量")
    p.add_argument("--no-hover", action="store_true")
    p.add_argument("--course-name", default="")
    p.add_argument("--limit", type=int, default=120, help="本次最多自动切换次数")
    p.add_argument("--hours", type=float, default=8, help="最长运行时间，含等待")
    p.add_argument("--timeout", type=int, default=45, help="wait 的最长等待秒数")
    p.add_argument("--stall", type=int, default=90, help="进度停滞多久后暂停")
    p.set_defaults(settle=3.0)
    a = p.parse_args()
    if a.url == "-" or a.cmd == "link":
        if sys.stdin.isatty():
            import getpass

            a.url = getpass.getpass("请在本机粘贴课程或章节链接，输入隐藏 ").strip()
        else:
            a.url = sys.stdin.readline(16384).strip()
        if not a.url:
            p.error("未输入地址")
    if a.cmd in ("start", "run"):
        if a.demo:
            if a.url or a.last or a.ollama or a.submit:
                p.error("离线 demo 不接收真实地址、历史记录、模型或提交选项")
            a.headless = True
            a.settle = 0.45
        if a.inspect and (a.first_unfinished or a.submit or a.ollama):
            p.error("只检查模式不能同时启用选章、答题或提交")
        if a.url and a.last:
            p.error("--url 与 --last 不能同时使用")
        if a.last:
            a.url = load(STATE / "last.json", {}).get("url")
            if not a.url:
                p.error("没有可恢复的非签名链接，请在浏览器重新打开或使用 --url -")
        if a.url and not route_kind(a.url):
            p.error(
                "请使用学习通或超星 HTTPS 课程首页 /mycourse/stu 或学习页 /mycourse/studentstudy"
            )
        if a.headless and not a.url and not a.demo:
            p.error("无界面运行需要 --url - 或 --last")
        if a.ollama and ("cloud" in a.ollama.lower() or not re.fullmatch(r"[\w.:/-]+", a.ollama)):
            p.error("只接受本地模型名")
        if not (0 <= a.limit <= 2000 and 0 < a.hours <= 72 and 10 <= a.stall <= 900):
            p.error("请检查 --limit、--hours 或 --stall")
        if (
            sys.platform == "linux"
            and not a.headless
            and not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"))
        ):
            p.error("没有图形桌面，请在可见桌面终端运行，或使用 --headless 并提供章节链接")
    return a


def acquire():
    fp = (STATE / "worker.lock").open("a+")
    try:
        if os.name == "nt":
            import msvcrt

            fp.seek(0)
            msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        fp.close()
        return None
    return fp


def alive():
    lock = acquire()
    if lock is None:
        return True
    lock.close()
    return False


def login_code(page, box):
    # Capture the site's QR image only, never an account form or QR data.
    path = box.path / "login.png"
    if not trusted(page.url) or urlsplit(page.url).hostname not in (
        "passport2.chaoxing.com",
        "passport2-api.chaoxing.com",
        "passport2.xuexitong.com",
        "passport2-api.xuexitong.com",
    ):
        path.unlink(missing_ok=True)
        return False
    code = page.locator("img#quickCode")
    if not code.count() or not code.first.is_visible():
        path.unlink(missing_ok=True)
        return False
    refresh = page.locator(".ewmDisable a").filter(has_text="重新获取")
    if refresh.count() and refresh.first.is_visible():
        refresh.first.click(timeout=2000)
        page.wait_for_timeout(800)
    save(path, code.first.screenshot(timeout=3500))
    return True


def run_session(pw, box, a):
    from catalog import Entry
    from engine import Engine, scan
    from playwright.sync_api import Error as BrowserError

    if a.demo:
        from demo import demo_context

        ctx, initial = demo_context(pw)
    else:
        initial = a.url or PORTAL
        ctx = pw.chromium.launch_persistent_context(
            str(STATE / "profile"),
            **browser_opts(pw, a.headless),
            args=["--disk-cache-size=100663296"],
            accept_downloads=False,
            viewport={"width": 1440, "height": 960},
            device_scale_factor=2,
        )
    ctx.set_default_timeout(4500)
    until = time.monotonic() + 3600 * a.hours
    try:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        box.status("opening", "正在打开离线模拟页" if a.demo else "正在打开学习通")
        page.goto(
            initial,
            wait_until="domcontentloaded",
            timeout=60000,
        )
        runner = None
        qr_time = 0
        is_qr = False
        last_url = None
        retry = False
        login_seen = False
        entry = Entry(box, a)
        interval = 220 if a.demo else 1100
        while time.monotonic() < until:
            cmd = box.command()
            if cmd == "stop":
                box.status("stopped", "已停止本次实验")
                return
            pages = ctx.pages
            if not pages or (runner and runner.page.is_closed()):
                box.status("stopped", "浏览器或课程标签已关闭")
                return
            if runner is None:
                page = pages[-1]
                host = urlsplit(page.url).hostname or ""
                if host.startswith("passport") and trusted(page.url):
                    login_seen = True
                    if a.headless and time.monotonic() - qr_time > 6:
                        try:
                            is_qr = login_code(page, box)
                        except BrowserError:
                            is_qr = False
                        qr_time = time.monotonic()
                    box.status(
                        "login",
                        "请在专属浏览器登录"
                        if not is_qr
                        else "请本人用学习通扫描 .runtime/login.png",
                    )
                else:
                    (STATE / "login.png").unlink(missing_ok=True)
                    is_qr = False
                    if (
                        login_seen
                        and not retry
                        and a.url
                        and not any(route_kind(p.url) for p in pages)
                        and host in ("i.chaoxing.com", "i.xuexitong.com")
                    ):
                        retry = True
                        page.goto(a.url, wait_until="domcontentloaded", timeout=60000)
                        continue
                    player = entry.poll(pages)
                    if player:
                        page = player
                        page.bring_to_front()
                        runner = Engine(page, box, a)
                        box.status("checking", "已绑定目标章节")
                        continue
                if not page.is_closed():
                    page.wait_for_timeout(interval)
                continue
            if cmd == "screen" and study(page.url) and scope(page.url) == runner.scope:
                try:
                    if not any(x["guard"] or x["exam"] for _, x in scan(page)):
                        save(STATE / "screen.png", page.screenshot(type="png", timeout=3500))
                except BrowserError:
                    pass
            if cmd == "pause":
                if study(page.url):
                    for frame in page.frames:
                        if trusted(frame.url):
                            try:
                                frame.evaluate(
                                    "()=>document.querySelectorAll('video,audio').forEach(v=>v.pause())"
                                )
                            except BrowserError:
                                pass
                runner.hold("已按指令暂停自动操作", False)
            elif cmd == "resume" and runner.held:
                page.bring_to_front()
                runner.resume()
            runner.tick()
            if runner.finished:
                return
            if (
                not runner.held
                and last_url != page.url
                and study(page.url)
                and scope(page.url) == runner.scope
            ):
                last_url = page.url
                if not a.demo:
                    save(STATE / "last.json", resume_record(last_url))
            page.wait_for_timeout(interval)
        box.status("limit", "达到本次运行时长上限")
    finally:
        ctx.close()


def worker(a, pw):
    lock = acquire()
    if lock is None:
        raise ValueError("已有运行任务，请用 status 查看")
    box = Mailbox()
    box.clear()
    box.info.update(demo=a.demo, inspect=a.inspect, auto_submit=a.submit)
    box.status("starting", "正在启动浏览器")
    try:
        run_session(pw, box, a)
    except KeyboardInterrupt:
        box.status("stopped", "用户已停止")
    except Exception as e:  # noqa: BLE001 - redact all browser errors before writing a shared status
        # Playwright exceptions may contain signed URLs. Keep these out of logs.
        box.status("error", diagnosis(e), error_type=type(e).__name__)
        return 1
    finally:
        box.clear()
        lock.close()
    return 0


def status():
    return {**load(STATE / "status.json", {"state": "idle"}), "running": alive()}


def start(a):
    if alive():
        raise ValueError("任务已经运行，请用 status 查看")
    old = status().get("run")
    args = [sys.executable, "-X", "utf8", "-u", str(ROOT / "app.py"), "run"]
    for key in ("inspect", "first_unfinished", "headless", "sound", "submit", "demo", "no_hover"):
        if getattr(a, key):
            args.append("--" + key.replace("_", "-"))
    for key in ("limit", "hours", "stall", "ollama", "course_name"):
        if getattr(a, key) is not None:
            args.extend(["--" + key.replace("_", "-"), str(getattr(a, key))])
    if a.url:
        args.extend(["--url", "-"])
    launch = (
        {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with (STATE / "worker.log").open("wb") as log:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.PIPE if a.url else subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            cwd=ROOT,
            **launch,
        )
        if a.url:
            proc.stdin.write((a.url + "\n").encode("utf-8"))
            proc.stdin.close()
    for _ in range(80):
        time.sleep(0.15)
        s = status()
        if proc.poll() is not None:
            if s.get("run") == old:
                raise ValueError("进程启动失败，请检查 .runtime/worker.log")
            break
        if s.get("run") != old and s["state"] not in ("starting", "opening"):
            break
    print(dump(s))
    return int(s["state"] == "error")


def control(a):
    if a.cmd == "report":
        from importlib.metadata import PackageNotFoundError, version

        try:
            package = version("playwright")
        except PackageNotFoundError:
            package = None
        s = status()
        safe = (
            "state",
            "running",
            "demo",
            "inspect",
            "auto_submit",
            "page_kind",
            "chapters",
            "pending",
            "frames",
            "players",
            "question_count",
            "has_next",
            "error_type",
            "switches",
            "ended",
            "filled",
            "submit_clicks",
            "receipts",
            "updated",
        )
        summary = {k: s[k] for k in safe if k in s}
        if s.get("state") in ("paused", "select", "error", "stopped"):
            summary["reason"] = s.get("message")
        print(
            dump(
                {
                    "release": "3.0-local",
                    "platform": sys.platform,
                    "python": sys.version.split()[0],
                    "playwright": package,
                    "desktop_hint": sys.platform == "win32"
                    or bool(os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")),
                    "session": summary,
                }
            )
        )
        return 0
    if a.cmd == "start":
        return start(a)
    if a.cmd in ("status", "wait"):
        end = time.monotonic() + max(0, a.timeout)
        while True:
            s = status()
            if (
                a.cmd == "status"
                or not s["running"]
                or time.monotonic() >= end
                or s["state"]
                in (
                    "login",
                    "select",
                    "catalog",
                    "inspected",
                    "review",
                    "paused",
                    "limit",
                    "end",
                    "error",
                    "stopped",
                )
                or (s["state"] == "question" and not (STATE / "answers.json").exists())
            ):
                print(dump(s))
                return 0
            time.sleep(0.8)
    s = status()
    if not s["running"]:
        raise ValueError("没有正在运行的任务")
    if a.cmd in ("catalog", "open"):
        listing = load(STATE / "catalog.json")
        if not listing or s["state"] not in ("catalog", "inspected"):
            raise ValueError("当前没有就绪的课程目录，请先检查 status")
        if a.cmd == "catalog":
            print(dump(listing["rows"]))
            return 0
        if s.get("inspect"):
            raise ValueError("只检查模式不进入课程，请先停止并重新启动正常模式")
        if (
            not a.ticket
            or not a.ticket.isdecimal()
            or not 1 <= int(a.ticket) <= len(listing["rows"])
        ):
            raise ValueError("请输入 catalog 中显示的章节序号")
        i = int(a.ticket) - 1
        if listing["rows"][i]["status"] == "blocked":
            raise ValueError("该行已锁定或无法安全定位")
        save(STATE / "open.json", {"index": i, "revision": listing["revision"]})
        print("已请求进入选定章节")
        return 0
    if a.cmd == "screen":
        if s["state"] in ("opening", "starting", "login", "select"):
            raise ValueError("请先完成登录并打开目标章节")
        image = STATE / "screen.png"
        image.unlink(missing_ok=True)
        save(STATE / "control.json", {"action": "screen", "run": s["run"]})
        for _ in range(40):
            time.sleep(0.25)
            if image.exists():
                print(".runtime/screen.png")
                return 0
        raise ValueError("当前页面不可截取，或任务仍在忙")
    if a.cmd == "question":
        q = load(STATE / "questions.json")
        if not q:
            raise ValueError("当前没有待处理题目")
        print(dump(q))
    elif a.cmd == "approve":
        if not a.ticket or s.get("ticket") != a.ticket or s["state"] != "review":
            raise ValueError("当前没有这批待复核的题目")
        save(STATE / "approved.json", {"id": a.ticket})
        print("仅允许提交已核对的这一批练习。")
    elif a.cmd == "answer":
        from quiz import validate

        q = load(STATE / "questions.json")
        if (
            not q
            or not a.ticket
            or q["id"] != a.ticket
            or s.get("ticket") != a.ticket
            or s["state"] != "question"
        ):
            raise ValueError("题目批次已变或当前不接受答案")
        answers = json.loads(sys.stdin.read(250000))
        validate(q["questions"], answers)
        save(STATE / "answers.json", {"id": a.ticket, "answers": answers})
        print("已交给本机脚本校验。请等待网页回填结果。")
    else:
        save(STATE / "control.json", {"action": a.cmd, "run": s["run"]})
        print("已发送控制指令")
    return 0


def diagnosis(exc):
    message = str(exc).lower()
    if (
        "executable doesn't exist" in message
        or "executable doesn't" in message
        or "not found at" in message
    ):
        return "未找到浏览器。可安装 Playwright Chromium 或使用本机已安装的 Chrome / Edge。"
    if "missing dependencies" in message or "error while loading shared libraries" in message:
        return "浏览器缺少系统运行库，请检查主机依赖。"
    if "display" in message or "xserver" in message:
        return "缺少图形桌面。请使用带桌面的设备，或在允许启动浏览器时使用无界面模式。"
    if "net::" in message or "page.goto" in message:
        return "网页未能正常加载，请检查网络或重新在官方页面打开课程入口。"
    if any(
        key in message
        for key in (
            "launch",
            "permission",
            "operation not permitted",
            "eacces",
            "eperm",
            "denied",
            "closed",
        )
    ):
        return (
            "浏览器进程受限或启动失败。云端限制无法由脚本解除，请改在允许启动浏览器的设备上运行。"
        )
    return "浏览器运行出错，请检查网络、页面与浏览器依赖"


def main():
    os.umask(0o077)
    a = options()
    if a.cmd == "check":
        from preflight import check

        check()
        return 0
    if a.cmd == "link":
        kind = route_kind(a.url)
        print(
            dump(
                {
                    "type": kind or "unsupported",
                    "course_and_class": bool(kind and all(scope(a.url))),
                }
            )
        )
        return 0 if kind else 1
    if a.cmd != "doctor":
        private_dir(STATE)
    if a.cmd not in ("doctor", "run"):
        return control(a)
    from playwright.sync_api import Error as BrowserError
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        if a.cmd == "doctor":
            try:
                b = pw.chromium.launch(**browser_opts(pw), timeout=15000)
                print("浏览器启动正常", b.version)
                b.close()
                return 0
            except (BrowserError, OSError) as exc:
                print(diagnosis(exc), file=sys.stderr)
                return 3 if "未找到浏览器" in diagnosis(exc) else 4
        return worker(a, pw)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ImportError:
        sys.exit("缺少依赖，请在 Windows 运行 .\\dot.cmd setup，在 Linux 运行 bash dot.sh setup")
    except PermissionError:
        sys.exit("当前环境拒绝进程启动或文件访问，请在可写且允许启动浏览器的设备上运行。")
    except (ValueError, OSError) as e:
        sys.exit(str(e))
