"""Offline checks for the Windows-only convenience features."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from catalog import portal_click
from common import ROOT, SCRIPT, Mailbox, browser_opts, load, save
from engine import BrowserError, Engine
from playwright.sync_api import sync_playwright
from quiz import model_message, ollama
from selftest import ANS, QA, fixture, tone, until


def hover_test(b, path):
    ctx, p, _, opts = fixture(b, QA)
    frame = p.frames[-1]
    frame.evaluate("""()=>{
       const v=document.querySelector("video");
       v.style.width="390px"; v.style.height="190px";
       v.addEventListener('mouseleave',()=>v.pause());
       v.addEventListener('play',()=>{if(!v.matches('video:hover'))v.pause();});
    }""")
    r = Engine(p, Mailbox(path), opts)
    until(r, "playing")
    v = frame.locator("video").first
    p.wait_for_timeout(45)
    assert v.evaluate("v=>v.matches('video:hover')&&!v.paused"), r.box.last
    p.mouse.move(2, 2)
    p.wait_for_timeout(50)
    assert v.evaluate("v=>v.paused&&!v.ended")
    track = r.media[(frame, 0)]
    track["attempt"] -= 6
    track["pointed"] -= 6
    r.tick()
    p.wait_for_timeout(45)
    assert v.evaluate("v=>v.matches('video:hover')&&!v.paused")
    for _ in range(2):
        p.mouse.move(2, 2)
        p.wait_for_timeout(30)
        track["attempt"] -= 6
        track["pointed"] -= 6
        r.tick()
    assert r.held and "反复暂停" in r.box.last["message"], r.box.last
    ctx.close()
    print("PASS  嵌套视频悬停、指针移出真暂停、恢复和多次暂停保护")


def portal_test(b):
    ctx = b.new_context(offline=True, service_workers="block")
    p = ctx.new_page()
    ctx.route(
        "**/*",
        lambda r: r.fulfill(
            content_type="text/html; charset=utf-8",
            body="""<a href="#" class="course-name" onclick="window.picked=1">示例课程</a>
      <a class="course-name" href="#">示例课程（下）</a>""",
        ),
    )
    p.goto("https://i.chaoxing.com/base")
    assert portal_click(p, "示例课程", "course") == 1
    assert p.evaluate("window.picked") == 1
    p.evaluate(
        "()=>{window.picked=0;document.body.appendChild(document.querySelector('a').cloneNode(true))}"
    )
    assert portal_click(p, "示例课程", "course") == 2 and not p.evaluate("window.picked")
    ctx.close()
    print("PASS  课程名精确匹配、同名课程不点击")


def manual_test(b, path):
    ctx, p, base, opts = fixture(b, QA, False)
    p.goto(base + "2")
    box = Mailbox(path)
    r = Engine(p, box, opts)
    until(r, "question")
    ticket = r.quiz["id"]
    save(path / "approved.json", {"id": ticket})
    r.tick()
    assert "空题" in box.last["message"]
    f = p.frames[-1]
    f.locator("input[name=a]").nth(1).check()
    f.locator("input[name=tf]").first.check()
    f.locator("input[type=text]").fill("9")
    f.locator(".num_option_dx").first.click()
    save(path / "approved.json", {"id": ticket})
    until(r, "end")
    assert box.info["receipts"] == 1
    ctx.close()
    print("PASS  手动作答、空题拦截、单批核对与结果读取")


def circles():
    html = """<style>
        body{margin:0;font:16px Arial} .questionLi{padding-bottom:16px}
        label,span{display:inline-block;line-height:30px;width:30px;text-align:center;border:1px solid #999;
            border-radius:50%;margin:7px 15px 7px 0;cursor:pointer}
        .check_answer{background:blue;color:white} li{list-style:none}
        .flat{height:0;clear:both;position:relative;top:0} .flat>*{float:left}
        section:has(.flat){display:grid;grid-auto-rows:46px}
        </style><script>function selectRow(row){
           row.parentElement.querySelectorAll('.check_answer').forEach(x=>x.classList.remove('check_answer'));
           row.firstElementChild.classList.add('check_answer')
        }</script>"""
    for n in range(1, 5):
        kind = "判断题" if n == 4 else "单选题"
        stem = "2 + 2 = 4" if n == 4 else f"{n} + 1 = ?"
        html += f'<div class="questionLi singleQuesId"><div class="newZy_TItle font-cxsecret">{n}【{kind}】{stem}</div><section>'
        for letter, value in zip("ABCD", ["对", "错"] if n == 4 else [2, 3, 4, 5]):
            row, tag, cls = [
                ('li class="before-after"', "label", "fl before"),
                ('div class="flat"', "span", "badge"),
                ("div", "label", "circle"),
                ("div", "span", "num_option"),
            ][n - 1]
            html += f'<{row} onclick="selectRow(this)"><{tag} class="{cls}">{letter}</{tag}><a class="after">{value}</a></{row.split()[0]}>'
        html += "</section></div>"
    return html + '<button id=submitWork onclick="window.sent=true">提交</button>'


def circle_test(b, path):
    ctx, page, base, opts = fixture(b, circles(), True)
    page.goto(base + "2")
    page.evaluate("""()=>{
      const header=document.createElement('div');
      header.style='position:fixed;top:0;left:0;background:red;width:100%;height:42px;z-index:99';
      header.textContent='章节详情'; document.body.prepend(header);
      document.querySelector('iframe').style='margin-top:400px;height:1200px';
      window.scrollBy(0,450);
    }""")
    f = page.frames[-1]
    box = Mailbox(path)
    r = Engine(page, box, opts)
    opts.ollama = "test"

    def uncertain(model, mailbox, payload, progress):
        progress.update(skipped=[1])
        return [[None, [2], [3], [1]]]

    with patch("engine.request_model", side_effect=uncertain):
        until(r, "question")
    doc = load(path / "questions.json")
    assert [len(x["options"]) for x in doc["questions"]] == [4, 4, 4, 2]
    assert all(q["kind"] == "single" and q["visual"] and "image" in q for q in doc["questions"])
    assert "乱码" not in model_message(dict(doc["questions"][0], stem="乱码"), box)["content"]
    assert (
        box.info["filled"] == 3 and not box.info["submit_clicks"] and "3/4" in box.last["message"]
    )
    assert f.locator(".check_answer").all_text_contents() == ["B", "C", "A"]
    save(path / "approved.json", {"id": doc["id"]})
    r.tick()
    assert "空题" in box.last["message"] and not f.evaluate("!!window.sent")
    f.locator("label.before").first.evaluate("e=>e.setAttribute('aria-disabled','true')")
    assert f.evaluate(SCRIPT, {})["questions"][0]["kind"] == "unsupported"
    ctx.close()
    print("PASS  圆形字母选项、浮动布局、顶栏遮挡、单题跳过、锁定与空题保护")


def read_only_test(b, path, immediate=False):
    html = """<div class="singleQuesId"><h3 class="newZy_TItle">【单选题】读图</h3>
        <p>A 选项一</p><p>B 选项二</p></div><button id=submitWork>提交</button>"""
    ctx, page, base, opts = fixture(b, html, True)
    page.goto(base + "2")
    box = Mailbox(path)
    opts.ollama = "test"
    r = Engine(page, box, opts)
    responses = [
        {"stem": "完整题干", "options": ["A 选项一", "B 选项二"], "complete": True},
        {"confident": True, "answer": [2]},
    ]
    def finish_on_poll(model, mailbox, payload, progress):
        # Deterministically complete the model on the tick that observes its result.
        class Pending(list):
            def __bool__(self):
                if not len(self):
                    ollama(model, mailbox, payload, self, progress)
                return len(self) > 0

        return Pending()

    with patch("quiz.chat", side_effect=responses):
        if immediate:
            with patch("engine.request_model", side_effect=finish_on_poll):
                until(r, "paused")
        else:
            until(r, "paused")
    result = load(path / "reading.json")
    assert "查看识题" in box.last["message"] and result["id"] == box.last["ticket"]
    assert result["items"][0]["answer"] == [2]
    assert box.info["filled"] == box.info["submit_clicks"] == 0
    ctx.close()
    print("PASS  选项控件缺失时保留图像识题结果，不写入或提交")


def chapter_form():
    doc = """<style>.before-after{display:flex;align-items:center;height:45px}
    .num_option{display:inline-block;width:32px;line-height:32px;text-align:center}
    .check_answer{background:#126bee;color:white} .after{margin-left:12px}</style>
    <script>
    function addChoice(row){
      for(const badge of row.parentElement.querySelectorAll('.num_option'))
        badge.classList.toggle("check_answer",row.contains(badge));
    }
    </script>"""
    for n in range(1, 5):
        kind = "判断题" if n == 4 else "单选题"
        attr = "" if n == 4 else 'aria-hidden="true"'
        doc += f"""<div class="singleQuesId"><div class="TiMu newTiMu">
        <div class="Zy_TItle clearfix">{n}【{kind}】练习 {n}</div>
        <div class="clearfix"><ul class="Zy_ulTop w-top fl" tabindex="-1" {attr}>"""
        for key in "AB" if n == 4 else "ABCD":
            doc += f"""<li class="font-cxsecret before-after" onclick="addChoice(this);"
              qid="{n}" qtype="0" tabindex="0" role="radio" aria-label="{key} 选项">
              <label class="fl before"><span class="num_option choice{n}" tabindex="-1"
                name="answer{n}" data="{key}">{key}</span></label>
              <a class="fl after" tabindex="-1" href="javascript:void(0);">选项 {key}</a>
              <div class="clear"></div></li>"""
        doc += f'</ul><input type="hidden" name="answer{n}"></div></div></div>'
    return (
        doc
        + """
    <div class="ZY_sub clearfix">
      <a class="btnSave workBtnIndex" role=button onclick="parent.postMessage('unexpected-save','*')">暂时保存</a>
      <a class="btnSubmit workBtnIndex" role=button href="javascript:void(0);" onclick="
        parent.postMessage('submit-'+Array.from(document.querySelectorAll('.check_answer'),e=>e.innerText).join(''),'*');
        document.querySelector('#confirmSubWin').style.display='block'">提交</a>
    </div>
    <div class="AlertCon02" id="confirmSubWin" style="display:none" role="alertdialog">
      <div class="con03"><p id="tipContent" role="option">确认提交？</p>
      <div class="marTop30"><a class="bluebtn" role="button" href="javascript:void(0);" onclick="
        parent.postMessage('confirm','*');document.querySelector('#confirmSubWin').style.display='none';
        document.querySelector('#submitBack').style.display='block'">确定</a>
      <a class="btnGray_1" role="button" onclick="parent.postMessage('unexpected-cancel','*')">取消</a></div></div>
    </div><div id="submitBack" style="display:none"><p>提交成功</p></div>"""
    )


def cycle_test(b, path):
    ctx, p, base, opts = fixture(b, chapter_form(), True)

    def chapter(route):
        number = int(route.request.url.rsplit("=", 1)[-1])
        command = (
            "disabled" if number == 4 else f"""onclick="location.href='{base}{number + 1}'" """
        )
        route.fulfill(
            content_type="text/html; charset=utf-8",
            body=f"""
          <div class="chapter-title">实验章节 {number}</div>
          <video controls src="{tone()}" onended="document.querySelector('iframe').style.display='block'"></video>
          <iframe width=850 height=1100 style="display:none" src="https://mooc2-ans.chaoxing.com/work/q"></iframe>
          <button id="prevNextFocusNext" {command}>下一节</button>
          <script>onmessage=e=>sessionStorage.events=(sessionStorage.events||'')+e.data+','</script>""",
        )

    ctx.route(base + "*", chapter)
    p.goto(base + "3")
    box = Mailbox(path)
    opts.ollama = "test"
    r = Engine(p, box, opts)

    def model(name, mailbox, payload, progress):
        assert [len(q["options"]) for q in payload["questions"]] == [4, 4, 4, 2]
        assert all("image" in q and q["kind"] == "single" for q in payload["questions"])
        return [[[3], [3], [4], [2]]]

    with patch("engine.request_model", side_effect=model):
        until(r, "end", 30)
    assert p.evaluate("sessionStorage.events") == "submit-CCDB,confirm," * 2
    assert box.info["ended"] == 2 and box.info["switches"] == 1
    assert box.info["receipts"] == box.info["submit_clicks"] == 2 and box.info["filled"] == 8
    f = p.frames[-1]
    f.locator("ul.Zy_ulTop").first.evaluate("e=>e.style.display='none'")
    assert not f.evaluate(SCRIPT, {})["questions"][0]["options"]
    f.locator("#confirmSubWin").evaluate("e=>e.style.display='block'")
    f.locator("#tipContent").evaluate("e=>e.textContent='有未作答题目，确认提交？'")
    assert not f.evaluate(SCRIPT, {})["confirm"]
    ctx.close()
    print("PASS  两章连续播放、8 题点选、两次提交及确认、回执后切章、隐藏项与漏答保护")


def work_popup_test(b, path):
    # Chapter page hosts the final dialog, while the answers stay inside
    # a different, nested work frame. Leave the popup open after clicking.
    popup = """<div class="maskDiv" id="workpop" style="display:none">
      <div class="popDiv wid440 Marking">
       <div class="popHead" id="workpopFocus" role="alertdialog">提示</div>
       <p id="popcontent" class="popWord fs16 colorIn" tabindex="0">确认提交？</p>
       <div class="popBottom">
        <a href="javascript:;" id="popok" role="button" aria-label="确定" onclick="window.nok++">提交</a>
        <a href="javascript:;" id="popno" role="button" aria-label="取消" onclick="window.ncancel++">取消</a>
       </div></div></div>"""
    for case in ("page", "two", "changed"):
        form = chapter_form()
        if case == "two":
            form = form.replace(
                "document.querySelector('#submitBack').style.display='block'",
                "parent.postMessage('show','*')",
            )
        else:
            form = form.replace(
                "document.querySelector('#confirmSubWin').style.display='block'",
                "parent.postMessage('show','*')",
            )
        ctx, p, base, opts = fixture(b, form, True)
        p.goto(base + "2")
        p.evaluate(
            """html=>{
          document.body.insertAdjacentHTML('afterbegin',html);
          window.nok=window.ncancel=window.nsubmit=window.nconfirm=0;
          onmessage=e=>{
            if(e.data==='show')document.querySelector('#workpop').style.display='block';
            if(e.data==='confirm')window.nconfirm++;
            if(e.data.startsWith('submit-'))window.nsubmit++;
          }
        }""",
            popup,
        )
        f = p.frames[-1]
        box = Mailbox(path)
        r = Engine(p, box, opts)
        until(r, "question")
        save(path / "answers.json", {"id": r.quiz["id"], "answers": [[3], [3], [4], [2]]})
        until(r, "submitting")
        with patch("engine.scan", side_effect=BrowserError("Frame detached")):
            r.tick()
            assert not r.held and r.quiz["stage"] == "sent" and box.info["submit_clicks"] == 1
        if case == "two":
            r.tick()
        p.locator("#popok").wait_for(state="visible", timeout=2000)
        assert p.evaluate(SCRIPT, {})["workConfirm"]
        for warning in ["未答完，确认提交？", "确认重新提交？", "最后一次机会，确认提交？"]:
            p.locator("#popcontent").evaluate("(e,s)=>e.textContent=s", warning)
            assert not p.evaluate(SCRIPT, {})["workConfirm"]
        p.locator("#popcontent").evaluate("e=>e.textContent='确认提交？'")
        if case == "changed":
            f.locator(".check_answer").first.evaluate("e=>e.classList.remove('check_answer')")
            r.tick()
            assert r.held and not p.evaluate("nok") and "答案已变化" in box.last["message"]
        else:
            for _ in range(4):
                r.tick()
            assert p.evaluate("[nsubmit,nconfirm,nok,ncancel]") == [1, int(case == "two"), 1, 0]
            assert not box.info["receipts"] and not box.info["switches"]
            p.locator("#workpop").evaluate("e=>e.style.display='none'")
            f.locator("#submitBack").evaluate("e=>e.style.display='block'")
            until(r, "end")
            assert box.info["submit_clicks"] == box.info["receipts"] == 1
        ctx.close()
    print("PASS  页面二次提交、内外双层确认、弹窗滞留不重复、答案变化和警示拦截")


def retry_test(b, path):
    # Replay a truncated third answer using the real worker, response parser,
    # browser clicks, and final receipt. Only the loopback server is mocked.
    ctx, p, base, opts = fixture(b, chapter_form(), True)
    p.goto(base + "2")
    box = Mailbox(path)
    opts.ollama = "qwen3.5:4b"
    runner = Engine(p, box, opts)

    def response(content=None, stop="stop"):
        res = MagicMock(status=200)
        res.read.return_value = json.dumps(
            {
                "done_reason": stop,
                "message": {"content": json.dumps(content) if content is not None else ""},
            }
        ).encode()
        return res

    replies = []
    for n, ans in enumerate([1, 3, 2, 1], 1):
        rows = ["A 对", "B 错"] if n == 4 else ["A 甲", "B 乙", "C 丙", "D 丁"]
        replies.append(response({"stem": f"练习 {n}", "options": rows, "complete": True}))
        if n == 3:
            replies.append(response(stop="length"))
        replies.append(response({"confident": True, "answer": [ans]}))
    with patch("quiz.http.client.HTTPConnection") as client:
        client.return_value.getresponse.side_effect = replies
        until(runner, "end")
        calls = [json.loads(c.kwargs["body"]) for c in client.return_value.request.call_args_list]
        assert [c["think"] for c in calls] == [False, True] * 3 + [False, False, True]
        assert calls[5]["messages"][1] == calls[6]["messages"][1]
        assert box.info["filled"] == 4 and box.info["submit_clicks"] == box.info["receipts"] == 1
        assert p.frames[-1].locator(".check_answer").all_text_contents() == ["A", "C", "B", "A"]
    ctx.close()
    q = {
        "kind": "single",
        "visual": False,
        "stem": "sample",
        "options": [{"n": 1, "text": "甲"}, {"n": 2, "text": "乙"}],
    }
    bad = response({"confident": True, "answer": [99]})
    abstain = response({"confident": False, "answer": [1]})
    for responses, expected in [
        ([abstain], "模型明确表示不确定"),
        ([response(stop="length"), response(stop="length")], "短答仍被截断"),
        ([bad, bad], "重试后答案格式仍无效"),
        ([response(stop="length"), abstain], "模型明确表示不确定"),
    ]:
        with patch("quiz.http.client.HTTPConnection") as client:
            client.return_value.getresponse.side_effect = responses
            sink = []
            info = {}
            ollama(opts.ollama, box, {"questions": [q]}, sink, info)
            assert client.call_count == len(responses) and sink == [[None]]
            assert info["skipped"] == [1] and info["readings"][0]["issue"] == expected
    print("PASS  第 3 题截断后单题重试、四题回填并提交一次、拒答与无效结果保护")


def same_chapter_test(b, path):
    """Chapter 24.4 keeps the same URL and heading as its card is replaced."""
    ctx, page, base, opts = fixture(b, QA, True)
    opts.ollama = "test"
    heading = '<div class="chapter-title">24.4 示例</div><div class="prev_title">24.4 示例</div>'
    start = (
        heading
        + """
      <ul><li id="dct1">1 视频</li><li id="dct2">2 章节测验</li></ul>
      <div id="card"><video controls src="MEDIA"></video></div>
      <button id="prevNextFocusNext" onclick="advance()">下一节</button>
      <script>
      function advance(){
        sessionStorage.clicks = String(Number(sessionStorage.clicks||0)+1);
        if(window.stuck) return;
        if(document.querySelector('iframe')) { location.href='NEXTURL'; return; }
        document.querySelector('#card').innerHTML='<p class="ans-work">加载中</p>';
        window.loadQuiz=()=>document.querySelector('#card').innerHTML=
          '<iframe height=700 width=800 src="https://mooc2-ans.chaoxing.com/work/q"></iframe>';
      }
      </script>"""
    )
    start = start.replace("MEDIA", tone()).replace("NEXTURL", base + "8")
    end = (
        '<div class="chapter-title">24.5 下一节</div><video controls src="'
        + tone()
        + '"></video><button id="prevNextFocusNext" disabled>下一节</button>'
    )
    docs = {base + "7": start, base + "8": end}
    for link in docs:
        ctx.route(
            link,
            lambda route: route.fulfill(
                content_type="text/html; charset=utf-8", body=docs[route.request.url]
            ),
        )
    page.goto(base + "7")
    box = Mailbox(path)
    runner = Engine(page, box, opts)
    # Mimic an earlier interactive exercise in this video.
    until(runner, "playing")
    runner.was_quiz = True
    until(runner, "switching")
    previous = runner.key
    runner.next_wait["since"] -= 23
    runner.tick()
    assert runner.next_wait and not runner.held and page.evaluate("sessionStorage.clicks") == "1"
    assert "等待题目加载" in box.last["message"]
    runner.next_wait["since"] -= 23
    runner.tick()
    assert runner.recovery["attempts"] == 1 and page.evaluate("sessionStorage.clicks") == "1"
    page.evaluate("()=>window.loadQuiz()")
    page.frame_locator("iframe").locator(".singleQuesId").first.wait_for(timeout=4000)
    assert page.url == base + "7"
    with patch("engine.request_model", return_value=[ANS]) as model:
        until(runner, "submitting", seconds=5)
        assert runner.key == previous and runner.next_wait is None and runner.recovery is None
        until(runner, "end", seconds=12)
        assert model.call_count == 1
    assert box.info["switches"] == 2 and box.info["ended"] == 2
    assert box.info["receipts"] == box.info["submit_clicks"] == 1
    assert page.url == base + "8" and page.evaluate("sessionStorage.clicks") == "2"
    page.goto(base + "7")
    page.evaluate("""()=>{
       window.stuck=true; sessionStorage.clicks=0; window.reselect=0;
       document.querySelector('#dct2').onclick=()=>window.reselect++;
    }""")
    runner = Engine(page, Mailbox(path), opts)
    until(runner, "switching")
    runner.next_wait["since"] -= 21
    runner.tick()
    assert not runner.held and runner.recovery["attempts"] == 1
    for attempt in (1, 2, 3):
        runner.tick()
        assert not runner.held and runner.recovery["attempts"] == attempt
        assert page.evaluate("window.reselect") == attempt
        runner.recovery["next"] -= 11
        runner.tick()
    assert runner.held and page.evaluate("sessionStorage.clicks") == "1"
    assert page.evaluate("window.reselect") == 3 and "3 次" in runner.box.last["message"]
    runner.resume()
    until(runner, "switching")
    runner.next_wait["since"] -= 21
    runner.tick()
    assert runner.recovery["attempts"] == 1
    runner.recovery["next"] -= 11
    runner.hold("已按指令暂停自动操作", False)
    runner.tick()
    assert runner.held and runner.recovery is None and page.evaluate("window.reselect") == 4
    page.goto(base + "7")
    page.evaluate("""()=>{
        window.stuck=true;sessionStorage.clicks=0; window.reselect=0;
        document.querySelector('#dct2').onclick=()=>{
          if(++window.reselect===2){
            document.querySelector('#card').innerHTML='<iframe height=700 width=800 src="https://mooc2-ans.chaoxing.com/work/q"></iframe>';
          }
        }
    }""")
    opts.ollama = None
    runner = Engine(page, Mailbox(path), opts)
    until(runner, "switching")
    runner.next_wait["since"] -= 21
    runner.tick()
    runner.recovery["next"] -= 5
    runner.tick()
    until(runner, "question")
    assert not runner.recovery and not runner.next_wait and not runner.held
    assert page.evaluate("[window.reselect,sessionStorage.clicks]") == [2, "1"]
    assert runner.box.info["switches"] == 1 and not runner.box.info["submit_clicks"]
    page.goto(base + "7")
    runner = Engine(page, Mailbox(path), opts)
    until(runner, "switching")
    page.evaluate("""()=>{window.loadQuiz();document.body.insertAdjacentHTML('afterbegin',
        '<div role="dialog">请完成人脸验证</div>')}""")
    page.frame_locator("iframe").locator(".singleQuesId").first.wait_for(timeout=4000)
    runner.tick()
    assert runner.held and "验证" in runner.box.last["message"] and not runner.quiz
    ctx.close()
    print(
        "PASS  同地址视频转测验、第二次恢复成功、三次无变化暂停、下一节只点一次、手动暂停、验证拦截"
    )


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as tmp, sync_playwright() as pw:
        b = pw.chromium.launch(**browser_opts(pw))
        try:
            hover_test(b, Path(tmp))
            portal_test(b)
            manual_test(b, Path(tmp))
            circle_test(b, Path(tmp))
            read_only_test(b, Path(tmp))
            read_only_test(b, Path(tmp), immediate=True)
            cycle_test(b, Path(tmp))
            work_popup_test(b, Path(tmp))
            retry_test(b, Path(tmp))
            same_chapter_test(b, Path(tmp))
        finally:
            b.close()
        print("LOCAL OK")
