"""
Loan Africa web server: serves the production build of the web app (like `npm run preview`) and forwards
API calls to the backend, so the browser only ever talks to one address. Started by ctl.py.

    /api/*, /health, /database/*   -> proxied to the API on 127.0.0.1:<api_port>
    files that exist under web/    -> served with long caching for hashed assets
    anything else                  -> index.html (client-side routes such as /loans or /track)
"""

import http.client
import json
import os
import posixpath
import sys
import urllib.parse
from datetime import datetime
from email.utils import formatdate

import la_runtime as rt

HOP_BY_HOP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailers',
              'transfer-encoding', 'upgrade', 'host'}
API_PREFIXES = ('/api/', '/database/')
TYPES = {  # explicit, so the Windows registry can never serve scripts as text/plain
    '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
    '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
    '.ico': 'image/x-icon', '.webp': 'image/webp', '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
    '.txt': 'text/plain; charset=utf-8', '.map': 'application/json; charset=utf-8', '.webmanifest': 'application/manifest+json',
}


class WebApp:
    def __init__(self, root, api_port):
        self.root = os.path.realpath(root)
        self.index = os.path.join(self.root, 'index.html')
        self.api_port = api_port

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO') or '/'
        if path.startswith(API_PREFIXES) or path == '/health':
            return self.proxy(environ, start_response)
        if environ['REQUEST_METHOD'] not in ('GET', 'HEAD'):
            start_response('405 Method Not Allowed', [('Content-Type', 'text/plain'), ('Allow', 'GET, HEAD')])
            return [b'Method not allowed']
        return self.static(path, environ, start_response)

    # ---------------------------------------------------------------- static files
    def static(self, path, environ, start_response):
        rel = posixpath.normpath(urllib.parse.unquote(path)).lstrip('/')
        full = os.path.realpath(os.path.join(self.root, *rel.split('/'))) if rel not in ('', '.') else self.index
        inside = full == self.root or full.startswith(self.root + os.sep)
        if not inside or not os.path.isfile(full):
            if posixpath.splitext(rel)[1] and not rel.endswith('.html'):
                start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
                return [b'Not found']
            full = self.index                                     # client-side route -> the single-page app
        ext = os.path.splitext(full)[1].lower()
        stat = os.stat(full)
        etag = f'"{int(stat.st_mtime)}-{stat.st_size}"'
        cache = 'public, max-age=31536000, immutable' if rel.startswith('static/') else 'no-cache'
        headers = [('Content-Type', TYPES.get(ext, 'application/octet-stream')), ('Cache-Control', cache),
                   ('ETag', etag), ('Last-Modified', formatdate(stat.st_mtime, usegmt=True)),
                   ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'same-origin')]
        if environ.get('HTTP_IF_NONE_MATCH') == etag:
            start_response('304 Not Modified', headers)
            return [b'']
        headers.append(('Content-Length', str(stat.st_size)))
        start_response('200 OK', headers)
        if environ['REQUEST_METHOD'] == 'HEAD':
            return [b'']
        f = open(full, 'rb')
        wrapper = environ.get('wsgi.file_wrapper')
        return wrapper(f, 64 * 1024) if wrapper else iter(lambda: f.read(64 * 1024), b'')

    # ---------------------------------------------------------------- API proxy
    def proxy(self, environ, start_response):
        url = environ.get('RAW_URI')                                # exact request target, as the browser sent it
        if not url:
            url = urllib.parse.quote((environ.get('PATH_INFO') or '/').encode('latin-1'), safe="/:@!$&'()*+,;=-._~")
            if environ.get('QUERY_STRING'):
                url += '?' + environ['QUERY_STRING']
        headers = {}
        for key, value in environ.items():
            if key.startswith('HTTP_'):
                name = key[5:].replace('_', '-').title()
                if name.lower() not in HOP_BY_HOP:
                    headers[name] = value
        if environ.get('CONTENT_TYPE'):
            headers['Content-Type'] = environ['CONTENT_TYPE']
        length = int(environ.get('CONTENT_LENGTH') or 0)
        body = environ['wsgi.input'].read(length) if length else None
        if body is not None:
            headers['Content-Length'] = str(len(body))
        client = environ.get('REMOTE_ADDR', '')
        prior = headers.get('X-Forwarded-For')
        headers['X-Forwarded-For'] = f'{prior}, {client}' if prior else client
        headers['X-Forwarded-Proto'] = environ.get('wsgi.url_scheme', 'http')
        headers['X-Forwarded-Host'] = environ.get('HTTP_HOST', '')

        conn = http.client.HTTPConnection('127.0.0.1', self.api_port, timeout=300)
        try:
            conn.request(environ['REQUEST_METHOD'], url, body=body, headers=headers)
            resp = conn.getresponse()
        except OSError:
            conn.close()
            payload = json.dumps({'error': 'The Loan Africa API is not running. Start the system with LoanAfrica.bat.',
                                  'code': 'API_UNAVAILABLE'}).encode()
            start_response('502 Bad Gateway', [('Content-Type', 'application/json'), ('Content-Length', str(len(payload)))])
            return [payload]
        out = [(k, v) for k, v in resp.getheaders() if k.lower() not in HOP_BY_HOP]
        start_response(f'{resp.status} {resp.reason}', out)

        def stream():
            try:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                conn.close()
        return stream()


def main():
    cfg = rt.settings()
    rt.attach_service('web', f"Loan Africa Web - port {cfg['web_port']}  (close this window to stop the web app)")
    if not os.path.isfile(os.path.join(rt.WEB_DIR, 'index.html')):
        print(f'ERROR: the web app build is missing ({rt.WEB_DIR}\\index.html). Re-extract the package.')
        sys.exit(2)
    import logging
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    from waitress import serve
    print(f"\n==== Loan Africa web server starting {datetime.now():%Y-%m-%d %H:%M:%S} ====")
    shown = 'localhost' if cfg['host'] in ('127.0.0.1', 'localhost') else cfg['host']
    print(f"Serving {rt.WEB_DIR} on http://{shown}:{cfg['web_port']}  (API proxied to 127.0.0.1:{cfg['api_port']})")
    serve(WebApp(rt.WEB_DIR, cfg['api_port']), host=cfg['host'], port=cfg['web_port'], threads=cfg['threads'],
          ident='LoanAfrica-Web', channel_timeout=300, max_request_body_size=64 * 1024 * 1024)


if __name__ == '__main__':
    main()
