"""Synthetic customers (fake people, fake numbers). Deterministic via a fixed seed."""

import csv
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

rng = random.Random(7)
FIRST = ["Asha", "Ben", "Carla", "Dev", "Elena", "Farid", "Grace", "Hiro", "Isla", "Jon"]
LAST = ["Rao", "Miller", "Santos", "Kim", "Novak", "Haddad", "Okafor", "Lund", "Reyes", "Park"]
STATES = ["CA", "NY", "TX", "WA", "IL", "FL"]
NOTES = [
    "Customer asked to update email to {email}.",
    "Called from {phone} about a declined card.",
    "Verified identity with SSN {ssn} on the call.",
    "Disputed charge on card {card}.",
    "No issues, general question about fees.",
]


def main(n: int = 40) -> None:
    out = Path(__file__).resolve().parents[1] / "sample_data" / "customers.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "customer_id",
                "full_name",
                "email",
                "phone",
                "date_of_birth",
                "government_id",
                "account_number",
                "state",
                "support_notes",
                "created_at",
            ]
        )
        for i in range(n):
            first, last = rng.choice(FIRST), rng.choice(LAST)
            email = f"{first}.{last}{i}@example.com".lower()
            phone = f"555-{rng.randint(100, 999)}-{rng.randint(1000, 9999)}"
            ssn = (
                f"9{rng.randint(10, 99)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}"  # 9xx: never issued
            )
            card = "4000" + "".join(str(rng.randint(0, 9)) for _ in range(12))
            note = rng.choice(NOTES).format(email=email, phone=phone, ssn=ssn, card=card)
            dob = date(1960, 1, 1) + timedelta(days=rng.randint(0, 15000))
            created = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(minutes=rng.randint(0, 1439))
            w.writerow(
                [
                    f"C{i:05d}",
                    f"{first} {last}",
                    email,
                    phone,
                    dob.isoformat(),
                    ssn,
                    "".join(str(rng.randint(0, 9)) for _ in range(12)),
                    rng.choice(STATES),
                    note,
                    created.isoformat(),
                ]
            )
    print(f"wrote {n} synthetic customers to {out}")


if __name__ == "__main__":
    main()
