"""Dependency-free checks, including the two domain families and both page types."""

import sys

from common import ROOT, fits, resume_record, route_kind, scope


def check():
    if sys.version_info < (3, 10):  # noqa: UP036
        raise ValueError("需要 Python 3.10+")
    for name in (
        "app",
        "catalog",
        "common",
        "engine",
        "quiz",
        "preflight",
        "selftest",
        "demo",
        "integration",
    ):
        compile((ROOT / (name + ".py")).read_text(encoding="utf8"), name + ".py", "exec")
    for name in ("screen.js", "catalog.js"):
        if not (ROOT / name).stat().st_size:
            raise ValueError("缺少页面检测脚本")
    url = "https://mooc2-ans.xuexitong.com/mooc2-ans/mycourse/stu?courseid=100&clazzid=10&enc=TEST"
    target = "https://mooc1.chaoxing.com/mycourse/studentstudy?courseId=100&classId=10&chapterId=1"
    if not (
        route_kind(url) == "catalog"
        and route_kind(target) == "study"
        and fits(scope(url), target)
        and not fits(scope(url), target.replace("Id=10&", "Id=11&"))
        and not route_kind(url + "&classid=5")
        and not route_kind(url.replace(".com/", ".com.invalid/"))
        and not route_kind(url.replace("https:", "http:"))
        and not route_kind(url.replace("stu?", "study-other?"))
        and not route_kind(url.replace("xuexitong", "fakexuexitong"))
        and "url" not in resume_record(url)
        and resume_record(target).get("url") == target
    ):
        raise ValueError("地址和课程标识测试未通过")
    print("CHECK OK | 脚本编译、入口与章节路由、班级核验、签名链接保护。未启动浏览器。")
