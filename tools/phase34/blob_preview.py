"""Optional Azure inventory via VM identity. No delete operation."""
from email.utils import parsedate_to_datetime,formatdate
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
import xml.etree.ElementTree as ET

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def preview():
    get=build_opener(NoRedirect(),ProxyHandler({})).open
    url='http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fstorage.azure.com%2F'
    with get(Request(url,headers={'Metadata':'true'}),timeout=8) as response:
        token=json.load(response)['access_token']
    base='https://siqrelease285d8b44ab.blob.core.windows.net/releases?'
    rows=[]
    marker=''
    for _ in range(50):
        query=urlencode(dict(restype='container',comp='list',maxresults=200,marker=marker))
        headers={'Authorization':'Bearer '+token,'x-ms-version':'2023-11-03','x-ms-date':formatdate(usegmt=True)}
        with get(Request(base+query,headers=headers),timeout=20) as response:
            root=ET.fromstring(response.read(2**21))
        for blob in root.findall('./Blobs/Blob'):
            name=blob.findtext('Name') or ''
            if re.fullmatch(r'(production|transfer)/[0-9a-f]{40}/[0-9]+-[0-9]+/siq-release\.zip',name):
                stamp=parsedate_to_datetime(blob.findtext('Properties/Last-Modified')).timestamp()
                rows.append((stamp,name,int(blob.findtext('Properties/Content-Length'))))
        marker=root.findtext('NextMarker')
        if not marker:break
    else:raise RuntimeError('Inventory exceeds 10000 entries')
    print('Matched archives',len(rows),'bytes',sum(x[2] for x in rows))
    for prefix in ('production/','transfer/'):
        group=sorted((x for x in rows if x[1].startswith(prefix)),reverse=True)
        for stamp,name,size in group[5:]:
            if time.time()-stamp>30*86400:
                print('Review only',name,size)
    print('No Azure changes.')
if __name__=='__main__':preview()
