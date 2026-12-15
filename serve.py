"""Single-process Waitress entry. Run with python -B serve.py."""
import os
import threading
from rotation import Rotation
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
    if host not in ("127.0.0.1","0.0.0.0") or mode not in ("analyst","keyless"):
        raise SystemExit("Invalid deployment configuration.")
    if host != "127.0.0.1" and mode != "analyst":
        raise SystemExit("Public binding requires the Analyst adapter.")
    if mode == "analyst":
        key = env.get("COINGECKO_PRO_API_KEY", "")
        if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
            raise SystemExit("Missing or invalid server credential.")
    try:
        port = int(env.get("PORT","8765"))
        if not 0 < port <= 65535:
            raise ValueError()
    except ValueError:
        raise SystemExit("Invalid PORT.") from None
    return host,port,mode


def main():
    from waitress import create_server
    host,port,mode = settings(os.environ)
    study = Rotation(mode)
    http = create_server(application(study),host=host,port=port,threads=6,
                         expose_tracebacks=False,ident="PoolScope",
                         max_request_body_size=8192,max_request_header_size=16384,
                         channel_timeout=30,clear_untrusted_proxy_headers=True)
    worker = threading.Thread(target=study.run,daemon=True)
    worker.start()
    try:
        http.run()
    finally:
        study.stop.set()
        http.close()


if __name__ == "__main__":
    main()
