"""Offline snapshots of local SemiconductorIQ databases. Restore only to a new directory."""
import argparse
import hashlib
import json
import os
from contextlib import closing
from pathlib import Path
import sqlite3

TABLES = {"accounts.sqlite3":"accounts","reviews.sqlite3":"decisions","predictions.sqlite3":"batches"}


def check(db, table):
    if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise ValueError("Database integrity check failed")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
        raise ValueError("Missing table "+table)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def copy_db(src, dest, clear=False):
    if src.is_symlink() or not src.is_file():
        raise ValueError("Expected a regular database file")
    with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as read:
        check(read,TABLES[src.name])
        with closing(sqlite3.connect(dest)) as write:
            read.backup(write)
            write.execute("PRAGMA journal_mode=DELETE")
            if clear and src.name=="accounts.sqlite3":
                write.execute("DELETE FROM sessions")
                write.commit()
            check(write,TABLES[src.name])


def backup(source, target):
    source, target = Path(source), Path(target)
    if not (source/"accounts.sqlite3").exists():
        raise ValueError("Accounts database missing. Verify SECOM_REVIEW_DIR.")
    target.mkdir(parents=True,mode=0o700,exist_ok=False)
    manifest={}
    for name in TABLES:
        if (source/name).exists():
            copy_db(source/name,target/name,True)
            manifest[name]=digest(target/name)
    (target/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest


def restore(source,target):
    source, target = Path(source), Path(target)
    files=json.loads((source/"manifest.json").read_text(encoding="utf-8"))
    if not isinstance(files,dict) or "accounts.sqlite3" not in files or set(files)-set(TABLES):
        raise ValueError("Unexpected backup contents")
    for name,expected in files.items():
        if (source/name).is_symlink() or digest(source/name)!=expected:
            raise ValueError("Backup mismatch: "+name)
    target.mkdir(mode=0o700,parents=True,exist_ok=False)
    for name in files:
        copy_db(source/name,target/name,True)
    return files


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["backup","restore"])
    parser.add_argument("directory",type=Path)
    parser.add_argument("--to",type=Path)
    args=parser.parse_args()
    if args.action=="restore":
        if not args.to: parser.error("Restore requires --to NEW_FOLDER")
        saved=restore(args.directory,args.to)
    else:
        if args.to: parser.error("Use backup NEW_FOLDER")
        saved=backup(Path(os.getenv("SECOM_REVIEW_DIR",Path.home()/".semiconductoriq")),args.directory)
    print("Verified:",", ".join(saved))
