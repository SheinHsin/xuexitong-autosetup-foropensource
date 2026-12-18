// Each call inspects one visible frame. Actions use transient element handles.
({op="read", i=0, j=0}) => {
  const all = (s, root=document) => Array.from(root.querySelectorAll(s));
  const visible = el => {
    if (!el || !el.getClientRects().length || el.closest('[hidden],[inert]')) return false;
    const excluded = el.closest('[aria-hidden="true"]');
    if (excluded) {
      // This chapter template removes its whole list from the accessibility
      // tree while painting ordinary radio buttons. Only allow those rows.
      const row = el.closest('li.before-after[role="radio"],li.before-after-checkbox[role="checkbox"]');
      if (!excluded.matches('ul.Zy_ulTop') || row?.parentElement!==excluded ||
          excluded.parentElement?.closest('[aria-hidden="true"]') ||
          !excluded.closest('.TiMu,.singleQuesId') ||
          !row.querySelector('label.before .num_option,label.before .num_option_dx')) return false;
    }
    if (el.checkVisibility && !el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility === 'visible';
  };
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const txt = el => clean(el?.innerText || el?.getAttribute("aria-label") || el?.title ||
    (el?.matches('input[type=button],input[type=submit]') ? el.value : ''));
  const shown = (s,r) => all(s,r).filter(visible);
  const first = (s,r) => shown(s,r)[0];
  const enabled = el => !!el && !el.closest(':disabled,.disabled,[aria-disabled=true],.locked,.lock');
  const unique = a => a.length === 1 ? a[0] : null;
  const safeButton = el => {
    if (!el || !enabled(el) || el.closest('[download], [target=_blank]')) return false;
    const a = el.closest('a[href]');
    if (!a || /^(#|javascript:)/i.test(a.getAttribute('href'))) return true;
    try {
      const u = new URL(a.href);
      const ids = url => Array.from(url.searchParams).map(([key,v])=>[key.toLowerCase().replace(/^clazzid$/,'classid'),v]);
      const base = new URL(location.href);
      return u.protocol==='https:' && !u.username && !u.password && !u.port
        && /(^|\.)(chaoxing|xuexitong)\.com$/i.test(u.hostname)
        && /^\/(?:mooc[12]-ans\/)?mycourse\/studentstudy(?:new)?(?:\.html)?\/?$/i.test(u.pathname)
        && ids(base).filter(([k])=>['courseid','classid'].includes(k)).every(([k,v])=>{
          const dest=ids(u).filter(([key])=>key===k);
          return dest.length>0 && dest.every(([,value])=>value===v);
        });
    } catch { return false; }
  };
  const video = shown('video,audio').filter(el=>!el.closest('.vjs-hidden,.vjs-ad-playing'));
  if (op==='video') return video[i] || null;
  const qSel = '.singleQuesId,.TiMu,.question-item[data-question-id],[data-questionid],.questionLi';
  const overlay = first('.ans-videoquiz,.tkTopic,.videoquiz,.video-quiz,[data-video-quiz-root]');
  let roots = shown(overlay ? '.tkItem,fieldset,'+qSel : qSel,overlay||document);
  roots = roots.filter(el=>!roots.some(p=>p!==el && el.contains(p)));
  if (overlay && !roots.length && first('.ans-videoquiz-opt,input[type=radio],input[type=checkbox]',overlay))
    roots=[overlay];
  const marker = '.num_option_dx,.num_option';
  const native = 'input[type=radio],input[type=checkbox]';
  const choiceRows = 'li.before-after,li.before-after-checkbox,.workTextWrap[qid],.answerBg,.Zy_ulTop li,.Cy_ulTop li,li[onclick*="addChoice"],li[onclick*="addMultipleChoice"]';
  const letter = el => (txt(el)||el.getAttribute('data-option')||el.getAttribute('data')||'').match(/^([A-Z])[.．、:：)）]?$/)?.[1];
  // Some chapter versions float the badge and text inside a zero-height row.
  // Bind only a complete A..N sequence in one question. Never click by coordinates.
  const letterRows = (root,title) => {
    const badges = shown('label,span,em,i,b,strong,div,a,button,p',root)
      .filter(e=>!title?.contains(e) && letter(e) && !e.closest('button[type=submit]'));
    const leaves = badges.filter(e=>!badges.some(c=>c!==e&&e.contains(c)));
    if(leaves.length<2 || leaves.length>26) return [];
    const records=[];
    for (const [idx,badge] of leaves.entries()) {
      if(letter(badge)!==String.fromCharCode(65+idx)) return [];
      let row=badge;
      while(row.parentElement && row.parentElement!==root &&
        !leaves.some(other=>other!==badge&&row.parentElement.contains(other))) {
        row=row.parentElement;
        if(row.matches(choiceRows+',li,[role=radio],[role=checkbox],.option-item')) break;
      }
      if(row===badge || row.contains(title) || row.querySelector('button[type=submit],input[type=submit]')) return [];
      if(!row.matches(choiceRows+',li,[role=radio],[role=checkbox],[onclick]') &&
          !row.querySelector(marker+','+native+',[onclick],label.before') && getComputedStyle(badge).cursor!=='pointer') return [];
      records.push({row,badge});
    }
    return records;
  };
  const fieldSel = 'textarea,input[type=text],input:not([type]),[contenteditable=true]';
  const figureId = root => {
    const parts = shown('img,svg,canvas,math',root).map(e=> {
      if(e.tagName==='IMG') return [e.currentSrc||e.src,e.alt,e.naturalWidth,e.naturalHeight];
      if(e.tagName==='CANVAS') {
        try{return e.toDataURL('image/png')}catch{return [e.width,e.height]}
      }
      return e.outerHTML;
    });
    let hash=2166136261;
    const data=JSON.stringify(parts);
    for(let k=0;k<data.length;k++)hash=Math.imul(hash^data.charCodeAt(k),16777619);
    return hash>>>0;
  };
  const readQuestion = root => {
    const title = first('.Zy_TItle,.newZy_TItle,.question-stem,.question-title,.mark_name,.tkTitle,.tkItem_title,.stem,[data-question-text],legend',root);
    const candidates = [
      choiceRows+',.ans-videoquiz-opt,.answer-option,.option-item',
      '[role=radio],[role=checkbox],label',
      marker,
      'input[type=radio],input[type=checkbox]'
    ];
    let rows=[];
    for(const sel of candidates) {
      rows=shown(sel,root).filter(e=>!e.matches('label')||e.control?.matches('input[type=radio],input[type=checkbox]'));
      rows=rows.filter(e=>!rows.some(p=>p!==e&&e.contains(p)));
      if(rows.length>=2) break;
    }
    let bound=[];
    const stem=txt(title)||txt(root).slice(0,2400);
    const choice=/单选|多选|不定项|判断|是非/.test(stem);
    if(choice) {
      bound=letterRows(root,title);
      if(bound.length>=2 && bound.length>=rows.length) rows=bound.map(b=>b.row);
      else bound=[];
    }
    const actions=[];
    const options=rows.map((row,n)=>{
      const badge=bound[n]?.badge;
      const m = row.matches(marker) ? row : row.querySelector(marker);
      const inp = row.matches('input') ? row : row.querySelector(native) || row.control;
      const badgeTarget = visible(m) ? m : badge;
      const click = visible(inp) ? inp : badgeTarget && getComputedStyle(badgeTarget).pointerEvents!=='none' ? badgeTarget : row;
      const label = row.querySelector('label.before,.before');
      const selected=Boolean(inp?.checked || [row,m,inp,badge,label].some(e=>e?.matches('.check_answer,.check_answer_dx,.checked,.selected,.check,.on,.active,.cur,[aria-checked=true],[aria-selected=true]')));
      const text = txt(row.matches(marker+',input') ? (row.closest('li,.answerBg,.workTextWrap,label')||inp?.labels?.[0]||row.parentElement) : row);
      actions.push(click);
      return {n:n+1,text,selected,locked:!visible(click)||!safeButton(click)||!!inp?.disabled||!!(m&&!enabled(m))||!!(badge&&!enabled(badge))};
    });
    const fields=shown(fieldSel,root).filter(e=>!e.readOnly&&enabled(e)&&!e.closest('.edui-toolbar,.edui-editor-toolbarbox'));
    let kind='unsupported';
    if (options.length>=2 && !fields.length) {
      if (/多选|不定项/.test(stem) || root.querySelector('input[type=checkbox],[role=checkbox],.num_option_dx')) kind='multi';
      else if (/单选|判断|是非/.test(stem)||root.querySelector('input[type=radio],[role=radio],.num_option')) kind='single';
    } else if(!options.length && fields.length && fields.length<=20) kind='text';
    if (/阅读理解|完形填空|连线题|排序题/.test(stem) || !stem || options.some(o=>o.locked)) kind='unsupported';
    const issue=kind!=='unsupported' ? '' : options.some(o=>o.locked) ? '选项不可操作' :
      choice && options.length<2 ? '未找到完整选项' : '题型或控件不明确';
    return {actions,fields, data:{stem, kind,options, issue, blanks:fields.length,
      values:fields.map(e=>e.isContentEditable?e.innerText:e.value),
      figure:figureId(root),visual:!!first('img,svg,canvas,math,.MathJax',root)||!!root.querySelector('[class*="cxsecret" i]')||/cxsecret/i.test(getComputedStyle(title||root).fontFamily+root.className+root.innerHTML.slice(0,4000))}};
  };
  if(op==='root')return roots[i]||null;
  if(op==='option'||op==='field') {
    if(!roots[i])return null;
    const q=readQuestion(roots[i]);
    return (op==='field'?q.fields:q.actions)[j]||null;
  }
  const buttons=shown('a,button,[role=button],input[type=button],input[type=submit],.btnSubmit,.nextChapter,#prevNextFocusNext,#right1');
  const buttonWith = (re,root) => unique(buttons.filter(el=>(!root||root.contains(el))&&safeButton(el)&&re.test(txt(el).replace(/\s/g,''))));
  const result=!!first('.newAnswerBx,.marking_cuo,.marking_dui,.marking_ban,.Zy_answer,.Py_answer,[data-quiz-status=completed],[data-quiz-completed=true]')
    || shown('#submitBack,#submitBack [role=alert],#submitBack p').some(e=>/提交成功|已成功提交|已提交[，。！\s]/.test(txt(e))&&!/未提交|失败|异常|未成功/.test(txt(e)))
    || shown('h1,h2,h3,.testTit_status,.mark_status,.workStatus,.score,.tips,.result,.answer_status,.submitSuccess,[data-quiz-status]').some(e=>/^(?:本次|作业|测验|练习|答题)?(?:已提交|已完成|提交成功|批阅中|待批阅|已批阅|本次得分)/.test(txt(e)));
  const guard = first('input[type=password],#quickCode,.nc-container .nc_scale,.geetest_panel,.captcha-wrapper,[id*=captcha] canvas,iframe[src*="captcha"],iframe[src*="faceverify" i],.chapterVideoFaceMaskDiv,.chapterVideoFaceQrMaskDiv,[data-face-verification],#fcqrimg,[data-login-required],.loginForm') ||
    first('#verifyCodeWin,#verifyCodeTipWin,#chapterVerificationCode,#chapterVerificationCodeTip') ||
    shown('[role=dialog],[role=alertdialog],[role=alert],.layui-layer,.vjs-modal-dialog-content,.popDiv,.maskDiv,.verification,.face-recognition,.alert,.modal,h1,h2').find(e=>/人脸(识别|验证|核验)|请.*(验证码|完成验证)|身份核验|安全验证|登录已失效|任务点.*未完成|尚未完成|异常播放|剩余答题次数|最后一次机会/.test(txt(e)));
  const exam=/\/(exam|examphone|examination|testpaper)(\/|$)/i.test(location.pathname) ||
    /在线考试|期末考试|期中考试|考试剩余|正在考试|考试系统/.test(document.title) ||
    !!first('.examCountDown,.exam-timer,#examTime,.examPaper');
  const submit=overlay ?
    unique(shown('.ans-videoquiz-submit,#videoquiz-submit,[data-video-quiz-submit],.videoquiz-submit',overlay).filter(safeButton)) || buttonWith(/^(提交|确定提交|提交答案)$/,overlay)
    : unique(shown('#submitWork,#submitTest,#workSubmit,.btnSubmit,[data-quiz-submit]').filter(e=>safeButton(e)&&/^(提交|提交作业|确认提交|提交答案|提交测验|保存并提交)$/.test(txt(e).replace(/\s/g,''))))
      ||buttonWith(/^(提交|提交作业|提交答案|提交测验)$/);
  const cont=overlay && (first('#videoquiz-continue,.ans-videoquiz-continue',overlay)||buttonWith(/^继续播放$/,overlay));
  // The mask, popup and button strip are one prompt. #workpopFocus may
  // contain the title only, with #popcontent and #popok as siblings.
  // Reject separate competing prompts. Never substitute the original submit button.
  const dialogs=shown('#confirmSubWin,#workpop,#workpopFocus,[role=dialog],[role=alertdialog],.layui-layer,.popDiv,.alertDialog,.ui-dialog,.dialog,.modal,.confirmBox,.popBox,.confirm-box,.zDialog,.alertBox,.popBottom')
    .filter(e=>/提交/.test(txt(e)));
  const dialog=unique(dialogs.filter(d=>!dialogs.some(other=>other!==d && d.contains(other))));
  const safePrompt=dialog && !dialogs.some(d=>/未答|未作答|漏答|未完成|未填|空题|剩余次数|最后一次|考试|交卷|验证|人脸|重新提交|重复提交|强制提交|提交失败/.test(txt(d)));
  const plainSubmit=e=>/^(?:是否)?(?:确定|确认)提交(?:本次练习|作业|答案|测验)?(?:吗)?[?？]?$/.test(txt(e).replace(/\s/g,''));
  const workBox=dialog && (dialog.closest('#workpop')||dialog.closest('#workpopFocus'));
  const isWork=workBox && (workBox.id==='workpopFocus'||workBox.querySelector('#popok,#popcontent'));
  const workOk=isWork && unique(shown('#popok',workBox));
  const workConfirm=safePrompt && workOk && safeButton(workOk) &&
    plainSubmit(unique(shown('#popcontent',workBox))) &&
    /^(提交|确定|确认提交|确定提交|确认)$/.test(txt(workOk).replace(/\s/g,'')) && workOk;
  const confirm=safePrompt && !isWork &&
    (dialog.id!=='confirmSubWin' || plainSubmit(first('#tipContent',dialog))) &&
    buttonWith(/^(确定|确认|确定提交|确认提交|确认提交作业|提交作业|提交答案|提交)$/,dialog);
  const nodeSel='.posCatalog_select:not(.firstLayer),#coursetree [id^="cur"]';
  const nodes=all(nodeSel).filter(e=>e.querySelector('.posCatalog_name,a')&&!e.querySelector(nodeSel));
  const active=nodes.find(e=>e.matches('.posCatalog_active,[aria-current=true]')||e.querySelector('.posCatalog_active,[aria-current=true]')) ||
    nodes.find(e=>e.id==='cur'+(new URL(location.href).searchParams.get('chapterId')||'__'));
  const titleEl=active?.querySelector('.posCatalog_name,.posCatalog_title,a');
  const step=first('.prev_title,.tabtags .curr,.tabtags .active,.tabtags .on,[role=tab][aria-selected=true]');
  const chapter=clean(titleEl?.title||txt(titleEl)||txt(first('#mainid .chapter-title,.chapterTitle,.chapter-title,.current-chapter')));
  const stepText=clean(step?.title||txt(step));
  const tabs=shown('.tabtags li,.tabtags a,[role=tab],.prev_ul li,.prev_next .prev_item')
    .filter(e=>!e.matches('.tabtags a')||!e.closest('li'))
    .filter(e=>/^(视频|章节测验|课后习题|课后练习|练习|随堂测验|测验)$/.test(clean(e.title||txt(e)).replace(/^[\s\d.、]+/,'')));
  const at=tabs.findIndex(e=>e===step||e.contains(step)||e.matches('.active,.curr,.on')||clean(e.title||txt(e))===stepText);
  const after=active?nodes[nodes.indexOf(active)+1]:null;
  const nextRow=after?.querySelector('.posCatalog_name,a');
  const navBtn=first('#prevNextFocusNext,#right1') || buttonWith(/^(下一节|下一章|下一小节|进入下一节|继续下一节|下一个任务点|下一任务点|下一章节|下节)$/);
  const intro=/^(学习目标|课程导学|导学|本节目标)$/.test(stepText);
  const go=(at>=0?tabs[at+1]:intro?tabs[0]:null) || navBtn || nextRow;
  const nav=safeButton(go)&&visible(go)&&!(/上一|选课|考试|提交|下一门|返回|未开放|锁定/.test(txt(go))) ? go : null;
  const navConfirm = unique(shown('.nextChapter').filter(e=>safeButton(e)&&/^(确定|下一节|继续下一节|进入下一节|下一章)$/.test(txt(e))));
  const quizTabs=shown('li[id^="dct"],.tabtags li,.prev_ul li,[role=tab]').filter(e=>
    safeButton(e) && !e.matches('.active,.curr,.on,.current,[aria-selected=true],[aria-current=true]') &&
    /^(?:\d+[.、]?)?(?:章节测验|课后习题|课后练习|随堂测验)$/.test(clean(e.title||txt(e)).replace(/\s/g,'')));
  const quizTab=unique(quizTabs.filter(e=>!quizTabs.some(child=>child!==e&&e.contains(child))));
  const target={submit,confirm,workConfirm,cont,nav,navConfirm,quizTab};
  if(op!=='read')return target[op]||null;
  const media=video.map(v=>({time:v.currentTime||0,total:Number.isFinite(v.duration)?v.duration:0,
    hover:v.matches('video:hover')||!!v.closest('.video-js')?.matches('.video-js:hover'),hidden:document.hidden,
    video:v.tagName==='VIDEO',paused:v.paused,ended:v.ended||!!v.closest('.vjs-ended'),error:v.error?.code||0}));
  return {guard:!!guard,exam,chapter,step:stepText,intro,media,overlay:!!overlay,
    result,questions:roots.map(r=>readQuestion(r).data),
    quizPending:!!first('.CeYan,.ans-work,iframe.ans-attach-ct[type=work],iframe[src*="/work/"]')||/测验|习题|练习/.test(stepText),
    doc:!!first('.insertdoc-online-ppt,.ans-insertdoc,.ans-insertdoc-online,#panView,.ans-attach-document'),
    last:!!active&&!after&&nodes.length>0 || !!navBtn&&!enabled(navBtn) ||
      !!first('[data-course-end],.course-end') || /已是最后一节|已到最后一节|已学完全部章节/.test(document.body?.innerText?.slice(-400)||''),
    empty:/^(暂无内容|本节暂无内容|暂无课程内容)$/.test(clean(document.body?.innerText)),
    nav:!!nav,navLabel:txt(nav).slice(0,55),navConfirm:!!navConfirm,quizTab:!!quizTab,cont:!!cont&&safeButton(cont),
    submit:!!submit,confirm:!!confirm,workConfirm:!!workConfirm,submitDialog:dialogs.length>0};
}
