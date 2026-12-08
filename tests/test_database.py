import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from database import connect, initialize


class DatabaseTests(unittest.TestCase):
    def test_initialization_preserves_existing_data(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "transfers.sqlite3"
            initialize(path)
            with closing(connect(path)) as db, db:
                self.assertEqual(db.execute("SELECT count(*) FROM transfers").fetchone()[0], 10)
                db.execute("UPDATE transfers SET status = 'CANCELLED' WHERE id = 1")
            initialize(path)
            with closing(connect(path)) as db:
                row = db.execute("SELECT status FROM transfers WHERE id = 1").fetchone()
                self.assertEqual(row["status"], "CANCELLED")

    def test_schema_rejects_another_customers_recipient(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "transfers.sqlite3"
            initialize(path)
            with closing(connect(path)) as db, self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(
                    """INSERT INTO transfers
                       (customer_id, recipient_id, amount_cents, fee_cents, total_cents)
                       VALUES (1, 3, 1000, 200, 1200)"""
                )
