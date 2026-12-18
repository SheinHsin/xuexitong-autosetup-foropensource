"""Windows companion panel. The player runs in its own process."""

import ctypes
import os
import re
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from common import ROOT, STATE, load, private_dir, save

from app import status

CFG = STATE / "preferences.json"
DEFAULT = {
    "target": "",
    "hover": True,
    "auto": True,
    "sound": False,
    "model": "",
    "submit": False,
}
BG = "#f3f6f7"
INK = "#102f36"
SUB = "#4e666c"
ACC = "#006d63"
LIGHT = "#e0f3ed"
FONT = "Microsoft YaHei UI"
LABELS = {
    "starting": "启动浏览器",
    "opening": "打开页面",
    "login": "请本人登录",
    "select": "等待选择课程",
    "catalog": "选择起始小节",
    "checking": "检查页面",
    "playing": "正在播放",
    "switching": "切换小节",
    "paused": "已暂停",
    "question": "等待作答",
    "solving": "本机模型作答中",
    "filling": "正在填写",
    "review": "请核对答案",
    "submitting": "等待提交结果",
    "end": "到达目录末尾",
    "limit": "达到运行上限",
    "error": "启动或运行失败",
    "stopped": "已停止",
    "idle": "准备就绪",
    "inspected": "正在检查目录",
}


def duration(t):
    t = int(t or 0)
    return (f"{t // 3600:d}:" if t >= 3600 else "") + f"{(t // 60) % 60:02d}:{t % 60:02d}"


def worker_args(cfg):
    args = [
        str(Path(sys.executable).with_name("python.exe"))
        if sys.platform == "win32"
        else sys.executable,
        "-X",
        "utf8",
        "-u",
        str(ROOT / "app.py"),
        "run",
    ]
    if cfg["target"]:
        args += ["--course-name", cfg["target"]]
    if cfg["auto"]:
        args += ["--first-unfinished"]
    if cfg["sound"]:
        args += ["--sound"]
    if not cfg["hover"]:
        args += ["--no-hover"]
    if cfg["model"]:
        args += ["--ollama", cfg["model"]]
        if cfg["submit"]:
            args += ["--submit"]
    return args


def label(parent, text, size=10, color=INK, bold=False, **opts):
    return tk.Label(
        parent,
        text=text,
        font=(FONT, size, "bold" if bold else "normal"),
        bg=parent.cget("bg"),
        fg=color,
        bd=0,
        anchor="w",
        justify="left",
        **opts,
    )


def button(parent, title, fn, primary=False):
    return tk.Button(
        parent,
        text=title,
        command=fn,
        bd=0,
        relief="flat",
        cursor="hand2",
        padx=13,
        pady=8,
        font=(FONT, 10, "bold"),
        highlightthickness=0,
        bg=ACC if primary else "#e2ecec",
        fg="white" if primary else INK,
        activebackground="#125b54" if primary else "#cee2df",
        activeforeground="white" if primary else INK,
    )


class Panel:
    def __init__(self, root, mode):
        self.r = root
        self.child = None
        self.starting = 0
        self.s = {}
        self.settings = {**DEFAULT, **load(CFG, {})}
        root.title("学习通  ·  本地连播")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.unit = max(1, root.winfo_fpixels("1i") / 96)
        self.wrap = int(424 * self.unit)
        self.width = int(506 * self.unit)
        root.geometry(
            f"+{max(5, root.winfo_screenwidth() - self.width - 36)}+{max(3, int(54 * self.unit))}"
        )
        heading = tk.Frame(root, bg=INK)
        heading.pack(fill="x")
        label(heading, "学习通   /   本地连播", 15, "white", True).pack(
            side="left", padx=22, pady=17
        )
        label(heading, "WINDOWS    3.9.0", 9, "#a2d8d0", True).pack(side="right", padx=22)
        self.main = tk.Frame(root, bg=BG)
        self.main.pack(padx=20, pady=17, fill="x")
        self.name = label(self.main, "", 11, SUB, True, wraplength=self.wrap)
        self.name.pack(fill="x", pady=(0, 12))
        card = tk.Frame(self.main, bg="white", padx=16, pady=14)
        card.pack(fill="x")
        self.head = label(card, "准备就绪", 15, ACC, True)
        self.head.pack(fill="x")
        self.title = label(card, "", 11, INK, True, wraplength=self.wrap)
        self.title.pack(fill="x", pady=(8, 5))
        self.hint = label(card, "", 10, SUB, wraplength=self.wrap)
        self.hint.pack(fill="x")
        progress = tk.Frame(card, bg="white")
        progress.pack(fill="x", pady=(14, 0))
        self.time = label(progress, "00:00  /  --:--", 10, SUB)
        self.time.pack(side="right", padx=(10, 0))
        self.track = tk.Canvas(
            progress, height=8, width=int(217 * self.unit), bg="#dfe9e8", highlightthickness=0
        )
        self.track.pack(side="left", fill="x", expand=True)
        self.hover = label(card, "", 9, ACC)
        self.hover.pack(fill="x", pady=(5, 0))
        totals = tk.Frame(self.main, bg=BG)
        totals.pack(fill="x", pady=14)
        self.counters = []
        for i, text in enumerate(("播放结束", "自动切换", "预填题数", "练习回执")):
            totals.columnconfigure(i, weight=1, uniform="col")
            col = tk.Frame(totals, bg=BG)
            col.grid(row=0, column=i, sticky="ew")
            v = label(col, "0", 15, INK, True)
            v.pack()
            label(col, text, 9, SUB).pack()
            self.counters.append(v)
        controls = tk.Frame(self.main, bg=BG)
        controls.pack(fill="x")
        self.go = button(controls, "开始连播", self.primary, True)
        self.go.pack(side="left", expand=True, fill="x")
        self.reading = button(controls, "查看识题", self.show_reading)
        self.reading.pack(side="left", padx=(8, 0))
        self.stop = button(controls, "停止", lambda: self.send("stop"))
        self.stop.pack(side="left", padx=8)
        button(controls, "设置", self.config).pack(side="left")
        self.tip = label(self.main, "", 9, SUB, wraplength=self.wrap)
        self.tip.pack(fill="x", pady=(12, 0))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        if mode == "start" and not self.s["running"]:
            self.start()
        if mode == "settings":
            root.after(150, self.config)

    def show_reading(self):
        data = load(STATE / "reading.json", {})
        if not data.get("items") or data.get("id") != self.s.get("ticket"):
            messagebox.showinfo(
                "查看识题", "当前没有可核对的识别结果，请等待模型读题。", parent=self.r
            )
            return
        win = tk.Toplevel(self.r)
        win.title("识题结果  ·  请与网页原题核对")
        win.transient(self.r)
        scroll = ttk.Scrollbar(win)
        scroll.pack(side="right", fill="y")
        body = tk.Text(
            win,
            wrap="word",
            width=60,
            height=23,
            font=(FONT, 11),
            padx=18,
            pady=16,
            spacing2=4,
            yscrollcommand=scroll.set,
        )
        body.pack(fill="both", expand=True)
        scroll.configure(command=body.yview)
        body.tag_configure("title", foreground=ACC, font=(FONT, 11, "bold"))
        for item in data["items"]:
            mode = "截图识别" if item["visual"] else "网页文字"
            body.insert("end", f"第 {item['number']} 题  ·  {mode}\n", "title")
            body.insert("end", item.get("stem", "") + "\n")
            for opt in item.get("options", []):
                body.insert("end", "    " + opt + "\n")
            answer = item.get("answer")
            result = item.get("issue", "等待分析")
            if answer:
                shown = [chr(64 + a) if type(a) is int and a <= 26 else str(a) for a in answer]
                result = "模型建议  " + "、".join(shown)
                if item.get("retry"):
                    result += "  （" + item["retry"] + "，短答重试成功）"
            body.insert("end", result + "\n\n", "title")
        body.config(state="disabled")

    def start(self):
        s = status()
        if s["running"] or self.starting:
            return
        self.s = s
        with (STATE / "worker.log").open("wb") as log:
            self.child = subprocess.Popen(
                worker_args(self.settings),
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self.starting = 12
        self.go.configure(text="启动中", state="disabled")
        self.head.configure(text="启动浏览器")
        self.hint.configure(text="正在打开专用浏览器，请在官方页面登录。")

    def send(self, action):
        s = status()
        if s["running"] and s["run"] == self.s.get("run"):
            save(STATE / "control.json", {"action": action, "run": s["run"]})
            self.go.configure(state="disabled")
            self.stop.configure(state="disabled")

    def primary(self):
        s = self.s
        if not s.get("running"):
            self.start()
        elif s["state"] == "paused":
            self.send("resume")
        elif s["state"] in ("question", "review"):
            if messagebox.askyesno(
                "核对本批练习", "已在网页核对全部答案，确定向平台提交这一批吗？", parent=self.r
            ):
                fresh = status()
                if (
                    fresh.get("ticket") == s.get("ticket")
                    and s.get("ticket")
                    and fresh["running"]
                    and fresh["state"] == s["state"]
                ):
                    save(STATE / "approved.json", {"id": s["ticket"]})
        elif s["state"] == "catalog":
            self.pick()
        else:
            self.send("pause")

    def pick(self):
        listing = load(STATE / "catalog.json", {})
        rows = listing.get("rows", [])
        if not rows:
            return
        win = tk.Toplevel(self.r)
        win.title("选择可见小节")
        win.configure(bg=BG)
        win.transient(self.r)
        ls = tk.Listbox(
            win,
            font=(FONT, 10),
            width=51,
            height=12,
            selectbackground=ACC,
            bd=0,
            highlightthickness=0,
        )
        ls.pack(padx=15, pady=15, fill="both", expand=True)
        for i, row in enumerate(rows):
            st = {"pending": "待完成", "done": "已完成", "unknown": "未标注", "blocked": "不可用"}[
                row["status"]
            ]
            ls.insert("end", f"  {i + 1}    {st}    {row['title'][:36]}")
            if row["status"] == "blocked":
                ls.itemconfig(i, fg="#95a2a5")

        def choose():
            if ls.curselection():
                i = ls.curselection()[0]
                if rows[i]["status"] != "blocked":
                    save(STATE / "open.json", {"revision": listing["revision"], "index": i})
                    win.destroy()

        button(win, "进入所选小节", choose, True).pack(pady=(0, 14))
        ls.bind("<Double-Button-1>", lambda _e: choose())

    def refresh(self):
        self.r.after(800, self.refresh)
        try:
            s = status()
        except OSError:
            return
        if self.starting and not s["running"] and self.child and self.child.poll() is None:
            self.starting -= 1
            return
        if (
            self.starting
            and not s["running"]
            and self.child
            and self.child.poll() not in (None, 0)
            and s.get("state") != "error"
        ):
            messagebox.showerror(
                "启动失败", "浏览器或依赖未能启动，请先运行“离线自检.cmd”。", parent=self.r
            )
        self.starting = 0
        self.s = s
        run = s["running"]
        k = s["state"]
        if not run and k not in ("end", "error", "idle", "limit", "stopped"):
            k = "stopped"
        text = LABELS.get(k, k)
        self.name.configure(text="目标课程    " + (self.settings["target"] or "在浏览器选择")[:32])
        self.head.configure(
            text=text, fg="#ac5019" if k in ("paused", "error", "question") else ACC
        )
        self.title.configure(
            text=(
                s.get("lesson")
                or (
                    "请在专用浏览器中操作"
                    if run
                    else (
                        "已配置模型　" + self.settings["model"]
                        if self.settings["model"]
                        else "手动作答模式"
                    )
                )
            )[:55]
        )
        hint = s.get("message", "点击开始后，在学习通页面登录并打开课程。")
        if k == "catalog":
            hint = f"发现 {s.get('chapters', 0)} 个条目，明确待完成 {s.get('pending', 0)} 个。请选起始小节。"
        if k == "select" and "登录并打开" in hint:
            hint = "等待课程列表。未自动进入时，请手动打开目标课的章节目录。"
        if k == "question" and hint.startswith("请在课程网页中作答"):
            hint = "请在课程网页填好答案，再回此面板点「提交本批」。"
        if not run and k == "stopped":
            hint = "运行已停止。可重新开始，或通过设置更换课程。"
        self.hint.configure(text=hint)
        t = s.get("seconds", 0)
        total = s.get("duration", 0)
        self.time.configure(text=duration(t) + "  /  " + (duration(total) if total else "--:--"))
        self.track.delete("all")
        if total:
            self.track.create_rectangle(
                0, 0, self.track.winfo_width() * min(1, t / total), 8, fill=ACC, outline=""
            )
        pointer = {
            "inside": "播放器内",
            "outside": "未确认，请将鼠标放在画面内",
            "off": "未启用",
        }.get(s.get("hover"), "等待视频")
        self.hover.configure(
            text="悬停    " + (pointer if run and k == "playing" else "播放时检测")
        )
        for v, key in zip(self.counters, ("ended", "switches", "filled", "receipts")):
            v.configure(text=str(s.get(key, 0)))
        buttons = {
            "paused": "继续",
            "playing": "暂停",
            "switching": "暂停",
            "checking": "暂停",
            "solving": "暂停",
            "question": "提交本批",
            "review": "提交本批",
            "catalog": "选择小节",
        }
        self.go.configure(
            text=buttons.get(k, "请在网页操作") if run else "开始连播",
            state="normal" if not run or k in buttons else "disabled",
        )
        self.stop.configure(state="normal" if run else "disabled")
        self.reading.configure(
            state="normal"
            if run and s.get("ticket") and (STATE / "reading.json").is_file()
            else "disabled"
        )
        self.tip.configure(
            text=(
                "自动提交已开启。请保持课程标签在前台，遇到验证请本人处理。"
                if s.get("auto_submit")
                else "自动提交已关闭。请保持课程标签在前台。"
            )
            if run
            else "可在设置中修改课程、音量和本机答题模型。"
        )
        self.r.update_idletasks()
        self.r.geometry(str(self.width) + "x" + str(self.r.winfo_reqheight() + 6))

    def config(self):
        win = tk.Toplevel(self.r)
        win.title("连播设置")
        win.configure(bg="white", padx=19, pady=16)
        win.transient(self.r)
        win.resizable(False, False)
        win.grab_set()
        values = {
            k: (tk.BooleanVar if type(v) is bool else tk.StringVar)(win, value=v)
            for k, v in self.settings.items()
        }
        label(win, "课程与播放", 13, INK, True).pack(fill="x")
        label(win, "精确匹配课程名，留空则由你在网页选择", 9, SUB).pack(fill="x", pady=(6, 4))

        def field(key):
            ttk.Entry(win, textvariable=values[key], font=(FONT, 11), width=37).pack(
                fill="x", ipady=4, pady=(0, 7)
            )

        def check(key, text):
            tk.Checkbutton(
                win,
                text=text,
                variable=values[key],
                font=(FONT, 10),
                bg="white",
                fg=INK,
                activebackground="white",
                anchor="w",
                bd=0,
            ).pack(fill="x", pady=3)

        field("target")
        check("auto", "自动进入首个明确未完成的小节")
        check("hover", "播放时将浏览器指针停在视频上")
        check("sound", "保留网页播放器原音量")
        ttk.Separator(win).pack(fill="x", pady=12)
        label(win, "本机答题模型（可选）", 11, INK, True).pack(fill="x")
        label(win, "填已安装的 Ollama 模型名，留空时由你作答。", 9, SUB).pack(fill="x", pady=(5, 4))
        field("model")
        check("submit", "在获准的实验课程中自动提交模型答案")
        label(win, "更改下次启动时生效。请先核实模型答案。", 9, SUB).pack(fill="x", pady=7)

        def apply():
            cfg = {k: v.get() for k, v in values.items()}
            for key in ("target", "model"):
                cfg[key] = cfg[key].strip()
            if len(cfg["target"]) > 90 or cfg["target"].startswith("-") or "://" in cfg["target"]:
                messagebox.showerror("课程名无效", "只填写短课程名，不要填链接。", parent=win)
                return
            if cfg["model"] and (
                not re.fullmatch(r"[\w][\w.:/-]{0,90}", cfg["model"])
                or "cloud" in cfg["model"].lower()
            ):
                messagebox.showerror("模型名无效", "只支持本机模型名。", parent=win)
                return
            if cfg["submit"] and not cfg["model"]:
                messagebox.showerror("请选择模型", "没有配置模型时请关闭自动提交。", parent=win)
                return
            if (
                cfg["submit"]
                and not self.settings["submit"]
                and not messagebox.askokcancel(
                    "启用自动提交？",
                    "限允许自动化的教学实验。模型可能答错，网页提交后可能无法撤销。",
                    parent=win,
                )
            ):
                return
            self.settings = cfg
            save(CFG, cfg)
            win.destroy()

        button(win, "保存设置", apply, True).pack(fill="x", pady=5)

    def close(self):
        if self.starting and self.child and self.child.poll() is None:
            self.r.after(650, self.close)
            return
        if status()["running"]:
            if not messagebox.askokcancel(
                "停止连播？", "关闭面板将停止任务并关闭专用浏览器。", parent=self.r
            ):
                return
            self.send("stop")
        self.r.destroy()


if __name__ == "__main__":
    os.umask(0o077)
    private_dir(STATE)
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    panel = Panel(root, sys.argv[1] if len(sys.argv) > 1 else "idle")
    root.mainloop()
