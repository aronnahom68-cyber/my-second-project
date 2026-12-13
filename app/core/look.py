"""How Market Desk looks and moves: the page's style sheet and the animated hero.

All the motion is drawing and CSS; it carries no logic. People who ask their system for less motion get a still page.
"""

CSS = """<style>
:root{--text:#f5f5f7;--muted:#86868b;--card:rgba(28,28,30,.62);--line:rgba(255,255,255,.07);
 --font:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text",Inter,"Helvetica Neue",Arial,sans-serif;
 --ease:cubic-bezier(.2,.75,.15,1)}
.stApp{background:#000;isolation:isolate}
/* the aurora: three slow, blurred lights drifting behind everything */
.stApp::before,.stApp::after{content:"";position:fixed;z-index:-1;pointer-events:none;border-radius:50%;
 filter:blur(90px);will-change:transform;opacity:.55}
.stApp::before{width:62vmax;height:62vmax;left:-18vmax;top:-30vmax;
 background:radial-gradient(circle at 50% 50%,rgba(41,151,255,.55),rgba(41,151,255,0) 62%);
 animation:drift1 34s ease-in-out infinite alternate}
.stApp::after{width:56vmax;height:56vmax;right:-20vmax;top:-12vmax;
 background:radial-gradient(circle at 50% 50%,rgba(162,89,255,.42),rgba(255,55,95,.18) 45%,rgba(0,0,0,0) 66%);
 animation:drift2 41s ease-in-out infinite alternate}
[data-testid="stAppViewContainer"]::before{content:"";position:fixed;z-index:-1;pointer-events:none;width:48vmax;
 height:48vmax;left:30vw;top:55vh;border-radius:50%;filter:blur(100px);opacity:.35;
 background:radial-gradient(circle,rgba(255,159,10,.35),rgba(48,209,88,.12) 50%,rgba(0,0,0,0) 68%);
 animation:drift3 47s ease-in-out infinite alternate}
@keyframes drift1{0%{transform:translate(0,0) scale(1)}50%{transform:translate(22vw,12vh) scale(1.15)}
 100%{transform:translate(8vw,30vh) scale(.95)}}
@keyframes drift2{0%{transform:translate(0,0) scale(1)}50%{transform:translate(-26vw,22vh) scale(1.2)}
 100%{transform:translate(-8vw,46vh) scale(.9)}}
@keyframes drift3{0%{transform:translate(0,0) scale(1)}50%{transform:translate(-30vw,-20vh) scale(1.25)}
 100%{transform:translate(18vw,-38vh) scale(1)}}
[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stBottom"]>div{background:transparent!important}
.stApp p, .stApp label, .stApp input, .stApp button p, .stApp li, .md{font-family:var(--font);
 -webkit-font-smoothing:antialiased}
#MainMenu, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], footer{display:none!important}
[data-testid="stMainBlockContainer"]{max-width:1160px;padding-top:1rem;padding-bottom:4rem}
div[data-stale="true"], .stale-element{opacity:1!important;transition:none!important}
.st-key-keeper{display:none!important}

/* top bar and ticker tape */
.md-top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;color:var(--text)}
.md-brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px;letter-spacing:-.01em}
.md-logo{width:22px;height:22px;border-radius:7px;animation:spin 14s linear infinite;
 background:conic-gradient(from var(--ang),#2997ff,#a259ff,#ff375f,#ff9f0a,#30d158,#2997ff);
 box-shadow:0 0 18px rgba(41,151,255,.45)}
.md-status{display:flex;gap:8px;flex-wrap:wrap}
.md-today{margin-left:12px;font-weight:500;font-size:14px;color:var(--muted)}
.md-agenda{margin:6px 0 18px;padding:16px 18px;border-radius:20px;background:rgba(28,28,30,.55);
  border:1px solid var(--line);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);animation:rise .6s both}
.md-agenda .k{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:6px}
.md-agenda .d{font-weight:600;color:var(--text);margin:10px 0 4px;font-size:15px}
.md-agenda .d span{color:var(--muted);font-weight:500;margin-left:6px}
.md-agenda .r{display:grid;grid-template-columns:78px 56px 1fr auto;gap:10px;align-items:baseline;padding:5px 0;
  border-top:1px solid rgba(255,255,255,.05);font-size:14px}
.md-agenda .t{color:var(--text);font-variant-numeric:tabular-nums}
.md-agenda .w{font-weight:600;font-size:12px;letter-spacing:.04em;text-transform:uppercase}
.md-agenda .h{color:var(--text)}
.md-agenda .s{color:var(--muted);font-size:12px;text-align:right}
@media (max-width:640px){.md-agenda .r{grid-template-columns:68px 1fr;row-gap:2px}
  .md-agenda .w{display:none}.md-agenda .s{grid-column:2;text-align:left}}
.md-splash{min-height:70vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;
  font-size:22px;font-weight:600;color:var(--text);animation:rise .8s both}
.md-splash .md-logo{width:34px;height:34px}
.st-key-slow{display:flex;justify-content:center;opacity:0;animation:rise .6s 6s forwards}
.md-gate{max-width:760px;margin:40px auto 10px;animation:rise .7s both}
.md-gate ul{margin:18px 0 6px;padding-left:20px;color:var(--text);line-height:1.7;font-size:16px}
.md-gate li{margin-bottom:6px}
.st-key-gate{max-width:760px;margin:0 auto}
.st-key-legal button p{font-size:12.5px!important;color:#8e8e93!important;text-decoration:underline}
.md-stats.md-stats4{grid-template-columns:repeat(4,1fr)}
@media (max-width:900px){.md-stats.md-stats4{grid-template-columns:repeat(2,1fr)}}
.md-note{color:var(--muted);font-size:13px;margin:-6px 0 22px;line-height:1.55}
.st-key-find_q input{font-size:17px!important;padding:14px 16px!important;border-radius:16px!important}
.st-key-found{padding:18px;border-radius:24px;background:rgba(28,28,30,.55);border:1px solid var(--line);
  margin:4px 0 26px;animation:rise .6s both}
.md-found .n{font-size:24px;font-weight:700;color:var(--text);letter-spacing:-.01em}
.md-found .s{color:var(--muted);font-size:14px;margin-top:2px}
.md-disclaim{margin:40px 0 10px;padding-top:18px;border-top:1px solid var(--line);color:#8e8e93;font-size:12.5px;
  line-height:1.6;text-align:center}
.md-pill{display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;
 background:rgba(255,255,255,.06);color:#c7c7cc;font-size:13px;backdrop-filter:blur(12px)}
.md-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#30d158;animation:mdpulse 2s infinite}
.md-dot.off{background:#636366;animation:none}
@keyframes mdpulse{0%{box-shadow:0 0 0 0 rgba(48,209,88,.55)}70%{box-shadow:0 0 0 9px rgba(48,209,88,0)}
 100%{box-shadow:0 0 0 0 rgba(48,209,88,0)}}
.md-tape{position:relative;overflow:hidden;margin:14px -4px 0;padding:9px 0;border-top:1px solid var(--line);
 border-bottom:1px solid var(--line);-webkit-mask:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent);
 mask:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent)}
.md-tape .run{display:flex;gap:34px;width:max-content;animation:tape 60s linear infinite}
.md-tape:hover .run{animation-play-state:paused}
.md-tape span{font-size:13px;color:#c7c7cc;white-space:nowrap;font-variant-numeric:tabular-nums}
.md-tape b{color:#f5f5f7;font-weight:600;margin-right:6px}
@keyframes tape{to{transform:translateX(-50%)}}

/* headings */
.md-h{font-size:clamp(34px,5vw,56px);font-weight:700;letter-spacing:-.035em;line-height:1.05;margin:46px 0 10px;
 color:var(--text);animation:rise .9s var(--ease) both}
.md-g{background:linear-gradient(90deg,#2997ff,#a259ff 25%,#ff375f 50%,#ff9f0a 75%,#2997ff);background-size:200% auto;
 -webkit-background-clip:text;background-clip:text;color:transparent;animation:flow 8s linear infinite}
@keyframes flow{to{background-position:200% center}}
.md-lead{font-size:19px;color:var(--muted);max-width:700px;line-height:1.45;margin:0 0 24px;
 animation:rise .9s .08s var(--ease) both}
@keyframes rise{from{opacity:0;transform:translateY(22px);filter:blur(6px)}to{opacity:1;transform:none;filter:none}}
.md-sum{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 18px}
.md-sum span{padding:7px 14px;border-radius:999px;background:var(--card);color:#d1d1d6;font-size:14px;
 backdrop-filter:blur(16px);border:1px solid var(--line);animation:rise .7s var(--ease) both}
.md-sum span:nth-child(2){animation-delay:.06s}.md-sum span:nth-child(3){animation-delay:.12s}
.md-sum span:nth-child(4){animation-delay:.18s}.md-sum span:nth-child(5){animation-delay:.24s}
.md-sum b{font-weight:700;margin-right:4px;color:#fff}

/* cards: frosted glass that glides in, lifts and glows in its own color */
[class*="st-key-c-"]{position:relative;background:var(--card);border-radius:24px;padding:20px 20px 14px!important;
 border:1px solid rgba(255,255,255,.07);backdrop-filter:blur(22px) saturate(150%);
 -webkit-backdrop-filter:blur(22px) saturate(150%);--c:142,142,147;
 transition:transform .35s var(--ease),box-shadow .35s var(--ease),border-color .35s;
 animation:cardin .8s var(--ease) both;gap:.4rem!important}
[class*="st-key-c-"]:hover{transform:translateY(-4px);border-color:rgba(var(--c),.45);
 box-shadow:0 22px 60px rgba(0,0,0,.55),0 0 42px rgba(var(--c),.16)}
[class*="st-key-c-"][class*="-buy"]{--c:48,209,88}
[class*="st-key-c-"][class*="-sell"]{--c:255,69,58}
[class*="st-key-c-"][class*="-hold"]{--c:100,210,255}
[class*="st-key-c-"][class*="-wait"]{--c:142,142,147}
[class*="st-key-c-"][class*="-done"]{--c:94,92,230;opacity:.82}
[class*="st-key-c-"][class*="-d1-"]{animation-delay:.06s}[class*="st-key-c-"][class*="-d2-"]{animation-delay:.12s}
[class*="st-key-c-"][class*="-d3-"]{animation-delay:.18s}[class*="st-key-c-"][class*="-d4-"]{animation-delay:.24s}
[class*="st-key-c-"][class*="-d5-"]{animation-delay:.3s}[class*="st-key-c-"][class*="-d6-"]{animation-delay:.36s}
[class*="st-key-c-"][class*="-d7-"]{animation-delay:.42s}[class*="st-key-c-"][class*="-d8-"]{animation-delay:.48s}
[class*="st-key-c-"][class*="-d9-"]{animation-delay:.54s}
@keyframes cardin{from{opacity:0;transform:translateY(34px) scale(.97);filter:blur(8px)}
 to{opacity:1;transform:none;filter:none}}
/* "do it now": a light runs round the border and the card breathes */
[class*="st-key-c-"][class*="-now"]{animation:cardin .8s var(--ease) both,breathe 2.6s ease-in-out .8s infinite}
[class*="st-key-c-"][class*="-now"]::before{content:"";position:absolute;inset:-1px;border-radius:inherit;padding:1.5px;
 pointer-events:none;background:conic-gradient(from var(--ang),rgba(var(--c),0) 0 55%,rgba(var(--c),1) 80%,
 #fff 86%,rgba(var(--c),0) 92%);-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);
 -webkit-mask-composite:xor;mask-composite:exclude;animation:spin 3.2s linear infinite}
@keyframes spin{to{--ang:360deg}}
@keyframes breathe{0%,100%{box-shadow:0 0 0 rgba(var(--c),0)}50%{box-shadow:0 0 46px rgba(var(--c),.28)}}
[class*="st-key-c-"] button{border-radius:999px!important;min-height:0!important;padding:5px 14px!important}
[class*="st-key-c-"] [data-testid="stPopover"] button{width:auto}
.md-row{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px}
.md-chip{font-size:12px;font-weight:700;letter-spacing:.06em;padding:5px 10px;border-radius:999px;
 color:rgb(var(--c));background-color:rgba(var(--c),.15)}
.md-chip.rdy{background-image:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.32) 50%,transparent 70%);
 background-size:250% 100%;animation:shimmer 2.6s linear infinite}
@keyframes shimmer{from{background-position:130% 0}to{background-position:-130% 0}}
.md-tag{font-size:11px;font-weight:700;letter-spacing:.06em;padding:4px 8px;border-radius:999px;margin-left:6px;
 color:#fff;background:linear-gradient(90deg,#5e5ce6,#a259ff)}
.md-state{font-size:13px;color:var(--muted);margin-left:8px}
.md-strat{font-size:12px;color:var(--muted);font-weight:500;text-align:right}
.md-head{font-size:22px;font-weight:650;letter-spacing:-.02em;color:var(--text);line-height:1.25}
.md-sub{font-size:15px;color:#a1a1a6;margin-top:6px;line-height:1.45}
.md-you{margin-top:10px;font-size:14px;color:#d1d1d6;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.md-you .pl{font-weight:650;font-variant-numeric:tabular-nums}
.md-ask{margin-top:10px;font-size:13px;color:#a1a1a6}
.md-when{display:flex;align-items:center;flex-wrap:wrap;gap:6px 7px;margin-top:16px;font-size:14px;color:var(--text)}
.md-when .lb{color:var(--muted);white-space:nowrap}
.md-when .tt{white-space:nowrap}
.md-when .cd{margin-left:auto;font-variant-numeric:tabular-nums;color:#c7c7cc;background:rgba(255,255,255,.07);
 padding:3px 9px;border-radius:999px;font-size:12px;white-space:nowrap}
.md-bar{margin-top:14px}
.md-bar .t{height:6px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden}
.md-bar .f{position:relative;height:100%;border-radius:999px;background:rgb(var(--c));overflow:hidden;
 box-shadow:0 0 14px rgba(var(--c),.55)}
.md-bar .f::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),
 transparent);transform:translateX(-100%);animation:sheen 2.8s ease-in-out infinite}
@keyframes sheen{to{transform:translateX(100%)}}
.md-bar .l{display:flex;justify-content:space-between;flex-wrap:wrap;gap:2px 8px;font-size:12px;color:var(--muted);
 margin-top:6px}
.md-bar .l span{white-space:nowrap}
details.md-more{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
details.md-more summary{cursor:pointer;color:#2997ff;font-size:14px;list-style:none}
details.md-more summary::-webkit-details-marker{display:none}
details.md-more summary::after{content:"  +";font-weight:600}
details[open].md-more summary::after{content:"  \\2212"}
details[open].md-more ul{animation:rise .5s var(--ease) both}
details.md-more ul{margin:8px 0 0;padding-left:18px;color:#a1a1a6;font-size:13.5px;line-height:1.5}
details.md-more .rk{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.1em;margin-top:12px}
.md-err{background:var(--card);border-radius:22px;padding:20px 22px;color:var(--muted);font-size:14px}
.md-notes{color:#6e6e73;font-size:13px;margin-top:16px;line-height:1.6}

/* live tiles */
.md-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}
.md-tile{position:relative;background:var(--card);border-radius:20px;padding:18px 18px 10px;
 border:1px solid rgba(255,255,255,.07);backdrop-filter:blur(20px);transition:transform .3s var(--ease),
 border-color .3s,box-shadow .3s}
.md-tile.in{animation:cardin .8s var(--ease) both}
.md-tile:hover{transform:translateY(-3px);border-color:rgba(255,255,255,.18);box-shadow:0 18px 44px rgba(0,0,0,.5)}
.md-tile .top{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.md-tk{font-size:17px;font-weight:700;color:var(--text);letter-spacing:-.01em}
.md-nm{font-size:13px;color:var(--muted);margin-top:1px}
.md-age{font-size:11px;color:var(--muted);white-space:nowrap;display:flex;align-items:center;gap:6px}
.md-px{font-size:27px;font-weight:650;letter-spacing:-.02em;color:var(--text);font-variant-numeric:tabular-nums;
 margin-top:10px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.md-px .v{border-radius:8px;padding:0 4px;margin:0 -4px}
.tk-up .v{animation:flashup 1.4s ease-out}
.tk-dn .v{animation:flashdn 1.4s ease-out}
@keyframes flashup{0%{background:rgba(48,209,88,.45);color:#fff}100%{background:transparent}}
@keyframes flashdn{0%{background:rgba(255,69,58,.45);color:#fff}100%{background:transparent}}
.md-ch{font-size:13px;font-weight:600;padding:3px 8px;border-radius:8px}
.md-badge{display:inline-block;margin:8px 6px 0 0;font-size:11px;font-weight:700;letter-spacing:.03em;
 padding:3px 9px;border-radius:999px}
.md-spark{display:block;width:100%;height:58px;margin-top:8px}
.md-big{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:26px 0 0;color:var(--text)}
.md-big .tk{font-size:22px;font-weight:700}
.md-big .px{font-size:44px;font-weight:650;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.md-big .ch{font-size:18px;font-weight:600}
.md-big .nm{color:var(--muted);font-size:15px}
.stPlotlyChart{animation:rise .9s var(--ease) both}

/* mine */
.md-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:20px}
.md-stat{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px 18px;
 backdrop-filter:blur(20px);animation:rise .8s var(--ease) both}
.md-stat:nth-child(2){animation-delay:.08s}.md-stat:nth-child(3){animation-delay:.16s}
.md-stat .k{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.1em}
.md-stat .v{font-size:30px;font-weight:650;letter-spacing:-.02em;color:var(--text);margin-top:4px;
 font-variant-numeric:tabular-nums}
.md-log{color:#a1a1a6;font-size:14px;line-height:1.9}
.md-log span{color:#6e6e73;font-variant-numeric:tabular-nums;margin-right:10px}

/* the assistant's orb */
.md-orbwrap{display:flex;flex-direction:column;align-items:center;margin:40px 0 6px;animation:rise 1s var(--ease) both}
.md-orb{position:relative;width:132px;height:132px;border-radius:50%;animation:float 6s ease-in-out infinite}
.md-orb i{position:absolute;inset:0;border-radius:50%;mix-blend-mode:screen;filter:blur(10px)}
.md-orb i:nth-child(1){background:conic-gradient(from var(--ang),#2997ff,#a259ff,#ff375f,#2997ff);
 animation:spin 7s linear infinite}
.md-orb i:nth-child(2){inset:10%;background:radial-gradient(circle at 30% 30%,#64d2ff,transparent 60%),
 radial-gradient(circle at 70% 70%,#ff375f,transparent 60%);animation:wob 5s ease-in-out infinite}
.md-orb i:nth-child(3){inset:18%;background:conic-gradient(from var(--ang),#ff9f0a,#30d158,#2997ff,#ff9f0a);
 animation:spin 4.5s linear infinite reverse;opacity:.8}
.md-orb b{position:absolute;inset:26%;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff,
 rgba(255,255,255,.2) 45%,transparent 70%);filter:blur(4px)}
.md-orb.busy{animation:float 6s ease-in-out infinite,beat 1.1s ease-in-out infinite}
.md-orb.busy i:nth-child(1){animation-duration:2s}.md-orb.busy i:nth-child(3){animation-duration:1.6s}
@keyframes wob{0%,100%{transform:scale(1) rotate(0)}33%{transform:scale(1.12,.92) rotate(60deg)}
 66%{transform:scale(.92,1.1) rotate(140deg)}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
@keyframes beat{0%,100%{scale:1}50%{scale:1.08}}
.md-orbt{font-size:clamp(30px,4.4vw,48px);font-weight:700;letter-spacing:-.03em;color:var(--text);margin-top:22px;
 text-align:center}
.md-orbs{color:var(--muted);font-size:17px;text-align:center;max-width:620px;line-height:1.45;margin-top:8px}
.md-dots{display:inline-flex;gap:5px;align-items:center;padding:8px 2px}
.md-dots i{width:8px;height:8px;border-radius:50%;background:linear-gradient(135deg,#2997ff,#a259ff);
 animation:dot 1.2s ease-in-out infinite}
.md-dots i:nth-child(2){animation-delay:.15s}.md-dots i:nth-child(3){animation-delay:.3s}
@keyframes dot{0%,80%,100%{transform:translateY(0);opacity:.4}40%{transform:translateY(-7px);opacity:1}}
.md-status-line{font-size:13px;color:var(--muted);margin-left:8px}
.md-src{font-size:13px;color:var(--muted);margin-top:6px}
.md-src a{color:#2997ff;text-decoration:none;margin-right:12px}
[data-testid="stChatMessage"]{background:var(--card)!important;border:1px solid var(--line);border-radius:22px;
 backdrop-filter:blur(20px);animation:rise .6s var(--ease) both;padding:14px 18px!important}
[data-testid="stChatMessageAvatarAssistant"]{background:conic-gradient(from var(--ang),#2997ff,#a259ff,#ff375f,
 #2997ff)!important;animation:spin 6s linear infinite;color:#fff!important}
[data-testid="stChatInput"]{border-radius:999px!important}
.md-keynote{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:18px 22px;color:#c7c7cc;
 font-size:15px;line-height:1.55;margin:12px 0;backdrop-filter:blur(20px)}
.md-keynote code{color:#64d2ff}

/* footer and controls */
.md-foot{margin-top:84px;padding-top:30px;border-top:1px solid var(--line)}
.md-foot h3{font-size:28px;font-weight:700;letter-spacing:-.02em;color:var(--text);margin:0 0 22px}
.md-rules{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:26px}
.md-rules h4{font-size:15px;color:var(--text);margin:0 0 8px;font-weight:650}
.md-rules ol{padding-left:18px;color:var(--muted);font-size:13px;line-height:1.55;margin:0}
.md-fine{color:#6e6e73;font-size:12px;margin-top:30px;line-height:1.6}
.st-key-controls{background:var(--card);border-radius:26px;padding:18px 22px 8px;border:1px solid var(--line);
 backdrop-filter:blur(24px) saturate(150%);animation:rise 1s .15s var(--ease) both}
.st-key-money_text input{font-size:30px!important;font-weight:650!important;letter-spacing:-.02em}
.st-key-preset button{border-radius:999px!important;padding:2px 10px!important;min-height:0!important}
.st-key-preset button p{font-size:13px!important}
.st-key-gfilter{margin:6px 0 4px}
.st-key-gfilter button{border-radius:999px!important}
[data-testid="stButtonGroup"] [aria-label]{flex-wrap:wrap!important}
.st-key-follow button[aria-pressed="true"] p::before{content:"✓ ";font-weight:700}
.st-key-follow button[aria-pressed="false"] p::before{content:"+ ";opacity:.7}
.st-key-follow button[aria-pressed="false"]{border-style:dashed!important;opacity:.8}
.st-key-gfilterbox [data-testid="stWidgetLabel"] p{font-size:12px!important;letter-spacing:.08em;text-transform:uppercase;
 color:#86868b!important}
.st-key-gfilterbox [data-testid="stButtonGroup"] button{min-height:0!important;padding:4px 14px!important;font-size:14px!important}
[data-testid="stLayoutWrapper"]:has(>.st-key-navbar){position:sticky;top:0;z-index:990}
.st-key-navbar{padding:6px 0 6px;
 background:#000;
 -webkit-backdrop-filter:saturate(180%) blur(20px);backdrop-filter:saturate(180%) blur(20px);
 border-bottom:1px solid rgba(255,255,255,.06)}
.st-key-navbar [data-testid="stButtonGroup"] [aria-label]{flex-wrap:nowrap!important;overflow-x:auto}
[data-testid="stLayoutWrapper"]:has(>[class*="st-key-c-"]){flex:1 1 auto}
.st-key-view{align-self:center;margin-top:34px}
.st-key-view [role="radiogroup"]{background:rgba(28,28,30,.8);border-radius:999px;padding:4px;gap:2px;
 backdrop-filter:blur(20px);border:1px solid var(--line)}
.st-key-view button{border:none!important;border-radius:999px!important;background:transparent!important;
 padding:7px 22px!important;min-height:0!important;transition:background .35s var(--ease),transform .2s}
.st-key-view button:active{transform:scale(.96)}
.st-key-view button p{color:#a1a1a6!important;font-weight:500;font-size:15px}
.st-key-view button[aria-checked="true"]{background:#f5f5f7!important;box-shadow:0 4px 18px rgba(255,255,255,.18)}
.st-key-view button[aria-checked="true"] p{color:#000!important;font-weight:600}
.st-key-slots button{border-radius:999px!important}
.md-split{color:var(--muted);font-size:13px;margin:-4px 0 6px}
@media (max-width:640px){.st-key-view button{padding:7px 12px!important}.st-key-view button p{font-size:14px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style>"""

ORB = '<div class="md-orb{busy}"><i></i><i></i><i></i><b></b></div>'
DOTS = '<span class="md-dots"><i></i><i></i><i></i></span>'

# ------------------------------------------------------------------------------------------------ the hero

HERO_CSS = """
:host{display:block}
.hero{position:relative;height:470px;overflow:hidden;border-radius:30px;color:#f5f5f7;
 font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display",Inter,"Helvetica Neue",Arial,sans-serif;
 -webkit-font-smoothing:antialiased;--c:#8e8e93}
.cv{position:absolute;inset:0;width:100%;height:100%;display:block}
.content{position:relative;z-index:2;text-align:center;padding:32px 14px 0}
.eyebrow{font-size:13px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:#86868b}
h1{font-size:clamp(40px,7.4vw,88px);line-height:1.04;letter-spacing:-.045em;margin:14px 0 0;font-weight:800;
 perspective:600px}
h1 .ch{display:inline-block;color:transparent;-webkit-background-clip:text;background-clip:text;
 background-image:linear-gradient(90deg,#2997ff,#a259ff 34%,#ff375f 67%,#ff9f0a);transform-origin:50% 80%}
h1.play .ch{animation:letter 1s cubic-bezier(.2,.75,.1,1) both}
@keyframes letter{from{opacity:0;transform:translateY(.5em) rotateX(-80deg) scale(.86);filter:blur(12px)}
 to{opacity:1;transform:none;filter:none}}
.head{font-size:clamp(22px,3.2vw,34px);font-weight:650;letter-spacing:-.02em;margin-top:18px}
.head i{display:inline-block;width:12px;height:12px;border-radius:50%;background:var(--c);margin-right:12px;
 vertical-align:middle;box-shadow:0 0 18px var(--c);animation:pulse 2s ease-in-out infinite}
@keyframes pulse{0%,100%{box-shadow:0 0 6px var(--c)}50%{box-shadow:0 0 26px var(--c),0 0 4px #fff}}
.sub{font-size:clamp(15px,1.8vw,19px);color:#86868b;margin-top:8px}
.intro .eyebrow{animation:up .9s cubic-bezier(.2,.75,.1,1) both}
.intro .head{animation:up 1s .45s cubic-bezier(.2,.75,.1,1) both}
.intro .sub{animation:up 1s .55s cubic-bezier(.2,.75,.1,1) both}
.intro .count{animation:up 1s .65s cubic-bezier(.2,.75,.1,1) both}
.intro .prog,.intro .at{animation:up 1s .75s cubic-bezier(.2,.75,.1,1) both}
@keyframes up{from{opacity:0;transform:translateY(18px);filter:blur(6px)}to{opacity:1;transform:none;filter:none}}
.count{display:flex;justify-content:center;gap:clamp(14px,3.4vw,40px);margin-top:24px;min-height:1px}
.u .n{display:flex;justify-content:center;font-size:clamp(36px,5vw,58px);font-weight:200;line-height:1;height:1em;
 overflow:hidden;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.dg{display:block;height:1em;overflow:hidden}
.strip{display:flex;flex-direction:column;transition:transform .8s cubic-bezier(.2,.9,.2,1)}
.strip b{display:block;height:1em;line-height:1em;font-weight:200}
.u .k{font-size:11px;color:#86868b;text-transform:uppercase;letter-spacing:.16em;margin-top:6px}
.nowbig{font-size:clamp(40px,6vw,64px);font-weight:800;color:var(--c);line-height:1;
 animation:nowp 1.8s ease-in-out infinite}
@keyframes nowp{0%,100%{text-shadow:0 0 10px var(--c);transform:scale(1)}
 50%{text-shadow:0 0 40px var(--c),0 0 2px #fff;transform:scale(1.05)}}
.prog{width:min(340px,64%);height:3px;margin:18px auto 0;background:rgba(255,255,255,.08);border-radius:3px;
 overflow:hidden}
.prog b{display:block;height:100%;width:0;border-radius:3px;background:linear-gradient(90deg,var(--c),#fff);
 box-shadow:0 0 12px var(--c);transition:width 1s linear}
.at{color:#86868b;font-size:14px;margin-top:12px}
.chip{position:absolute;right:18px;bottom:16px;z-index:2;font-size:12px;color:#d1d1d6;background:rgba(0,0,0,.35);
 -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);padding:6px 11px;border-radius:999px;
 border:1px solid rgba(255,255,255,.1);font-variant-numeric:tabular-nums;opacity:0;transition:opacity .8s}
.chip.on{opacity:1}
@media (max-width:640px){.hero{height:540px}.chip{left:50%;right:auto;transform:translateX(-50%)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

HERO_JS = r"""
const PAL = ["#2997ff", "#a259ff", "#ff375f", "#ff9f0a"];

function rgba(hex, a) {
  const h = (hex || "#8e8e93").replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map(x => x + x).join("") : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
function el(tag, cls, parent) { const e = document.createElement(tag); if (cls) e.className = cls; parent.appendChild(e); return e; }
function ease(x) { return 1 - Math.pow(1 - x, 3); }

function build(root) {
  const hero = el("div", "hero", root);
  const cv = el("canvas", "cv", hero);
  const content = el("div", "content", hero);
  const s = {
    root, hero, cv, ctx: cv.getContext("2d"), content,
    eb: el("div", "eyebrow", content), h1: el("h1", "", content), head: el("div", "head", content),
    sub: el("div", "sub", content), count: el("div", "count", content), prog: el("div", "prog", content),
    at: el("div", "at", content), chip: el("div", "chip", hero),
    mouse: { x: .5, y: .5, tx: .5, ty: .5 }, parts: [], W: 0, H: 0, dpr: 1, sig: null, lineT: -1e9,
    visible: true, last: -1, units: null, start: Date.now(),
    still: window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  };
  s.bar = el("b", "", s.prog);
  const n = window.innerWidth < 640 ? 38 : 70;
  for (let i = 0; i < n; i++) s.parts.push(part(s, true));
  hero.addEventListener("pointermove", e => {
    const r = hero.getBoundingClientRect();
    s.mouse.tx = (e.clientX - r.left) / r.width; s.mouse.ty = (e.clientY - r.top) / r.height; s.mouse.on = true;
  });
  hero.addEventListener("pointerleave", () => { s.mouse.tx = .5; s.mouse.ty = .5; s.mouse.on = false; });
  new ResizeObserver(() => size(s)).observe(hero);
  if (window.IntersectionObserver) new IntersectionObserver(es => { s.visible = es[0].isIntersecting; }).observe(hero);
  size(s);
  const loop = t => {
    if (!hero.isConnected) return;
    requestAnimationFrame(loop);
    if (document.hidden || !s.visible) return;
    frame(s, t);
  };
  requestAnimationFrame(loop);
  return s;
}

function part(s, anywhere) {
  return { x: Math.random() * (s.W || 1000), y: anywhere ? Math.random() * (s.H || 470) : (s.H || 470) + 10,
           v: .15 + Math.random() * .45, r: .6 + Math.random() * 1.8, a: .25 + Math.random() * .6,
           k: Math.random() * 6.28, c: PAL[Math.floor(Math.random() * 4)] };
}

function size(s) {
  const r = s.hero.getBoundingClientRect();
  s.dpr = Math.min(window.devicePixelRatio || 1, 2);
  s.W = r.width; s.H = r.height;
  s.cv.width = Math.round(r.width * s.dpr); s.cv.height = Math.round(r.height * s.dpr);
  s.ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
  paintLetters(s);
  if (s.still) frame(s, 0);
}

// one gradient across the whole title, though every letter moves on its own
function paintLetters(s) {
  const w = s.h1.getBoundingClientRect().width;
  for (const c of s.h1.children) {
    c.style.backgroundSize = `${w}px 100%`;
    c.style.backgroundPosition = `${-c.offsetLeft + s.h1.offsetLeft}px 0`;
  }
}

function ribbons(s, t) {
  const { ctx, W, H } = s;
  const col = s.data ? s.data.color : "#8e8e93";
  const cols = [col, PAL[0], PAL[1], PAL[2]];
  for (let r = 0; r < 3; r++) {
    const g = ctx.createLinearGradient(0, 0, W, 0);
    g.addColorStop(0, rgba(cols[(r + 1) % 4], 0));
    g.addColorStop(.45, rgba(cols[r % 4], .9));
    g.addColorStop(1, rgba(cols[(r + 2) % 4], 0));
    ctx.strokeStyle = g; ctx.lineWidth = 1;
    const base = H * (.28 + r * .16) + (s.mouse.y - .5) * 40 * (r + 1);
    const sp = 1 + r * .35;
    for (let k = 0; k < 16; k++) {
      ctx.globalAlpha = .085 - k * .004;
      ctx.beginPath();
      for (let x = -20; x <= W + 20; x += 12) {
        const u = x / W;
        const y = base
          + Math.sin(u * 3.1 + t * .00032 * sp + r * 2.1 + k * .085) * H * .13
          + Math.sin(u * 7.3 - t * .00055 * sp + k * .05 + r) * H * .035
          + Math.sin(u * 1.3 + t * .00018) * H * .05 * (s.mouse.x - .5)
          + k * 2.4;
        x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

function particles(s, t) {
  const { ctx, W, H } = s;
  const mx = s.mouse.x * W, my = s.mouse.y * H;
  for (let i = 0; i < s.parts.length; i++) {
    const p = s.parts[i];
    p.y -= p.v; p.x += Math.sin(t * .0005 + p.k) * .22;
    if (s.mouse.on) {
      const dx = p.x - mx, dy = p.y - my, d = Math.hypot(dx, dy);
      if (d < 130 && d > .1) { const f = (1 - d / 130) * 2.2; p.x += dx / d * f; p.y += dy / d * f; }
    }
    if (p.y < -12 || p.x < -20 || p.x > W + 20) s.parts[i] = part(s, false);
    const a = p.a * (.55 + .45 * Math.sin(t * .002 + p.k));
    ctx.globalAlpha = a * .25; ctx.fillStyle = p.c;
    ctx.beginPath(); ctx.arc(p.x, p.y, p.r * 4, 0, 6.283); ctx.fill();
    ctx.globalAlpha = a; ctx.fillStyle = "#fff";
    ctx.beginPath(); ctx.arc(p.x, p.y, p.r * .7, 0, 6.283); ctx.fill();
  }
  ctx.globalAlpha = 1;
}

function line(s, t) {
  const d = s.data; if (!d || !d.line || d.line.length < 2) return;
  const { ctx, W, H } = s;
  const v = d.line, n = v.length;
  let lo = Math.min(...v), hi = Math.max(...v); if (hi - lo < 1e-12) hi = lo + 1;
  const top = H * .66, bot = H * .96;
  const p = s.still ? 1 : ease(Math.min(1, Math.max(0, (performance.now() - s.lineT) / 2200)));
  const m = Math.max(2, Math.round(n * p));
  const pts = [];
  for (let i = 0; i < m; i++) pts.push([i / (n - 1) * W, top + (hi - v[i]) / (hi - lo) * (bot - top)]);
  const col = d.line_color || d.color;
  const g = ctx.createLinearGradient(0, top, 0, H);
  g.addColorStop(0, rgba(col, .22)); g.addColorStop(1, rgba(col, 0));
  ctx.beginPath(); ctx.moveTo(pts[0][0], H);
  for (const q of pts) ctx.lineTo(q[0], q[1]);
  ctx.lineTo(pts[pts.length - 1][0], H); ctx.closePath(); ctx.fillStyle = g; ctx.fill();
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  for (const [w, a] of [[9, .10], [4, .22], [1.8, .95]]) {
    ctx.beginPath(); pts.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]));
    ctx.strokeStyle = rgba(col, a); ctx.lineWidth = w; ctx.stroke();
  }
  const [hx, hy] = pts[pts.length - 1];
  const pr = 7 + 5 * Math.sin(t * .004);
  const rg = ctx.createRadialGradient(hx, hy, 0, hx, hy, pr * 3);
  rg.addColorStop(0, rgba(col, .6)); rg.addColorStop(1, rgba(col, 0));
  ctx.fillStyle = rg; ctx.beginPath(); ctx.arc(hx, hy, pr * 3, 0, 6.283); ctx.fill();
  ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(hx, hy, 3, 0, 6.283); ctx.fill();
}

function frame(s, t) {
  const m = s.mouse;
  m.x += (m.tx - m.x) * .05; m.y += (m.ty - m.y) * .05;
  s.content.style.transform = `translate(${Math.round((m.x - .5) * -14)}px,${Math.round((m.y - .5) * -10)}px)`;
  const { ctx, W, H } = s;
  ctx.clearRect(0, 0, W, H);
  ctx.globalCompositeOperation = "lighter";
  ribbons(s, t);
  if (!s.still) particles(s, t);
  ctx.globalCompositeOperation = "source-over";
  line(s, t);
  const sec = Math.floor(Date.now() / 1000);
  if (sec !== s.last) { s.last = sec; tick(s); }
}

function digits(box, text) {
  // a rolling digit per character: a strip of 0-9 that slides to the number
  while (box.children.length < text.length) {
    const dg = el("span", "dg", box); const st = el("span", "strip", dg);
    for (let i = 0; i < 10; i++) el("b", "", st).textContent = i;
  }
  while (box.children.length > text.length) box.removeChild(box.lastChild);
  [...text].forEach((ch, i) => { box.children[i].firstChild.style.transform = `translateY(${-Number(ch)}em)`; });
}

function tick(s) {
  const d = s.data; if (!d) return;
  if (d.target == null) {
    const want = d.now ? "now" : "none";
    if (s.units !== want) { s.count.innerHTML = d.now ? '<div class="nowbig">Now</div>' : ""; s.units = want; }
    s.bar.style.width = d.now ? "100%" : "0";
    return;
  }
  let left = Math.floor((d.target - Date.now()) / 1000);
  if (left <= 0) {
    if (s.units !== "now") { s.count.innerHTML = '<div class="nowbig">Now</div>'; s.units = "now"; }
    s.bar.style.width = "100%";
    return;
  }
  const days = Math.floor(left / 86400); left %= 86400;
  const parts = [];
  if (days) parts.push([days, "days"]);
  parts.push([Math.floor(left / 3600), "hrs"], [Math.floor(left % 3600 / 60), "min"], [left % 60, "sec"]);
  const kind = parts.map(p => p[1]).join();
  if (s.units !== kind) {
    s.count.innerHTML = "";
    for (const [, k] of parts) { const u = el("div", "u", s.count); el("div", "n", u); el("div", "k", u).textContent = k; }
    s.units = kind;
  }
  parts.forEach(([v], i) => digits(s.count.children[i].firstChild, String(v).padStart(2, "0")));
  const total = Math.max((d.target - s.start) / 1000, 3600);
  s.bar.style.width = `${Math.min(100, Math.max(2, 100 * (1 - (d.target - Date.now()) / 1000 / total)))}%`;
}

function update(s, d) {
  s.data = d;
  s.hero.style.setProperty("--c", d.color);
  if (d.sig !== s.sig) {
    let seen = false;
    try { seen = window.sessionStorage.getItem("md-hero") === d.sig; window.sessionStorage.setItem("md-hero", d.sig); }
    catch (e) { }
    const play = !seen && !s.still;
    s.sig = d.sig; s.start = Date.now(); s.units = null;
    s.eb.textContent = d.eyebrow;
    s.h1.innerHTML = "";
    [...d.tag].forEach((ch, i) => {
      const c = el("span", "ch", s.h1); c.textContent = ch === " " ? " " : ch;
      c.style.animationDelay = `${i * 42}ms`;
    });
    s.h1.className = play ? "play" : "";
    requestAnimationFrame(() => paintLetters(s));
    s.hero.classList.remove("intro"); void s.hero.offsetWidth;
    if (play) s.hero.classList.add("intro");
    s.lineT = play ? performance.now() + 500 : -1e9;
  }
  s.head.innerHTML = ""; el("i", "", s.head); s.head.appendChild(document.createTextNode(d.head));
  s.sub.textContent = d.sub; s.at.textContent = d.at;
  s.chip.textContent = d.chip || ""; s.chip.classList.toggle("on", !!d.chip);
  s.last = -1;
  if (s.still) frame(s, 0);
}

export default function (component) {
  const { data, parentElement } = component;
  if (!data) return;
  let s = parentElement.__md;
  if (!s || !s.hero.isConnected) { s = build(parentElement); parentElement.__md = s; }
  update(s, data);
}
"""
