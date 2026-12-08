"""
Load ELAND's branches into the system.

Run once from the kyc-backend folder:
    python seed_branches.py

Safe to run again: branches that already exist (same name, any capitals) are skipped.
Add or correct branches in the list below and run it again.
"""

import uuid
from datetime import datetime

from wsgi_with_postgres import app
from models import db, Branch, AuditLog

# (Branch name, short code, city/town)
BRANCHES = [
    ('Head Office', 'HO', ''),
    ('Agent Gwanda', 'AGW', 'Gwanda'),
    ('Agent Mutare', 'AMU', 'Mutare'),
    ('Agent Ngundu', 'ANG', 'Ngundu'),
    ('Bindura', 'BIN', 'Bindura'),
    ('Bulawayo', 'BYO', 'Bulawayo'),
    ('Bulawayo Old', 'BYOOLD', 'Bulawayo'),
    ('Chinhoyi', 'CHN', 'Chinhoyi'),
    ('Chipinge', 'CHP', 'Chipinge'),
    ('Chiredzi', 'CHR', 'Chiredzi'),
    ('Chivhu', 'CHV', 'Chivhu'),
    ('Gokwe', 'GOK', 'Gokwe'),
    ('Gweru', 'GWE', 'Gweru'),
    ('Kadoma', 'KAD', 'Kadoma'),
    ('Kwekwe', 'KWE', 'Kwekwe'),
    ('Marondera', 'MAR', 'Marondera'),
    ('Masvingo', 'MSV', 'Masvingo'),
    ('Mt Darwin', 'MTD', 'Mount Darwin'),
    ('Murambinda', 'MRB', 'Murambinda'),
    ('Mutare', 'MUT', 'Mutare'),
    ('Zvishavane', 'ZVI', 'Zvishavane'),
]


def unique_code(code):
    """Use the code given, or add a number if another branch already has it."""
    candidate, n = code, 1
    while Branch.query.filter_by(code=candidate).first():
        n += 1
        candidate = f"{code}{n}"
    return candidate


def main():
    added, skipped = [], []
    with app.app_context():
        for name, code, city in BRANCHES:
            existing = Branch.query.filter(db.func.lower(Branch.name) == name.lower()).first()
            if existing:
                skipped.append(f"{name} (already exists as {existing.code})")
                continue
            branch = Branch(
                id=f"BR-{uuid.uuid4().hex[:6].upper()}",
                name=name,
                code=unique_code(code),
                city=city or None,
                is_active=True,
                created_by='Branch setup script'
            )
            db.session.add(branch)
            db.session.flush()
            db.session.add(AuditLog(
                id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
                action='branch.create', entity_type='branch', entity_id=branch.id,
                user_name='Branch setup script', details=f"{branch.name} ({branch.code})",
                created_at=datetime.utcnow()
            ))
            added.append(f"{branch.name} ({branch.code})")
        db.session.commit()

    print(f"\nAdded {len(added)} branch(es):")
    for line in added:
        print(f"  + {line}")
    if skipped:
        print(f"\nSkipped {len(skipped)}:")
        for line in skipped:
            print(f"  - {line}")
    print("\nDone. Open Admin > Branches to add addresses and phone numbers.\n")


if __name__ == '__main__':
    main()
