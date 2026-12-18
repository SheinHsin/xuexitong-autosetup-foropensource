"""Walk one selected course, using visible UI and real media events."""

import re
import secrets
import time

from common import SCRIPT, digest, load, params, save, scope, study, trusted
from playwright.sync_api import Error as BrowserError
from quiz import (
    Changed,
    click,
    element,
    fill,
    matches,
    publish,
    request_model,
    reread,
    signature,
    validate,
)


def scan(page):
    if not study(page.url):
        raise Changed("已离开学习页")
    views = []
    visible = set()
    for f in page.frames:
        if f != page.main_frame:
            if f.parent_frame not in visible:
                continue
            el = f.frame_element()
            try:
                if not el.is_visible():
                    continue
            finally:
                el.dispose()
            if not trusted(f.url) and f.url not in ("about:blank", "about:srcdoc", ""):
                continue
        visible.add(f)
        views.append((f, f.evaluate(SCRIPT, {})))
    return views


def page_values(qs):
    return [
        item["values"]
        if item["kind"] == "text"
        else [o["n"] for o in item["options"] if o["selected"]]
        for item in qs
    ]


def identity(page, views):
    label = next((x["chapter"] for _, x in views if x["chapter"]), "")
    step = next((x["step"] for _, x in views if x["step"]), "")
    return digest([params(page.url), label, step]), " · ".join(
        dict.fromkeys(filter(None, (label, step)))
    )[:100] or "当前章节"


def point_at_video(page, frame, el):
    """Use viewport coordinates from Playwright, including nested and clipped frames."""
    el.scroll_into_view_if_needed(timeout=2200)
    rect = el.bounding_box()
    if not rect:
        return False
    vp = page.evaluate("()=>[innerWidth,innerHeight]")
    rects = [rect, {"x": 0, "y": 0, "width": vp[0], "height": vp[1]}]
    parent = frame
    while parent.parent_frame:
        host = parent.frame_element()
        try:
            visible = host.bounding_box()
            if not visible:
                return False
            rects.append(visible)
        finally:
            host.dispose()
        parent = parent.parent_frame
    x = max(r["x"] for r in rects)
    y = max(r["y"] for r in rects)
    w = min(r["x"] + r["width"] for r in rects) - x
    h = min(r["y"] + r["height"] for r in rects) - y
    if w < 10 or h < 10:
        return False
    page.mouse.move(x + 0.55 * w, y + 0.42 * h)
    return el.evaluate(
        "v=>v.matches('video:hover')||!!v.closest('.video-js')?.matches('.video-js:hover')"
    )


class Engine:
    # Seconds to observe the page after each attempt. The normal scan still
    # runs on every tick, including while waiting for the next retry.
    RETRY_DELAYS = (4, 6, 10)

    def __init__(self, page, box, opts):
        self.page, self.box, self.opts = page, box, opts
        self.scope = scope(page.url)
        self.status = box.status
        self.held = False
        self.finished = False
        self.key = None
        self.seen = set()
        self.submissions = set()
        self.filled_questions = set()
        self.completed_quizzes = set()
        self.next_wait = None
        self.quiz = None
        self.grace = opts.settle
        self.dialog_warning = None
        self.last_error = None
        self.recovery = None
        page.on("dialog", self.dialog)

    def dialog(self, d):
        q = self.quiz
        if (
            d.type == "confirm"
            and q
            and q.get("stage") == "sent"
            and not q.get("confirmed")
            and time.monotonic() - q["since"] < 10
            and (self.opts.submit or q.get("approved"))
            and re.fullmatch(
                r"\s*(?:是否|确定|确认|您确定|您确认|是否确认|请确认)?提交(?:答案|测验|作业)?(?:吗|么)?[?？!！。]?\s*",
                d.message,
            )
        ):
            q["confirmed"] = True
            d.accept()
        elif d.type == "alert" and re.fullmatch(r"\s*提交成功[!！。]?\s*", d.message):
            if q:
                q["receipt"] = True
            d.accept()
        else:
            self.dialog_warning = "网页弹出了额外提示，已取消，请在浏览器核对"
            d.dismiss()

    def hold(self, msg, photo=True):
        self.recovery = None
        self.held = True
        if photo and study(self.page.url):
            try:
                save(self.box.path / "screen.png", self.page.screenshot(type="png", timeout=3000))
            except BrowserError:
                pass
        self.status("paused", msg)

    def retry(self, now, reason):
        """Return True once per attempt; leave navigation and submission locks intact."""
        if self.recovery is None:
            self.recovery = {"attempts": 0, "next": now}
        state = self.recovery
        if now < state["next"]:
            return False
        n = state["attempts"]
        if n >= len(self.RETRY_DELAYS):
            self.hold(f"{reason}。自动尝试 {n} 次后仍无进展，已暂停。")
            return False
        state.update(attempts=n + 1, next=now + self.RETRY_DELAYS[n])
        self.status("checking", f"{reason}，正在自动恢复 {n + 1}/{len(self.RETRY_DELAYS)}。")
        return True

    def progressed(self):
        if self.recovery is not None:
            self.recovery = None
            self.status("checking", "已检测到新内容或播放进度，继续运行")

    def resume(self):
        self.recovery = None
        self.last_error = None
        self.dialog_warning = None
        self.held = False
        self.next_wait = None
        self.clear_quiz()
        self.since = time.monotonic()
        self.media = {}
        self.idle_since = None
        (self.box.path / "screen.png").unlink(missing_ok=True)
        self.status("checking", "已恢复，重新检查章节")

    def clear_quiz(self):
        if self.quiz and "progress" in self.quiz:
            self.quiz["progress"]["cancel"] = True
        self.box.clear_question()
        self.quiz = None

    def change(self, key, label, now):
        if self.key is not None and self.next_wait:
            if key in self.seen:
                self.hold("重复进入相同章节，已停止循环")
                return
            self.box.info["switches"] += 1
        self.progressed()
        self.key = key
        self.seen.add(key)
        self.box.info["lesson"] = label
        self.next_wait = None
        self.clear_quiz()
        self.since = now
        self.idle_since = None
        self.media = {}
        self.was_quiz = False
        self.status("checking", "等待章节加载")

    def playback(self, f, i, m, now):
        track = self.media.setdefault(
            (f, i), {"time": -1, "progress": now, "tries": 0, "attempt": -100, "ended": False}
        )
        hover = m["video"] and not getattr(self.opts, "no_hover", False)
        self.box.info["hover"] = "off" if not hover else "inside" if m["hover"] else "outside"
        if m["hidden"] and m["paused"]:
            self.retry(now, "课程标签在后台，请切回课程页")
            return
        if abs(track["time"] - m["time"]) > 0.05:
            if track["time"] >= 0 or not m["error"]:
                self.progressed()
            track.update(time=m["time"], progress=now, tries=0, ended=False)
        if m["error"] or now - track["progress"] > self.opts.stall:
            if self.retry(now, "播放器加载出错" if m["error"] else "播放进度停滞"):
                el = element(f, "video", i)
                try:
                    if hover and not m["hidden"]:
                        point_at_video(self.page, f, el)
                    el.evaluate("v=>{if(!v.ended && !v.error)v.play().catch(()=>{})}")
                finally:
                    el.dispose()
            return
        if hover and not m["hidden"] and not m["hover"] and now - track.get("pointed", -100) > 4:
            track["pointed"] = now
            el = element(f, "video", i)
            try:
                if point_at_video(self.page, f, el):
                    self.box.info["hover"] = "inside"
            finally:
                el.dispose()
        if m["paused"] and now - track["attempt"] >= 5:
            attempts = [t for t in track.get("recent", []) if now - t < 45]
            if len(attempts) >= 3:
                self.hold(
                    "视频反复暂停。请保持课程窗口在前台，把鼠标放在画面内，检查弹窗后点继续。",
                    False,
                )
                return
            track["recent"] = attempts + [now]
            track["attempt"] = now
            track["tries"] += 1
            el = element(f, "video", i)
            try:
                el.scroll_into_view_if_needed(timeout=2500)
                if not self.opts.sound:
                    el.evaluate("v=>v.muted=true")
                play = el.evaluate_handle(
                    "v=>v.closest('.video-js')?.querySelector('.vjs-big-play-button')||null"
                )
                try:
                    btn = play.as_element()
                    if btn and btn.is_visible() and m["time"] < 0.1:
                        btn.click(timeout=2400)
                    else:
                        el.evaluate("v=>{if(!v.ended && v.paused)v.play().catch(()=>{})}")
                finally:
                    play.dispose()
                if hover:
                    self.box.info["hover"] = (
                        "inside" if point_at_video(self.page, f, el) else "outside"
                    )
                    track["pointed"] = now
            finally:
                el.dispose()
        self.status(
            "playing", "正在播放或等待缓冲", seconds=int(m["time"]), duration=int(m["total"])
        )

    def record_fill(self, sig, answers):
        self.filled_questions.update(
            (self.key, sig, index) for index, value in enumerate(answers) if value is not None
        )
        self.box.info["filled"] = len(self.filled_questions)

    def prepare_quiz(self, f, x, now):
        qs = x["questions"]
        sig = signature(qs)
        q = self.quiz
        if not q or (q["sig"], q["frame"]) != (sig, f):
            self.progressed()
            self.clear_quiz()
            self.quiz = {
                "sig": sig,
                "frame": f,
                "id": secrets.token_hex(6),
                "url": self.page.url,
                "since": now,
                "stage": "loading",
                "overlay": x["overlay"],
            }
            self.status("checking", "正在核对题目")
            return
        if q["stage"] == "loading":
            if now - q["since"] < min(2, self.grace):
                return
            payload = publish(self.box, f, qs, q["id"], self.box.info["lesson"])
            for n, item in enumerate(qs, 1):
                if item["kind"] == "unsupported":
                    detail = item.get("issue") or "题型未适配"
                    if self.opts.ollama and detail == "未找到完整选项" and not item["options"]:
                        target = payload["questions"][n - 1]
                        kind = "multi" if re.search("多选|不定项", item["stem"]) else "single"
                        target.update(visual=True, kind=kind, read_only=True)
                        q["unbound"] = True
                        continue
                    self.hold(
                        f"第 {n} 题{detail}（识别到 {len(item['options'])} 项），请核对网页。"
                    )
                    return
            q["stage"] = "asking"
            if self.opts.ollama:
                q["progress"] = {}
                q["initial"] = page_values(qs)
                q["pending"] = request_model(self.opts.ollama, self.box, payload, q["progress"])
        if q["stage"] == "asking":
            answer = None
            skipped = []
            # The worker publishes its last reading before appending the answer.
            # Snapshot readiness first. A later completion waits until the next tick.
            model_ready = bool(q.get("pending"))
            readings = q.get("progress", {}).get("readings")
            if readings and q.get("written_readings") is not readings:
                save(self.box.path / "reading.json", {"id": q["id"], "items": readings})
                q["written_readings"] = readings
            reason = "请在课程网页中作答并核对，提交后会继续检测。"
            approval = self.box.path / "approved.json"
            if load(approval, {}).get("id") == q["id"]:
                approval.unlink(missing_ok=True)
                values = page_values(qs)
                try:
                    validate(qs, values)
                except ValueError:
                    q["manual_error"] = True
                else:
                    q.update(stage="review", answers=values, approved=True, since=now)
                    self.status("checking", "核对网页中的选项与输入")
                    return
            path = self.box.path / "answers.json"
            req = load(path)
            if req:
                path.unlink(missing_ok=True)
                if req.get("id") == q["id"]:
                    answer = req["answers"]
            elif model_ready:
                answer = q.pop("pending")[0]
                progress = q["progress"]
                skipped = progress.get("skipped", [])
                if page_values(qs) != q["initial"]:
                    answer = None
                    q["fallback"] = "作答期间网页选项已改变，已保留网页内容，请手动核对。"
                elif answer is None:
                    q["fallback"] = (
                        f"第 {progress.get('number', 1)} 题{progress.get('reason', '模型未响应')}，请手动核对。"
                    )
            elif "pending" in q:
                p = q["progress"]
                mode = p.get("mode", "准备读题")
                position = f"{p.get('number', 1)}/{len(qs)}"
                hint = f"本机模型正在{mode}  {position}，首次加载可能较慢。"
                if mode == "短答重试":
                    hint = f"{position}  {p.get('retry_reason', '输出不完整')}，正在仅重试这一题。"
                self.status(
                    "solving",
                    hint,
                    ticket=q["id"],
                )
                return
            if q.get("fallback"):
                reason = q["fallback"]
            if q.get("manual_error"):
                reason = "仍有空题或无法识别的选项，请检查网页后再次确认。"
            if answer is None:
                self.status("question", reason, ticket=q["id"], count=len(qs))
                return
            if skipped:
                # Never send a partial set through the auto-submit path, even
                # if the user enabled it for other, fully answered pages.
                count = len(qs) - len(skipped)
                if count:
                    q["stage"] = "filling"
                    fill(f, q["sig"], q["url"], answer, partial=True)
                    self.record_fill(q["sig"], answer)
                if q.get("unbound"):
                    self.held = True
                    self.status(
                        "paused",
                        "部分题目无法定位按钮，请点「查看识题」核对，并在网页完成后点继续。",
                        ticket=q["id"],
                    )
                    return
                numbers = "、".join(map(str, skipped[:8])) + ("等" if len(skipped) > 8 else "")
                issues = {row["issue"] for row in progress.get("readings", []) if row.get("issue")}
                issue = next(iter(issues)) if len(issues) == 1 else "请查看识题结果"
                q["fallback"] = (
                    f"已预填 {count}/{len(qs)}。第 {numbers} 题，{issue}。请核对并补全。"
                )
                q["stage"] = "asking"
                self.status("question", q["fallback"], ticket=q["id"], count=len(qs))
                return
            try:
                validate(qs, answer)
            except ValueError as exc:
                self.status("question", str(exc), ticket=q["id"])
                return
            q["stage"] = "filling"
            retried = [
                str(row["number"])
                for row in q.get("progress", {}).get("readings", [])
                if row.get("retry") and row.get("answer")
            ]
            prefix = f"第 {'、'.join(retried)} 题重试成功。" if retried else ""
            self.status("filling", prefix + "正在填写，并逐题核对选中状态")
            fill(f, q["sig"], q["url"], answer)
            q.update(stage="review", answers=answer, since=time.monotonic())
            self.record_fill(q["sig"], answer)
            self.status(
                "checking" if self.opts.submit else "review", "答案已填入，等待核对", ticket=q["id"]
            )
            return
        if q["stage"] == "review":
            if not self.opts.submit and not q.get("approved"):
                path = self.box.path / "approved.json"
                if load(path, {}).get("id") != q["id"]:
                    self.status(
                        "review",
                        "请核对网页中的答案，确认后可在面板提交本批。",
                        ticket=q["id"],
                    )
                    return
                path.unlink(missing_ok=True)
                values = page_values(qs)
                try:
                    validate(qs, values)
                except ValueError:
                    q.update(stage="asking", manual_error=True)
                    return
                q.update(approved=True, answers=values, since=now)
            if now - q["since"] < min(2, self.grace):
                return
            if not x["submit"]:
                if now - q["since"] > 8:
                    self.retry(now, "未找到唯一的练习提交按钮")
                return
            self.progressed()
            fresh = reread(f, q["sig"], q["url"])
            if (
                fresh["submitDialog"]
                or not fresh["submit"]
                or not matches(fresh["questions"], q["answers"])
            ):
                self.hold("页面或答案发生变化，取消提交")
                return
            nonce = (self.key, q["sig"])
            if nonce in self.submissions:
                self.hold("本次运行已经点过提交，禁止重复点击")
                return
            self.submissions.add(nonce)
            q.update(stage="sent", since=now)
            self.box.info["submit_clicks"] += 1
            self.status("submitting", "已请求提交，正在检查页面确认框")
            click(f, "submit")

    def quiz_progress(self, views, now):
        q = self.quiz
        if not q or q["stage"] not in ("sent", "review"):
            return False
        x = next((x for f, x in views if f == q["frame"]), None)
        if q.get("receipt") or (x and (x["result"] or x["cont"])):
            self.box.info["receipts"] += 1
            # An in-video question does not complete the end-of-lesson quiz.
            if not q["overlay"]:
                self.completed_quizzes.add((self.key, q["sig"]))
                self.was_quiz = True
            self.clear_quiz()
            self.idle_since = None
            self.status("checking", "已识别练习结果")
            return True
        if q["stage"] == "sent":
            if now - q["since"] > 18:
                self.hold("没有明确提交回执，请人工核对，不会重试提交")
                return True
            # A work frame may first confirm inside the quiz, then open a
            # distinct confirmation in the enclosing course page. Each is one-shot.
            owner = q["frame"]
            prompts = []
            while owner is not None:
                for f, view in views:
                    if f == owner and view["submitDialog"]:
                        action = (
                            "workConfirm"
                            if view["workConfirm"]
                            else "confirm"
                            if view["confirm"]
                            else None
                        )
                        prompts.append((f, action))
                owner = owner.parent_frame
            if len(prompts) == 1 and x:
                frame, action = prompts[0]
                if (
                    not action
                    or q.get("work_confirmed")
                    or (action == "confirm" and q.get("confirmed"))
                ):
                    return True
                if (
                    self.page.url != q["url"]
                    or signature(x["questions"]) != q["sig"]
                    or not matches(x["questions"], q["answers"])
                ):
                    self.hold("确认前题目或答案已变化，已停止提交")
                    return True
                if action == "workConfirm":
                    q["work_confirmed"] = True
                    self.status("submitting", "已识别页面上的「确认提交？」弹窗，正在确认")
                else:
                    self.status("submitting", "已识别练习确认框，正在确认")
                q.update(confirmed=True, since=now)
                click(frame, action)
                self.status("submitting", "已点击确认，等待平台回执")
                return True
        if x and q["overlay"] and not x["overlay"]:
            self.clear_quiz()
            self.status("checking", "随堂题已关闭，重新检查视频")
            self.media = {}
            return True
        if q["stage"] == "sent":
            return True
        if x and x["questions"] and signature(x["questions"]) == q["sig"]:
            return False
        if not x or not x["questions"]:
            self.hold("作答区变化，未看到明确结果，请核对提交状态")
            return True
        return False

    def tick(self):
        if self.held or self.finished:
            return
        try:
            self.step(time.monotonic())
            self.last_error = None
        except Changed as exc:
            self.hold(str(exc), False)
        except BrowserError:
            now = time.monotonic()
            if self.quiz and self.quiz["stage"] == "filling":
                self.hold("填写期间控件发生变化，已停止")
            elif self.quiz and self.quiz["stage"] == "sent":
                # A receipt may replace the iframe. Keep the original deadline
                # and the one-shot submission lock while waiting for it.
                if now - self.quiz["since"] > 18:
                    self.hold("提交期间页面连接中断，请核对结果，不会重试提交")
            elif self.last_error is not None and now - self.last_error > 12:
                self.retry(now, "网页结构持续变化或按钮不可用")
            elif self.last_error is None:
                self.last_error = now

    def step(self, now):
        if self.dialog_warning:
            return self.hold(self.dialog_warning, False)
        if not study(self.page.url) or scope(self.page.url) != self.scope:
            return self.hold("学习页、登录状态或课程标识有变化，已暂停", False)
        views = scan(self.page)
        self.box.info.update(
            page_kind="study",
            frames=len(views),
            players=sum(len(x["media"]) for _, x in views),
            question_count=sum(len(x["questions"]) for _, x in views),
            has_next=any(x["nav"] for _, x in views),
        )
        if any(x["guard"] or x["exam"] for _, x in views):
            return self.hold("检测到验证、任务限制或考试页面，请本人处理", False)
        key, label = identity(self.page, views)
        if key != self.key:
            if self.quiz and self.quiz["stage"] == "sent" and self.quiz_progress(views, now):
                return
            if self.key and self.next_wait and now - self.next_wait["since"] < min(2, self.grace):
                return
            return self.change(key, label, now)
        items = [(f, i, m) for f, x in views for i, m in enumerate(x["media"])]
        ready = [
            (f, x)
            for f, x in views
            if x["questions"]
            and not x["result"]
            and (self.key, signature(x["questions"])) not in self.completed_quizzes
        ]
        if self.next_wait:
            wait = self.next_wait
            conf = next((f for f, x in views if x["navConfirm"]), None)
            # The player and the chapter exercise can occupy different cards
            # under the exact same URL and heading. We never navigate while
            # ready contains an open quiz, so these questions are new.
            new_quiz = (
                wait["after_media"]
                and any(not view["overlay"] for _, view in ready)
                and all(m["ended"] for _, _, m in items)
            )
            new_media = any(not m["ended"] and not m["error"] for _, _, m in items)
            if (
                (new_quiz or new_media)
                and not conf
                and not any(view["submitDialog"] for _, view in views)
            ):
                self.progressed()
                self.next_wait = None
                self.box.info["switches"] += 1
                self.idle_since = None
                self.was_quiz = False
                self.status(
                    "checking",
                    "已进入本节测验，正在检查题目"
                    if new_quiz
                    else "已检测到新视频，正在检查播放器",
                )
                # Continue through the normal readiness and stability checks.
            elif conf and not wait["confirmed"]:
                wait["confirmed"] = True
                click(conf, "navConfirm")
                return
            else:
                loading_quiz = wait["after_media"] and any(x["quizPending"] for _, x in views)
                if now - wait["since"] > (45 if loading_quiz else 20):
                    if self.retry(now, "测验内容未加载" if loading_quiz else "尚未确认页面切换"):
                        # Only a specific quiz tab is safe to reselect. Never
                        # replay a relative Next click, which could skip a task.
                        targets = [f for f, view in views if view["quizTab"]]
                        if (
                            wait["after_media"]
                            and len(targets) == 1
                            and not loading_quiz
                            and not conf
                            and not ready
                            and not wait["confirmed"]
                            and not any(
                                v["submitDialog"] or v["overlay"] or v["result"] for _, v in views
                            )
                        ):
                            click(targets[0], "quizTab")
                elif loading_quiz:
                    self.status("switching", "已进入测验页面，等待题目加载")
                return
        if now - self.since < self.grace:
            return
        if self.quiz_progress(views, now):
            return
        for f, x in views:
            if x["cont"]:
                if now - getattr(self, "last_cont", -100) < 4:
                    return
                self.last_cont = now
                self.media = {}
                click(f, "cont")
                return
        for f, x in ready:
            if x["overlay"] or (self.quiz and f == self.quiz["frame"]):
                self.idle_since = None
                return self.prepare_quiz(f, x, now)
        if any(x["overlay"] for _, x in views):
            return self.hold("检测到未适配的随堂互动，请查看画面")
        if self.quiz:
            self.clear_quiz()
        for f, i, m in items:
            if m["ended"]:
                if not self.media.get((f, i), {}).get("ended"):
                    self.progressed()
                    self.box.info["ended"] += 1
                    self.media[(f, i)] = {
                        "ended": True,
                        "time": -1,
                        "attempt": -100,
                        "progress": now,
                        "tries": 0,
                    }
            else:
                self.idle_since = None
                return self.playback(f, i, m, now)
        if ready:
            self.idle_since = None
            return self.prepare_quiz(*ready[0], now)
        if self.idle_since is None:
            self.idle_since = now
            self.status("checking", "等待后续视频、任务点或章节练习")
        elapsed = now - self.idle_since
        if elapsed < self.grace:
            return
        result = self.was_quiz or any(x["result"] for _, x in views)
        if any(x["doc"] for _, x in views):
            return self.hold("本节还有课件，请在页面中阅读后切到下一步")
        if any(x["quizPending"] for _, x in views) and not result:
            if elapsed > 20:
                self.retry(now, "测验未加载或无法识别")
            return
        if not (items or result or any(x["intro"] or x["empty"] for _, x in views)):
            if elapsed > 18:
                self.retry(now, "未找到可播放内容或练习")
            return
        nav = next((f for f, x in views if x["nav"]), None)
        if not nav:
            if any(x["last"] for _, x in views):
                self.status("end", "已到目录末尾，请核对平台学习记录")
                self.finished = True
            elif elapsed > 15:
                self.retry(now, "未找到下一节或课程末尾")
            return
        if self.box.info["switches"] >= self.opts.limit:
            self.finished = True
            self.status("limit", "达到本次切换上限")
            return
        self.progressed()
        self.next_wait = {
            "since": now,
            "confirmed": False,
            "after_media": bool(items),
        }
        self.status("switching", "正在切换到下一步或下一节")
        click(nav, "nav")
