"""The eye: X_ITE in Chrome, two views, four moments. python eye.py list.json outdir"""

import sys, json, os, base64, time, http.server, threading, functools
from playwright.sync_api import sync_playwright

HTML = """<!doctype html><script type="module">
import X3D from "/xite/x_ite.min.mjs"; window.X3D=X3D; await X3D(); window.ready=1;</script>
<x3d-canvas id=c style="width:%dpx;height:%dpx;display:block" antialiased="false" preserveDrawingBuffer="true" splashScreen="false" notifications="false" contentScale="1"></x3d-canvas>"""
JS = """async([src,times,views])=>{const b=document.getElementById('c').browser; const s=await b.createX3DFromString(src); await b.replaceWorld(s);
const out=[]; const get=n=>{try{return s.getNamedNode(n)}catch(e){return null}};
for(const t of ['Clock','Beats']){const n=get(t); if(n) n.enabled=false;}
for(const [v,t] of views.flatMap(v=>times.map(t=>[v,t]))){ const vp=get(v); if(vp){vp.jump=true; vp.set_bind=true;}
 for(const n of ['YawPath','ShoulderPath','ElbowPath','WristPath','BeaconPath','BallPath']){const q=get(n); if(q) try{q.set_fraction=t}catch(e){}}
 await b.nextFrame(); await b.nextFrame(); await b.nextFrame();
 out.push(b.canvas? b.canvas[0]?.toDataURL('image/png') : document.getElementById('c').shadowRoot.querySelector('canvas').toDataURL('image/png'));}
return out;}"""


def serve(root):
    H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    H.log_message = lambda *a: None

    class Q(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k):
            super().__init__(*a, directory=root, **k)

        def log_message(s, *a):
            pass

    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
    threading.Thread(target=h.serve_forever, daemon=True).start()
    return h.server_port


def shoot(items, outdir, size=(480, 300), times=(0.07, 0.3355, 0.6, 0.85), views=("Wide", "Cell")):
    os.makedirs("/tmp/xsrv", exist_ok=True)
    if not os.path.exists("/tmp/xsrv/xite"):
        os.symlink("/home/user/xite/node_modules/x_ite/dist", "/tmp/xsrv/xite")
    open(f"/tmp/xsrv/p{os.getpid()}.html", "w").write(HTML % size)
    port = serve("/tmp/xsrv")
    os.makedirs(outdir, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=[
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--no-sandbox",
                "--ignore-gpu-blocklist",
            ],
        )
        pg = b.new_page(viewport=dict(width=size[0] + 20, height=size[1] + 20))
        err = []
        pg.on("console", lambda m: err.append(m.text))
        pg.goto(f"http://127.0.0.1:{port}/p{os.getpid()}.html")
        pg.wait_for_function("window.ready", timeout=60000)
        log = {}
        for n, f in items:
            err.clear()
            t = time.time()
            try:
                r = pg.evaluate(JS, [open(f).read(), list(times), list(views)])
                for i, u in enumerate(r):
                    open(f"{outdir}/{n}-{i}.png", "wb").write(base64.b64decode(u.split(",")[1]))
                log[n] = dict(
                    ok=True,
                    msg=[e for e in err if "warn" in e.lower() or "error" in e.lower() or "Bad" in e][:3],
                    s=time.time() - t,
                )
            except Exception as e:
                log[n] = dict(ok=False, msg=[str(e)[:200]])
        b.close()
    return log


if __name__ == "__main__":
    print(
        json.dumps(
            shoot(
                json.load(open(sys.argv[1])),
                sys.argv[2],
                times=tuple(json.loads(sys.argv[3])) if len(sys.argv) > 3 else (0.07, 0.3355, 0.6, 0.85),
            ),
            indent=0,
        )[:3000]
    )
