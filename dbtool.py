import argparse
import sqlite3
import sys
from contextlib import closing

from app import DATABASE, FIELDS, connect


def validate(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("SQLite integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Foreign key check failed")
    for table in FIELDS:
        db.execute(f"SELECT id FROM {table} LIMIT 1")


def dump():
    uri = DATABASE.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as source, closing(connect(":memory:")) as snapshot:
        source.backup(snapshot)
        validate(snapshot)
        for line in snapshot.iterdump():
            print(line)


def restore():
    with closing(connect(":memory:")) as candidate:
        # iterdump emits tables alphabetically, so validate references after loading.
        candidate.execute("PRAGMA foreign_keys = OFF")
        candidate.executescript(sys.stdin.read())
        validate(candidate)
        with closing(connect()) as target:
            candidate.backup(target)
        counts = {table: candidate.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in FIELDS}
        print(f"Restore OK: {counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["dump", "restore"])
    operation = parser.parse_args().operation
    if operation == "dump":
        dump()
    else:
        restore()
