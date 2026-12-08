import getpass
import uuid
from datetime import datetime

from werkzeug.security import generate_password_hash

from wsgi_with_postgres import app, password_problem
from models import db, StaffUser, AuditLog


def main():
    with app.app_context():
        admins = StaffUser.query.filter_by(role='Administrator').order_by(StaffUser.full_name).all()
        if not admins:
            print("\nNo Administrator accounts exist yet.")
            print("Open http://localhost:3000 and complete the First-Time Setup.\n")
            return

        print("\nAdministrator accounts:")
        for user in admins:
            status = 'active' if user.is_active else 'DEACTIVATED'
            print(f"  - username: {user.username:<20} name: {user.full_name}  ({status})")

        username = input("\nUsername to reset: ").strip().lower()
        user = StaffUser.query.filter(db.func.lower(StaffUser.username) == username).first()
        if not user:
            print(f"No staff member with the username '{username}'. Nothing changed.\n")
            return

        while True:
            password = getpass.getpass("New password (typing is hidden): ")
            problem = password_problem(password)
            if problem:
                print(f"  {problem}. Try again.")
                continue
            if getpass.getpass("Type it again: ") != password:
                print("  The passwords do not match. Try again.")
                continue
            break

        user.password_hash = generate_password_hash(password)
        user.must_change_password = False
        user.is_active = True
        user.failed_attempts = 0
        user.locked_until = None
        user.token_version = (user.token_version or 0) + 1
        db.session.add(AuditLog(
            id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
            action='staff.password_reset', entity_type='staff_user', entity_id=user.id,
            user_name='Command-line reset', details=f'Password reset for {user.username} from the server',
            created_at=datetime.utcnow()
        ))
        db.session.commit()
        print(f"\nDone. {user.full_name} can now log in as '{user.username}' with the new password.\n")


if __name__ == '__main__':
    main()