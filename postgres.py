"""Persistent backend for Vercel. Run migrations before serving requests."""
import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash


class Database:
    def __init__(self):
        self.connection = psycopg.connect(os.environ["DATABASE_URL"],row_factory=dict_row,connect_timeout=8)

    def execute(self, sql, args=()):
        # Application SQL uses positional SQLite placeholders throughout.
        return self.connection.execute(sql.replace("?", "%s"),args)

    def close(self):
        self.connection.close()

    def commit(self):
        self.connection.commit()


def open_database():
    return Database()


def migrate():
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        db.execute("select pg_advisory_xact_lock(615271)")
        db.execute(Path(__file__).with_name("schema.postgres.sql").read_text())
        if db.execute("select 1 from users where demo=1 union all select 1 from pgs where demo=1 limit 1").fetchone():
            raise RuntimeError("Choose a production database without fictional data.")
        if not db.execute("select 1 from users where role='admin'").fetchone():
            email=os.environ["NESTLY_ADMIN_EMAIL"].strip().lower()
            password=os.environ["NESTLY_ADMIN_PASSWORD"]
            if "@" not in email or len(password)<12: raise ValueError("Provide valid bootstrap admin settings.")
            db.execute("insert into users(name,email,password,role) values(%s,%s,%s,'admin')",
                       ("Administrator",email,generate_password_hash(password)))


if __name__=="__main__":
    migrate()
    print("Nestly schema is ready.")

