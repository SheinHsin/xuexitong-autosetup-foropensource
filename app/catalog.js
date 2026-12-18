// Read the rendered catalogue only. Click its own control, never build a signed URL.
({index=-1,course,clazz})=>{
  const visible=e=>!!e && !!e.getClientRects().length &&
    !e.closest('[hidden],[aria-hidden="true"]') &&
    (e.checkVisibility?e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}):getComputedStyle(e).visibility==='visible');
  const text=e=>(e?.innerText||e?.title||'').replace(/\s+/g,' ').trim();
  const blocked=Array.from(document.querySelectorAll('input[type=password],#quickCode,.geetest_panel,.captcha-wrapper,.chapterVideoFaceMaskDiv,[data-face-verification],.face-recognition,.examPaper')).some(visible);
  const matches=a=>{
    const raw=a?.getAttribute('href')?.trim();
    if (!raw||raw.startsWith('#')||/^javascript:/i.test(raw))return true;
    try{
      const u=new URL(raw, location.href);
      if(u.protocol!=='https:'||u.port||u.username||u.password||!/(^|\.)(chaoxing|xuexitong)\.com$/i.test(u.hostname)
         ||!/^\/(?:mooc[12]-ans\/)?mycourse\/studentstudy(?:new)?(?:\.html)?\/?$/i.test(u.pathname))return false;
      const entries=Array.from(u.searchParams);
      return [[course,/^courseid$/i],[clazz,/^cla(?:ss|zz)id$/i]].every(([v,re])=>{
        const target=entries.filter(([k])=>re.test(k));
        return !v || (target.length && target.every(([,val])=>v===val));
      });
    }catch{return false;}
  };
  const sel='.chapter_item,.posCatalog_select:not(.firstLayer),[data-chapter-id],.catalog_item';
  let rows=Array.from(document.querySelectorAll(sel)).filter(e=>visible(e)&&!e.querySelector(sel));
  if(!rows.length)rows=Array.from(document.querySelectorAll('a[href*="/mycourse/studentstudy" i]')).filter(visible);
  const out=rows.map(row=>{
    let control=row.matches('a')?row:row.querySelector('a.clicktitle,a[href*="/mycourse/studentstudy" i],.posCatalog_name,.catalog_name,[data-chapter-link]');
    if(control?.closest("a"))control=control.closest("a");
    const title=text(row.querySelector(".catalog_name,.posCatalog_name,.chapter-name")||control).slice(0,140);
    const count=text(row.querySelector(".catalog_points_yi .orangeNew,.catalog_points_yi,.jobUnfinishCount,.orangeNew"));
    const task=text(row.querySelector(".catalog_task,.task-status,.jobStatus"));
    const pending=/^\d+$/.test(count)?Number(count):null;
    const lock=!!row.closest('.lock,.locked,.disable,.disabled,[aria-disabled=true]') ||
      !!row.querySelector('.icon_lock,.icon_locked,.catalog_lock,.lock,[aria-disabled=true]') ||
      /未开放|未解锁|已锁定|未到开放时间|考试|交卷/.test(text(row));
    const open=visible(control)&&!!title&&!lock&&!control.matches('[download],:disabled')&&matches(control);
    const status=!open?'blocked':pending>0||/未完成|进行中|待学习/.test(task)?'pending':
       pending===0 || row.querySelector('.icon_Completed,.icon_completed')||/已完成|已学完/.test(task)?'done':'unknown';
    return {title,status,control};
  });
  if(index>=0)return !blocked&&out[index]&&out[index].status!=='blocked'?out[index].control:null;
  return {blocked,rows:out.map(({title,status})=>({title,status}))};
}
