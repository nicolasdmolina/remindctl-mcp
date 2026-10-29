"""Show a local OAuth handoff without printing OAuth parameters or raw diagnostics."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import threading
from urllib.parse import urlsplit
from launch import client_spec


def main():
    command, env = client_spec()
    command[1] = str(Path(command[1]).with_name("client.js"))
    command.remove("--silent")
    authorization = {"url": None}

    class Handoff(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{server.server_port}" or self.path != "/":
                self.send_error(404)
                return
            if authorization["url"] is None:
                self.send_error(503, "Sign-in not ready; refresh shortly")
                return
            self.send_response(302)
            self.send_header("Location", authorization["url"])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()

    # Browsers may preconnect without sending a request. A threaded server keeps
    # that idle connection from blocking the handoff or bounded shutdown.
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handoff)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    child = subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)

    def consume():
        for line in child.stderr:
            candidate = line.strip()
            parsed = urlsplit(candidate) if candidate.startswith("https://") else None
            if parsed and parsed.netloc == "nicolass-mac-mini.tail6333e8.ts.net" and parsed.path == "/.idp/auth":
                authorization["url"] = candidate
                print(json.dumps({"approval_page": f"http://127.0.0.1:{server.server_port}/", "client": "Nicky Reminders workspace client"}), flush=True)

    threading.Thread(target=consume, daemon=True).start()
    try:
        code = child.wait(timeout=360)
    except subprocess.TimeoutExpired:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
        code = 2
    finally:
        authorization["url"] = None
        server.shutdown()
        server.server_close()
    print(json.dumps({"authentication_probe": "PASS" if code == 0 else "BLOCKED", "exit_code": code}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
