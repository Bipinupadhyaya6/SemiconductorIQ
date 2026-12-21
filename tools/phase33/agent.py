"""Consume one signed main release using only the VM's storage reader identity."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from email.utils import formatdate
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

HOME = Path.home()
STATE = HOME / '.siq33'
KEY = Path(__file__).with_name('verify.pem')
BASE = 'https://siqrelease285d8b44ab.blob.core.windows.net/releases/production/'
IMDS = 'http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fstorage.azure.com%2F'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def reader():
    fetch = build_opener(ProxyHandler({}), NoRedirect()).open
    with fetch(Request(IMDS, headers={'Metadata': 'true'}), timeout=10) as r:
        token = json.load(r)['access_token']

    def get(name, limit):
        headers = {'Authorization': 'Bearer ' + token, 'x-ms-version': '2023-11-03',
                   'x-ms-date': formatdate(usegmt=True)}
        with fetch(Request(BASE + name, headers=headers), timeout=45) as response:
            data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Oversized blob')
        return data
    return get


def event(status, request):
    line = f'{int(time.time())} {status} {request}'
    with (STATE / 'history.log').open('a') as f:
        print(line, file=f, flush=True)
        os.fsync(f.fileno())
    print(line, flush=True)


def process(raw, get, helper, work, armed):
    sig, msg = work / 'signature', work / 'request'
    sig.write_bytes(raw[:64])
    msg.write_bytes(raw[64:])
    subprocess.run(['openssl', 'pkeyutl', '-verify', '-rawin', '-pubin',
                    '-inkey', KEY, '-sigfile', sig, '-in', msg],
                   stdout=subprocess.DEVNULL, check=True, timeout=10)
    text = raw[64:].decode('ascii')
    match = re.fullmatch(r'siq33 1503569354 Production main (plan|deploy) ([1-9]\d*) ([1-9]\d*) ([1-9]\d*) (\d{10}) ([a-f0-9]{40}) ([a-f0-9]{64})', text)
    if not match:
        raise ValueError('Wrong release format or target')
    mode, number, attempt, run, issued, commit, digest = match.groups()
    cursor = STATE / 'cursor'
    seq = (int(number), int(attempt))
    last = json.loads(cursor.read_text())
    if type(last) is not list or len(last) != 2 or any(type(v) is not int or v < 0 for v in last):
        raise ValueError('Invalid release cursor')
    if seq <= tuple(last):
        return
    if not -60 <= time.time() - int(issued) <= 1800:
        raise ValueError('Expired or future request. Dispatch a fresh run.')
    if mode == 'deploy' and not armed:
        raise ValueError('Deploy refused in rehearsal mode')
    if mode == 'deploy' and int(issued) <= int((STATE / 'armed-at').read_text()):
        raise ValueError('Dispatch a new run after arming')
    if mode == 'deploy' and not (STATE / 'plan-ok').exists():
        raise ValueError('First complete a signed plan')
    archive = work / 'siq-release.zip'
    archive.write_bytes(get(f'{commit}/{run}-{attempt}/siq-release.zip', helper.LIMIT))
    actual, _ = helper.read(archive, digest)
    if actual != commit:
        raise ValueError('Commit mismatch')
    # Claim before activation. Failures need a new approved attempt.
    temp = STATE / 'next'
    with temp.open('w') as f:
        json.dump(seq, f)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(cursor)
    fd = os.open(STATE, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    event('START', text)
    args = [sys.executable, '-I', HOME / 'release.py', mode, archive, digest]
    if mode == 'deploy':
        args.extend(['--approve', commit])
    try:
        subprocess.run(args, check=True)
    except BaseException:
        event('FAILED-check-journal', text)
        raise
    if mode == 'plan':
        (STATE / 'plan-ok').write_text(text)
    event('OK', text)


def main():
    import importlib.util
    os.umask(0o077)
    if HOME != Path('/home/azureuser') or os.geteuid() == 0 or sys.argv[1:] not in ([], ['--armed']):
        raise SystemExit('Run as azureuser. Default is plan only.')
    spec = importlib.util.spec_from_file_location('siq_release', HOME / 'release.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    with (STATE / 'lock').open('a') as lock, tempfile.TemporaryDirectory() as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        get = reader()
        try:
            raw = get('request.bin', 1024)
        except HTTPError as e:
            if e.code == 404:
                print('No published request')
                return
            raise
        process(raw, get, helper, Path(tmp), '--armed' in sys.argv)


if __name__ == '__main__':
    main()
