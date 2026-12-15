"""Persistent backend for Vercel. Run migrations before serving requests."""
import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash


class Database:
    def __init__(self, connection=None):
        self.connection = (
            connection
            if connection is not None
            else psycopg.connect(
                os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=8
            )
        )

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
    import model

    with psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=8
    ) as connection:
        db = Database(connection)
        db.execute("select pg_advisory_xact_lock(615271)")
        db.execute(Path(__file__).with_name("schema.postgres.sql").read_text())
        if not db.execute("select 1 from users where role='admin'").fetchone():
            email = os.environ["NESTLY_ADMIN_EMAIL"].strip().lower()
            password = os.environ["NESTLY_ADMIN_PASSWORD"]
            if "@" not in email or len(password) < 12:
                raise ValueError("Provide valid bootstrap admin settings.")
            db.execute(
                "insert into users(name,email,password,role) values(?,?,?,?)",
                ("Administrator", email, generate_password_hash(password), "admin"),
            )
        model.seed_production_sample_catalogue(db)
        db.execute(Path(__file__).with_name("housing.sql").read_text())
        model.seed_workspace_room(db)


if __name__=="__main__":
    migrate()
    print("Nestly schema is ready.")

