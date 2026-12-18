"""Start the GUI in the same environment as the verified worker."""

import importlib.util
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    if sys.version_info < (3, 10) or not importlib.util.find_spec("tkinter"):
        sys.exit("Python 3.10+ with Tk is required.")
    if not importlib.util.find_spec("playwright"):
        sys.exit(3)
    if sys.argv[1:] not in (["start"], ["settings"], ["idle"], ["check"]):
        sys.exit(1)
    if sys.argv[1] == "check":
        from gui import DEFAULT, worker_args

        args = worker_args(DEFAULT)
        assert Path(args[0]).exists() and "--first-unfinished" in args and "--submit" not in args
        print("LAUNCHER OK")
        sys.exit(0)
    subprocess.Popen(
        [sys.executable, "-X", "utf8", str(root / "gui.py"), sys.argv[1]],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
