"""Bind one home page to a same-course player across redirects and tabs."""

import time
from urllib.parse import urlsplit

from common import ROOT, digest, fits, load, route_kind, save, scope, study, trusted
from playwright.sync_api import Error as BrowserError

CAT = (ROOT / "catalog.js").read_text(encoding="utf-8")


def portal_click(page, name, action):
    """Only portal cards or its Courses tab. Never click a fuzzy match."""
    if not trusted(page.url) or urlsplit(page.url).hostname not in (
        "i.xuexitong.com",
        "i.chaoxing.com",
    ):
        return 0
    hits = []
    try:
        for frame in page.frames:
            if not trusted(frame.url):
                continue
            candidates = frame.evaluate_handle(
                r"""({name,action})=>{
                const clean=x=>(x||'').replace(/\s+/g,'').replace(/^[《]|[》]$/g,'');
                const sel=action==='menu'?'a,[role=tab],.courseMenu,.menubar li,[role=menubar] [role=menuitem][name="课程"],.menu-list-ul h3[title="课程"]':'.courseName,.course-name,.course-title,.courseTitle,.course_name,.course-cover,.course-list a,a[title],a[href*="/mycourse/stu"],.course-info a,.course-cover a';
                const hits=new Set();
                for(const e of document.querySelectorAll(sel)){
                    if(!e.getClientRects().length||e.closest('[hidden],.disabled,[aria-disabled=true]'))continue;
                    const wanted=action==='menu'?'课程':clean(name);
                    if(![e.title,e.innerText,e.getAttribute('aria-label')].some(t=>clean(t)===wanted))continue;
                    const a=e.closest('a,[role=tab],[role=menuitem],[onclick]')||e.querySelector('a')||e;
                    const href=a.getAttribute('href')||'';
                    if(a.matches('[download]'))continue;
                    if(href&&!href.startsWith('#')&&!/^javascript:/i.test(href)){
                        let u;try{u=new URL(href,location.href)}catch{continue}
                        if(u.protocol!=='https:'||u.username||u.password||u.port||!/(^|\.)(chaoxing|xuexitong)\.com$/.test(u.hostname))continue;
                    }
                    hits.add(a);
                }
                return Array.from(hits);
            }""",
                {"name": name, "action": action},
            )
            try:
                for h in candidates.get_properties().values():
                    if h.as_element() and h.as_element().is_visible():
                        hits.append(h.as_element())
                    else:
                        h.dispose()
            finally:
                candidates.dispose()
        if len(hits) == 1:
            hits[0].click(timeout=3000)
        return len(hits)
    finally:
        for el in hits:
            el.dispose()


def read_catalog(page, expected):
    if route_kind(page.url) != "catalog" or not fits(expected, page.url):
        return None, []
    choices = []
    args = dict(zip(("course", "clazz"), expected))
    for f in page.frames:
        if f != page.main_frame:
            if not trusted(f.url) and f.url not in ("about:blank", "about:srcdoc"):
                continue
            if any(x and y and x != y for x, y in zip(expected, scope(f.url))):
                continue
            parent = f
            visible = True
            while parent.parent_frame:
                handle = parent.frame_element()
                try:
                    visible = handle.is_visible()
                finally:
                    handle.dispose()
                if not visible:
                    break
                parent = parent.parent_frame
            if not visible:
                continue
        result = f.evaluate(CAT, args)
        if result["blocked"]:
            return None, None
        if result["rows"]:
            choices.append((f, result["rows"]))
    if len(choices) != 1:
        return None, []
    return choices[0]


class Entry:
    def __init__(self, box, opts):
        self.box = box
        self.opts = opts
        self.expected = scope(opts.url) if opts.url else (None, None)
        self.stable = None
        self.attempt = False
        self.revision = None
        self.changed = time.monotonic()
        self.portal_since = None
        self.tried_menu = False
        self.tried_card = False

    def _reset(self):
        self.revision = None
        for name in ("catalog.json", "open.json"):
            (self.box.path / name).unlink(missing_ok=True)

    def poll(self, pages):
        homes = [p for p in pages if route_kind(p.url) == "catalog" and fits(self.expected, p.url)]
        if len(homes) == 1:
            cur = scope(homes[0].url)
            self.expected = tuple(x or y for x, y in zip(self.expected, cur))
        players = [p for p in pages if study(p.url)]
        self.box.info["page_kind"] = "study" if players else "catalog" if homes else "other"
        self.box.info["frames"] = len((players or homes or pages)[0].frames)
        good = [p for p in players if fits(self.expected, p.url)]
        if len(good) == 1 and len(homes) <= 1 and all(scope(good[0].url)):
            self._reset()
            p = good[0]
            if self.opts.inspect:
                self.box.status("inspected", "已识别章节学习页，只检查模式未控制播放器或练习")
                return None
            if self.stable == (p, p.url):
                return p
            self.stable = (p, p.url)
            self.box.status("checking", "正在核对目标章节")
            return None
        self.stable = None
        if players:
            self._reset()
            self.box.status(
                "select", "课程或班级不一致、标识不全，或同一课程开了多个学习页。请核对标签。"
            )
            return None
        if len(homes) != 1:
            self._reset()
            target = getattr(self.opts, "course_name", "")
            if (
                not homes
                and target
                and not self.opts.inspect
                and not self.opts.demo
                and not self.tried_card
            ):
                if self.portal_since is None:
                    self.portal_since = time.monotonic()
                if time.monotonic() - self.portal_since >= 2:
                    try:
                        found = portal_click(pages[-1], target, "course")
                        if found:
                            self.tried_card = True
                            self.box.status(
                                "select",
                                "已点选目标课程，等待目录"
                                if found == 1
                                else "找到多门同名课程，请手动选择班级",
                            )
                            return None
                        if not self.tried_menu and time.monotonic() - self.portal_since >= 4:
                            self.tried_menu = True
                            portal_click(pages[-1], target, "menu")
                    except BrowserError:
                        self.tried_card = True
            self.box.status("select", "请登录并打开一个课程首页或目标章节，关闭多余课程标签")
            return None
        page = homes[0]
        try:
            frame, rows = read_catalog(page, self.expected)
        except BrowserError:
            self.box.status("checking", "等待目录加载")
            return None
        if rows is None:
            self._reset()
            self.box.status("select", "课程页需要本人登录或验证")
            return None
        if not rows:
            self._reset()
            self.box.status("select", "已识别课程入口，请在浏览器打开章节目录或直接点入小节")
            return None
        token = digest([self.box.run, self.expected, rows])
        now = time.monotonic()
        path = self.box.path / "catalog.json"
        if self.revision != token:
            self.revision = token
            self.changed = now
            save(path, {"revision": token, "rows": [{"n": i + 1, **r} for i, r in enumerate(rows)]})
        pending = [i for i, r in enumerate(rows) if r["status"] == "pending"]
        info = {"chapters": len(rows), "pending": len(pending)}
        if self.opts.inspect:
            self.box.status(
                "inspected", "已识别课程首页与目录，未点击任何章节。用 catalog 查看。", **info
            )
            return None
        if not all(self.expected):
            self.box.status("catalog", "缺课程或班级标识，请手动打开章节。", **info)
            return None
        if self.attempt:
            if now - self.attempt > 18:
                self.box.status(
                    "select", "已点击一次但未找到同课学习页，请在浏览器核对。不会重试。"
                )
            else:
                self.box.status("opening", "等待同课程、同班级的章节页")
            return None
        if now - self.changed < self.opts.settle:
            self.box.status("checking", "目录加载中，等待条目稳定")
            return None
        request = self.box.path / "open.json"
        req = load(request)
        if req:
            request.unlink(missing_ok=True)
            if req.get("revision") != token:
                self.box.status("catalog", "章节列表已变化，请重新选择", **info)
                return None
            i = req["index"]
        elif self.opts.first_unfinished and pending:
            i = pending[0]
        else:
            self.box.status(
                "catalog", "目录已就绪。请使用 catalog 和 open 序号，或在浏览器点入小节。", **info
            )
            return None
        if i < 0 or i >= len(rows) or rows[i]["status"] == "blocked":
            self.box.status("catalog", "该章节不可进入，请重新选择", **info)
            return None
        self.attempt = time.monotonic()
        try:
            f2, again = read_catalog(page, self.expected)
            if f2 != frame or again != rows:
                self.box.status("select", "目录已变化，请手动打开目标章节")
                return None
            handle = frame.evaluate_handle(
                CAT, {"index": i, "course": self.expected[0], "clazz": self.expected[1]}
            )
            try:
                target = handle.as_element()
                if target:
                    target.click(timeout=4000)
            finally:
                handle.dispose()
        except BrowserError:
            # A page change can detach the handle right after a successful click.
            pass
        self.box.status("opening", "已尝试打开选定的小节，等待章节页")
        return None
