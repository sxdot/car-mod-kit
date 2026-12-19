#!/usr/bin/env python3
"""Upload a mod ZIP to the GT Mod Manager website (https://gtmods.site), as the site's own uploader does.

    python3 -I gtmods_upload.py login                 # once, by the person, in a terminal: asks for the password
    python3 -I gtmods_upload.py whoami                # which account the saved session is
    python3 -I gtmods_upload.py upload --game gt3r --zip X.zip --picture X.png --name "..." --slug ... \
        --description "..." [--version 1.0] [--license "..."] [--category cars] [--dry-run]

The session cookie is kept in ~/.config/gtmods/session (mode 600) and never printed. An AI agent uses `whoami` and
`upload`; it never types the password: `login` is for the person. A mod whose slug already exists for that game gets
the ZIP as a new version (`--version` must be new); its name, category and description stay as first uploaded.

The API (server/internal/api/upload.go in GT-Mod-Manager): POST /api/v1/mods/upload, Content-Type
application/vnd.gtmods.upload, headers X-GTMods-Upload: 1, X-GTMods-Metadata-Length, X-GTMods-Screenshot-Length;
the body is the metadata JSON, then the picture (JPEG or PNG, at most 4 MiB), then the ZIP. Standard library only.
"""
import argparse, getpass, http.cookiejar, io, json, os, pathlib, re, sys, urllib.error, urllib.request

SITE = os.environ.get('GTMODS_URL', 'https://gtmods.site').rstrip('/')
COOKIE = '__Host-gtmods_session'
SESSION = pathlib.Path(os.environ.get('GTMODS_SESSION_FILE', pathlib.Path.home() / '.config/gtmods/session'))
MAX_PICTURE = 4 << 20


def request(method, path, body=None, headers=None, session=None, timeout=60):
    h = {'Accept': 'application/json', 'User-Agent': 'gtmods-upload/1.0'}  # no Origin header: a non-browser client
    h.update(headers or {})
    if session:
        h['Cookie'] = f'{COOKIE}={session}'
    req = urllib.request.Request(SITE + path, data=body, headers=h, method=method)
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        with opener.open(req, timeout=timeout) as r:
            data, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        data, status = e.read(), e.code
    try:
        out = json.loads(data or b'null')
    except ValueError:
        out = {'error': data[:300].decode('utf-8', 'replace')}
    return status, out, {c.name: c.value for c in jar}


def saved_session():
    if not SESSION.exists():
        sys.exit(f'No saved session: the person runs  python3 -I {sys.argv[0]} login  in a terminal first.')
    return SESSION.read_text(encoding='utf-8').strip()


def whoami(session):
    status, me, _ = request('GET', '/api/v1/auth/me', session=session)
    if status != 200 or not isinstance(me, dict):
        sys.exit(f'The saved session is not signed in (HTTP {status}): run  login  again.')
    return me.get('user', me)


def cmd_login(a):
    if not sys.stdin.isatty():
        sys.exit('login asks for the password in a terminal; run it yourself, not through an agent.')
    ident = a.user or input('Username or email: ').strip()
    pw = getpass.getpass('Password: ')
    status, out, cookies = request('POST', '/api/v1/auth/login', json.dumps({'identifier': ident, 'password': pw}).encode(),
                                   {'Content-Type': 'application/json'})
    if status != 200 or COOKIE not in cookies:
        sys.exit(f'Login failed (HTTP {status}): {out.get("error") if isinstance(out, dict) else out}')
    SESSION.parent.mkdir(parents=True, exist_ok=True)
    SESSION.touch(mode=0o600); SESSION.chmod(0o600); SESSION.write_text(cookies[COOKIE], encoding='utf-8')
    print('Signed in as', whoami(cookies[COOKIE]).get('username'), '- session saved to', SESSION)


def cmd_whoami(a):
    me = whoami(saved_session())
    print(me.get('username'), '(role:', me.get('role'), ')')


def own_mod_id(session, game, name):
    """The mod's id among the signed-in account's own submissions (only its uploader can add a version)."""
    path = '/api/v1/me/submissions'
    for _ in range(200):  # the list comes in pages, newest first; 'next' is the cursor for the page after
        status, out, _ = request('GET', path, session=session)
        rows = out if isinstance(out, list) else next((v for v in (out or {}).values() if isinstance(v, list)), [])
        for r in rows:
            if r.get('game') == game and r.get('name') == name:
                return r['mod_id']
        nxt = out.get('next') if isinstance(out, dict) else None
        if not nxt or not rows:
            break
        path = f'/api/v1/me/submissions?before={nxt}'
    sys.exit(f'{game} mod "{name}" exists but is not among this account\'s uploads: choose another --slug')


def picture_bytes(path):
    data = pathlib.Path(path).read_bytes()
    if len(data) <= MAX_PICTURE and (data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n'):
        return data  # the site takes JPEG or PNG; anything else (WebP...) becomes JPEG below
    from PIL import Image  # only for a picture that is not JPEG/PNG or is over the site's 4 MiB
    im = Image.open(path).convert('RGB'); buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=90); data = buf.getvalue()
    if len(data) > MAX_PICTURE:
        sys.exit(f'{path}: still over 4 MiB as JPEG; use a smaller picture')
    return data


def cmd_upload(a):
    z = pathlib.Path(a.zip)
    if not z.is_file() or z.suffix.lower() != '.zip':
        sys.exit(f'{z}: not a ZIP file')
    if a.game not in ('gt3r', 'gt4r'):
        sys.exit('--game must be gt3r or gt4r')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,79}', a.slug):
        sys.exit('--slug: lower case letters, digits and dashes, 2-80 long')
    if len(a.license) > 160:
        sys.exit('--license: at most 160 characters')
    pic = picture_bytes(a.picture) if a.picture else b''
    status, cats, _ = request('GET', '/api/v1/categories')
    slugs = [c['slug'] for c in cats] if status == 200 else []
    if a.category not in slugs:
        sys.exit(f'--category {a.category!r} is not one of the site\'s: {", ".join(slugs)}')
    status, existing, _ = request('GET', f'/api/v1/mods/{a.game}/{a.slug}')
    update = status == 200
    meta = {'Version': a.version, 'Changelog': a.changelog, 'License': a.license, 'PackageFormat': 'native'}
    if update:
        mod_id = own_mod_id(saved_session(), a.game, existing.get('name')) if not a.dry_run else '<id>'
        path = f'/api/v1/mods/{mod_id}/versions'
    else:
        path = '/api/v1/mods/upload'
        meta.update(Name=a.name, Slug=a.slug, Game=a.game, Category=a.category, Description=a.description)
    m = json.dumps(meta).encode()
    print(('NEW VERSION of ' if update else 'NEW MOD ') + f'{a.game}/{a.slug}: {z.name} ({z.stat().st_size} bytes), '
          f'picture {len(pic)} bytes')
    print(json.dumps(meta, indent=1))
    if a.dry_run:
        print('dry run: nothing sent'); return
    session = saved_session()
    me = whoami(session)
    if a.expect_user and me.get('username', '').lower() != a.expect_user.lower():
        sys.exit(f'Signed in as {me.get("username")}, not {a.expect_user}: the site shows the signed-in account as the uploader.')
    body = m + pic + z.read_bytes()
    headers = {'Content-Type': 'application/vnd.gtmods.upload', 'X-GTMods-Upload': '1',
               'X-GTMods-Metadata-Length': str(len(m))}
    if pic:
        headers['X-GTMods-Screenshot-Length'] = str(len(pic))
    status, out, _ = request('POST', path, body, headers, session, timeout=3600)
    if status != 201:
        sys.exit(f'Upload refused (HTTP {status}): {out.get("error") if isinstance(out, dict) else out}')
    state = out.get('status') if isinstance(out, dict) else None
    print('Uploaded by', me.get('username'), '-', 'published' if state == 'approved' else f'status: {state} (awaiting approval)')
    print(f'{SITE}/mods/{a.game}/{a.slug}  (mod {out.get("mod_id")}, version {out.get("version_id")})')


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = p.add_subparsers(dest='cmd', required=True)
l = sub.add_parser('login'); l.add_argument('--user'); l.set_defaults(f=cmd_login)
sub.add_parser('whoami').set_defaults(f=cmd_whoami)
u = sub.add_parser('upload')
u.add_argument('--game', required=True, help='gt3r or gt4r: the site\'s game section')
u.add_argument('--zip', required=True); u.add_argument('--picture', help='PNG or JPEG shown on the mod page')
u.add_argument('--name', required=True); u.add_argument('--slug', required=True)
u.add_argument('--description', default=''); u.add_argument('--category', default='cars')
u.add_argument('--version', default='1.0'); u.add_argument('--changelog', default='')
u.add_argument('--license', default='You can do whatever the hell you want with this mod')
u.add_argument('--expect-user', default='sxdot', help='refuse unless signed in as this account ("" to skip)')
u.add_argument('--dry-run', action='store_true')
u.set_defaults(f=cmd_upload)
a = p.parse_args(); a.f(a)
