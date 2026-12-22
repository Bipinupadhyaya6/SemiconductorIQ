"""Small local sampler for the SemiconductorIQ VM. No third-party modules."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

HOME = Path.home()
STATE = HOME / '.siq34'
HOST = '65.52.170.5.sslip.io'
DBS = {'accounts.sqlite3', 'reviews.sqlite3', 'predictions.sqlite3'}


def cmd(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout.strip()


def cpu():
    values = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return sum(values), sum(values[3:5])


def resources():
    t, idle = cpu()
    time.sleep(1)
    t2, idle2 = cpu()
    mem = {line.split(':')[0]: int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()}
    disk = shutil.disk_usage(HOME)
    return dict(cpu_pct=round(100*(1-(idle2-idle)/max(1,t2-t)),1),
                available_mib=mem['MemAvailable']//1024,
                disk_pct=round(100*disk.used/disk.total,1),
                free_gib=round(disk.free/2**30,2))


def snapshot(folder, now):
    # Daily cron is at 20:30 UTC. Allow 15 minutes for completion.
    due = ((int(now)-73800-900)//86400)*86400+73800
    items = sorted(p for p in folder.glob('auto-*') if re.fullmatch(r'auto-\d{8}-\d{6}',p.name))
    if not items:
        return 'missing'
    latest = items[-1]
    stamp = datetime.strptime(latest.name,'auto-%Y%m%d-%H%M%S').replace(tzinfo=timezone.utc).timestamp()
    if stamp < due or stamp > now+60:
        return 'overdue-or-clock'
    if latest.is_symlink() or not latest.is_dir():
        return 'invalid'
    mf = latest/'manifest.json'
    if not mf.is_file() or mf.is_symlink():
        return 'writing' if now-stamp < 900 else 'incomplete'
    manifest = json.loads(mf.read_text())
    if not isinstance(manifest,dict) or set(manifest)!=DBS:
        return 'incomplete'
    for name in DBS:
        path = latest/name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            return 'incomplete'
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=manifest[name]:
                return 'checksum-error'
    return 'ok'


def history_status(lines, now):
    deploy = 'unknown'
    for line in reversed(lines):
        fields = line.split()
        if len(fields) < 8 or fields[2]!='siq33':
            continue
        if fields[1].startswith('FAILED') and (fields[6]=='deploy' or line == lines[-1]):
            return 'failed'
        if fields[1]=='START':
            return 'stalled' if now-int(fields[0])>900 else 'running'
        if fields[6]=='deploy' and fields[1] in ('OK','SKIP'):
            return 'ok'
    return deploy


def sample():
    now = int(time.time())
    row = dict(utc=datetime.fromtimestamp(now,timezone.utc).isoformat(),**resources())
    alarms = []
    for unit in ['semiconductoriq.service','nginx.service','cron.service','siq33.timer']:
        if cmd('systemctl','is-active',unit)!='active':
            alarms.append(unit+' inactive')
    if cmd('systemctl','show','-p','Result','--value','siq33.service')!='success':
        alarms.append('release agent error')
    try:
        row['deployment'] = history_status((HOME/'.siq33/history.log').read_text().splitlines(),now)
    except (OSError,ValueError):
        row['deployment']='unreadable'
    if row['deployment'] not in ('ok','running'):
        alarms.append('deployment '+row['deployment'])
    try:
        row['backup'] = snapshot(HOME/'siq-backups',now)
    except (OSError,ValueError):
        row['backup']='unreadable'
    if row['backup'] not in ('ok','writing'):
        alarms.append('daily backup '+row['backup'])
    for path,expected,label in [('/health','200','health'),('/api/v1/auth/me','401','guest')]:
        result = cmd('curl','--noproxy','*','--resolve',HOST+':443:127.0.0.1',
                     '-sS','--max-time','6','-o','/dev/null','-w','%{http_code} %{time_total}','https://'+HOST+path)
        status,_,seconds = result.partition(' ')
        row[label+'_ms'] = round(float(seconds or 0)*1000)
        row[label+'_http'] = status
        if status != expected:
            alarms.append(label+' HTTP error')
    return row, alarms


def evaluate(row, alarms, previous):
    counters = {}
    for label,flag in [('high CPU',row['cpu_pct']>=90),('low available memory',row['available_mib']<100),
                       ('slow HTTPS',max(row['health_ms'],row['guest_ms'])>=2000)]:
        counters[label] = previous.get(label,0)+1 if flag else 0
        if counters[label]>=3:
            alarms.append(label)
    if row['disk_pct']>=85 or row['free_gib']<2:
        alarms.append('low disk space')
    return sorted(set(alarms)), counters


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def notify(text):
    url = (STATE/'discord.url').read_text().strip()
    if not re.fullmatch(r'https://discord\.com/api/webhooks/[0-9]+/[A-Za-z0-9._-]+',url):
        raise ValueError('Invalid webhook')
    data = json.dumps({'content':'SemiconductorIQ | '+text,'allowed_mentions':{'parse':[]}}).encode()
    req = Request(url+'?wait=true',data,{'Content-Type':'application/json','User-Agent':'SemiconductorIQ/34'})
    with build_opener(NoRedirect(),ProxyHandler({})).open(req,timeout=8) as res:
        if res.status not in (200,204):
            raise ValueError('Delivery failed')


def update(row, alarms):
    state = STATE/'state.json'
    prev = json.loads(state.read_text()) if state.exists() else {}
    alerts,counts = evaluate(row,alarms,prev.get('counts',{}))
    row['alerts']=alerts
    print(json.dumps(row),flush=True)
    log = STATE/'metrics.jsonl'
    if log.exists() and log.stat().st_size>2_000_000:
        log.replace(STATE/'previous.jsonl')
    with log.open('a') as f:
        print(json.dumps(row),file=f)
    pending=prev.get('pending',[])
    if alerts!=prev.get('alerts',[]):
        msg = 'ALERT | '+', '.join(alerts) if alerts else 'RECOVERED'
        print(msg,flush=True)
        pending.append(msg)
    enabled=(STATE/'discord.url').exists()
    if enabled and not prev.get('enabled') and alerts and not pending:
        pending.append('ALERT | '+', '.join(alerts))
    if not enabled:
        pending=[]
    elif pending:
        try:
            notify(' // '.join(pending[-5:]))
            pending=[]
        except Exception:
            print('Webhook delivery failed. Retry on next sample.',flush=True)
    tmp=STATE/'state.tmp'
    tmp.write_text(json.dumps(dict(counts=counts,alerts=alerts,enabled=enabled,pending=pending[-5:])))
    tmp.replace(state)
    return 1 if pending else 0


def main():
    os.umask(0o077)
    if sys.argv[1:]==['--test-alert']:
        try:
            notify('Test from VM')
        except Exception:
            sys.exit('Webhook delivery failed. Check the private configuration.')
        return
    row, alarms = sample()
    if sys.argv[1:]==['--record']:
        STATE.mkdir(mode=0o700,exist_ok=True)
        sys.exit(update(row,alarms))
    row['alerts'],_=evaluate(row,alarms,{})
    print(json.dumps(row,indent=2))


if __name__=='__main__':
    main()
