import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from app import create_app
from database import initialize


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "transfers.sqlite3"
        initialize(self.path)
        self.application = validator(create_app(self.path))

    def request(self, method, path, body=None):
        route, _, query = path.partition("?")
        data = json.dumps(body).encode("utf-8") if body is not None else b""
        environ = {}
        setup_testing_defaults(environ)
        environ.update(
            REQUEST_METHOD=method,
            PATH_INFO=route,
            QUERY_STRING=query,
            CONTENT_LENGTH=str(len(data)),
            CONTENT_TYPE="application/json",
        )
        environ["wsgi.input"] = io.BytesIO(data)
        response = {}

        def start_response(status, headers, exc_info=None):
            response["status"] = int(status.split()[0])

        result = self.application(environ, start_response)
        try:
            payload = json.loads(b"".join(result))
        finally:
            result.close()
        return response["status"], payload

    def test_health_checks_database_without_creating_it(self):
        self.assertEqual(self.request("GET", "/health"), (200, {"status": "ok"}))
        self.path.unlink()
        with self.assertLogs(level="ERROR"):
            status, payload = self.request("GET", "/health")
        self.assertEqual((status, payload), (503, {"error": "Database unavailable."}))
        self.assertFalse(self.path.exists())

    def test_create_and_fetch_transfer(self):
        status, transfer = self.request(
            "POST", "/transfers", {"customerId": 3, "recipientId": 4, "amount": 67.50}
        )
        self.assertEqual(status, 201)
        self.assertEqual(transfer["amount"], "67.50")
        self.assertEqual(transfer["fee"], "2.03")
        self.assertEqual(transfer["total"], "69.53")
        self.assertEqual(transfer["status"], "PENDING")
        self.assertEqual((transfer["customerId"], transfer["recipientId"]), (3, 4))
        self.assertEqual(self.request("GET", f"/transfers/{transfer['id']}"), (200, transfer))

    def test_create_accepts_both_inclusive_limits(self):
        for amount, total in [("10.00", "12.00"), ("1000.00", "1030.00")]:
            with self.subTest(amount=amount):
                status, transfer = self.request(
                    "POST", "/transfers", {"customerId": 3, "recipientId": 4, "amount": amount}
                )
                self.assertEqual(status, 201)
                self.assertEqual(transfer["total"], total)

    def test_create_rejects_invalid_inputs_without_inserting(self):
        valid = {"customerId": 3, "recipientId": 4, "amount": "50.00"}
        cases = [
            ({"customerId": 99}, "Customer does not exist."),
            ({"recipientId": 1}, "Recipient does not belong"),
            ({"customerId": True}, "positive integer ID"),
            ({"recipientId": None}, "positive integer ID"),
            ({"amount": "9.99"}, "between USD"),
            ({"amount": "1000.01"}, "between USD"),
            ({"amount": "10.001"}, "whole number of cents"),
            ({"amount": False}, "between USD"),
        ]
        for change, expected in cases:
            with self.subTest(change=change):
                status, payload = self.request("POST", "/transfers", valid | change)
                self.assertEqual(status, 400)
                self.assertIn(expected, payload["error"])
        self.assertEqual(self.request("GET", "/customers/3/transfers"), (200, []))

    def test_missing_transfer_returns_not_found(self):
        self.assertEqual(self.request("GET", "/transfers/999")[0], 404)
        self.assertEqual(self.request("PATCH", "/transfers/999/cancel")[0], 404)

    def test_cancel_only_changes_a_pending_transfer(self):
        status, transfer = self.request("PATCH", "/transfers/1/cancel")
        self.assertEqual(status, 200)
        self.assertEqual(transfer["status"], "CANCELLED")
        self.assertEqual(self.request("GET", "/transfers/1"), (200, transfer))
        self.assertEqual(self.request("PATCH", "/transfers/1/cancel")[0], 409)
        self.assertEqual(self.request("PATCH", "/transfers/3/cancel")[0], 409)
        self.assertEqual(self.request("GET", "/transfers/3")[1]["status"], "PAID")

    def test_list_orders_and_filters_customer_transfers(self):
        status, transfers = self.request("GET", "/customers/1/transfers")
        self.assertEqual(status, 200)
        self.assertEqual([row["id"] for row in transfers], [1, 2, 3, 4, 5])
        status, transfers = self.request("GET", "/customers/1/transfers?status=PENDING")
        self.assertEqual(status, 200)
        self.assertEqual([row["id"] for row in transfers], [1, 2])
        self.assertEqual(self.request("GET", "/customers/1/transfers?status=OPEN")[0], 400)
