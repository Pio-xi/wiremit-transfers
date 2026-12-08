# Wiremit transfers

A small USD transfer API built with Python and SQLite. The focus is backend
correctness because a transfer needs an exact fee, a recipient owned by the
customer, and a cancellation that only succeeds while the transfer is pending.

## Start

With Docker and Compose v2 installed, run this from the repository root.

```sh
docker compose up --build
```

The `db-init` service loads the schema and demo records into a SQLite file in a
named volume. The API starts after initialization and opens the same file. A
successful `db-init` exits with code 0. SQLite runs in the application process.
Compose reads `DATABASE_PATH` from the environment or a `.env` copied from
`.env.example`. A custom container path should remain under `/var/lib/wiremit`
to use the volume. There are no database credentials. Records persist across
restarts. For a fresh demo, `docker compose down -v` deletes the demo volume
and its transfers. Run it only when those records can be discarded.

To run without Docker, use Python 3.12 (the same version as Docker and CI).

```sh
python -m database init
python -m app
```

The local default database is `data/transfers.sqlite3`. Set `DATABASE_PATH`
to use a different file. Initialization is safe to repeat and preserves
existing transfers.

## API

IDs are positive integers. POST accepts amounts as JSON numbers or decimal
strings in USD. Amounts must be whole cents and the bounds are inclusive.
Responses return money as two-decimal strings. Timestamps are UTC.

| Method and path | Result |
| --- | --- |
| `GET /health` | 200 with `{"status":"ok"}` when SQLite can read the transfers table. 503 when the database is unavailable. |
| `POST /transfers` | 201 with the saved pending transfer. 400 with an error message for invalid input. |
| `GET /transfers/{id}` | 200 with the transfer, or 404 for an unknown transfer. |
| `PATCH /transfers/{id}/cancel` | 200 with the cancelled transfer, 404 for an unknown transfer, or 409 for a transfer that has already left PENDING. |
| `GET /customers/{id}/transfers` | 200 with a newest-first array. Optional `?status=PENDING` filters by one of the four uppercase statuses. Invalid statuses return 400. |

For listing, a valid ID with no matching transfers returns an empty array.
Transfers created in the same second are ordered by descending ID. Monthly
reporting includes all statuses, groups by customer, uses calendar months in
UTC, and orders by total principal.

## Demo

From a fresh start, check health and run the three reports before making
changes. The reports show old pending transfers, monthly totals, and the demo
customer with no transfers.

```sh
curl -sS http://127.0.0.1:8000/health
docker compose exec api python -m database queries
```

For a local run without Compose, use `python -m database queries`.

```sh
curl -sS -i http://127.0.0.1:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId":1,"recipientId":1,"amount":"67.50"}'

curl -sS -i http://127.0.0.1:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId":1,"recipientId":3,"amount":"50.00"}'
```

The first request creates a transfer with a USD 2.03 fee and a USD 69.53
total. The second returns 400 because recipient 3 belongs to customer 2.
Use the new transfer ID in the next commands. It is 11 on a fresh database.

```sh
curl -sS -i http://127.0.0.1:8000/transfers/11
curl -sS -i -X PATCH http://127.0.0.1:8000/transfers/11/cancel
curl -sS -i -X PATCH http://127.0.0.1:8000/transfers/11/cancel
curl -sS 'http://127.0.0.1:8000/customers/1/transfers?status=CANCELLED'
```

The first cancellation returns 200 and the repeat returns 409.

## Tests and design

```sh
python -m unittest discover -v
```

The suite uses temporary SQLite databases and exercises the HTTP handlers,
fee rules, and database integrity. GitHub Actions runs it on every push.

The original fee function used a 30% rate, compared the fee to the minimum
without assigning it, and rounded to whole dollars. This version uses
`Decimal` for the 3% rate, applies the USD 2.00 minimum, and rounds half up to cents. SQLite
stores each monetary value as an integer number of cents and checks the fee
and total. A composite foreign key enforces recipient ownership even for
direct SQL writes. Cancellation checks the ID and status in the same UPDATE
so two attempts cannot both succeed.

For a live service, the next step would be authentication and ownership checks
against the signed-in customer's identity. Idempotency keys on creation would
also prevent duplicate transfers when clients retry. This practical records
transfer requests and does not move funds.
