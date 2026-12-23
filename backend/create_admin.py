from getpass import getpass

from sqlalchemy import func, select

from app.auth import hash_password
from app.database import SessionLocal
from app.models import User


def main() -> None:
    email = input("Admin email: ").strip().lower()
    full_name = input("Admin full name: ").strip()
    password = getpass("Admin password (12+ characters): ")
    confirmation = getpass("Confirm admin password: ")

    if not email or "@" not in email or len(email) > 255:
        raise SystemExit("Enter a valid admin email address.")
    if not full_name or len(full_name) > 100:
        raise SystemExit("Enter an admin name of 1 to 100 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    try:
        password_hash = hash_password(password)
    except ValueError as error:
        raise SystemExit(str(error)) from error

    with SessionLocal.begin() as session:
        user = session.scalar(
            select(User)
            .where(func.lower(User.email) == email)
            .order_by(User.id)
            .limit(1)
        )

        if user is not None and user.role != "admin":
            raise SystemExit("That email already belongs to a non-admin account.")

        if user is None:
            session.add(
                User(
                    full_name=full_name,
                    email=email,
                    password_hash=password_hash,
                    role="admin",
                    is_active=True,
                )
            )
            action = "Created"
        else:
            user.full_name = full_name
            user.email = email
            user.password_hash = password_hash
            user.is_active = True
            action = "Updated"

    print(f"{action} admin account for {email}.")


if __name__ == "__main__":
    main()
