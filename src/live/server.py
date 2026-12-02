"""HTTPS receiver for the phone: analyses each completed Watch recording.

    python server.py --cert cert.pem --key key.pem [--port 8443] [--model <file>]

POST /complete/{session}  CSV body; saved, analysed, and the result returned as JSON
POST /batch/{session}     live batches; accepted and ignored until the live view exists
GET  /health              model hash
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from analyze import DEFAULT_MODEL, ROOT, analyze_csv, load_detector

NAME = re.compile(r"[0-9A-Fa-f-]{1,64}")
MAX_BODY = 200 * 1024 * 1024  # about 9 hours at 100 Hz


def make_server(host: str, port: int, model_path: str, out_dir: str,
                context: ssl.SSLContext | None = None) -> ThreadingHTTPServer:
    detector, model = load_detector(model_path)
    os.makedirs(out_dir, exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, body: dict | None = None) -> None:
            data = json.dumps(body).encode() if body is not None else b""
            self.send_response(status)
            if body is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path == "/health":
                self.reply(200, {"model": model})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self) -> None:
            kind, _, session = self.path.strip("/").partition("/")
            length = int(self.headers.get("Content-Length") or 0)
            if kind not in ("batch", "complete") or not NAME.fullmatch(session):
                return self.reply(404, {"error": "not found"})
            if length > MAX_BODY:
                return self.reply(413, {"error": "recording too large"})
            body = self.rfile.read(length)
            if kind == "batch":
                return self.reply(204)
            watch = self.headers.get("X-Watch-ID", "")
            stem = session + ("_" + watch if NAME.fullmatch(watch) else "")
            with open(os.path.join(out_dir, stem + ".csv"), "wb") as fh:
                fh.write(body)
            try:
                self.reply(200, analyze_csv(body, detector, model))
            except ValueError as error:
                self.reply(400, {"error": str(error)})

    server = ThreadingHTTPServer((host, port), Handler)
    if context:
        server.socket = context.wrap_socket(server.socket, server_side=True)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cert", help="TLS certificate (PEM)")
    parser.add_argument("--key", help="TLS private key (PEM)")
    parser.add_argument("--insecure-http", action="store_true", help="plain HTTP, for local tests only")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", default=os.path.join(ROOT, "data", "private", "recordings"))
    args = parser.parse_args(argv)
    context = None
    if not args.insecure_http:
        if not (args.cert and args.key):
            parser.error("--cert and --key are required (the phone only connects over HTTPS)")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
    server = make_server(args.host, args.port, args.model, args.out, context)
    print(f"listening on {'http' if context is None else 'https'}://{args.host}:{server.server_address[1]}")
    server.serve_forever()


if __name__ == "__main__":
    main()
