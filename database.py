"""SQLite connections, first-run initialization, and demo reports."""

import argparse
import csv
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent


def database_path() -> Path:
    return Path(os.environ.get("DATABASE_PATH", "data/transfers.sqlite3")).resolve()


def connect(path: Path, *, create: bool = False) -> sqlite3.Connection:
    mode = "rwc" if create else "rw"
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path, create=True)) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 1:
            return
        if version != 0:
            raise RuntimeError(f"Unsupported database version: {version}")

        schema = (PROJECT_DIR / "schema.sql").read_text(encoding="utf-8")
        seed = (PROJECT_DIR / "seed.sql").read_text(encoding="utf-8")
        with db:
            db.executescript(f"BEGIN IMMEDIATE;\n{schema}\n{seed}\nPRAGMA user_version = 1;\nCOMMIT;")


def show_queries(path: Path) -> None:
    queries = (PROJECT_DIR / "queries.sql").read_text(encoding="utf-8")
    output = csv.writer(sys.stdout)
    with closing(connect(path)) as db:
        for statement in queries.strip().rstrip(";").split(";"):
            print(statement.strip().splitlines()[0].removeprefix("-- "))
            result = db.execute(statement)
            output.writerow(column[0] for column in result.description)
            output.writerows(result)
            print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "queries"))
    if parser.parse_args().command == "init":
        initialize(database_path())
    else:
        show_queries(database_path())
