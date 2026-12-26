#!/usr/bin/env python3
"""Proxy HTTP local para Navidrome en iPad 3 (iOS 8).

El iPad habla HTTP con este proceso y este reenvía a Navidrome.
También sirve únicamente index.html como cliente web.

Pistas transcodificadas: Navidrome contesta esas pistas con 200 y sin
soporte de rangos (y a veces sin Content-Length, en chunked). Safari de
iOS 8 pide rangos (bytes=0-1...) y, al recibir siempre 200 desde el byte 0,
reinterpreta el flujo y vuelve a empezar la misma pista en bucle. Para
evitarlo, cuando el upstream responde 200 a una petición con Range o
entrega el cuerpo sin Content-Length, el proxy lee la respuesta completa,
la guarda un rato en memoria y la sirve como un fichero normal:
Content-Length, Accept-Ranges: bytes y 206 + Content-Range si toca.
"""

import argparse
import collections
import http.client
import http.server
import json
import os
import re
import ssl
import threading
import time
import urllib.parse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INDEX = os.path.join(BASE_DIR, "index.html")
DEFAULT_UPSTREAM = os.environ.get("NAVIDROME_UPSTREAM", "http://127.0.0.1:4533")
DEFAULT_PREFIX = os.environ.get("NAVIDROME_PREFIX", "/navidrome")
DEFAULT_HOST = os.environ.get("PROXY_HOST", "0.0.0.0")
DEFAULT_PORT = int(os.environ.get("PROXY_PORT", "8081"))
DEFAULT_TIMEOUT = int(os.environ.get("UPSTREAM_TIMEOUT", "180"))

# Respuestas que se guardan en memoria (p. ej. una pista transcodificada).
CACHE_TTL_SECONDS = 600.0
CACHE_MAX_BYTES = 64 * 1024 * 1024
# Tope duro para leer de una vez una respuesta sin longitud conocida.
BUFFER_MAX_BYTES = 256 * 1024 * 1024

HOP_BY_HOP = (
    "host", "connection", "keep-alive", "proxy-connection",
    "transfer-encoding", "upgrade", "te", "trailer"
)
UPSTREAM_SKIP = (
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-length",
    "date", "server"
)
SECRET_PARAMS = r"(?:ApiKey|api_key|token|password|pass|p|t|s)"
RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def parse_range(value, total):
    """(inicio, fin) del rango; None si no se soporta; 'unsatisfiable' si cae fuera."""
    if not value:
        return None
    m = RANGE_RE.match(value.strip())
    if not m:
        return None
    first, last = m.group(1), m.group(2)
    if first == "" and last == "":
        return None
    if first == "":
        suffix = int(last)
        if suffix <= 0 or total == 0:
            return "unsatisfiable"
        start = max(0, total - suffix)
        end = total - 1
    else:
        start = int(first)
        if start >= total:
            return "unsatisfiable"
        if last == "":
            end = total - 1
        else:
            end = int(last)
            if end < start:
                return None
            end = min(end, total - 1)
    return start, end


class ProxyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_request(self, code="-", size="-"):
        path = re.sub(
            r"([?&]" + SECRET_PARAMS + r"=)[^&\s]+",
            r"\1<oculto>",
            self.path,
            flags=re.IGNORECASE
        )
        self.log_message('"%s %s %s" %s %s', self.command, path,
                         self.request_version, str(code), str(size))

    def _is_proxy(self):
        prefix = self.server.prefix
        return self.path == prefix or self.path.startswith(prefix + "/")

    def do_GET(self):
        if self._is_proxy():
            self._proxy()
        else:
            self._serve_static()

    def do_HEAD(self):
        if self._is_proxy():
            self._proxy()
        else:
            self._serve_static()

    def do_POST(self):
        if self._is_proxy():
            self._proxy()
        else:
            self.send_error(405)

    def do_DELETE(self):
        if self._is_proxy():
            self._proxy()
        else:
            self.send_error(405)

    def do_OPTIONS(self):
        if self._is_proxy():
            self._proxy()
        else:
            self.send_error(405)

    def _serve_static(self):
        if self.command not in ("GET", "HEAD"):
            self.send_error(405)
            return
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        try:
            with open(self.server.index_path, "rb") as fh:
                data = fh.read()
        except OSError:
            self.send_error(404)
            return
        marker = "<head><script>window.__NAVIDROME_PROXY__=%s;</script>" % json.dumps(self.server.prefix)
        text = data.decode("utf-8", "replace")
        if "<head>" in text:
            text = text.replace("<head>", marker, 1)
        data = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _rewrite_location(self, value):
        up = self.server.upstream
        prefix = self.server.prefix
        for base in (up.scheme + "://" + up.netloc,):
            if value.startswith(base + "/") or value == base:
                return prefix + value[len(base):]
        if value.startswith("/") and not value.startswith("//"):
            return prefix + value
        return value

    # --------------------------------------------------------- servidor de
    # respuestas ya completas en memoria (rangos incluidos)

    def _send_media(self, ctype, body, range_header, extra=None):
        total = len(body)
        rng = parse_range(range_header, total) if range_header else None
        if rng == "unsatisfiable":
            self.send_response(416, "Range Not Satisfiable")
            if ctype:
                self.send_header("Content-Type", ctype)
            self.send_header("Content-Range", "bytes */%d" % total)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        start = end = None
        if rng:
            start, end = rng
            self.send_response(206, "Partial Content")
            payload = body[start:end + 1]
        else:
            self.send_response(200, "OK")
            payload = body
        if extra:
            for key, value in extra:
                self.send_header(key, value)
        if ctype:
            self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        if rng:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _read_upstream(self, resp):
        """Lee el cuerpo entero. (ok, datos): ok=False si supera BUFFER_MAX_BYTES."""
        reader = getattr(resp, "read", resp.read1)
        chunks = []
        total = 0
        while True:
            chunk = reader(65536)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > BUFFER_MAX_BYTES:
                return False, b"".join(chunks)
        return True, b"".join(chunks)

    def _send_partial_then_stream(self, resp, partial):
        """Salida de emergencia si el cuerpo es enorme: lo leído y el resto en directo."""
        self.send_response(resp.status, resp.reason)
        ctype = resp.getheader("Content-Type")
        for key, value in resp.getheaders():
            lk = key.lower()
            if lk in UPSTREAM_SKIP or lk in ("accept-ranges", "content-range"):
                continue
            self.send_header(key, value)
        self.send_header("Connection", "close")
        self.close_connection = True
        self.end_headers()
        if self.command != "HEAD":
            if partial:
                self.wfile.write(partial)
            reader = getattr(resp, "read", resp.read1)
            while True:
                chunk = reader(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def _proxy(self):
        parsed = urllib.parse.urlsplit(self.path)
        prefix = self.server.prefix
        path = parsed.path[len(prefix):] or "/"
        if self.server.upstream_path:
            path = self.server.upstream_path.rstrip("/") + path
        if parsed.query:
            path += "?" + parsed.query

        # 1) ¿Está ya en memoria (misma URL pedida hace poco)?
        if self.command in ("GET", "HEAD"):
            hit = self.server.cache_get(self.path)
            if hit is not None:
                body, ctype = hit
                self._send_media(ctype, body, self.headers.get("Range"))
                return

        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None

        headers = {}
        for key, value in self.headers.items():
            if key.lower() in HOP_BY_HOP:
                continue
            headers[key] = value
        headers["Accept-Encoding"] = "identity"

        up = self.server.upstream
        if up.scheme == "https":
            context = ssl.create_default_context()
            conn = http.client.HTTPSConnection(
                up.hostname, up.port or 443, context=context,
                timeout=self.server.upstream_timeout
            )
        else:
            conn = http.client.HTTPConnection(
                up.hostname, up.port or 80,
                timeout=self.server.upstream_timeout
            )
        headers_sent = False
        try:
            conn.request(self.command, path, body=body, headers=headers)
            resp = conn.getresponse()

            # 2) Respuesta completa que el cliente podría querer trocear:
            #    upstream contestó 200 a una petición con Range, o no da longitud.
            range_header = self.headers.get("Range")
            upstream_length = resp.getheader("Content-Length")
            wants_buffer = (
                self.command in ("GET", "HEAD")
                and resp.status == 200
                and (range_header is not None or upstream_length is None)
            )
            if wants_buffer:
                ok, data = self._read_upstream(resp)
                if ok:
                    ctype = resp.getheader("Content-Type") or "application/octet-stream"
                    extra = [
                        (key, value)
                        for key, value in resp.getheaders()
                        if key.lower() not in UPSTREAM_SKIP
                        and key.lower() not in ("accept-ranges", "content-range", "content-type")
                        and key.lower() != "location"
                    ]
                    for key, value in resp.getheaders():
                        if key.lower() == "location":
                            extra.append((key, self._rewrite_location(value)))
                    self._send_media(ctype, data, range_header, extra)
                    if self.command == "GET":
                        self.server.cache_put(self.path, data, ctype)
                else:
                    self._send_partial_then_stream(resp, data)
                return

            self.send_response(resp.status, resp.reason)
            for key, value in resp.getheaders():
                lk = key.lower()
                if lk in UPSTREAM_SKIP:
                    continue
                if lk == "location":
                    value = self._rewrite_location(value)
                self.send_header(key, value)

            content_length = resp.getheader("Content-Length")
            if content_length is not None:
                self.send_header("Content-Length", content_length)
            else:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            headers_sent = True

            if self.command != "HEAD":
                reader = getattr(resp, "read1", resp.read)
                while True:
                    chunk = reader(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            if headers_sent:
                self.log_error("Proxy interrupted: %r", exc)
            else:
                msg = ("Proxy error: " + repr(exc)).encode("utf-8", "replace")
                try:
                    self.send_response(502)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(msg)
                except Exception:
                    pass
        finally:
            conn.close()


class ProxyServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, upstream_url, prefix, timeout, index_path):
        parsed = urllib.parse.urlsplit(upstream_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("URL upstream no válida: " + upstream_url)
        self.upstream = parsed
        self.upstream_path = parsed.path.rstrip("/") if parsed.path and parsed.path != "/" else ""
        self.prefix = prefix
        self.upstream_timeout = timeout
        self.index_path = index_path
        self.cache = collections.OrderedDict()
        self.cache_bytes = 0
        self.cache_lock = threading.Lock()
        super().__init__(address, ProxyHandler)

    def cache_get(self, key):
        with self.cache_lock:
            item = self.cache.get(key)
            if item is None:
                return None
            body, ctype, expires = item
            if expires < time.time():
                del self.cache[key]
                self.cache_bytes -= len(body)
                return None
            self.cache.move_to_end(key)
            return body, ctype

    def cache_put(self, key, body, ctype):
        if len(body) > CACHE_MAX_BYTES:
            return
        with self.cache_lock:
            old = self.cache.pop(key, None)
            if old is not None:
                self.cache_bytes -= len(old[0])
            self.cache[key] = (body, ctype, time.time() + CACHE_TTL_SECONDS)
            self.cache_bytes += len(body)
            while self.cache_bytes > CACHE_MAX_BYTES and self.cache:
                _old_key, (old_body, _old_type, _old_exp) = self.cache.popitem(last=False)
                self.cache_bytes -= len(old_body)


def main():
    parser = argparse.ArgumentParser(
        description="Proxy HTTP local para Navidrome en iPad 3"
    )
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="Interfaz de escucha (por defecto 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="Puerto de escucha (por defecto 8081)")
    parser.add_argument("--upstream", default=DEFAULT_UPSTREAM,
                        help="URL de Navidrome (por defecto http://127.0.0.1:4533)")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX,
                        help="Prefijo de proxy (por defecto /navidrome)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help="Timeout upstream en segundos (por defecto 180)")
    parser.add_argument("--index", default=DEFAULT_INDEX,
                        help="Ruta del index.html a servir")
    args = parser.parse_args()

    prefix = "/" + args.prefix.strip("/")
    if prefix == "/":
        parser.error("--prefix no puede ser /")

    server = ProxyServer(
        (args.host, args.port), args.upstream, prefix, args.timeout, args.index
    )
    print("Proxy en http://%s:%d/ -> %s/ (prefijo local %s)" % (
        args.host, args.port, args.upstream.rstrip("/"), prefix), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
