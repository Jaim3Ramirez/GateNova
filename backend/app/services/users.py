from sqlalchemy import text
from sqlalchemy.orm import Session


def read_user_roles(db: Session) -> list[str]:
    rows = db.execute(
        text(
            """
            SELECT e.enumlabel
            FROM pg_type t
            JOIN pg_enum e ON t.oid = e.enumtypid
            WHERE t.typname = 'rol_user'
            ORDER BY e.enumsortorder
            """
        )
    ).all()
    return [row[0] for row in rows]
