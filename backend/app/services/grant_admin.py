"""Grant an existing account the administrator role from the server console."""
import argparse
from sqlalchemy import select
from app.database.connection import engine
from app.database.models import roles, users


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    email = parser.parse_args().email.strip().lower()
    with engine.begin() as conn:
        admin = conn.execute(select(roles.c.id).where(roles.c.name == "admin")).scalar_one()
        result = conn.execute(users.update().where(users.c.email == email).values(roles_id=admin))
        if not result.rowcount:
            parser.exit(1, "Учётная запись не найдена.\n")


if __name__ == "__main__":
    main()
