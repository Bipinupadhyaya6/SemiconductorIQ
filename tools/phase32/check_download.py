"""Read an approved test blob into memory on the Azure VM. Never install it."""
import hashlib
import io
import json
import re
import sys
import zipfile
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import URLError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def check(blob, digest, fetch):
    match = re.fullmatch(r'transfer/([0-9a-f]{40})/[0-9]+-[0-9]+/siq-release\.zip', blob)
    if not match or not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('Invalid blob path or SHA-256')
    url = 'http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fstorage.azure.com%2F'
    with fetch(Request(url, headers={'Metadata': 'true'}), timeout=10) as r:
        token = json.load(r)['access_token']
    url = 'https://siqrelease285d8b44ab.blob.core.windows.net/releases/' + blob
    headers = {'Authorization': 'Bearer ' + token, 'x-ms-version': '2023-11-03'}
    from email.utils import formatdate
    headers['x-ms-date'] = formatdate(usegmt=True)
    limit = 24 * 1024 * 1024
    with fetch(Request(url, headers=headers), timeout=45) as r:
        data = r.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Size or SHA-256 mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.namelist().count('COMMIT') != 1 or archive.getinfo('COMMIT').file_size != 40 or archive.read('COMMIT') != match[1].encode():
            raise ValueError('Commit mismatch')
    print('PASS | VM download, SHA-256 and commit verified. No deployment.')

if __name__ == '__main__':
    try:
        blob, digest = sys.argv[1:]
        check(blob, digest, build_opener(ProxyHandler({}), NoRedirect()).open)
    except (URLError, ValueError, KeyError, TimeoutError, zipfile.BadZipFile) as error:
        sys.exit(f'Download verification failed: {error}')
