"""Single-process Waitress entry. Run with python -B serve.py."""
import os
import threading
from rotation import Rotation
from fixed import FixedStudy
from snapshot import Snapshot
from server import response

STATUS = {200:"OK", 404:"Not Found", 405:"Method Not Allowed", 503:"Service Unavailable"}


def application(study):
    def app(environ, start_response):
        method = environ.get("REQUEST_METHOD")
        path = environ.get("PATH_INFO","")
        if environ.get("QUERY_STRING") and path.startswith("/api/"):
            path = ""
        code, body, headers = response(study, path, method)
        start_response(str(code)+" "+STATUS[code], headers)
        return [b"" if method=="HEAD" else body]
    return app


def settings(env):
    host = env.get("POOLSCOPE_BIND", "127.0.0.1")
    mode = env.get("POOLSCOPE_SOURCE", "keyless")
    opt=env.get("POOLSCOPE_PUBLIC_KEYLESS","0")
    if host not in ("127.0.0.1","0.0.0.0") or mode not in ("snapshot","keyless") or opt not in ("0","1"):
        raise SystemExit("Invalid PoolScope configuration.")
    if mode=="keyless" and host!="127.0.0.1" and opt!="1":
        raise SystemExit("Public binding requires explicit keyless opt-in.")
    try:
        port = int(env.get("PORT","8765"))
        if not 0 < port <= 65535:
            raise ValueError()
    except ValueError:
        raise SystemExit("Invalid PORT.") from None
    return host,port,mode


def select_study(mode,env):
    if mode=="snapshot":
        return Snapshot(env.get("POOLSCOPE_SAMPLE_B64"))
    if "POOLSCOPE_SAMPLE_B64" in env:
        raise SystemExit("Choose snapshot mode or remove the historical comparison set.")
    return FixedStudy() if env.get("POOLSCOPE_PUBLIC_KEYLESS")=="1" else Rotation(mode)


def main():
    from waitress import create_server
    host,port,mode = settings(os.environ)
    study = select_study(mode,os.environ)
    http = create_server(application(study),host=host,port=port,threads=6,
                         expose_tracebacks=False,ident="PoolScope",
                         max_request_body_size=8192,max_request_header_size=16384,
                         channel_timeout=30,clear_untrusted_proxy_headers=True)
    if mode=="keyless":
        threading.Thread(target=study.run,daemon=True).start()
    try:
        http.run()
    finally:
        study.stop.set()
        http.close()


if __name__ == "__main__":
    main()
