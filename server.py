"""Run once with python -B server.py. No filesystem HTTP fallback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, os, threading
from provider import Study

ROOT = Path(__file__).resolve().parent
FILES = {"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),"/style.css":("style.css","text/css")}
def response(study, path, method="GET"):
    code, content, mime = 404, b"Not found", "text/plain"
    if method not in ("GET","HEAD"):
        code,content = 405,b"Read only"
    elif path in FILES:
        fn,mime = FILES[path]
        content = (ROOT/"web"/fn).read_bytes()
        code = 200
    elif path == "/healthz":
        code,content = 200,b"ok"
    elif path in ("/readyz","/readyz/full"):
        ready=study.readiness(full=path.endswith("/full"))
        code,content=(200,b"ready") if ready else (503,b"not ready")
    elif path.startswith("/api/"):
        result = study.view(path)
        if result is not None:
            content = json.dumps(result,separators=(",",":"),allow_nan=False).encode()
            code,mime = 200,"application/json"
    headers = [
        ("Content-Type",mime+"; charset=utf-8"),("Content-Length",str(len(content))),
        ("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),
        ("Referrer-Policy","no-referrer"),("X-Frame-Options","DENY"),
        ("Content-Security-Policy","default-src 'none'; img-src data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")]
    if code == 405:
        headers.append(("Allow","GET, HEAD"))
    return code,content,headers


def make_server(study, port):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PoolScope"
        sys_version = ""
        def log_message(self,*args):
            pass
        def do_GET(self):
            code, content, headers = response(study, self.path, self.command)
            self.send_response(code)
            for key,value in headers:
                self.send_header(key,value)
            self.end_headers()
            if self.command == "HEAD":
                return
            try:
                self.wfile.write(content)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):
                pass
        do_HEAD = do_GET
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)


if __name__=="__main__":
    study = Study("keyless")
    with make_server(study,int(os.getenv("PORT","8765"))) as server:
        print("PoolScope local study at http://127.0.0.1:"+str(server.server_port)+"/",flush=True)
        threading.Thread(target=study.run,daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
