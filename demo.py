"""Interactive local demo. Run from this folder with Python 3.12."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

PORT = 8785
import base64
import tempfile
import cv2
import numpy as np
from frameFilter import process_video


def render(q):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        path = root/"sample.mp4"
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 24, (320,180))
        try:
            for n in range(48):
                img = np.full((180,320,3), (61,38,22), np.uint8)
                cv2.circle(img, (28+n*5,88+int(42*np.sin(n/6))), 19, (197,235,96), -1)
                cv2.putText(img, f"Frame {n:02}", (12,165), cv2.FONT_HERSHEY_SIMPLEX, .58, (255,245,222),1)
                writer.write(img)
        finally:
            writer.release()
        process_video(path,{path.name:{"label":"FAKE"}},root/"out",max(1,min(24,q["stride"])))
        return [dict(name=p.name,png=base64.b64encode(p.read_bytes()).decode())
                for p in sorted(root.rglob("*.png"))]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return self.send_error(403)
        request = urlsplit(self.path)
        if request.path == "/":
            body = Path(__file__).with_name("demo.html").read_bytes()
            mime = "text/html"
        elif request.path == "/data" and self.headers.get("X-Demo") == "local":
            try:
                params = {k: int(v[0]) for k, v in parse_qs(request.query).items()}
                body = json.dumps(render(params)).encode()
                mime = "application/json"
            except (ValueError, IndexError, KeyError, TypeError):
                return self.send_error(400)
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Open http://127.0.0.1:{PORT}", flush=True)
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

