"""관리자 지정 CLI.

사용법:
  python -m app.v2.cli grant-admin <이메일>
  python -m app.v2.cli revoke-admin <이메일>
  python -m app.v2.cli list-users
"""
import sys

from app.db.database import get_connection, init_db
from app.v2 import store


def _set_admin(email: str, value: int) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE v2_users SET is_admin = ? WHERE email = ?", (value, email.strip().lower())
        )
        return cur.rowcount


def main(argv: list) -> int:
    init_db()
    store.init_v2_schema()
    if len(argv) >= 2 and argv[0] == "grant-admin":
        n = _set_admin(argv[1], 1)
        print("관리자 지정 완료" if n else "해당 이메일 사용자가 없습니다.")
        return 0 if n else 1
    if len(argv) >= 2 and argv[0] == "revoke-admin":
        n = _set_admin(argv[1], 0)
        print("관리자 해제 완료" if n else "해당 이메일 사용자가 없습니다.")
        return 0 if n else 1
    if argv == ["list-users"]:
        with get_connection() as conn:
            for r in conn.execute("SELECT email, display_name, is_admin FROM v2_users ORDER BY id"):
                print(f"{r['email']}\t{r['display_name']}\tadmin={bool(r['is_admin'])}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
