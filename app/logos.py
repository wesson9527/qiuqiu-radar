"""Bounded thumbnail cache. Only fetch official, HTTPS, non-redirecting OKX CDN URLs."""

import io, base64, threading, queue, time, urllib.request, re

try:
    from PIL import Image
except ImportError:
    Image = None


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


jobs = queue.Queue(256)
cache = {}
pending = set()
lock = threading.Lock()


def lookup(url):
    if (
        Image is None
        or not isinstance(url, str)
        or not re.fullmatch(
            r"https://static\.oklink\.com/cdn/web3/[A-Za-z0-9_./?%&=+~-]{1,1024}", url
        )
    ):
        return ""
    with lock:
        expiry, value = cache.get(url, (0, ""))
        if expiry < time.time() and url not in pending and not jobs.full():
            pending.add(url)
            jobs.put_nowait(url)
        return value


def worker():
    client = urllib.request.build_opener(Direct())
    while True:
        url = jobs.get()
        value = ""
        try:
            with client.open(
                urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                timeout=6,
            ) as resp:
                raw = resp.read(1048577)
            if len(raw) <= 1048576:
                with Image.open(
                    io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP", "GIF"]
                ) as im:
                    if im.width * im.height <= 4000000:
                        im.thumbnail((64, 64))
                        out = io.BytesIO()
                        im.convert("RGBA").save(out, "WEBP", quality=72)
                        value = base64.b64encode(out.getvalue()).decode()
        except Exception:
            pass
        with lock:
            cache[url] = (time.time() + (86400 if value else 300), value)
            pending.discard(url)
            if len(cache) > 1000:
                cache.pop(next(iter(cache)))
        jobs.task_done()


def start():
    for _ in range(4):
        threading.Thread(target=worker, daemon=True).start()
