"""รถไฟ บางซื่อ ⇄ เชียงราก   รัน: python train.py  (ใช้แค่ไลบรารีมาตรฐาน)"""
import json
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TZ = timezone(timedelta(hours=7))
PORT = 8000
BOARDING_MIN = 15  # เริ่มสถานะ "เตรียมขึ้นขบวน" ก่อนรถออกกี่นาที

# (ขบวน, เวลาออกต้นทาง, เวลาถึงปลายทาง, เฉพาะวันทำงาน) โปรดเช็กกับ รฟท. ก่อนเดินทาง
TRAINS = {
    "out": [  # บางซื่อ → เชียงราก
        ("303", "04:35", "05:15", False),
        ("339", "05:26", "06:08", True),
        ("201", "10:03", "10:48", False),  # บางตารางระบุเวลาออก 10:38
        ("209", "11:35", "12:19", False),
        ("301", "16:53", "17:41", False),
        ("341", "17:24", "18:10", False),
        ("317", "17:53", "18:38", True),
        ("313", "18:43", "19:29", True),
    ],
    "back": [  # เชียงราก → บางซื่อ
        ("314", "05:41", "06:26", True),
        ("302", "06:23", "07:12", False),
        ("342", "07:18", "08:07", False),
        ("208", "09:05", "09:52", False),
        ("202", "12:55", "13:42", False),
        ("210", "19:31", "20:15", False),
    ],
}


def status_of(now, dep, arr):
    """คืน (รหัสสถานะ, ข้อความ, วินาทีที่เหลือ, ความคืบหน้า 0-1)"""
    if now < dep - timedelta(minutes=BOARDING_MIN):
        return "wait", "ยังไม่ถึงเวลา", (dep - now).total_seconds(), 0
    if now < dep:
        return "board", "เตรียมขึ้นขบวน", (dep - now).total_seconds(), 0
    if now < arr:
        return "move", "ขบวนกำลังเดินทาง", (arr - now).total_seconds(), (now - dep) / (arr - dep)
    return "done", "ถึงจุดหมายแล้ว", 0, 1


def snapshot(way="out", sim=None):
    now = datetime.now(TZ)
    weekend = now.weekday() >= 5
    if sim:
        h, m, sec = map(int, sim.split(":"))
        now = now.replace(hour=h, minute=m, second=sec)
    trains = []
    for no, d, a, weekday_only in TRAINS[way]:
        dep, arr = (now.replace(hour=int(t[:2]), minute=int(t[3:]), second=0, microsecond=0) for t in (d, a))
        code, text, left, progress = status_of(now, dep, arr)
        off = weekday_only and weekend and not sim
        if off:
            code, text, left, progress = "off", "ไม่วิ่งวันนี้", 0, 0
        trains.append(dict(no=no, dep=d, arr=a, weekday=weekday_only, code=code, text=text, left=int(left), progress=progress))
    return dict(now=now.strftime("%H:%M:%S"), trains=trains)


PAGE = r"""<!doctype html><html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>บางซื่อ ⇄ เชียงราก</title>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Thai:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--ink:#17324d;--sky:#dcecf5;--paper:#fff;--red:#c8462f;--cream:#f6e7bd;--green:#3f7d5c}
*{box-sizing:border-box;margin:0}
body{font-family:'IBM Plex Sans Thai',sans-serif;background:#f4f8fa;color:var(--ink);padding:24px 16px}
main{max-width:760px;margin:auto}
header{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap}
h1{font-size:1.7rem} #clock{font-size:1.4rem;font-variant-numeric:tabular-nums}
.scene{position:relative;height:230px;margin:16px 0;border-radius:20px;overflow:hidden;background:var(--sky)}
.city,.sleepers{position:absolute;left:0;width:200%;animation:scroll 12s linear infinite paused}
.city{bottom:52px;height:70px;opacity:.35;background:repeating-linear-gradient(90deg,#7fa8c0 0 34px,transparent 34px 60px,#93b8cc 60px 110px,transparent 110px 160px)}
.sleepers{bottom:36px;height:5px;background:repeating-linear-gradient(90deg,var(--ink) 0 14px,transparent 14px 20px);animation-duration:3s}
.ground{position:absolute;bottom:0;width:100%;height:36px;background:#b9d3b0}
.train{position:absolute;bottom:41px;left:calc(var(--p,0)*(100% - 170px) + 10px);width:150px;transition:left 1s linear}
.back .train svg{transform:scaleX(-1)}
.move .city,.move .sleepers{animation-play-state:running}
.back .city,.back .sleepers{animation-direction:reverse}
.board .train{animation:glow 1.2s ease-in-out infinite alternate}
.stops{position:absolute;bottom:8px;left:14px;right:14px;display:flex;justify-content:space-between;font-weight:600;font-size:.85rem}
@keyframes scroll{to{transform:translateX(-50%)}}
@keyframes glow{to{filter:drop-shadow(0 0 10px #f2b63c)}}
#status{font-size:2rem;font-weight:600} .done #status{color:var(--green)} .board #status{color:var(--red)}
ol{display:flex;gap:8px;list-style:none;padding:0;margin:14px 0}
li{flex:1;border-top:6px solid #cfdde6;padding-top:6px;font-size:.85rem;transition:border-color .5s}
li.on{border-color:var(--red);font-weight:600}
.list{display:grid;gap:8px} h2{font-size:1rem;margin:20px 0 8px}
.ways{display:flex;gap:8px;margin-top:14px}.ways button{flex:1;justify-content:center}.off{opacity:.55}
button{font:inherit;color:inherit;background:var(--paper);border:2px solid transparent;border-radius:10px;padding:10px 14px;cursor:pointer;display:flex;justify-content:space-between;gap:8px;text-align:left}
button[aria-pressed=true]{border-color:var(--ink)} button:focus-visible{outline:3px solid #f2b63c}
#demo{margin-top:12px}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body><main>
<header><h1>บางซื่อ ⇄ เชียงราก</h1><div id="clock"></div></header>
<div class="ways"><button data-w="out">ขาไป บางซื่อ → เชียงราก</button><button data-w="back">ขากลับ เชียงราก → บางซื่อ</button></div>
<div id="app">
 <div class="scene"><div class="city"></div><div class="ground"></div><div class="sleepers"></div>
  <div class="train" id="train"><svg viewBox="0 0 150 50" width="100%" aria-hidden="true">
   <path d="M4 4H120Q146 8 146 32V40H4Z" fill="#c8462f"/><path d="M4 4H120Q136 7 142 20H4Z" fill="#17324d"/>
   <path d="M14 9h20v8H14zM44 9h20v8H44zM74 9h20v8H74zM104 9h20v8h-20z" fill="#dcecf5"/>
   <circle cx="30" cy="42" r="7" fill="#17324d"/><circle cx="118" cy="42" r="7" fill="#17324d"/></svg></div>
  <div class="stops" id="stops"></div></div>
 <p id="status" aria-live="polite"></p><p id="detail"></p>
 <ol><li data-s="board">เตรียมขึ้นขบวน</li><li data-s="move">กำลังเดินทาง</li><li data-s="done">ถึงจุดหมายแล้ว</li></ol>
</div>
<button id="demo">ดูตัวอย่างการเดินทาง (เร่งเวลา)</button>
<h2>วิ่งทุกวัน</h2><div class="list" id="daily"></div>
<h2>วิ่งเฉพาะวันทำงาน (จันทร์-ศุกร์)</h2><div class="list" id="weekday"></div>
</main><script>
const $=id=>document.getElementById(id);
let way='out', picked=null, sim=null, current=null;
const hms=s=>[s/3600,s/60%60,s%60].map(v=>String(Math.floor(v)).padStart(2,'0')).join(':');
const secs=t=>{const [h,m]=t.split(':');return h*3600+m*60};
async function tick(){
 const asked=way; let data;
 try{data=await (await fetch('/api?way='+way+(sim!==null?'&sim='+hms(sim):''))).json()}
 catch(e){$('status').textContent='ติดต่อโปรแกรมไม่ได้ ตรวจว่า train.py ยังรันอยู่';return}
 if(asked!==way)return;
 const list=data.trains;
 const t=list.find(x=>x.no===picked)||list.find(x=>x.code!=='done'&&x.code!=='off')||list[list.length-1];
 current=t;
 $('clock').textContent=(sim!==null?'ตัวอย่าง ':'')+data.now;
 $('app').className=t.code+' '+way;
 $('train').style.setProperty('--p',way==='out'?t.progress:1-t.progress);
 $('status').textContent=t.text;
 const count=t.code==='done'||t.code==='off'?'':` · ${t.code==='move'?'ถึงใน':'ออกใน'} ${hms(t.left)}`;
 $('detail').textContent=`ขบวน ${t.no} ออก ${t.dep} ถึง ${t.arr}`+count;
 $('stops').innerHTML=['บางซื่อ','ดอนเมือง','รังสิต','เชียงราก'].map(n=>`<span>${n}</span>`).join('');
 document.querySelectorAll('li').forEach(e=>e.classList.toggle('on',e.dataset.s===t.code));
 document.querySelectorAll('[data-w]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.w===way));
 for(const [id,flag] of [['daily',false],['weekday',true]])
  $(id).replaceChildren(...list.filter(x=>x.weekday===flag).map(x=>{const b=document.createElement('button');
   b.innerHTML=`<b>ขบวน ${x.no}</b><span>${x.dep} → ${x.arr}</span><span>${x.text}</span>`;
   b.className=x.code; b.setAttribute('aria-pressed',x.no===t.no);
   b.onclick=()=>{picked=x.no;sim=null;tick()};return b}));
 if(sim!==null){sim+=60; if(sim>secs(t.arr)+180)sim=null}
}
document.querySelectorAll('[data-w]').forEach(b=>b.onclick=()=>{way=b.dataset.w;picked=sim=current=null;tick()});
$('demo').onclick=()=>{if(!current)return;picked=current.no;sim=secs(current.dep)-300};
tick();setInterval(tick,1000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api":
            try:
                q = parse_qs(url.query)
                body = json.dumps(snapshot(q.get("way", ["out"])[0], q.get("sim", [None])[0]))
            except (ValueError, KeyError):
                return self.send_error(400)
            kind = "application/json"
        elif url.path == "/":
            body, kind = PAGE, "text/html"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"เปิด http://localhost:{PORT}  (กด Ctrl+C เพื่อหยุด)")
    webbrowser.open(f"http://localhost:{PORT}")
    server.serve_forever()
