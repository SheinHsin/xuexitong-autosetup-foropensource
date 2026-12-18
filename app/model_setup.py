"""Interactive, opt-in Windows installer for the local model. No course access."""

import http.client
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from common import STATE, load, private_dir, save
from official_download import download

DEFAULT_BIN = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
CACHE = Path(os.environ["LOCALAPPDATA"]) / "XuexitongLocal/Downloads"
MODEL = "qwen3.5:4b"
VERSION = "0.40.23"
URL = f"https://github.com/ollama/ollama/releases/download/v{VERSION}/OllamaSetup.exe"
SHA = "ab11abbbec528719564035320b059156dce1b5b7812c36c0c5ca7c581ca35e99"


def find_cli():
    for p in (DEFAULT_BIN, shutil.which("ollama.exe")):
        if p and Path(p).is_file():
            return Path(p).resolve()
    return None


def running():
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=1.2)
    try:
        conn.request("GET", "/api/version")
        reply = conn.getresponse()
        return reply.status == 200 and bool(json.loads(reply.read(4096)).get("version"))
    except (OSError, ValueError, http.client.HTTPException, AttributeError):
        return False
    finally:
        conn.close()


def apply_proxy():
    if not os.environ.get("HTTPS_PROXY"):
        value = urllib.request.getproxies().get("https", "")
        parsed = urllib.parse.urlsplit(value)
        if (
            parsed.scheme in ("http", "https")
            and parsed.hostname in ("127.0.0.1", "localhost", "::1")
            and not parsed.username
            and not parsed.password
            and parsed.port
        ):
            os.environ["HTTPS_PROXY"] = value
            print("本次启动的 Ollama 将使用现有本机 HTTPS 代理。不会修改系统代理。")
    os.environ["NO_PROXY"] = ",".join(
        filter(None, (os.environ.get("NO_PROXY", ""), "localhost,127.0.0.1,::1"))
    )


def install():
    from gui import CFG, DEFAULT

    cli = find_cli()
    if os.environ.get("OLLAMA_HOST", "") not in (
        "",
        "localhost:11434",
        "127.0.0.1:11434",
        "http://127.0.0.1:11434",
        "http://localhost:11434",
    ):
        raise ValueError("检测到自定义服务地址。请确认 Ollama 使用本机默认端口。")
    print("本机模型安装助手 · 请先关闭连播面板。")
    if cli:
        print("复用已安装的 Ollama", cli)
    elif running():
        raise ValueError("服务已运行，但找不到 ollama.exe。请检查 PATH 并重新打开助手。")
    else:
        print("将下载约 2.1 GB 的官方 Ollama 安装包，核验 SHA-256 后打开安装向导。")
        print("缓存位置", CACHE)
    print("将拉取 qwen3.5:4b，约 3.3 GB。请确认磁盘空间充足。")
    print("保留已有模型目录。不会开启自动提交或访问课程。")
    if input("输入 Y 并按回车继续，其他输入取消  ").strip().upper() != "Y":
        print("已取消。")
        return
    if not cli:
        CACHE.mkdir(parents=True, exist_ok=True)
        exe = CACHE / f"OllamaSetup-{VERSION}.exe"
        download(URL, exe, SHA)
        subprocess.run([str(exe)], check=True)
        cli = find_cli()
        if not cli:
            raise ValueError("请完成官方安装。如使用自定义目录，请重新打开助手以刷新 PATH。")
    apply_proxy()
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"
    if not running():
        app = cli.with_name("ollama app.exe")
        if app.is_file():
            os.startfile(str(app))
    for _ in range(25):
        if running():
            break
        time.sleep(1)
    else:
        raise ValueError("请从开始菜单启动 Ollama，再双击助手。")
    print("正在拉取模型，下载期间请保持窗口打开。")
    subprocess.run([str(cli), "pull", MODEL], check=True)
    private_dir(STATE)
    cfg = {**DEFAULT, **load(CFG, {})}
    if cfg.get("model") and cfg["model"] != MODEL:
        print("保留原有模型设置。可在面板手动选择 " + MODEL)
    else:
        cfg.update(model=MODEL, submit=False)
        save(CFG, cfg)
        print("已填写模型名，自动提交关闭。")
    print("安装完成。保持 Ollama 运行，双击「一键开始.cmd」。")


if __name__ == "__main__":
    try:
        install()
    except (ValueError, OSError, EOFError, subprocess.CalledProcessError) as err:
        print("安装中止。", err)
        sys.exit(1)
