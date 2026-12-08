"""
Loan Africa controller, run by LoanAfrica.bat with the bundled Python:

    LoanAfrica.bat                 start everything (first run: create the database, load branches, check the AI model)
    LoanAfrica.bat stop            stop the API and the web app
    LoanAfrica.bat status          what is running
    LoanAfrica.bat demo            load the demo portfolio (140 sample borrowers), then start
    LoanAfrica.bat reset-admin     reset an Administrator password
    options: --no-browser  --no-pause
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

import la_runtime as rt

CREATE_NEW_CONSOLE = 0x00000010
SW_SHOWMINNOACTIVE = 7


def say(text=''):
    print(text, flush=True)


def banner():
    info = rt.build_info()
    say()
    say('  ======================================================')
    say('    L O A N   A F R I C A   -   AI credit decisioning')
    say(f"    production build {info.get('version', '')}  ({info.get('build_id', '')})")
    say('  ======================================================')


def fail(title, *hints):
    say()
    say('  ' + '=' * 70)
    say(f'    FAILED: {title}')
    say('  ' + '-' * 70)
    for h in hints:
        say(f'    {h}')
    say('  ' + '=' * 70)
    return 1


# ---------------------------------------------------------------- probes

def http_get(url, timeout=3.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return None, b''


def api_up(cfg):
    status, _ = http_get(f"http://127.0.0.1:{cfg['api_port']}/health")
    return status == 200


def web_up(cfg):
    status, body = http_get(f"http://127.0.0.1:{cfg['web_port']}/")
    return status == 200 and b'<title>Loan Africa' in body


def port_pids(port):
    try:
        out = subprocess.run(['netstat', '-ano', '-p', 'tcp'], capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return set()
    pids = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3].upper() == 'LISTENING' and re.search(rf':{port}$', parts[1]):
            pids.add(int(parts[4]))
    return pids


def kill(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)


def tail(path, lines=25):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            content = f.readlines()[-lines:]
        return ['      ' + l.rstrip() for l in content] or ['      (log is empty)']
    except OSError:
        return ['      (no log yet)']


# ---------------------------------------------------------------- actions

def run_backend_tool(module, *args):
    """Run a backend helper (bootstrap, reset_admin_password) with the production environment."""
    return subprocess.call([rt.PYTHON, '-X', 'utf8', '-m', module, *args], cwd=rt.ROOT, env=rt.backend_env())


def initialise():
    """First run, or first run of a new build: database tables, branches, AI model check."""
    marker = os.path.join(rt.INSTANCE_DIR, '.initialised')
    build_id = rt.build_info().get('build_id', 'unknown')
    if os.path.exists(marker) and open(marker).read().strip() == build_id:
        say('      Database and AI engine ready.')
        return 0
    say('      Preparing the database and AI engine (first start of this build)...')
    os.makedirs(rt.INSTANCE_DIR, exist_ok=True)
    log_path = os.path.join(rt.LOG_DIR, 'init.log')
    with open(log_path, 'a', encoding='utf-8') as log:
        log.write(f"\n==== init {time.strftime('%Y-%m-%d %H:%M:%S')} build {build_id} ====\n")
        log.flush()
        proc = subprocess.run([rt.PYTHON, '-X', 'utf8', '-m', 'bootstrap', 'init'], cwd=rt.ROOT,
                              env=rt.backend_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding='utf-8', errors='replace')
        log.write(proc.stdout)
    for line in proc.stdout.splitlines():
        if line.strip().startswith(('Database ready', 'Branches', 'No branches', 'AI-Credit', 'Staff', 'ERROR', 'Training')):
            say('        ' + line.strip())
    if proc.returncode != 0:
        return fail('Preparing the database failed', 'See logs\\init.log for details.')
    with open(marker, 'w') as f:
        f.write(build_id)
    return 0


def spawn(module):
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = SW_SHOWMINNOACTIVE
    return subprocess.Popen([rt.PYTHON, '-X', 'utf8', '-m', module], cwd=rt.ROOT, env=rt.backend_env(),
                            creationflags=CREATE_NEW_CONSOLE, startupinfo=si, close_fds=True)


def wait_for(check, proc, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return True
        if proc is not None and proc.poll() is not None:     # the service exited: no point waiting
            return False
        time.sleep(1)
    return check()


def start_service(cfg, name, module, port, check, seconds):
    label = 'API' if name == 'api' else 'Web app'
    if check(cfg):
        say(f'      {label} is already running on port {port}.')
        return 0
    busy = port_pids(port)
    if busy:
        return fail(f'Port {port} is in use by another program (PID {", ".join(map(str, sorted(busy)))})',
                    'Close that program, or choose another port in config\\settings.ini, then start again.')
    say(f'      Starting the {label.lower()}...')
    proc = spawn(module)
    if not wait_for(lambda: check(cfg), proc, seconds):
        say(f'      Last lines of logs\\{name}.log:')
        for line in tail(os.path.join(rt.LOG_DIR, f'{name}.log')):
            say(line)
        return fail(f'The {label.lower()} did not start', f'See logs\\{name}.log for the full error.')
    return 0


def start(cfg, open_browser, demo):
    os.makedirs(rt.LOG_DIR, exist_ok=True)
    os.makedirs(rt.UPLOAD_DIR, exist_ok=True)
    say()
    say('  [1/3] Database and AI engine')
    if initialise():
        return 1
    if demo:
        say('      Loading the demo portfolio (1-3 minutes)...')
        if run_backend_tool('bootstrap', 'demo'):
            return fail('Loading the demo portfolio failed', 'See the ERROR line above.')
    say()
    say('  [2/3] API')
    if start_service(cfg, 'api', 'serve_api', cfg['api_port'], api_up, 120):
        return 1
    say()
    say('  [3/3] Web app')
    if start_service(cfg, 'web', 'serve_web', cfg['web_port'], web_up, 60):
        return 1

    host = 'localhost' if cfg['host'] in ('127.0.0.1', 'localhost', '0.0.0.0') else cfg['host']
    url = f"http://{host}:{cfg['web_port']}"
    status, body = http_get(f"http://127.0.0.1:{cfg['web_port']}/api/auth/setup-status")
    needs_setup = status == 200 and json.loads(body or b'{}').get('needs_setup')
    if open_browser:
        webbrowser.open(url)
    say()
    say('  ======================================================')
    say('    Loan Africa is running')
    say('  ------------------------------------------------------')
    say(f'    Open            {url}')
    say(f'    Borrower portal {url}/track')
    if cfg['host'] == '0.0.0.0':
        say('    Other computers on your network can use this PC\'s address with the same port.')
    if needs_setup:
        say('    First visit: create the Administrator account.')
    say()
    say('    The API and web app run in two minimised windows.')
    say('    Stop:  LoanAfrica.bat stop   (or close those two windows)')
    say('    Logs:  logs\\api.log   logs\\web.log')
    say('  ======================================================')
    return 0


def stop(cfg):
    say()
    say('  Stopping Loan Africa...')
    for name, port, check in (('web', cfg['web_port'], web_up), ('api', cfg['api_port'], api_up)):
        pid_file = os.path.join(rt.LOG_DIR, f'{name}.pid')
        if os.path.exists(pid_file):
            try:
                kill(int(open(pid_file).read().strip()))
            except ValueError:
                pass
            os.remove(pid_file)
        if check(cfg):                                         # started some other way: stop whatever serves it
            for pid in port_pids(port):
                kill(pid)
    time.sleep(1)
    still = [n for n, c in (('API', api_up), ('web app', web_up)) if c(cfg)]
    if still:
        return fail(f"Could not stop the {' and '.join(still)}", 'Close their windows by hand.')
    say('  Stopped.')
    return 0


def status(cfg):
    say()
    say(f"    API       {'running on port ' + str(cfg['api_port']) if api_up(cfg) else 'not running'}")
    say(f"    Web app   {'running on port ' + str(cfg['web_port']) if web_up(cfg) else 'not running'}")
    db = os.path.join(rt.INSTANCE_DIR, 'loan_africa.db')
    say(f"    Database  {('app\\instance\\loan_africa.db (' + str(round(os.path.getsize(db) / 1e6, 1)) + ' MB)') if os.path.exists(db) else 'not created yet (created on first start)'}")
    return 0


def main(argv):
    args = [a.lower() for a in argv]
    pause = '--no-pause' not in args and sys.stdin is not None and sys.stdin.isatty()
    open_override = False if '--no-browser' in args else None
    commands = [a for a in args if not a.startswith('--')]
    command = commands[0] if commands else 'start'
    banner()
    try:
        cfg = rt.settings()
    except SystemExit as e:
        rc = fail(str(e))
    else:
        if command in ('start', 'demo'):
            rc = start(cfg, cfg['open_browser'] if open_override is None else False, demo=(command == 'demo'))
        elif command == 'stop':
            rc = stop(cfg)
        elif command == 'status':
            rc = status(cfg)
        elif command in ('reset-admin', 'resetadmin'):
            rc = run_backend_tool('reset_admin_password')
        elif command in ('help', '/?', '-h'):
            say(__doc__)
            rc = 0
        else:
            rc = fail(f'Unknown command "{command}"', 'Use: LoanAfrica.bat [start|stop|status|demo|reset-admin]')
    if pause:
        say()
        try:
            input('  Press Enter to close this window (Loan Africa keeps running). ' if rc == 0 and command in ('start', 'demo')
                  else '  Press Enter to close this window. ')
        except EOFError:
            pass
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
