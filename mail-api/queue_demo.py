"""Synthetic fixture for the isolated Compose queue demo."""
import argparse
import os

from app import Email
from mail_queue import _transaction, enqueue

SOURCE = "compose-recovery-demo"
MESSAGE = "synthetic-1042"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seed", "status"])
    action = parser.parse_args().action
    path = os.environ.get("MAIL_DB_PATH")
    if path != "/demo-data/queue-demo.db":
        parser.error("This fixture must use the dedicated Compose demo database")
    if action == "seed":
        item = Email(source=SOURCE, message_id=MESSAGE, subject="Synthetic demo",
                     body="Gdzie jest moja paczka? Zamowienie testowe 1042.")
        print(f"queued={int(enqueue(path, item))}")
        return
    with _transaction(path) as conn:
        pending, = conn.execute("SELECT COUNT(*) FROM mail_queue").fetchone()
        result_count, = conn.execute("SELECT COUNT(*) FROM email_results").fetchone()
        result = conn.execute(
            "SELECT category, intent FROM email_results WHERE source=? AND message_id=?",
            (SOURCE, MESSAGE),
        ).fetchone()
    print(f"pending={pending}, result_count={result_count}, "
          f"category={result[0] if result else '-'}, intent={result[1] if result else '-'}")


if __name__ == "__main__":
    main()
