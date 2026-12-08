"""Small WSGI API for the demo transfer service."""

import argparse
import json
import logging
import re
import sqlite3
from contextlib import closing
from decimal import Decimal, InvalidOperation
from http import HTTPStatus
from pathlib import Path
from wsgiref.simple_server import make_server
from urllib.parse import parse_qs

from database import connect, database_path
from fees import CENT, calculate_fee

STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}
MAX_SQLITE_ID = 2**63 - 1
MAX_BODY_BYTES = 4096
TRANSFER_ROUTE = re.compile(r"/transfers/([0-9]{1,19})(/cancel)?")
CUSTOMER_ROUTE = re.compile(r"/customers/([0-9]{1,19})/transfers")
DECIMAL_INPUT = re.compile(r"[0-9]+(?:\.[0-9]+)?")


class RequestError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


def read_json(environ: dict) -> dict:
    try:
        length = int(environ.get("CONTENT_LENGTH", ""))
    except ValueError:
        length = 0
    if not 0 < length <= MAX_BODY_BYTES:
        raise RequestError(HTTPStatus.BAD_REQUEST, "Provide a JSON body up to 4096 bytes.")

    try:
        body = json.loads(
            environ["wsgi.input"].read(length).decode("utf-8"),
            parse_float=Decimal,
        )
    except (ValueError, InvalidOperation, RecursionError):
        raise RequestError(HTTPStatus.BAD_REQUEST, "Provide valid JSON.") from None

    if not isinstance(body, dict):
        raise RequestError(HTTPStatus.BAD_REQUEST, "The request body must be a JSON object.")
    return body


def read_id(value, name: str) -> int:
    if type(value) is not int or not 1 <= value <= MAX_SQLITE_ID:
        raise RequestError(HTTPStatus.BAD_REQUEST, f"{name} must be a positive integer ID.")
    return value


def read_amount(value) -> Decimal:
    if isinstance(value, str) and DECIMAL_INPUT.fullmatch(value):
        value = Decimal(value)
    elif type(value) is int:
        value = Decimal(value)

    if not isinstance(value, Decimal) or not value.is_finite() or not 10 <= value <= 1000:
        raise RequestError(HTTPStatus.BAD_REQUEST, "amount must be between USD 10.00 and 1000.00.")
    amount = value.quantize(CENT)
    if amount != value:
        raise RequestError(HTTPStatus.BAD_REQUEST, "amount must be a whole number of cents.")
    return amount


def as_dollars(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def transfer_json(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": as_dollars(row["amount_cents"]),
        "fee": as_dollars(row["fee_cents"]),
        "total": as_dollars(row["total_cents"]),
        "status": row["status"],
        "createdAt": row["created_at"],
    }


def get_transfer(db: sqlite3.Connection, transfer_id: int) -> dict:
    row = db.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
    if row is None:
        raise RequestError(HTTPStatus.NOT_FOUND, "Transfer not found.")
    return transfer_json(row)


def create_transfer(db: sqlite3.Connection, body: dict) -> dict:
    customer_id = read_id(body.get("customerId"), "customerId")
    recipient_id = read_id(body.get("recipientId"), "recipientId")
    amount = read_amount(body.get("amount"))
    amount_cents = int(amount * 100)
    fee_cents = int(calculate_fee(amount) * 100)

    with db:
        db.execute("BEGIN IMMEDIATE")
        customer = db.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if customer is None:
            raise RequestError(HTTPStatus.BAD_REQUEST, "Customer does not exist.")
        recipient = db.execute(
            "SELECT 1 FROM recipients WHERE id = ? AND customer_id = ?",
            (recipient_id, customer_id),
        ).fetchone()
        if recipient is None:
            raise RequestError(HTTPStatus.BAD_REQUEST, "Recipient does not belong to this customer.")
        result = db.execute(
            """INSERT INTO transfers
               (customer_id, recipient_id, amount_cents, fee_cents, total_cents)
               VALUES (?, ?, ?, ?, ?)""",
            (customer_id, recipient_id, amount_cents, fee_cents, amount_cents + fee_cents),
        )
        transfer = get_transfer(db, result.lastrowid)
    return transfer


def cancel_transfer(db: sqlite3.Connection, transfer_id: int) -> dict:
    with db:
        updated = db.execute(
            "UPDATE transfers SET status = 'CANCELLED' WHERE id = ? AND status = 'PENDING'",
            (transfer_id,),
        )
        transfer = get_transfer(db, transfer_id)
        if updated.rowcount == 0:
            raise RequestError(HTTPStatus.CONFLICT, "Only PENDING transfers can be cancelled.")
    return transfer


def list_transfers(db: sqlite3.Connection, customer_id: int, query: str) -> list[dict]:
    filters = parse_qs(query, keep_blank_values=True).get("status")
    sql = "SELECT * FROM transfers WHERE customer_id = ?"
    params = [customer_id]
    if filters is not None:
        if len(filters) != 1 or filters[0] not in STATUSES:
            raise RequestError(
                HTTPStatus.BAD_REQUEST, "status must be PENDING, PAID, FAILED or CANCELLED."
            )
        sql += " AND status = ?"
        params.append(filters[0])
    sql += " ORDER BY created_at DESC, id DESC"
    return [transfer_json(row) for row in db.execute(sql, params)]


def dispatch(environ: dict, path: Path) -> tuple[HTTPStatus, dict | list]:
    method = environ["REQUEST_METHOD"]
    route = environ["PATH_INFO"]

    if (method, route) == ("GET", "/health"):
        with closing(connect(path)) as db:
            db.execute("SELECT 1 FROM transfers LIMIT 1").fetchone()
        return HTTPStatus.OK, {"status": "ok"}

    if (method, route) == ("POST", "/transfers"):
        body = read_json(environ)
        with closing(connect(path)) as db:
            return HTTPStatus.CREATED, create_transfer(db, body)

    match = TRANSFER_ROUTE.fullmatch(route)
    if match:
        transfer_id = read_id(int(match[1]), "Transfer ID")
        if method == "GET" and not match[2]:
            with closing(connect(path)) as db:
                return HTTPStatus.OK, get_transfer(db, transfer_id)
        if method == "PATCH" and match[2]:
            with closing(connect(path)) as db:
                return HTTPStatus.OK, cancel_transfer(db, transfer_id)

    match = CUSTOMER_ROUTE.fullmatch(route)
    if method == "GET" and match:
        customer_id = read_id(int(match[1]), "Customer ID")
        with closing(connect(path)) as db:
            return HTTPStatus.OK, list_transfers(db, customer_id, environ["QUERY_STRING"])

    raise RequestError(HTTPStatus.NOT_FOUND, "Endpoint not found.")


def create_app(path: Path):
    def application(environ, start_response):
        try:
            status, payload = dispatch(environ, path)
        except RequestError as error:
            status, payload = error.status, {"error": str(error)}
        except sqlite3.OperationalError:
            logging.exception("Database operation failed")
            status, payload = HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Database unavailable."}
        except sqlite3.DatabaseError:
            logging.exception("Unexpected database error")
            status, payload = HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Database error."}

        body = json.dumps(payload).encode("utf-8")
        start_response(
            f"{status.value} {status.phrase}",
            [("Content-Type", "application/json"), ("Content-Length", str(len(body)))],
        )
        return [body]

    return application


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    with make_server(args.host, 8000, create_app(database_path())) as server:
        print(f"Transfer API is listening on {args.host}:8000.", flush=True)
        server.serve_forever()
