"""Loan Africa API: the Flask application served by Waitress (production WSGI server). Started by ctl.py."""

import logging
import os
import sys
from datetime import datetime

import la_runtime as rt


def main():
    cfg = rt.settings()
    rt.attach_service('api', f"Loan Africa API - port {cfg['api_port']}  (close this window to stop the API)")
    os.environ.update(rt.backend_env())                     # must be set before the app is imported
    os.makedirs(rt.UPLOAD_DIR, exist_ok=True)
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format='%(asctime)s %(name)s %(levelname)s %(message)s')

    print(f"\n==== Loan Africa API starting {datetime.now():%Y-%m-%d %H:%M:%S} (build {rt.build_info().get('build_id')}) ====")
    from waitress import serve
    import wsgi_with_postgres as appmod

    # The API only listens on this computer; browsers reach it through the web server's /api proxy.
    print(f"Loan Africa API listening on http://127.0.0.1:{cfg['api_port']}")
    serve(appmod.app, host='127.0.0.1', port=cfg['api_port'], threads=cfg['threads'],
          ident='LoanAfrica-API', channel_timeout=300, max_request_body_size=64 * 1024 * 1024)


if __name__ == '__main__':
    main()
