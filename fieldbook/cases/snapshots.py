"""Consistent SQLite snapshots protected with the local Windows user's DPAPI key."""
import argparse
import os
import sqlite3
import time
from pathlib import Path

from fieldbook.access import dpapi


def snapshot(db):
    folder=db.parent/".fieldbook-backups"
    folder.mkdir(exist_ok=True)
    stamp=time.strftime("%Y%m%d-%H%M%S",time.gmtime())
    dst=folder/f"{db.stem}-{stamp}-{time.time_ns()%1000000:06d}.dpapi"
    with sqlite3.connect(db) as src, sqlite3.connect(":memory:") as dest:
        src.backup(dest)
        if dest.execute("pragma quick_check").fetchone()[0]!="ok":
            raise ValueError("Database check failed")
        data=dpapi(dest.serialize())
    temp=dst.with_suffix(".part")
    with temp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    temp.rename(dst)
    return dst


def recover(src,dst):
    data=dpapi(src.read_bytes(),True)
    with sqlite3.connect(":memory:") as db:
        db.deserialize(data)
        if db.execute("pragma integrity_check").fetchone()[0]!="ok":
            raise ValueError("Invalid backup")
        db.execute("select id from cases limit 1")
    with dst.open("xb") as f:
        f.write(data)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Restore a Fieldbook snapshot to a NEW database file.")
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    recover(args.snapshot,args.output)
    print("Verified and restored",args.output)
