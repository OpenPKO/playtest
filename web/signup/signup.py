import hashlib
import html
import os
import re
import socket
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import psycopg

NAME_RE = re.compile(r"[A-Za-z0-9_]{3,16}")
LIMIT, WINDOW = 10, 3600
PROXY_HOST = "caddy"
GATE_PUBLIC_HOST = os.environ["GATE_PUBLIC_HOST"]
GATE_PUBLIC_PORT = os.environ["GATE_PUBLIC_PORT"]
CONTENT_URL = "https://github.com/OpenPKO/playtest/releases/latest"
INSTALL_URL = "https://openpko.org/download/"
STATIC_TYPES = {".woff2": "font/woff2", ".webp": "image/webp", ".ico": "image/x-icon"}
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
STATIC = {
    "/static/" + name: (STATIC_TYPES[ext], open(os.path.join(STATIC_DIR, name), "rb").read())
    for name in os.listdir(STATIC_DIR)
    if (ext := os.path.splitext(name)[1]) in STATIC_TYPES
}

# shortcut: rate limit lives in memory and resets on container restart, move it to postgres if restarts get abused
created = defaultdict(deque)
lock = threading.Lock()

PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>OpenPKO playtest</title>
<link rel="icon" href="/static/favicon.ico" type="image/x-icon">
<style>
@font-face{{font-family:Barlow;font-weight:600;font-display:swap;src:url(/static/barlow-latin-600.woff2) format("woff2")}}
:root{{color-scheme:dark;--ink:#f2f3f4;--bg:#141517;--raised:#1c1d20;--accent:#ffd35c;--link:#9ccfff;--text:color-mix(in srgb,var(--ink) 75%,var(--bg));--gray-3:color-mix(in srgb,var(--ink) 60%,var(--bg));--gray-5:color-mix(in srgb,var(--ink) 16%,var(--bg));--gray-6:color-mix(in srgb,var(--ink) 8%,var(--bg));--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue","Noto Sans",Arial,sans-serif;--heading:Barlow,var(--sans);--mono:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,"Liberation Mono","Courier New",monospace}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:var(--sans);line-height:1.75;-webkit-font-smoothing:antialiased;color:var(--text);background:var(--bg)}}
.title{{padding:1.5rem 1rem;border-bottom:1px solid var(--gray-6)}}
.title h1{{display:flex;align-items:center;gap:.75rem;max-width:45rem;margin:0 auto}}
.title a{{display:flex}}
.title img{{width:2.5rem;height:2.5rem}}
main{{max-width:47rem;margin:0 auto;padding:1.5rem 1rem 3rem}}
h1,h2{{font-family:var(--heading);font-weight:600;line-height:1.2;color:var(--ink)}}
h1{{font-size:2.1875rem}}
h2{{margin:0 0 .5rem;font-size:1.5rem}}
p{{margin:0 0 1rem}}
a{{color:var(--link)}}
a:hover{{color:var(--ink)}}
.aside{{margin:0 0 1.5rem;padding:1rem;border-left:.25rem solid var(--aside-border);background:var(--aside-bg);color:var(--ink)}}
.caution{{--aside-border:hsl(41 82% 63%);--aside-bg:hsl(41 39% 22%)}}
.note{{--aside-border:hsl(234 100% 60%);--aside-bg:hsl(234 54% 20%)}}
.danger{{--aside-border:hsl(339 82% 63%);--aside-bg:hsl(339 39% 22%)}}
.success{{--aside-border:hsl(101 82% 63%);--aside-bg:hsl(101 39% 22%)}}
.steps{{margin:2rem 0 0;padding:0;list-style:none;counter-reset:step}}
.steps>li{{position:relative;min-height:2.125rem;padding:0 0 1.5rem 2.75rem;counter-increment:step}}
.steps>li:before{{content:counter(step);position:absolute;left:0;top:0;width:1.75rem;height:1.75rem;line-height:1.75rem;text-align:center;font-size:.8125rem;font-weight:600;color:var(--ink);background:var(--gray-6);box-shadow:inset 0 0 0 1px var(--gray-5);border-radius:99rem}}
.steps>li:after{{content:"";position:absolute;left:calc(.875rem - .5px);top:2.125rem;bottom:.375rem;width:1px;background:var(--gray-5)}}
.steps>li:last-child:after{{display:none}}
.steps h2{{padding-top:.15rem}}
.box{{padding:1.5rem;background:var(--raised);border:1px solid var(--gray-5);border-radius:.5rem}}
label{{display:block;margin:0 0 1rem;font-weight:600;color:var(--ink)}}
input[type=text],input[type=password]{{display:block;width:100%;margin-top:.25rem;padding:.5rem .75rem;font:inherit;font-weight:400;color:var(--ink);background:var(--bg);border:1px solid var(--gray-5);border-radius:.5rem}}
input[type=text]:focus,input[type=password]:focus{{outline:none;border-color:var(--accent)}}
label.check{{display:flex;align-items:center;gap:.5rem;font-weight:400;color:var(--text)}}
input[type=checkbox]{{width:1rem;height:1rem;margin:0;accent-color:var(--accent)}}
button{{display:inline-flex;align-items:center;min-height:3.5rem;padding:0 1.75rem;font:600 1.25rem var(--heading);color:#1c1604;background:var(--accent);border:0;border-radius:999rem;cursor:pointer}}
button:hover{{background:#ffe08a}}
button:focus-visible{{outline:2px solid var(--ink);outline-offset:3px}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:.25rem 1rem;margin:0 0 1rem;padding:.75rem 1rem;background:var(--raised);border:1px solid var(--gray-5);border-radius:.5rem}}
dt{{color:var(--gray-3)}}
dd{{margin:0;font-family:var(--mono);color:var(--ink);user-select:all}}
</style>
</head>
<body>
<div class="title"><h1><a href="https://openpko.org/" aria-label="openpko.org"><img src="/static/icon.webp" alt="" width="40" height="40"></a>OpenPKO playtest</h1></div>
<main>
<p class="aside caution">This is a test server with limited GM accounts, to try the OpenPKO client and help test it. It is not a server to play on. It may be reset or go offline at any time, and you may lose your accounts and characters.</p>
<ol class="steps">
<li>
<h2>Create an account</h2>
<div class="box">
{message}
<form method="post" action="/">
<label>Username <input type="text" name="username" value="{username}" required minlength="3" maxlength="16" pattern="[A-Za-z0-9_]+" autocomplete="username"></label>
<label>Password <input type="password" name="password" required minlength="4" maxlength="32" autocomplete="new-password"></label>
<label class="check"><input type="checkbox" name="gm"> GM account</label>
<button type="submit">Create account</button>
</form>
</div>
</li>
<li>
<h2>Install the client</h2>
<p>Download OpenPKO and follow the <a href="{install}">install steps</a>.</p>
</li>
<li>
<h2>Get the content</h2>
<p>Download the zip from the <a href="{content}">latest content release</a> and unzip it as the install steps say.</p>
<p class="aside note">Installing the content manually is temporary. A later version of OpenPKO will download it from each server when you join it.</p>
</li>
<li>
<h2>Add the server</h2>
<p>In the client, open Online, then Add server. Give the server any name, and type:</p>
<dl>
<dt>Host</dt><dd>{host}</dd>
<dt>Port</dt><dd>{port}</dd>
</dl>
<p>Then join the server and log in with your account.</p>
</li>
</ol>
</main>
</body>
</html>
"""


def connect(prefix):
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ[prefix + "_DB_NAME"],
        user=os.environ[prefix + "_DB_USER"],
        password=os.environ[prefix + "_DB_PASSWORD"],
        autocommit=True,
    )


def create(name, password, gm):
    digest = hashlib.blake2s(password.encode()).hexdigest().upper()
    with connect("ACCOUNT") as acc:
        row = acc.execute(
            "insert into account_login (name, password) values (%s, %s) on conflict (name) do nothing returning id",
            (name, digest),
        ).fetchone()
        if row is None:
            return 409, "Username taken."
        if gm:
            try:
                with connect("GAME") as game:
                    game.execute(
                        "insert into account (ato_id, ato_nome, ator_ids, jmes) values (%s, %s, '0', 10)",
                        (row[0], name),
                    )
            except psycopg.Error:
                acc.execute("delete from account_login where id = %s", row)
                raise
    return 200, f"Account {name} created."


def signup(ip, name, password, gm):
    if not NAME_RE.fullmatch(name):
        return 400, "Username must be 3 to 16 characters from A-Z, a-z, 0-9 and _."
    if not 4 <= len(password) <= 32:
        return 400, "Password must be 4 to 32 characters."
    with lock:
        recent = created[ip]
        while recent and recent[0] < time.monotonic() - WINDOW:
            recent.popleft()
        if len(recent) >= LIMIT:
            return 429, "Too many accounts from your address, try again later."
        try:
            status, message = create(name, password, gm)
        except psycopg.Error as e:
            print(f"signup {name} failed: {e}", flush=True)
            return 500, "Could not create the account, try again later."
        if status == 200:
            recent.append(time.monotonic())
        return status, message


def visitor_address(peer, forwarded):
    try:
        proxies = set(socket.gethostbyname_ex(PROXY_HOST)[2])
    except OSError:
        proxies = set()
    if peer in proxies and forwarded:
        return forwarded.split(",")[-1].strip()
    return peer


class Handler(BaseHTTPRequestHandler):
    def render(self, status, message="", username=""):
        body = PAGE.format(
            message=f'<p class="aside {"success" if status == 200 else "danger"}">{html.escape(message)}</p>'
            if message
            else "",
            username=html.escape(username),
            host=html.escape(GATE_PUBLIC_HOST),
            port=html.escape(GATE_PUBLIC_PORT),
            install=INSTALL_URL,
            content=CONTENT_URL,
        ).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        file = STATIC.get(self.path)
        if file is None:
            self.render(200)
            return
        content_type, body = file
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=604800")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or int(length) > 4096:
            self.render(400, "Bad request.")
            return
        form = parse_qs(self.rfile.read(int(length)).decode(errors="replace"))
        name = form.get("username", [""])[0]
        ip = visitor_address(self.client_address[0], self.headers.get("X-Forwarded-For"))
        status, message = signup(ip, name, form.get("password", [""])[0], "gm" in form)
        self.render(status, message, "" if status == 200 else name)


ThreadingHTTPServer(("", 8080), Handler).serve_forever()
