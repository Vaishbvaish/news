"""Try the app on this computer: python serve.py, then open http://localhost:8000"""
import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(SimpleHTTPRequestHandler):
    """Python's basic server can't jump to the middle of a recording; this adds that."""

    def send_head(self):
        wanted = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))
        path = self.translate_path(self.path)
        if not wanted or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        start = int(wanted.group(1))
        end = min(int(wanted.group(2) or size - 1), size - 1)
        if start > end:
            self.send_error(416)
            return None
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self.left = end - start + 1
        file = open(path, "rb")
        file.seek(start)
        return file

    def copyfile(self, source, output):
        left = self.__dict__.pop("left", None)
        try:
            if left is None:
                return super().copyfile(source, output)
            while left > 0 and (data := source.read(min(65536, left))):
                output.write(data)
                left -= len(data)
        except ConnectionError:
            pass  # the browser moved on to another part

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Open http://localhost:8000 (press Ctrl+C to stop)")
    folder = Path(__file__).parent / "public"
    ThreadingHTTPServer(("127.0.0.1", 8000), partial(Handler, directory=str(folder))).serve_forever()
