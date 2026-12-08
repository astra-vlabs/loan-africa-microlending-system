"""
Shared paths, settings and logging for the packaged Loan Africa runtime (dist/).

Layout of an exported package:
    LoanAfrica.bat          launcher (calls `runtime\\python.exe -m ctl ...`)
    config\\settings.ini     ports, network binding, browser
    runtime\\                embedded CPython + site-packages (+ VC++ runtime DLLs)
    app\\                    compiled backend (.pyc), seed data, trained AI models, instance\\ (database), uploads\\
    web\\                    production build of the web app
    logs\\                   api.log, web.log, init.log and pid files (created at run time)
"""

import configparser
import ctypes
import json
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
RUNTIME_DIR = os.path.join(ROOT, 'runtime')
PYTHON = os.path.join(RUNTIME_DIR, 'python.exe')
WEB_DIR = os.path.join(ROOT, 'web')
LOG_DIR = os.path.join(ROOT, 'logs')
CONFIG_FILE = os.path.join(ROOT, 'config', 'settings.ini')
INSTANCE_DIR = os.path.join(APP_DIR, 'instance')
UPLOAD_DIR = os.path.join(APP_DIR, 'uploads', 'customers')

DEFAULTS = {'host': '127.0.0.1', 'web_port': '3000', 'api_port': '5000', 'threads': '8', 'open_browser': 'yes'}


def settings():
    parser = configparser.ConfigParser()
    parser.read_dict({'server': DEFAULTS})
    if os.path.exists(CONFIG_FILE):
        parser.read(CONFIG_FILE, encoding='utf-8')
    s = parser['server']

    def port(key):
        value = s.get(key, DEFAULTS[key]).strip()
        if not value.isdigit() or not 1 <= int(value) <= 65535:
            raise SystemExit(f'config\\settings.ini: {key} must be a port number (1-65535), not "{value}"')
        return int(value)

    cfg = {
        'host': (s.get('host') or '127.0.0.1').strip(),
        'web_port': port('web_port'),
        'api_port': port('api_port'),
        'threads': max(2, int((s.get('threads') or '8').strip() or 8)),
        'open_browser': (s.get('open_browser') or 'yes').strip().lower() in ('yes', 'true', '1', 'on'),
    }
    if cfg['web_port'] == cfg['api_port']:
        raise SystemExit('config\\settings.ini: web_port and api_port must be different')
    return cfg


def build_info():
    try:
        with open(os.path.join(APP_DIR, 'build_info.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'build_id': 'unknown', 'version': 'unknown'}


def backend_env(base=None):
    """Environment for every backend process: production config, SQLite in app\\instance, UTF-8 output."""
    env = dict(base if base is not None else os.environ)
    env['FLASK_ENV'] = 'production'
    env.setdefault('DATABASE_URL', 'sqlite:///loan_africa.db')     # relative: Flask-SQLAlchemy puts it in app\instance
    env['PYTHONUTF8'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    env.pop('PYTHONPATH', None)
    env.pop('PYTHONHOME', None)
    return env


class Tee:
    """Write to the service's console window and its log file at the same time."""

    def __init__(self, *streams):
        self.streams = [s for s in streams if s is not None]

    def write(self, data):
        for s in self.streams:
            try:
                s.write(data)
                s.flush()
            except Exception:
                pass
        return len(data)

    def flush(self):
        for s in self.streams:
            try:
                s.flush()
            except Exception:
                pass

    def isatty(self):
        return False


def attach_service(name, title):
    """Console title, rotating log file tee'd with the console, and a pid file for `LoanAfrica.bat stop`."""
    os.makedirs(LOG_DIR, exist_ok=True)
    try:
        ctypes.windll.kernel32.SetConsoleTitleW(title)
    except Exception:
        pass
    log_path = os.path.join(LOG_DIR, f'{name}.log')
    if os.path.exists(log_path) and os.path.getsize(log_path) > 5 * 1024 * 1024:
        os.replace(log_path, log_path + '.1')
    log = open(log_path, 'a', encoding='utf-8', buffering=1)
    sys.stdout = Tee(sys.__stdout__, log)
    sys.stderr = Tee(sys.__stderr__, log)
    with open(os.path.join(LOG_DIR, f'{name}.pid'), 'w') as f:
        f.write(str(os.getpid()))
    return log_path
