"""Build a code-only ZIP or compare and install an approved ZIP on the Phase 28 VM."""
from pathlib import Path
import os, sys, stat, tempfile, subprocess, hashlib, zipfile, re, time, json, argparse
from datetime import datetime, timezone

HOME = Path.home()
BASE = HOME/'SemiconductorIQ'
POOL = HOME/'siq-releases'
LINK = POOL/'current'
DB = HOME/'.semiconductoriq'
UNIT = 'semiconductoriq.service'
ML = 'machine_learning/secom_api'
UI = 'frontend/quality-console/src'
HOST = '65.52.170.5.sslip.io'
GROUPS = {
 'backend': 'main.py online.py quality_console.py access.py review_history.py prediction_history.py secom_team.py investigate.py investigate.html',
 'agents':'secom_investigation.py',
 ML:'__init__.py api.py batch.py model.py drift.py monitoring.py monitor_view.py export.py explanations.py review.html',
 UI: '400Regular.woff 700Bold.woff OFL.txt SpaceGrotesk-OFL.txt charts.js chip.svg client.js console.js motion.js journal.js session.js analytics.js replay.js assistant.js upload.js history.js admin.js access.css icons.js index.html main.js processor.webp space-400Regular.woff space-700Bold.woff style.css'
}
FILES = {f'{p}/{n}' for p,names in GROUPS.items() for n in names.split()}
INIT = {'backend/__init__.py','agents/__init__.py','machine_learning/__init__.py'}
LIMIT = 24*1024*1024
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(data): return hashlib.sha256(data).hexdigest()
def command(*args):
    return subprocess.check_output(args,text=True,timeout=60).strip()
def build(root, output, commit):
    check(re.fullmatch('[0-9a-f]{40}',commit),'Expected Git commit')
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('COMMIT',commit)
        for name in sorted(FILES | INIT):
            path = root/name
            check(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()),name)
            data = b'' if name in INIT and not path.exists() else path.read_bytes()
            z.writestr(name,data)
def read(path,sha):
    import io
    check(path.stat().st_size <= LIMIT,'Oversized release')
    raw = path.read_bytes()
    check(digest(raw)==sha,'Wrong archive SHA-256')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        check(len(names)==len(set(names)) and set(names)==FILES|INIT|{'COMMIT'},'Unexpected archive contents')
        check(sum(i.file_size for i in z.infolist())<=LIMIT,'Expanded size exceeds limit')
        for i in z.infolist():
            check(stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),'Only regular files allowed')
        commit=z.read('COMMIT').decode()
        check(re.fullmatch('[0-9a-f]{40}',commit),'Bad commit')
        data={name:z.read(name) for name in FILES|INIT}
    for name,body in data.items():
        if name.endswith('.py'): compile(body,name,'exec')
    return commit,data

def compare(source,data):
    changes=[]
    for name,body in sorted(data.items()):
        f=source/name
        old=f.read_bytes() if f.is_file() else None
        if old is None and name in INIT and not body: continue
        if old!=body:
            if old is not None and name.endswith(('.py','.js','.html','.css','.txt','.svg')) and old.replace(b'\r\n',b'\n')==body.replace(b'\r\n',b'\n'): continue
            changes.append(name)
    return changes

def stage(dest,data):
    dest.mkdir(mode=0o700)
    for name,body in data.items():
        p=dest/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(body)
    for name in (ML+'/local','machine_learning/evaluation'):
        check((BASE/name).is_dir(),'Missing shared directory '+name)
        (dest/name).symlink_to(BASE/name,target_is_directory=True)

def probe(dest):
    # Use a fresh process so model and import paths come from the candidate.
    code = """
from backend.online import create_app
from machine_learning.secom_api import api, explanations, monitoring
from machine_learning.secom_api.model import LOCAL
import json,math
app=create_app()
expected=json.loads((LOCAL/'expected.json').read_text())
record=api.Record(**json.loads((LOCAL/'example.json').read_text()))
result=api.predict(record)
for key in ('failure_score','anomaly_score'):
    if not math.isclose(getattr(result,key),expected[key],abs_tol=1e-10,rel_tol=1e-9):
        raise RuntimeError('Saved prediction mismatch')
explanations.read_cases()
monitoring.validation()
print('Candidate startup, saved scores and reports OK')
"""
    with tempfile.TemporaryDirectory() as db:
        env=dict(HOME=str(HOME),PATH='/usr/bin:/bin',SIQ_PUBLIC_HOST=HOST,
                 SECOM_REVIEW_DIR=db, PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
        subprocess.run([BASE/'.venv/bin/python','-c',code],cwd=dest,env=env,timeout=100,check=True)

def live(dest):
    for _ in range(15):
        try:
            pid=int(command('systemctl','show','-p','MainPID','--value',UNIT))
            check(pid>0 and Path(f'/proc/{pid}/cwd').resolve()==dest.resolve(),'Service path mismatch')
            for path,expected in [('/health','200'),('/console/','200'),('/api/v1/auth/me','401')]:
                status=command('curl','-sS','--max-time','4','--resolve',HOST+':443:127.0.0.1',
                    '--noproxy','*','-o','/dev/null','-w','%{http_code}','https://'+HOST+path)
                check(status==expected,path+' returned '+status)
            print('HTTPS health, console and login boundary OK')
            return
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
            time.sleep(2)
    raise RuntimeError('Live checks failed for '+str(dest))

def point(dest):
    tmp=POOL/('.next-'+str(os.getpid()))
    tmp.symlink_to(dest,target_is_directory=True)
    os.replace(tmp,LINK)
def restart():
    subprocess.run(['sudo','-n','systemctl','restart',UNIT],check=True,timeout=110)
def switch(old,new):
    point(new)
    try:
        restart()
        live(new)
    except BaseException:
        print('Activation failed. Restoring previous code.',flush=True)
        point(old)
        restart()
        live(old)
        print('Previous release verified.')
        raise

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['build','plan','deploy'])
    parser.add_argument('zip',nargs='?',type=Path,default=Path('siq-release.zip'))
    parser.add_argument('sha',nargs='?')
    parser.add_argument('--approve',help='Full reviewed main commit')
    args=parser.parse_args()
    if args.action=='build':
        root=Path(__file__).resolve().parents[2]
        commit=command('git','-C',str(root),'rev-parse','HEAD')
        build(root,args.zip,commit)
        sha=digest(args.zip.read_bytes())
        read(args.zip,sha)
        print(commit,sha)
        return
    import fcntl
    os.umask(0o077)
    check(os.geteuid()!=0 and HOME==Path('/home/azureuser'),'Run as azureuser without sudo')
    commit,data=read(args.zip,args.sha)
    wd=Path(command('systemctl','show','-p','WorkingDirectory','--value',UNIT))
    check(wd in (BASE,LINK),'Unexpected service path')
    old=wd.resolve(strict=True)
    check(old==BASE or old.parent==POOL,'Unexpected active directory')
    print('Candidate',commit,'Current',old)
    changes=compare(old,data)
    print('Different or missing tracked release files:',len(changes),*changes,sep='\n')
    extra = sorted(str(x.relative_to(old)) for folder in GROUPS for x in (old/folder).glob('*')
                   if x.is_file() and x.suffix in {'.py','.js','.css','.html','.mjs'} and
                   str(x.relative_to(old)) not in data)
    print("Other top-level code outside release (check imports):",*extra,sep="\n")
    print('Review custom subdirectories and VM-only files separately.')
    if args.action=='plan': return
    check(args.approve==commit,'Review the plan, then supply --approve FULL_MAIN_COMMIT')
    check(wd==LINK and LINK.is_symlink(),'Complete one-time systemd setup first')
    check(command('systemctl','show','-p','User','--value',UNIT)=='azureuser','Check service user')
    with (POOL/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check(LINK.resolve()==old,'Concurrent deployment')
        live(old)
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        dest=POOL/(stamp+'-'+commit[:12])
        stage(dest,data)
        probe(dest)
        snap=HOME/'siq-backups'/('release-'+stamp)
        subprocess.run([BASE/'.venv/bin/python',BASE/'tools/phase25/store.py','backup',snap],
                       env=dict(os.environ,SECOM_REVIEW_DIR=str(DB)),check=True,timeout=90)
        check(set(json.loads((snap/'manifest.json').read_text()))=={'accounts.sqlite3','reviews.sqlite3','predictions.sqlite3'},'Incomplete backup')
        print('Previous release:',old,'Backup:',snap,flush=True)
        switch(old,dest)
        print('Deployed',commit)
if __name__=='__main__': main()
