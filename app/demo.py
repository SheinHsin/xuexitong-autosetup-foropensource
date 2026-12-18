"""A local-only fake course. No real credentials, browser profiles or network traffic."""

from common import browser_opts
from selftest import tone

HOME = "https://mooc2-ans.xuexitong.com/mooc2-ans/mycourse/stu?courseid=100&clazzid=10&enc=DEMO"
CATALOG = "https://mooc2-ans.xuexitong.com/mooc2-ans/mycourse/studentcourse?courseid=100&clazzid=10"
PLAYER = "https://mooc1.chaoxing.com/mycourse/studentstudy?courseId=100&classId=10&chapterId=2"
FOOT = """<div class="chapter-title">离线模拟章节</div>
<div class="singleQuesId"><div class="Zy_TItle">【单选题】水结冰时是何种状态？</div>
<label><input type=radio name=one>固态</label><label><input type=radio name=one>气态</label></div>
<button class="btnSubmit" onclick="this.outerHTML='<h2 class=result>提交成功</h2>'">提交</button>
<button id=prevNextFocusNext disabled>下一节</button>"""


def demo_context(pw):
    # An empty user_data_dir asks Playwright for a new temporary profile.
    ctx = pw.chromium.launch_persistent_context(
        "", **browser_opts(pw), offline=True, service_workers="block", accept_downloads=False
    )
    rows = ""
    for n, title, count, css in (
        (1, "示例已学", 0, ""),
        (2, "模拟小节", 2, ""),
        (3, "示例未开放", 1, "locked"),
    ):
        link = PLAYER[:-1] + str(n)
        rows += f"""<div class="chapter_item {css}"><a class="clicktitle" target="_blank" href="{link}"><span class="catalog_name">{title}</span></a>
                <span class="catalog_task"><span class="catalog_points_yi">{count}</span></span></div>"""
    pages = {
        HOME: f'<h1>离线模拟课程</h1><iframe width=800 height=500 src="{CATALOG}"></iframe>',
        CATALOG: rows,
        PLAYER: f'<video controls src="{tone()}"></video>' + FOOT,
    }

    def serve(route):
        page = pages.get(route.request.url)
        if page is None:
            route.abort()
        else:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=page)

    ctx.route("**/*", serve)
    return ctx, HOME
