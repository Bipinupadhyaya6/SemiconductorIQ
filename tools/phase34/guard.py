"""Generate a reviewed patch only for the known Phase 33 agent."""
import hashlib
import sys
from pathlib import Path

EXPECTED='5413a46424ece02db531c98cb5862cebc35ffcab9145d755011419d4b580c826'
BLOCK='''
def skip_duplicate(helper, commit, files):
    # Only skip an exact, healthy, previously successful deployment.
    history = STATE / 'history.log'
    if not history.is_file():
        return False
    last = next((row.split() for row in reversed(history.read_text().splitlines())
                 if len(row.split()) == 13 and row.split()[6] == 'deploy'), [])
    if not last or last[1] not in ('OK','SKIP') or last[-2] != commit:
        return False
    with (helper.POOL/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = helper.LINK.resolve(strict=True)
        if current.parent!=helper.POOL or not current.name.endswith('-'+commit[:12]):
            return False
        for name, data in files.items():
            p = current/name
            if p.is_symlink() or not p.is_file() or p.resolve()!=p or p.read_bytes()!=data:
                return False
        for name in (helper.ML+'/local','machine_learning/evaluation'):
            if (current/name).resolve(strict=True)!=(helper.BASE/name).resolve(strict=True):
                return False
        helper.live(current)
        return True

'''


def generate(source):
    if hashlib.sha256(source.encode()).hexdigest()!=EXPECTED:
        raise ValueError('Agent differs from Phase 33. Original left unchanged.')
    source=source.replace('def process(',BLOCK+'def process(').replace('actual, _ = helper.read','actual, files = helper.read')
    source=source.replace('    # Claim before',"""    skip = mode=='deploy' and skip_duplicate(helper, commit, files)
    # Claim before""")
    source=source.replace("    event('START', text)","""    if skip:
        event('SKIP', text)
        print('Healthy deployment already matches. No backup or restart.')
        return
    event('START', text)""")
    compile(source,'agent.py','exec')
    return source


if __name__=='__main__':
    result=generate(Path(sys.argv[1]).read_text())
    with Path(sys.argv[2]).open('x') as out:
        out.write(result)
