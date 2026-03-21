#!/usr/bin/env python3
"""
Minimal data-quality check for CI (GitHub Actions).
Requires DB_* environment variables or config/eurostat_config.yaml (via same env pattern).
"""
from __future__ import annotations

import os
import sys


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return int(raw)


def main() -> int:
    try:
        import psycopg2
    except ImportError:
        print("ERROR: psycopg2 is required. Install requirements.txt", file=sys.stderr)
        return 1

    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "5432"))
    dbname = os.getenv("DB_NAME", "economic_data")
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "")

    min_wb = _int_env("MIN_WORLD_BANK_ROWS", 0)
    min_es = _int_env("MIN_EUROSTAT_ROWS", 1)

    sslmode = os.getenv("DB_SSLMODE", "prefer")
    if not str(sslmode).strip():
        sslmode = "prefer"

    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            sslmode=sslmode,
        )
    except Exception as e:
        print(f"ERROR: Could not connect to database: {e}", file=sys.stderr)
        return 1

    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM economic_data WHERE source = %s",
                ("World Bank",),
            )
            wb = cur.fetchone()[0]

            cur.execute(
                "SELECT COUNT(*) FROM economic_data WHERE source = %s",
                ("Eurostat",),
            )
            es = cur.fetchone()[0]

            cur.execute(
                """
                SELECT source, COUNT(*) AS n, MAX(collected_at) AS last_at
                FROM economic_data
                WHERE source IN ('World Bank', 'Eurostat')
                GROUP BY source
                ORDER BY source
                """
            )
            freshness = cur.fetchall()
    finally:
        conn.close()

    print("Data quality summary:")
    print(f"  World Bank rows: {wb} (min required: {min_wb})")
    print(f"  Eurostat rows:   {es} (min required: {min_es})")
    print("Freshness:")
    for row in freshness:
        print(f"  {row[0]}: count={row[1]}, last_collected_at={row[2]}")

    failed = []
    if wb < min_wb:
        failed.append(f"World Bank row count {wb} < {min_wb}")
    if min_es > 0 and es < min_es:
        failed.append(f"Eurostat row count {es} < {min_es}")

    if failed:
        print("FAILED:", file=sys.stderr)
        for msg in failed:
            print(f"  - {msg}", file=sys.stderr)
        return 1

    print("OK: Data quality checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
