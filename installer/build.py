"""Build on Windows with Python 3.10+ and the .NET Framework 4.x compiler."""

import hashlib
import os
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BASENAME = "Xuexitong-3.9.0-win-x64"
EXE = DIST / (BASENAME + "-Setup.exe")
ZIP = DIST / (BASENAME + "-Portable.zip")
# Never walk the source directory: local browser profiles and answers may be present.
FILES = [
    "一键开始.cmd",
    "更换课程与设置.cmd",
    "配置本地模型.cmd",
    "离线自检.cmd",
    "使用说明.txt",
    "README.md",
] + [
    "app/" + name
    for name in [
        "app.py",
        "boot.py",
        "catalog.py",
        "catalog.js",
        "common.py",
        "demo.py",
        "dot.cmd",
        "engine.py",
        "gui.py",
        "integration.py",
        "localtest.py",
        "model_setup.py",
        "official_download.py",
        "preflight.py",
        "quiz.py",
        "requirements.txt",
        "screen.js",
        "selftest.py",
    ]
]


def build():
    DIST.mkdir(exist_ok=True)
    with ZipFile(ZIP, "w", compression=ZIP_DEFLATED) as z:
        for name in FILES:
            f = ROOT / name
            if f.is_symlink() or f.resolve() != f:
                raise ValueError(name)
            data = f.read_bytes()
            if name.endswith(".cmd"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            z.writestr(name, data)
    with ZipFile(ZIP) as z:
        assert z.namelist() == FILES and not z.testzip()
    csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run(
        [
            str(csc),
            "/nologo",
            "/target:winexe",
            "/r:System.Windows.Forms.dll",
            "/r:System.Drawing.dll",
            "/optimize+",
            "/platform:x64",
            "/codepage:65001",
            "/r:System.IO.Compression.dll",
            "/r:System.IO.Compression.FileSystem.dll",
            "/r:Microsoft.CSharp.dll",
            "/resource:" + ZIP.name + ",payload",
            "/out:" + EXE.name,
            "..\\installer\\Setup.cs",
            "..\\installer\\Window.cs",
        ],
        cwd=DIST,
        check=True,
    )
    manifest = "".join(
        hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n" for f in (EXE, ZIP)
    )
    (DIST / "SHA256SUMS.txt").write_text(manifest, encoding="ascii")
    print(manifest)


if __name__ == "__main__":
    build()
