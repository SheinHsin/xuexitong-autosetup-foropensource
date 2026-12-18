"""Resumable, SHA-checked ranges from the same official GitHub release."""

import concurrent.futures
import contextlib
import hashlib
import http.client
import msvcrt
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

TOTAL = 2111474664
CHUNK = 8 * 1024 * 1024
COUNT = (TOTAL + CHUNK - 1) // CHUNK


def download(url, destination, expected, workers=10):
    path = Path(destination).with_suffix(".download.lock")
    with path.open("a+b") as guard:
        guard.seek(0)
        try:
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValueError("同一安装包正在其他窗口下载，请等待完成。") from exc
        _download(url, destination, expected, workers)


def _download(url, destination, expected, workers):
    destination = Path(destination)
    cache = destination.parent / (destination.stem + ".ranges")
    cache.mkdir(exist_ok=True)
    if cache.is_symlink():
        raise ValueError("请检查分段缓存位置")
    if destination.exists():
        with destination.open("rb") as f:
            h = hashlib.sha256()
            for buf in iter(lambda: f.read(1024 * 1024), b""):
                h.update(buf)
            if h.hexdigest() == expected:
                print("安装包已下载，SHA-256 核验通过。", flush=True)
                return
        raise ValueError("已有同名文件校验不符，请先检查缓存目录")
    if not 1 <= workers <= 12:
        raise ValueError("分段并发数量不合适")
    if not url.startswith("https://github.com/ollama/ollama/releases/download/"):
        raise ValueError("仅允许 Ollama 官方发布文件")
    lock = threading.Lock()
    cancelled = threading.Event()
    origin = [None, 0.0]
    progress = {}
    errors = {}

    def piece(i):
        return cache / f"{i:04}.chunk"

    def size(i):
        return min(CHUNK, TOTAL - i * CHUNK)

    # Reuse complete blocks from a legacy partial download without changing it.
    old = destination.with_suffix(".part")
    if old.is_file() and not (cache / "ignore-legacy").exists():
        try:
            with old.open("rb") as f:
                n = min(COUNT - 1, os.fstat(f.fileno()).st_size // CHUNK)
                for i in range(n):
                    if not piece(i).exists():
                        f.seek(i * CHUNK)
                        block = f.read(CHUNK)
                        if len(block) == CHUNK:
                            piece(i).write_bytes(block)
        except OSError:
            pass
    for i in range(COUNT):
        p = piece(i)
        if p.exists() and p.stat().st_size > size(i):
            raise ValueError("分段文件尺寸异常")
        progress[i] = p.stat().st_size if p.exists() else 0

    def request(link, start, end):
        req = urllib.request.Request(
            link,
            headers={
                "Range": f"bytes={start}-{end}",
                "Accept-Encoding": "identity",
                "User-Agent": "Ollama-Local-Setup/3.8.1",
            },
        )
        res = urllib.request.urlopen(req, timeout=25)
        dest = urllib.parse.urlsplit(res.geturl())
        if dest.scheme != "https" or dest.hostname not in (
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "github.com",
        ):
            res.close()
            raise ValueError("下载地址异常")
        if res.status != 206 or res.headers.get("Content-Range") != f"bytes {start}-{end}/{TOTAL}":
            res.close()
            raise ValueError("服务器未返回请求的分段")
        return res

    def get_link():
        with lock:
            if not origin[0] or time.monotonic() > origin[1]:
                with request(url, 0, 0) as r:
                    origin[:] = [r.geturl(), time.monotonic() + 1200]
            return origin[0]

    def fetch(i):
        p = piece(i)
        for attempt in range(10):
            if cancelled.is_set():
                return
            offset = p.stat().st_size if p.exists() else 0
            if offset == size(i):
                progress[i] = offset
                return
            start = i * CHUNK + offset
            end = i * CHUNK + size(i) - 1
            try:
                with request(get_link(), start, end) as res, p.open("ab") as f:
                    while offset < size(i) and not cancelled.is_set():
                        buf = res.read(min(128 * 1024, size(i) - offset))
                        if not buf:
                            raise OSError("分段连接中断")
                        f.write(buf)
                        offset += len(buf)
                        progress[i] = offset
                return
            except (OSError, ValueError, http.client.HTTPException) as exc:
                key = str(getattr(exc, "code", type(exc).__name__))
                errors[key] = errors.get(key, 0) + 1
                if key in ("403", "401", "618"):
                    with lock:
                        origin[0] = None
                if attempt == 9:
                    raise OSError(f"分段 {i} 下载失败（{key}），重开可续传") from None
                cancelled.wait(min(10, 1 + attempt))

    started = time.monotonic()
    initial = sum(progress.values())
    print(
        f"已保留 {initial / 1048576:.1f} MiB，{workers} 路分段下载。中断后重新运行可继续。",
        flush=True,
    )
    last = started
    prev = initial
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(fetch, i) for i in range(COUNT) if progress[i] < size(i)}
        try:
            while futures:
                done, futures = concurrent.futures.wait(
                    futures, timeout=5, return_when=concurrent.futures.FIRST_EXCEPTION
                )
                for item in done:
                    item.result()
                now = time.monotonic()
                current = sum(progress.values())
                rate = (current - prev) / max(now - last, 0.01)
                avg = (current - initial) / max(now - started, 0.01)
                eta = f"{(TOTAL - current) / avg / 60:.1f} min" if avg else "..."
                print(
                    f"{current / TOTAL * 100:5.1f}%  {current / 1048576:.1f}/{TOTAL / 1048576:.1f} MiB  {rate / 1048576:.2f} MiB/s  ETA {eta}  retries {dict(errors)}",
                    flush=True,
                )
                last, prev = now, current
        finally:
            cancelled.set()
    print("分段完成，正在合并并核验 SHA-256…", flush=True)
    combined = cache / "combined.tmp"
    h = hashlib.sha256()
    with combined.open("wb") as out:
        for i in range(COUNT):
            with piece(i).open("rb") as part:
                for buf in iter(lambda: part.read(1024 * 1024), b""):
                    h.update(buf)
                    out.write(buf)
    if h.hexdigest() != expected or combined.stat().st_size != TOTAL:
        # Do not trust invalid partial blocks in a later attempt.
        combined.unlink(missing_ok=True)
        for i in range(COUNT):
            piece(i).unlink(missing_ok=True)
        (cache / "ignore-legacy").touch()
        raise ValueError("文件校验不符，未运行安装包。请重新下载。")
    combined.rename(destination)
    print("SHA-256 OK  " + h.hexdigest(), flush=True)
    for i in range(COUNT):
        with contextlib.suppress(OSError):
            piece(i).unlink()
    with contextlib.suppress(OSError):
        (cache / "ignore-legacy").unlink(missing_ok=True)
        cache.rmdir()
