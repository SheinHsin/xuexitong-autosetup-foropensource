"""Network-isolated Chromium test with synthetic pages. No account needed."""

import base64
import io
import json
import time
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from common import ROOT, Mailbox, browser_opts, load, save, study, trusted
from engine import Engine
from playwright.sync_api import sync_playwright
from quiz import Changed, fill, ollama, signature, validate

import app


def tone():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(8000)
        fh.writeframes(b"\x00\x00" * 4400)
    return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()


def fixture(browser, qa, auto=True):
    ctx = browser.new_context(service_workers="block", offline=True)
    page = ctx.new_page()
    base = "https://mooc1.chaoxing.com/mycourse/studentstudy?courseId=17&classId=42&chapterId="
    one = (
        """<div class="chapter-title">1. 实验</div>
        <iframe src="https://mooc2-ans.chaoxing.com/cards" width="780" height="540"></iframe>
        <button id="prevNextFocusNext" onclick="location.href="""
        + "'"
        + base
        + "2'"
        + """">下一节</button>"""
    )
    two = """<div class="chapter-title">2. 练习</div><div class="prev_title">章节测验</div>
        <iframe height="700" width="800" src="https://mooc2-ans.chaoxing.com/work/q"></iframe>
        <button id="prevNextFocusNext" disabled>下一节</button>"""
    docs = {
        base + "1": one,
        base + "2": two,
        "https://mooc2-ans.chaoxing.com/cards": '<iframe width=720 height=450 src="https://mooc1.chaoxing.com/player"></iframe>',
        "https://mooc1.chaoxing.com/player": ('<video controls src="' + tone() + '"></video>') * 2,
        "https://mooc2-ans.chaoxing.com/work/q": qa,
    }

    def offline(route):
        doc = docs.get(route.request.url)
        if doc is None:
            route.abort()
        else:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=doc)

    ctx.route("**/*", offline)
    page.goto(base + "1")
    return (
        ctx,
        page,
        base,
        SimpleNamespace(settle=0.12, limit=5, submit=auto, stall=12, ollama=None, sound=False),
    )


QA = """<style>li{display:block}span{display:inline-block;padding:4px}.check_answer_dx{background:lime}</style>
<div class="singleQuesId"><div class="newZy_TItle">【单选题】1+1=?</div>
<ul class="Zy_ulTop"><li><label><input type="radio" name="a">1</label></li>
<li><label><input type="radio" name="a">2</label></li></ul></div>
<div class="questionLi singleQuesId"><h3 class="mark_name">【多选题】偶数</h3>
<div class="stem_answer">
<div class="answerBg"><span onclick="this.classList.toggle('check_answer_dx')" class="num_option_dx">A</span>2</div>
<div class="answerBg"><span onclick="this.classList.toggle('check_answer_dx')" class="num_option_dx check_answer_dx">B</span>3</div>
<div class="answerBg"><span onclick="this.classList.toggle('check_answer_dx')" class="num_option_dx">C</span>4</div></div></div>
<div class="TiMu"><div class="Zy_TItle">【判断题】图形是圆形吗？
<svg width="25" height="25"><circle cx="12" cy="12" r="10" /></svg></div>
<label><input type="radio" name="tf">对</label><label><input type="radio" name="tf">错</label></div>
<div class="singleQuesId"><div class="Zy_TItle">【填空题】三的平方</div><input type=text></div>
<button class="btnSubmit" onclick="if(confirm('确认提交吗？')) document.body.innerHTML='<h2 class=result>提交成功</h2>'">提交</button>"""
ANS = [[2], [1, 3], [1], ["9"]]


def until(r, goal, seconds=16):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        r.tick()
        state = r.box.last["state"]
        if state == goal:
            return
        if state in ("paused", "end", "limit"):
            break
        r.page.wait_for_timeout(80)
    raise AssertionError((goal, r.box.last))


def tests(browser, path):
    assert study("https://mooc1.chaoxing.com/mycourse/studentstudy?chapterId=1")
    assert not trusted("https://chaoxing.com.test.invalid/")
    assert not trusted("https://x@mooc1.chaoxing.com/")
    assert not trusted("http://i.chaoxing.com")
    ctx, page, base, opts = fixture(browser, QA)
    box = Mailbox(path)
    r = Engine(page, box, opts)
    until(r, "question")
    assert box.info["switches"] == 1 and box.info["ended"] == 2
    q = load(path / "questions.json")
    qs = q["questions"]
    assert [x["kind"] for x in qs] == ["single", "multi", "single", "text"]
    assert qs[2]["visual"] and (path / qs[2]["image"]).stat().st_size > 100
    responses = []
    for idx, answer in enumerate(ANS):
        if idx == 2:
            ocr = MagicMock(status=200)
            ocr.read.return_value = json.dumps(
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "stem": "图形是圆形吗？",
                                "options": ["A 对", "B 错"],
                                "complete": True,
                            }
                        )
                    }
                }
            ).encode()
            responses.append(ocr)
        response = MagicMock(status=200)
        response.read.return_value = json.dumps(
            {"message": {"content": json.dumps({"confident": True, "answer": answer})}}
        ).encode()
        responses.append(response)
    with patch("quiz.http.client.HTTPConnection") as client:
        client.return_value.getresponse.side_effect = responses
        result = []
        ollama("test", box, q, result)
        assert result == [ANS] and client.call_count == 5
        assert all(c.args == ("127.0.0.1", 11434) for c in client.call_args_list)
        image_req = client.return_value.request.call_args_list[2]
        assert json.loads(image_req.kwargs["body"])["messages"][1]["images"]
        analysis_req = json.loads(client.return_value.request.call_args_list[3].kwargs["body"])
        assert "图形是圆形吗" in analysis_req["messages"][1]["content"]
        assert analysis_req["messages"][1]["images"]
        client.return_value.getresponse.side_effect = ConnectionError
        ollama("test", box, q, result)
        assert result[-1] is None
    print("PASS  模拟本机模型响应、题图请求、失败回退")
    for bad in (
        [[1]],
        [[0], [1], [1], ["9"]],
        [[True], [1], [1], ["9"]],
        [[1], [1, 1], [1], ["9"]],
    ):
        try:
            validate(qs, bad)
            raise AssertionError("accepted invalid payload")
        except ValueError:
            pass
    save(path / "answers.json", {"id": "expired", "answers": ANS})
    r.tick()
    assert box.info["filled"] == 0
    save(path / "answers.json", {"id": q["id"], "answers": ANS})
    until(r, "end")
    assert box.info["receipts"] == box.info["submit_clicks"] == 1
    assert box.info["filled"] == 4
    assert not (path / "questions.json").exists()
    ctx.close()
    print("PASS  多层跨域页面、连续播放两段媒体、切章、截图、四种题型、批次校验、一次提交和回执")
    ctx, page, base, opts = fixture(browser, QA, False)
    page.goto(base + "2")
    r = Engine(page, Mailbox(path), opts)
    until(r, "question")
    doc = load(path / "questions.json")
    frame = page.frames[-1]
    frame.locator(".Zy_ulTop li").first.evaluate("li=>li.append(' changed')")
    try:
        fill(frame, signature(doc["questions"]), page.url, ANS)
        raise AssertionError("changed choices accepted")
    except Changed:
        pass
    r.tick()
    until(r, "question")
    new = load(path / "questions.json")
    assert new["id"] != doc["id"]
    save(path / "answers.json", {"id": new["id"], "answers": ANS})
    until(r, "review")
    r.tick()
    assert r.box.info["submit_clicks"] == 0 and r.box.info["filled"] == 4
    page.evaluate("history.replaceState(null,'','?courseId=18&classId=42&chapterId=2')")
    until(r, "paused")
    assert "课程" in r.box.last["message"]
    ctx.close()
    print("PASS  选项变化拒写、默认仅预填、跨课程停止")
    ctx, page, base, opts = fixture(browser, QA)
    page.evaluate("document.body.innerHTML='<div role=dialog>请完成人脸验证</div>'")
    r = Engine(page, Mailbox(path), opts)
    until(r, "paused")
    assert "验证" in r.box.last["message"]
    ctx.close()
    print("PASS  验证提示暂停")

    parent = (
        QA.split("<button")[0]
        + """<button id="submitWork"
      onclick="parent.postMessage('show','*')">提交</button>
      <script>onmessage=e=>{if(e.data==='receipt')document.body.innerHTML='<p class=testTit_status>已提交</p>'}</script>"""
    )
    ctx, page, base, opts = fixture(browser, parent, False)
    page.goto(base + "2")
    page.evaluate("""()=>{
      const d=document.createElement('div');
      d.id='workpop'; d.style.display='none'; d.className='popDiv';
      d.innerHTML='确认提交本次练习？<button>确定</button>';
      d.querySelector('button').onclick=()=>{
        document.querySelector('iframe').contentWindow.postMessage('receipt','*');
        d.remove();
      };
      document.body.prepend(d);
      onmessage=e=>{if(e.data==='show')d.style.display='block'};
    }""")
    r = Engine(page, Mailbox(path), opts)
    until(r, "question")
    ticket = r.box.last["ticket"]
    save(path / "answers.json", {"id": ticket, "answers": ANS})
    until(r, "review")
    save(path / "approved.json", {"id": "wrong"})
    r.tick()
    assert not r.box.info["submit_clicks"]
    save(path / "approved.json", {"id": ticket})
    until(r, "end")
    assert r.box.info["receipts"] == r.box.info["submit_clicks"] == 1
    ctx.close()
    print("PASS  单批复核、父层提交确认框、子页面回执")

    pop = """<div class="ans-videoquiz"><div class=tkItem>
    <span class=tkTitle>单选题：1+1</span><div class=ans-videoquiz-opt><input type=radio name=x>1</div>
    <div class=ans-videoquiz-opt><input type=radio name=x>2</div></div>
    <button id=videoquiz-submit onclick="this.style.display='none';this.nextElementSibling.style.display='block'">提交</button>
    <button id=videoquiz-continue onclick="this.parentElement.remove()" style="display:none">继续播放</button></div>"""
    ctx, page, base, opts = fixture(browser, pop + "<video controls src='" + tone() + "'></video>")
    page.goto(base + "2")
    page.locator(".prev_title").evaluate("e=>e.textContent='视频'")
    r = Engine(page, Mailbox(path), opts)
    until(r, "question")
    save(path / "answers.json", {"id": r.box.last["ticket"], "answers": [[2]]})
    until(r, "playing")
    assert r.box.info["submit_clicks"] == 1
    ctx.close()
    print("PASS  视频互动题、继续播放")

    ctx, page, base, opts = fixture(
        browser, QA.split("<button")[0] + "<button class=btnSubmit>提交</button>"
    )
    page.goto(base + "2")
    r = Engine(page, Mailbox(path), opts)
    until(r, "question")
    save(path / "answers.json", {"id": r.box.last["ticket"], "answers": ANS})
    until(r, "submitting")
    r.quiz["since"] -= 21
    until(r, "paused")
    assert r.box.info["submit_clicks"] == 1 and not r.box.info["receipts"]
    ctx.close()
    print("PASS  缺少提交回执时暂停，不重复提交")

    ctx, page, base, opts = fixture(browser, QA)
    box = Mailbox(path)
    ctx.route(
        "https://passport2.chaoxing.com/login",
        lambda r: r.fulfill(
            content_type="text/html",
            body='<img id="quickCode" width="80" height="80" src="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22%3E%3C/svg%3E"><input type=password>',
        ),
    )
    page.goto("https://passport2.chaoxing.com/login")
    assert app.login_code(page, box)
    data = (path / "login.png").read_bytes()
    assert int.from_bytes(data[16:20], "big") == int.from_bytes(data[20:24], "big") == 80
    page.goto(base + "1")
    assert not app.login_code(page, box) and not (path / "login.png").exists()
    ctx.close()
    print("PASS  模拟登录页只截取指定区域，离开后清除")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as tmp, sync_playwright() as pw:
        b = pw.chromium.launch(**browser_opts(pw))
        try:
            tests(b, Path(tmp))
        finally:
            b.close()
    print("SELFTEST OK")
