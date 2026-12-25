/* review-demo.js: demo mode + "Agent CLI preview" drawer, shared by the answer-collecting templates.
   SOURCE OF TRUTH. The templates are self-contained single files, so this code is inlined into each one
   between the review-demo:begin / review-demo:end markers by tools/sync-review-demo.py. Edit here, then run it.

   Demo mode is on when the URL has ?demo=1, when the page has a review:mode meta tag set to demo
   (no /api request is made at all then), or when the template's server probe fails (404, network error,
   non-JSON reply). In demo mode answers stay in localStorage only.

   Template wiring (see any template):
     RD.noApi()          true when the probe must be skipped (meta tag or ?demo=1)
     RD.demo()           switch to demo mode (probe failed or skipped)
     RD.init({body, after, rowClass, noteAfter, meta, closeMenu})
                         body(): the exact JSON the page submits to POST /api/submit/<page_id>
                         after: element the "Agent CLI preview" row is inserted after
     RD.changed()        call after every save; refreshes the open drawer */
(function(){
  if(window.ReviewDemo)return;
  var M=document.querySelector('meta[name="review:mode"]');
  var forced=!!(M&&/^demo$/i.test(M.getAttribute("content")||""))||/[?&]demo=1(?:&|$)/.test(location.search);
  var cfg=null,isDemo=false,dr=null,pre=null,note=null,metaLink=null,lastFocus=null;
  var CMD="review answers my-project --latest";
  var CSS=
    "#rd-drawer{position:fixed;z-index:60;top:0;right:0;bottom:0;width:min(460px,100vw);display:flex;flex-direction:column;"+
      "background:var(--paper,#fff);color:var(--ink,#1d2228);border-left:1px solid var(--chrome-line,var(--line,#dde1e6));"+
      "box-shadow:0 8px 32px rgba(0,0,0,.18);font:14px/1.45 'Inter Variable',Inter,'Segoe UI',system-ui,-apple-system,sans-serif}"+
    "#rd-drawer[hidden]{display:none}"+
    "#rd-drawer .rd-h{display:flex;align-items:center;gap:8px;padding:12px 12px 8px 16px;border-bottom:1px solid var(--chrome-line,var(--line,#dde1e6))}"+
    "#rd-drawer .rd-h b{flex:1;font-weight:650;font-size:15px}"+
    "#rd-drawer .rd-b{flex:1;overflow:auto;padding:12px 16px 16px}"+
    "#rd-drawer p{margin:0 0 10px;color:var(--ink-2,var(--muted,#5b6570));font-size:13px}"+
    "#rd-drawer .rd-l{display:flex;align-items:center;justify-content:space-between;margin:14px 0 6px;font-size:12px;font-weight:600;letter-spacing:.02em;text-transform:uppercase;color:var(--ink-3,var(--muted,#5b6570))}"+
    "#rd-drawer pre{margin:0;padding:10px 12px;border-radius:6px;background:var(--bg,#eef0f3);border:1px solid var(--chrome-line,var(--line,#dde1e6));"+
      "font:12.5px/1.5 ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace;white-space:pre-wrap;word-break:break-word;color:var(--ink,#1d2228)}"+
    "#rd-drawer pre.rd-cmd{white-space:pre;overflow:auto}"+
    "#rd-drawer button{font:inherit;color:inherit;cursor:pointer}"+
    "#rd-drawer .rd-c{border:1px solid var(--chrome-line,var(--line,#dde1e6));background:transparent;border-radius:5px;padding:2px 9px;font-size:12px;text-transform:none;letter-spacing:0;font-weight:500}"+
    "#rd-drawer .rd-c:hover,#rd-drawer .rd-x:hover{background:var(--hover,rgba(127,127,127,.12))}"+
    "#rd-drawer .rd-x{border:0;background:transparent;border-radius:6px;padding:4px 10px;font-size:13px}"+
    ".rd-note{font-size:12px;color:var(--ink-3,var(--muted,#5b6570));padding:2px 8px 6px}"+
    ".rd-meta{border:0;background:transparent;padding:0;margin:0;font:inherit;font-size:12px;color:var(--ink-3,var(--muted,#5b6570));cursor:pointer;text-decoration:underline;text-underline-offset:2px;white-space:nowrap;flex:none}"+
    ".rd-meta:hover{color:var(--ink,#1d2228)}"+
    "@media (max-width:760px){#rd-drawer{top:auto;left:0;width:auto;max-height:72vh;border-left:0;border-top:1px solid var(--chrome-line,var(--line,#dde1e6));border-radius:12px 12px 0 0}"+
      ".rd-meta{display:none}}"+
    "@media print{#rd-drawer,.rd-meta{display:none!important}}";
  function el(t,c,x){var n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n;}
  function body(){try{return cfg&&cfg.body?cfg.body():{};}catch(e){return {error:String(e)};}}
  function text(){return JSON.stringify(body(),null,2);}
  function copy(s,btn){
    function done(ok){btn.textContent=ok?"Copied":"Copy failed";setTimeout(function(){btn.textContent="Copy";},1400);}
    if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(s).then(function(){done(true);},function(){done(fallback(s));});
    else done(fallback(s));}
  function fallback(s){var t=el("textarea");t.value=s;t.style.position="fixed";t.style.opacity="0";document.body.append(t);t.select();
    var ok=false;try{ok=document.execCommand("copy");}catch(e){}t.remove();return ok;}
  function build(){
    if(dr)return;
    var st=el("style");st.textContent=CSS;document.head.append(st);
    dr=el("div");dr.id="rd-drawer";dr.hidden=true;dr.setAttribute("role","dialog");dr.setAttribute("aria-label","Agent CLI preview");
    var h=el("div","rd-h");h.append(el("b","","Agent CLI preview"));var x=el("button","rd-x","Close");x.type="button";x.onclick=close;h.append(x);
    var b=el("div","rd-b");
    b.append(el("p","","What an agent reads back after you answer. On a review server the page submits this JSON on every change; the agent fetches it with:"));
    var l1=el("div","rd-l");l1.append(el("span","","Command"));var c1=el("button","rd-c","Copy");c1.type="button";l1.append(c1);
    var cmd=el("pre","rd-cmd",CMD);c1.onclick=function(){copy(CMD,c1);};
    var l2=el("div","rd-l");l2.append(el("span","","Returns (this page, live)"));var c2=el("button","rd-c","Copy");c2.type="button";l2.append(c2);
    pre=el("pre","rd-json");c2.onclick=function(){copy(pre.textContent,c2);};
    var dn=el("p","rd-dn","Demo: answers stay in this browser. Nothing is sent anywhere.");dn.style.marginTop="12px";dn.hidden=true;
    b.append(l1,cmd,l2,pre,dn);dr.append(h,b);document.body.append(dr);
    dr.addEventListener("keydown",function(ev){if(ev.key==="Escape"){ev.stopPropagation();close();}});
  }
  function render(){if(pre)pre.textContent=text();if(dr)dr.querySelector(".rd-dn").hidden=!isDemo;}
  function open(){build();if(cfg&&cfg.closeMenu)try{cfg.closeMenu();}catch(e){}
    lastFocus=document.activeElement;render();dr.hidden=false;dr.querySelector(".rd-x").focus();}
  function close(){if(!dr||dr.hidden)return;dr.hidden=true;if(lastFocus&&lastFocus.focus)try{lastFocus.focus();}catch(e){}}
  function after(ref,n){if(ref&&ref.parentNode)ref.parentNode.insertBefore(n,ref.nextSibling);}
  function showDemo(){
    if(!cfg)return;
    if(!note){note=el("div","rd-note","Demo: answers stay in this browser");note.setAttribute("role","note");after(cfg.noteAfter||cfg.after,note);}
    if(!metaLink&&cfg.meta){metaLink=el("button","rd-meta","Demo · CLI preview");metaLink.type="button";metaLink.title="What an agent would read back";metaLink.onclick=open;
      cfg.meta.append(metaLink);}
    render();}
  window.ReviewDemo={
    noApi:function(){return forced;},
    isDemo:function(){return isDemo;},
    demo:function(){isDemo=true;showDemo();},
    init:function(c){cfg=c||{};build();
      var r=el("button",cfg.rowClass||"mrow");r.type="button";r.id="rd-open";r.title="The command an agent runs and the JSON it gets back";
      if((cfg.rowClass||"mrow")==="mrow"){var s=el("span","lab","Agent CLI preview");r.append(s);}else r.textContent="CLI preview";
      r.onclick=open;after(cfg.after,r);
      document.addEventListener("keydown",function(ev){if(ev.key==="Escape"&&dr&&!dr.hidden){close();}});
      if(isDemo||forced){isDemo=true;showDemo();}},
    changed:function(){if(dr&&!dr.hidden)render();},
    open:open,close:close,body:body
  };
})();
