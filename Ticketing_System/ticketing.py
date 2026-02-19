import argparse
import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Tuple, Any

DB_PATH = os.path.join(os.path.dirname(__file__), "tickets.db")


def now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            priority TEXT NOT NULL CHECK(priority IN ('low','medium','high')),
            status TEXT NOT NULL CHECK(status IN ('open','in_progress','resolved','closed')),
            assignee TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            author TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(ticket_id) REFERENCES tickets(id) ON DELETE CASCADE
        )
        """
    )
    conn.commit()


def ensure_db() -> sqlite3.Connection:
    conn = connect()
    init_db(conn)
    return conn


def create_ticket(
    title: str,
    description: Optional[str],
    priority: str,
    assignee: Optional[str],
) -> int:
    conn = ensure_db()
    ts = now()
    cur = conn.execute(
        "INSERT INTO tickets(title, description, priority, status, assignee, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (title.strip(), description or "", priority, "open", assignee or "", ts, ts),
    )
    conn.commit()
    return cur.lastrowid


def list_tickets(
    status: Optional[str],
    assignee: Optional[str],
    search: Optional[str],
) -> List[sqlite3.Row]:
    conn = ensure_db()
    clauses = []
    params: List[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if assignee:
        clauses.append("assignee = ?")
        params.append(assignee)
    if search:
        like = f"%{search}%"
        clauses.append("(title LIKE ? OR description LIKE ?)")
        params.extend([like, like])
    where = ""
    if clauses:
        where = "WHERE " + " AND ".join(clauses)
    rows = conn.execute(
        f"SELECT id, title, priority, status, assignee, created_at, updated_at FROM tickets {where} ORDER BY created_at DESC",
        params,
    ).fetchall()
    return rows


def view_ticket(ticket_id: int) -> Tuple[Optional[sqlite3.Row], List[sqlite3.Row]]:
    conn = ensure_db()
    t = conn.execute(
        "SELECT * FROM tickets WHERE id = ?",
        (ticket_id,),
    ).fetchone()
    comments = conn.execute(
        "SELECT id, body, author, created_at FROM comments WHERE ticket_id = ? ORDER BY created_at ASC",
        (ticket_id,),
    ).fetchall()
    return t, comments


def update_ticket(
    ticket_id: int,
    title: Optional[str],
    description: Optional[str],
    priority: Optional[str],
    status: Optional[str],
    assignee: Optional[str],
) -> bool:
    conn = ensure_db()
    sets = []
    params: List[Any] = []
    if title is not None:
        sets.append("title = ?")
        params.append(title.strip())
    if description is not None:
        sets.append("description = ?")
        params.append(description)
    if priority is not None:
        sets.append("priority = ?")
        params.append(priority)
    if status is not None:
        sets.append("status = ?")
        params.append(status)
    if assignee is not None:
        sets.append("assignee = ?")
        params.append(assignee)
    if not sets:
        return False
    sets.append("updated_at = ?")
    params.append(now())
    params.append(ticket_id)
    cur = conn.execute(
        f"UPDATE tickets SET {', '.join(sets)} WHERE id = ?",
        params,
    )
    conn.commit()
    return cur.rowcount > 0


def add_comment(ticket_id: int, body: str, author: Optional[str]) -> int:
    conn = ensure_db()
    ts = now()
    cur = conn.execute(
        "INSERT INTO comments(ticket_id, body, author, created_at) VALUES(?,?,?,?)",
        (ticket_id, body, author or "", ts),
    )
    conn.commit()
    return cur.lastrowid


def delete_ticket(ticket_id: int) -> bool:
    conn = ensure_db()
    cur = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    conn.commit()
    return cur.rowcount > 0


def set_status(ticket_id: int, status: str) -> bool:
    return update_ticket(ticket_id, None, None, None, status, None)


def stats() -> List[sqlite3.Row]:
    conn = ensure_db()
    rows = conn.execute(
        """
        SELECT status, COUNT(*) as count
        FROM tickets
        GROUP BY status
        ORDER BY
            CASE status
                WHEN 'open' THEN 1
                WHEN 'in_progress' THEN 2
                WHEN 'resolved' THEN 3
                WHEN 'closed' THEN 4
                ELSE 5
            END
        """
    ).fetchall()
    return rows


def print_table(rows: List[sqlite3.Row]) -> None:
    if not rows:
        print("No records.")
        return
    headers = rows[0].keys()
    widths = {h: max(len(h), *(len(str(r[h])) for r in rows)) for h in headers}
    line = " | ".join(h.ljust(widths[h]) for h in headers)
    print(line)
    print("-" * len(line))
    for r in rows:
        print(" | ".join(str(r[h]).ljust(widths[h]) for h in headers))


def valid_priority(p: str) -> str:
    v = p.lower()
    if v not in ("low", "medium", "high"):
        raise argparse.ArgumentTypeError("priority must be low, medium, or high")
    return v


def valid_status(s: str) -> str:
    v = s.lower()
    if v not in ("open", "in_progress", "resolved", "closed"):
        raise argparse.ArgumentTypeError("status must be open, in_progress, resolved, or closed")
    return v


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(prog="ticketing")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_create = sub.add_parser("create")
    p_create.add_argument("--title", required=True)
    p_create.add_argument("--description")
    p_create.add_argument("--priority", type=valid_priority, default="medium")
    p_create.add_argument("--assignee")

    p_list = sub.add_parser("list")
    p_list.add_argument("--status", type=valid_status)
    p_list.add_argument("--assignee")
    p_list.add_argument("--search")

    p_view = sub.add_parser("view")
    p_view.add_argument("--id", type=int, required=True)

    p_update = sub.add_parser("update")
    p_update.add_argument("--id", type=int, required=True)
    p_update.add_argument("--title")
    p_update.add_argument("--description")
    p_update.add_argument("--priority", type=valid_priority)
    p_update.add_argument("--status", type=valid_status)
    p_update.add_argument("--assignee")

    p_comment = sub.add_parser("comment")
    p_comment.add_argument("--id", type=int, required=True)
    p_comment.add_argument("--body", required=True)
    p_comment.add_argument("--author")

    p_close = sub.add_parser("close")
    p_close.add_argument("--id", type=int, required=True)

    p_reopen = sub.add_parser("reopen")
    p_reopen.add_argument("--id", type=int, required=True)

    p_delete = sub.add_parser("delete")
    p_delete.add_argument("--id", type=int, required=True)

    p_stats = sub.add_parser("stats")

    args = parser.parse_args(argv)

    if args.cmd == "create":
        ticket_id = create_ticket(args.title, args.description, args.priority, args.assignee)
        print(ticket_id)
    elif args.cmd == "list":
        rows = list_tickets(args.status, args.assignee, args.search)
        print_table(rows)
    elif args.cmd == "view":
        t, comments = view_ticket(args.id)
        if t is None:
            print("Not found")
        else:
            print(f"id: {t['id']}")
            print(f"title: {t['title']}")
            print(f"description: {t['description']}")
            print(f"priority: {t['priority']}")
            print(f"status: {t['status']}")
            print(f"assignee: {t['assignee']}")
            print(f"created_at: {t['created_at']}")
            print(f"updated_at: {t['updated_at']}")
            if comments:
                print("")
                print("comments:")
                for c in comments:
                    print(f"- {c['created_at']} {c['author']}: {c['body']}")
    elif args.cmd == "update":
        ok = update_ticket(args.id, args.title, args.description, args.priority, args.status, args.assignee)
        print("OK" if ok else "No changes")
    elif args.cmd == "comment":
        cid = add_comment(args.id, args.body, args.author)
        print(cid)
    elif args.cmd == "close":
        ok = set_status(args.id, "closed")
        print("OK" if ok else "Not found")
    elif args.cmd == "reopen":
        ok = set_status(args.id, "open")
        print("OK" if ok else "Not found")
    elif args.cmd == "delete":
        ok = delete_ticket(args.id)
        print("OK" if ok else "Not found")
    elif args.cmd == "stats":
        rows = stats()
        print_table(rows)


if __name__ == "__main__":
    main()
