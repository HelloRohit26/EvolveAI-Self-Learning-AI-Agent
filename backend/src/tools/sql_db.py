"""Read-only SQL access for the data-analyst agent (SQLite).

Three layers stop the agent from changing data:
  1. the file is opened with SQLite's read-only URI mode (mode=ro);
  2. an authorizer allows only reading (SELECT, reading columns, functions, CTEs);
  3. a progress handler aborts queries that run longer than SQL_TIMEOUT_SEC.
Results are capped at SQL_MAX_ROWS rows so a bad query cannot flood the prompt.
"""
import sqlite3
import time
from pathlib import Path
from typing import List, Tuple

_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    getattr(sqlite3, "SQLITE_RECURSIVE", 33),
}


class ReadOnlyDatabase:
    def __init__(self, path: Path | str, timeout_sec: float = 10.0, max_rows: int = 50):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"Database not found: {self.path}")
        self.timeout_sec = timeout_sec
        self.max_rows = max_rows

    def _connect(self, guarded: bool) -> sqlite3.Connection:
        con = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        if guarded:
            con.set_authorizer(
                lambda action, *_: sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY
            )
            deadline = time.monotonic() + self.timeout_sec
            con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
        return con

    # ----------------------------------------------------------- metadata (trusted)
    def tables(self) -> List[Tuple[str, int, List[str]]]:
        with self._connect(guarded=False) as con:
            names = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            out = []
            for n in names:
                cols = [r[1] for r in con.execute(f'PRAGMA table_info("{n}")')]
                count = con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0]
                out.append((n, count, cols))
            return out

    def describe(self, table: str) -> str:
        with self._connect(guarded=False) as con:
            known = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if table not in known:
                return f"ERROR: no table named {table!r}. Tables: {', '.join(sorted(known))}"
            ddl = con.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
            cols = list(con.execute(f'PRAGMA table_info("{table}")'))
            lines = [f"Table {table}", f"DDL: {ddl}", "Columns:"]
            for _, name, ctype, *_ in cols:
                distinct = con.execute(f'SELECT COUNT(DISTINCT "{name}") FROM "{table}"').fetchone()[0]
                line = f"  - {name} {ctype} ({distinct} distinct)"
                if ctype.upper() == "TEXT" and distinct <= 12:
                    vals = [r[0] for r in con.execute(
                        f'SELECT "{name}", COUNT(*) FROM "{table}" GROUP BY 1 ORDER BY 2 DESC')]
                    line += f" values: {vals}"
                else:
                    lo, hi = con.execute(f'SELECT MIN("{name}"), MAX("{name}") FROM "{table}"').fetchone()
                    line += f" range: {lo} .. {hi}"
                lines.append(line)
            sample = con.execute(f'SELECT * FROM "{table}" LIMIT 3')
            header = [d[0] for d in sample.description]
            lines.append("Sample rows:")
            lines.append(_markdown(header, sample.fetchall()))
            return "\n".join(lines)

    # ----------------------------------------------------------- agent queries (guarded)
    def query_rows(self, sql: str, max_rows: int | None = None) -> Tuple[List[str], List[tuple], bool]:
        """Run one read-only statement. Returns (columns, rows, truncated); raises QueryError."""
        limit = max_rows or self.max_rows
        sql = sql.strip().rstrip(";").strip()
        if ";" in sql:
            raise QueryError("run one statement at a time.")
        try:
            with self._connect(guarded=True) as con:
                cur = con.execute(sql)
                if cur.description is None:
                    raise QueryError("only read queries (SELECT / WITH) are allowed.")
                header = [d[0] for d in cur.description]
                rows = cur.fetchmany(limit + 1)
        except sqlite3.DatabaseError as e:
            msg = str(e)
            if "interrupted" in msg:
                msg = f"query took longer than {self.timeout_sec}s and was stopped; simplify it"
            elif "not authorized" in msg:
                msg = "not allowed: this database is read-only (SELECT / WITH only)"
            raise QueryError(msg) from e
        return header, [tuple(r) for r in rows[:limit]], len(rows) > limit

    def query(self, sql: str) -> str:
        try:
            header, rows, truncated = self.query_rows(sql)
        except QueryError as e:
            return f"ERROR: {e}"
        text = _markdown(header, rows)
        if truncated:
            text += f"\n... more rows not shown (limit {self.max_rows}); aggregate or add LIMIT."
        return text

    def schema_overview(self) -> str:
        """Description of every table, for prompts that need the whole picture at once."""
        return "\n\n".join(self.describe(name) for name, _, _ in self.tables())


class QueryError(ValueError):
    """A query was refused or failed; the message is safe to show to the model."""


def _markdown(header: list, rows: list) -> str:
    if not rows:
        return "(0 rows)"
    out = ["| " + " | ".join(map(str, header)) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join("NULL" if v is None else str(v) for v in r) + " |" for r in rows]
    return "\n".join(out)
