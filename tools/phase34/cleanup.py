"""Local release retention. Default is an inventory. Never touches Azure or backups."""
from pathlib import Path
import argparse
import fcntl
import re
import shutil
import time

def candidates(pool, now):
    link=pool/'current'
    active=link.resolve(strict=True)
    if not link.is_symlink() or active.parent!=pool or not active.is_dir():
        raise ValueError('Unexpected active release')
    versions=sorted([p for p in pool.iterdir() if re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]{12}',p.name)
                     and not p.is_symlink() and p.is_dir() and p!=active],reverse=True)
    return [p for p in versions[3:] if now-p.stat().st_mtime>14*86400 and
            (p/'backend/online.py').is_file() and not p.is_mount()]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--remove',help='One exact eligible directory name from the preview')
    args=parser.parse_args()
    pool=Path.home()/'siq-releases'
    if pool.is_symlink() or not pool.is_dir():
        raise ValueError('Unexpected releases directory')
    with (pool/'.lock').open('r') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        eligible=candidates(pool,time.time())
        print('Eligible old VM releases:',[p.name for p in eligible])
        if args.remove:
            target=next((p for p in eligible if p.name==args.remove),None)
            if not target or not shutil.rmtree.avoids_symlink_attacks:
                raise ValueError('Refusing removal')
            shutil.rmtree(target)
            print('Removed',target.name)


if __name__=='__main__':
    main()
