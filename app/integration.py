"""Exercise the actual terminal worker, with a disposable copy and an offline browser."""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from common import ROOT


def run(home):
    def cli(*args, data="", ok=True):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "app.py", *args],
            cwd=home,
            text=True,
            encoding="utf-8",
            input=data,
            capture_output=True,
            timeout=26,
            check=False,
        )
        if ok != (result.returncode == 0):
            raise AssertionError((args, result.returncode, result.stdout, result.stderr))
        return result.stdout.strip()

    def status(goal, seconds=18):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            item = json.loads(cli("status"))
            if goal == "shutdown" and not item["running"]:
                time.sleep(0.75)
                return item
            if goal == item["state"] and item["running"]:
                return item
            if not item["running"] or item["state"] == "error":
                break
            time.sleep(0.2)
        log = home / ".runtime" / "worker.log"
        raise AssertionError((goal, item, log.read_text(encoding="utf8") if log.exists() else ""))

    def stop():
        if json.loads(cli("status"))["running"]:
            cli("stop")
            status("shutdown")

    try:
        cli("check")
        link = "https://mooc2-ans.xuexitong.com/mooc2-ans/mycourse/stu?courseid=100&clazzid=10&enc=FAKE_SECRET"
        result = cli("link", data=link)
        assert "FAKE_SECRET" not in result and json.loads(result)["type"] == "catalog"
        cli("start", "--demo", "--inspect")
        state = status("inspected")
        assert (
            state["demo"] and state["inspect"] and state["chapters"] == 3 and state["pending"] == 1
        )
        assert [r["status"] for r in json.loads(cli("catalog"))] == ["done", "pending", "blocked"]
        cli("open", "2", ok=False)
        cli("start", "--demo", ok=False)
        stop()
        print("PASS  只检查、目录识别、禁止误入章节、并发锁、后台停止")
        cli("start", "--demo")
        status("catalog")
        cli("open", "3", ok=False)
        cli("open", "2")
        q = status("question")
        report = cli("report")
        assert "https" not in report and "chapterId" not in report and "模拟小节" not in report
        assert json.loads(report)["session"]["page_kind"] == "study"
        assert q["ended"] == 1 and q["submit_clicks"] == 0
        ticket = json.loads(cli("question"))["id"]
        cli("answer", ticket, data="[[1]]")
        status("review")
        cli("approve", ticket)
        last = status("shutdown")
        assert last["state"] == "end" and last["receipts"] == 1
        print("PASS  手选章节、双域名跨标签、终端交互、单批复核、退出")
        cli("start", "--demo", "--first-unfinished")
        status("question")
        cli("pause")
        status("paused")
        cli("resume")
        status("question")
        stop()
        assert not (home / ".runtime" / "profile").exists()
        assert not (home / ".runtime" / "last.json").exists()
        print("PASS  首个未完成小节、暂停恢复、隔离用户配置")
    finally:
        stop()


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT, prefix="offline-") as tmp:
        home = Path(tmp)
        for pattern in ("*.py", "*.js"):
            for file in ROOT.glob(pattern):
                shutil.copy2(file, home / file.name)
        run(home)
    print("INTEGRATION OK")
