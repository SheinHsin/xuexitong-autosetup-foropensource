"""Install and verify a local Ollama model for the Windows panel."""

import argparse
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


def models():
    """None means unavailable. An empty list means Ollama is ready but empty."""
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=3)
    try:
        conn.request("GET", "/api/tags")
        reply = conn.getresponse()
        if reply.status != 200:
            raise ValueError("本机 11434 端口未返回模型列表。请检查 Ollama 是否正常。")
        items = json.loads(reply.read(4 * 1024 * 1024))["models"]
        if not isinstance(items, list):
            raise TypeError
        return {m["name"] for m in items if not m.get("remote_host")}
    except ConnectionRefusedError:
        return None
    except (
        KeyError,
        TypeError,
        AttributeError,
        json.JSONDecodeError,
        http.client.HTTPException,
    ) as exc:
        raise ValueError("本机服务响应异常。请退出并重新打开 Ollama。") from exc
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
    os.environ["NO_PROXY"] = ",".join(
        filter(None, (os.environ.get("NO_PROXY", ""), "localhost,127.0.0.1,::1"))
    )
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"


def wait_ready(seconds):
    for _ in range(seconds):
        found = models()
        if found is not None:
            return found
        time.sleep(1)
    return None


def ensure_service():
    found = models()
    if found is not None:
        print("正在复用本机的 Ollama 服务。")
        return found
    if os.environ.get("OLLAMA_HOST", "").rstrip("/") not in (
        "",
        "localhost:11434",
        "127.0.0.1:11434",
        "http://127.0.0.1:11434",
        "http://localhost:11434",
    ):
        raise ValueError("检测到自定义服务地址。请先启动使用本机默认端口的 Ollama。")
    apply_proxy()
    cli = find_cli()
    if not cli:
        CACHE.mkdir(parents=True, exist_ok=True)
        exe = CACHE / f"OllamaSetup-{VERSION}.exe"
        if not exe.exists() and shutil.disk_usage(CACHE).free < 8 * 1024**3:
            raise ValueError("系统盘空间不足。请先腾出至少 12 GB，再双击安装包。")
        print("正在下载 Ollama 官方安装包，约 2.1 GB。请保持联网。")
        download(URL, exe, SHA)
        print("校验通过，正在安装 Ollama。请稍候。")
        subprocess.run(
            [str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], check=True
        )
        found = wait_ready(8)
        if found is not None:
            return found
        cli = find_cli()
    if not cli:
        raise ValueError("未找到 Ollama。请从开始菜单打开 Ollama 后重试。")
    print("正在启动本机 Ollama 服务。")
    app = cli.with_name("ollama app.exe")
    if app.is_file():
        os.startfile(str(app))
    else:
        subprocess.Popen(
            [str(cli), "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    found = wait_ready(45)
    if found is None:
        raise ValueError("Ollama 启动超时。请从开始菜单打开 Ollama 后重试。")
    return found


def pull():
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=180)
    try:
        conn.request(
            "POST",
            "/api/pull",
            body=json.dumps({"model": MODEL, "stream": True}),
            headers={"Content-Type": "application/json"},
        )
        reply = conn.getresponse()
        if reply.status != 200:
            raise OSError("Ollama 未能开始下载。请检查网络，或更新 Ollama 后重试。")
        last = -1
        for line in reply:
            event = json.loads(line)
            if event.get("error"):
                error = str(event["error"]).lower()
                if "space" in error or "disk full" in error:
                    raise ValueError("模型目录所在磁盘空间不足，请清理后重试。")
                if "version" in error or "upgrade" in error:
                    raise ValueError("当前 Ollama 版本过旧。请更新 Ollama 后重试。")
                raise OSError("模型下载中断。请检查网络后重试。")
            if event.get("status") == "success":
                return
            total = event.get("total") or 0
            done = event.get("completed") or 0
            if total > 100_000_000:
                percent = min(100, int(100 * done / total))
                if percent != last:
                    print(
                        f"下载模型 {percent}%　{done / 1e9:.2f} / {total / 1e9:.2f} GB", flush=True
                    )
                    last = percent
            elif event.get("status") == "verifying sha256 digest":
                print("模型下载完毕，正在校验文件。")
        raise OSError("模型下载未收到完成信号。")
    finally:
        conn.close()


def install(auto=False, check_local=False):
    from gui import CFG, DEFAULT

    original = load(CFG, {})
    if not isinstance(original, dict) or (CFG.exists() and load(CFG) is None):
        raise ValueError("已有配置无法读取。请检查 preferences.json，原文件未改动。")
    cfg = {**DEFAULT, **original}
    if not auto:
        print("将自动安装或复用 Ollama，并配置 qwen3.5:4b。首次约下载 5.4 GB。")
        if input("输入 Y 并按回车继续，其他输入取消  ").strip().upper() != "Y":
            print("已取消。")
            return
    found = models() if check_local else ensure_service()
    if found is None:
        raise ValueError("未检测到正在运行的本地服务。")
    target = cfg.get("model") or MODEL
    if target not in found and target != MODEL:
        raise ValueError("找不到你指定的模型。已保留原设置，请在「课程与设置」中检查模型名。")
    if target not in found:
        if check_local:
            raise ValueError("本机未安装目标模型。")
        for attempt in range(3):
            print(f"正在下载 {MODEL}，约 3.3 GB。第 {attempt + 1} 次尝试。")
            try:
                pull()
                break
            except (OSError, http.client.HTTPException, json.JSONDecodeError):
                if MODEL in (models() or set()):
                    break
                if attempt == 2:
                    raise ValueError(
                        "模型下载未完成。请检查网络和磁盘空间，再双击同一安装包。"
                    ) from None
                print("连接中断，稍后自动重试。")
                time.sleep(3 * (attempt + 1))
    else:
        print(f"本机已有 {target}，跳过下载。")
    if target not in (models() or set()):
        raise ValueError("未能确认模型已保存。请重新打开 Ollama 后再试。")
    if not cfg.get("model"):
        if load(CFG, {}) != original:
            raise ValueError("安装期间设置已更改，请关闭连播面板后重试。")
        private_dir(STATE)
        cfg.update(model=MODEL, submit=False)
        save(CFG, cfg)
    print(f"已确认本地模型 {target}，配置完成。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--auto", action="store_true")
    parser.add_argument("--check-local", action="store_true")
    args = parser.parse_args()
    try:
        install(args.auto, args.check_local)
    except (
        ValueError,
        OSError,
        EOFError,
        subprocess.CalledProcessError,
        http.client.HTTPException,
    ) as err:
        print("配置未完成。", err, flush=True)
        sys.exit(1)
