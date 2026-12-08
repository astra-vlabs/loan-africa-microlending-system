"""
Build dist/: a self-contained, runnable production package of Loan Africa for Windows x64.

    backend\\.venv\\Scripts\\python.exe deploy\\build_dist.py             full build
    backend\\.venv\\Scripts\\python.exe deploy\\build_dist.py --skip-web  reuse dist\\web from the previous build
    ... --force                                                         rebuild even if dist\\ holds a database

The build machine needs the backend venv (start.bat creates it), Node.js for the web build, and internet
access the first time (embeddable Python from python.org, wheels from PyPI). The package needs none of them.

What ends up in dist\\ (and nothing else):
    LoanAfrica.bat, LoanAfrica-Stop.bat, README.txt, config\\settings.ini
    runtime\\   official embeddable CPython (same version as the venv) + site-packages (wheels only, tests stripped)
                + app-local VC++ runtime DLLs, so no redistributable is needed
    app\\       backend compiled to .pyc (no .py source), seed data, trained AI models
    web\\       `npm run build` output (minified, no source maps)
"""

import argparse
import hashlib
import json
import os
import py_compile
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BACKEND = os.path.join(ROOT, 'backend')
FRONTEND = os.path.join(ROOT, 'frontend')
DIST = os.path.join(ROOT, 'dist')
CACHE = os.path.join(HERE, '.cache')

VERSION = '1.0.0'
APP_MODULES = ['wsgi_with_postgres', 'models', 'database_config', 'ai_credit', 'bootstrap', 'seed_branches',
               'seed_demo_portfolio', 'reset_admin_password']
RUNTIME_MODULES = ['la_runtime', 'serve_api', 'serve_web', 'ctl']
APP_DATA = ['chart_of_accounts_seed.json']
MODEL_FILES = ['ai_credit_model.joblib', 'ai_credit_metrics.json', 'credit_model.joblib']
EXTRA_PACKAGES = ['waitress>=3.0.2,<4']
SKIP_PACKAGES = {'pip', 'setuptools', 'wheel'}
VC_DLLS = ['msvcp140.dll', 'msvcp140_1.dll', 'msvcp140_2.dll', 'msvcp140_atomic_wait.dll', 'msvcp140_codecvt_ids.dll',
           'vcomp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'concrt140.dll']
SYSTEM32 = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32')


def step(text):
    print(f'\n== {text}', flush=True)


def die(text):
    print(f'\nBUILD FAILED: {text}', flush=True)
    sys.exit(1)


def run(cmd, **kw):
    print('   $ ' + ' '.join(cmd), flush=True)
    rc = subprocess.call(cmd, **kw)
    if rc != 0:
        die(f'command failed ({rc}): {" ".join(cmd)}')


def size_mb(path):
    total = 0
    for dirpath, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total / 1e6


def write_crlf(path, text):
    with open(path, 'w', encoding='ascii', newline='\r\n') as f:
        f.write(text.replace('\r\n', '\n'))


# ---------------------------------------------------------------- PE import scanner (DLL dependency check)

def pe_imports(path):
    with open(path, 'rb') as f:
        data = f.read()
    if data[:2] != b'MZ':
        return []
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        return []
    sections_n = struct.unpack_from('<H', data, pe + 6)[0]
    opt_size = struct.unpack_from('<H', data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', data, opt)[0]
    dirs = opt + (112 if magic == 0x20B else 96)
    sections = []
    for i in range(sections_n):
        vsize, vaddr, rsize, rptr = struct.unpack_from('<IIII', data, opt + opt_size + 40 * i + 8)
        sections.append((vaddr, max(vsize, rsize), rptr))

    def offset(rva):
        for va, size, ptr in sections:
            if va <= rva < va + size:
                return rva - va + ptr
        return None

    def cstr(o):
        return data[o:data.index(b'\0', o)].decode('ascii', 'replace')

    names = []
    for index, desc_size, name_field in ((1, 20, 12), (13, 32, 4)):          # imports, delay-load imports
        rva = struct.unpack_from('<I', data, dirs + 8 * index)[0]
        o = offset(rva) if rva else None
        while o is not None and o + desc_size <= len(data):
            name_rva = struct.unpack_from('<I', data, o + name_field)[0]
            if not name_rva:
                break
            n = offset(name_rva)
            if n is None:
                break
            names.append(cstr(n))
            o += desc_size
    return names


def check_dlls(runtime):
    """Every DLL a binary in the runtime needs must ship with it or be part of Windows itself."""
    shipped = {}
    for dirpath, _, files in os.walk(runtime):
        for f in files:
            if f.lower().endswith('.dll'):
                shipped.setdefault(f.lower(), dirpath)
    redist = {d.lower() for d in VC_DLLS}
    missing = {}
    for dirpath, _, files in os.walk(runtime):
        for f in files:
            if not f.lower().endswith(('.pyd', '.dll', '.exe')):
                continue
            for dep in pe_imports(os.path.join(dirpath, f)):
                d = dep.lower()
                if d.startswith(('api-ms-win-', 'ext-ms-')) or d in shipped:
                    continue
                if d not in redist and os.path.exists(os.path.join(SYSTEM32, dep)):
                    continue                                                    # part of Windows
                missing.setdefault(dep, []).append(os.path.relpath(os.path.join(dirpath, f), runtime))
    return missing


# ---------------------------------------------------------------- build steps

def preflight(args):
    if os.name != 'nt' or sys.maxsize <= 2 ** 32:
        die('build on 64-bit Windows with the backend venv: backend\\.venv\\Scripts\\python.exe deploy\\build_dist.py')
    if sys.prefix == sys.base_prefix:
        die('run this with the backend venv Python (backend\\.venv\\Scripts\\python.exe), which has the runtime packages')
    if not args.skip_web and not shutil.which('npm'):
        die('npm was not found: Node.js is needed on the build machine for the web build')
    if os.path.exists(DIST):
        data = [p for p in (os.path.join(DIST, 'app', 'instance', 'loan_africa.db'),) if os.path.exists(p)]
        if data and not args.force:
            die(f'{data[0]} exists: dist\\ holds live data. Move it somewhere safe, or pass --force to discard it.')


def build_web(args):
    target = os.path.join(DIST, 'web')
    if args.skip_web:
        saved = os.path.join(CACHE, 'web')
        if not os.path.isfile(os.path.join(saved, 'index.html')):
            die('--skip-web: there is no previous web build in deploy\\.cache\\web')
        shutil.copytree(saved, target)
        return
    step('Web app: production build (npm run build)')
    env = dict(os.environ, GENERATE_SOURCEMAP='false', REACT_APP_API_URL='', CI='false', BROWSER='none')
    run(['npm.cmd', 'run', 'build'], cwd=FRONTEND, env=env)
    build = os.path.join(FRONTEND, 'build')
    shutil.rmtree(os.path.join(CACHE, 'web'), ignore_errors=True)
    shutil.copytree(build, os.path.join(CACHE, 'web'))
    shutil.copytree(build, target)
    shutil.rmtree(build, ignore_errors=True)                                 # keep the source tree clean
    maps = [f for _, _, fs in os.walk(target) for f in fs if f.endswith('.map')]
    if maps:
        die(f'source maps found in the web build: {maps[:3]}')


def build_runtime():
    step('Runtime: embeddable CPython')
    v = sys.version_info
    version = f'{v.major}.{v.minor}.{v.micro}'
    os.makedirs(CACHE, exist_ok=True)
    archive = os.path.join(CACHE, f'python-{version}-embed-amd64.zip')
    if not os.path.exists(archive):
        url = f'https://www.python.org/ftp/python/{version}/python-{version}-embed-amd64.zip'
        print(f'   downloading {url}', flush=True)
        tmp = archive + '.part'
        curl = shutil.which('curl')
        if curl:   # resumable, retried, fails on a stall instead of hanging
            run([curl, '-L', '--fail', '--retry', '8', '--retry-delay', '3', '--retry-all-errors', '-C', '-',
                 '--speed-limit', '2000', '--speed-time', '45', '--connect-timeout', '20', '-o', tmp, url])
        else:
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, 'wb') as f:
                shutil.copyfileobj(r, f)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:
                os.remove(tmp)
                die('the downloaded Python archive is corrupt; run the build again')
        os.replace(tmp, archive)
    runtime = os.path.join(DIST, 'runtime')
    with zipfile.ZipFile(archive) as z:
        z.extractall(runtime)
    pth = [f for f in os.listdir(runtime) if f.endswith('._pth')]
    if not pth:
        die('the embeddable Python has no ._pth file')
    zip_name = f'python{v.major}{v.minor}.zip'
    with open(os.path.join(runtime, pth[0]), 'w', encoding='ascii', newline='\r\n') as f:
        f.write(f'{zip_name}\n.\nLib\\site-packages\n..\\app\nimport site\n')
    print(f'   CPython {version} embeddable -> runtime\\ ({pth[0]} points at Lib\\site-packages and ..\\app)')

    step('Runtime: packages (wheels only, exact versions from the build venv)')
    freeze = subprocess.run([sys.executable, '-m', 'pip', 'freeze', '--exclude-editable'], capture_output=True, text=True,
                            check=True).stdout.splitlines()
    pins = [l.strip() for l in freeze if l.strip() and not l.startswith('#')
            and l.split('==')[0].strip().lower() not in SKIP_PACKAGES]
    reqs = os.path.join(CACHE, 'requirements-dist.txt')
    with open(reqs, 'w', encoding='utf-8') as f:
        f.write('\n'.join(pins + EXTRA_PACKAGES) + '\n')
    site = os.path.join(runtime, 'Lib', 'site-packages')
    run([sys.executable, '-m', 'pip', 'install', '--target', site, '--only-binary=:all:', '--no-compile',
         '--disable-pip-version-check', '--no-warn-script-location', '--quiet', '-r', reqs])

    removed = 0
    for dirpath, dirnames, _ in os.walk(site, topdown=True):
        for d in list(dirnames):
            if d in ('tests', '__pycache__'):
                shutil.rmtree(os.path.join(dirpath, d), ignore_errors=True)
                dirnames.remove(d)
                removed += 1
    shutil.rmtree(os.path.join(site, 'bin'), ignore_errors=True)               # console scripts: not used
    print(f'   removed {removed} test/cache folders')
    run([sys.executable, '-m', 'compileall', '-q', '-j', '0', site], stdout=subprocess.DEVNULL)

    step('Runtime: app-local VC++ runtime DLLs')
    copied = []
    for dll in VC_DLLS:
        src = os.path.join(SYSTEM32, dll)
        dst = os.path.join(runtime, dll)
        if os.path.exists(src) and not os.path.exists(dst):
            shutil.copy2(src, dst)
            copied.append(dll)
    print('   ' + (', '.join(copied) or 'already present'))
    return version


def build_app(py_version):
    step('Backend: compile to bytecode')
    app = os.path.join(DIST, 'app')
    os.makedirs(os.path.join(app, 'instance'), exist_ok=True)
    os.makedirs(os.path.join(app, 'uploads', 'customers'), exist_ok=True)
    sources = [(os.path.join(BACKEND, f'{m}.py'), m) for m in APP_MODULES] + \
              [(os.path.join(HERE, 'runtime', f'{m}.py'), m) for m in RUNTIME_MODULES]
    digest = hashlib.sha256()
    for src, name in sources:
        if not os.path.exists(src):
            die(f'missing source module {src}')
        with open(src, 'rb') as f:
            digest.update(f.read())
        py_compile.compile(src, cfile=os.path.join(app, f'{name}.pyc'), dfile=f'app\\{name}.py', doraise=True)
    print(f'   {len(sources)} modules -> app\\*.pyc')
    for name in APP_DATA:
        shutil.copy2(os.path.join(BACKEND, name), os.path.join(app, name))
    for name in MODEL_FILES:
        src = os.path.join(BACKEND, 'instance', name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(app, 'instance', name))
        elif name.startswith('ai_credit'):
            die(f'trained AI model {src} is missing: start the system once (start.bat) so it trains')
    packages = {}
    for line in open(os.path.join(CACHE, 'requirements-dist.txt'), encoding='utf-8'):
        if '==' in line:
            k, v = line.strip().split('==', 1)
            packages[k] = v
    import importlib.metadata as md
    site = os.path.join(DIST, 'runtime', 'Lib', 'site-packages')
    for dist_info in os.listdir(site):
        if dist_info.endswith('.dist-info') and dist_info.lower().startswith('waitress'):
            packages['waitress'] = dist_info[len('waitress-'):-len('.dist-info')]
    build_id = datetime.now().strftime('%Y%m%d-%H%M') + '-' + digest.hexdigest()[:8]
    with open(os.path.join(app, 'build_info.json'), 'w', encoding='utf-8') as f:
        json.dump({'product': 'Loan Africa', 'version': VERSION, 'build_id': build_id,
                   'built_at': datetime.now().isoformat(timespec='seconds'), 'python': py_version,
                   'packages': packages}, f, indent=2)
    return build_id


def build_package_files():
    step('Launcher, configuration, README')
    pkg = os.path.join(HERE, 'package')
    for name in ('LoanAfrica.bat', 'LoanAfrica-Stop.bat', 'README.txt'):
        with open(os.path.join(pkg, name), encoding='utf-8') as f:
            write_crlf(os.path.join(DIST, name), f.read())
    os.makedirs(os.path.join(DIST, 'config'), exist_ok=True)
    with open(os.path.join(pkg, 'settings.ini'), encoding='utf-8') as f:
        write_crlf(os.path.join(DIST, 'config', 'settings.ini'), f.read())


def verify():
    step('Verify the package')
    problems = []
    for dirpath, _, files in os.walk(os.path.join(DIST, 'app')):
        for f in files:
            if f.endswith(('.py', '.pyw')):
                problems.append(f'source file in app\\: {f}')
    for dirpath, _, files in os.walk(os.path.join(DIST, 'web')):
        for f in files:
            if f.endswith(('.map', '.jsx', '.ts', '.tsx')):
                problems.append(f'source file in web\\: {f}')

    # Import everything with a clean environment (no PATH to any Python) from the package itself
    clean = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'VIRTUAL_ENV', 'CONDA'))}
    clean['PATH'] = os.pathsep.join([SYSTEM32, os.path.dirname(SYSTEM32), os.path.join(SYSTEM32, 'Wbem')])
    probe = ('import sys, flask, flask_cors, flask_sqlalchemy, sqlalchemy, waitress, numpy, pandas, scipy, scipy.stats, '
             'sklearn, sklearn.ensemble, sklearn.linear_model, xgboost, joblib, openpyxl, la_runtime, ctl, serve_api, serve_web; '
             'import ai_credit as ai; b = __import__("joblib").load(r"app\\instance\\ai_credit_model.joblib"); '
             's = ai.generate_population(3, seed=2).iloc[0]; '
             'r = ai.assess(b, {k: (None if s[k] != s[k] else s[k]) for k in ai.FEATURES}); '
             'print("runtime OK", sys.version.split()[0], "| xgboost", xgboost.__version__, "| sample score", r["score"])')
    proc = subprocess.run([os.path.join(DIST, 'runtime', 'python.exe'), '-X', 'utf8', '-W', 'error::UserWarning', '-c', probe],
                          cwd=DIST, env=clean, capture_output=True, text=True)
    print('   ' + (proc.stdout.strip() or proc.stderr.strip()[-600:]))
    if proc.returncode != 0:
        problems.append('the packaged runtime cannot import the AI engine (see above)')

    # The whole Flask app from bytecode only (in-memory database, throwaway key: nothing is written to dist\)
    app_env = dict(clean, FLASK_ENV='testing', SECRET_KEY='build-verification-only')
    app_probe = ('import wsgi_with_postgres as a; c = a.app.test_client(); r = c.get("/health"); '
                 'print("app OK | routes", len(list(a.app.url_map.iter_rules())), "| /health", r.status_code)')
    proc = subprocess.run([os.path.join(DIST, 'runtime', 'python.exe'), '-X', 'utf8', '-c', app_probe],
                          cwd=DIST, env=app_env, capture_output=True, text=True)
    print('   ' + (proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr.strip()[-800:]))
    if proc.returncode != 0 or 'app OK' not in proc.stdout:
        problems.append('the packaged runtime cannot start the Flask application (see above)')
    leftovers = [f for f in os.listdir(os.path.join(DIST, 'app', 'instance')) if f not in MODEL_FILES]
    if leftovers:
        problems.append(f'the verification wrote files into app\\instance: {leftovers}')

    missing = check_dlls(os.path.join(DIST, 'runtime'))
    if missing:
        for dep, users in missing.items():
            problems.append(f'{dep} is needed by {users[0]} but is neither shipped nor part of Windows')
    else:
        print('   DLL dependencies: every binary resolves to the package or to Windows itself')

    for part in ('runtime', 'app', 'web'):
        print(f'   {part:8s} {size_mb(os.path.join(DIST, part)):7.1f} MB')
    print(f'   total    {size_mb(DIST):7.1f} MB')
    if problems:
        die('\n  - ' + '\n  - '.join(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--skip-web', action='store_true')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    started = time.time()
    preflight(args)
    if os.path.exists(DIST):
        step('Removing the previous dist\\')
        shutil.rmtree(DIST)
    os.makedirs(DIST)
    build_web(args)
    py_version = build_runtime()
    build_id = build_app(py_version)
    build_package_files()
    verify()
    print(f'\nBUILD OK: dist\\ (build {build_id}) in {time.time() - started:.0f}s. Start it with dist\\LoanAfrica.bat', flush=True)


if __name__ == '__main__':
    main()
