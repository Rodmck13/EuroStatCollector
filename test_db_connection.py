#!/usr/bin/env python3
"""
Test database connection with corrected configuration
"""

import os
import psycopg2
import yaml
import sys


def test_database_connection():
    """Test database connection with current config"""

    # Load config
    try:
        with open('config/eurostat_config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
    except Exception as e:
        print(f"❌ Error loading config: {e}")
        return False

    db_config_raw = config.get('database', {})

    host = os.getenv('DB_HOST', db_config_raw.get('host', 'localhost'))
    port = int(os.getenv('DB_PORT', str(db_config_raw.get('port', 5432))))
    dbname = os.getenv('DB_NAME') or db_config_raw.get('database') or db_config_raw.get('name', 'economic_data')
    user = os.getenv('DB_USER', db_config_raw.get('user', 'postgres'))
    password = os.getenv('DB_PASSWORD') if os.getenv('DB_PASSWORD') is not None else db_config_raw.get('password', '')
    sslmode = os.getenv('DB_SSLMODE', db_config_raw.get('sslmode', 'prefer'))

    safe_print = {
        'host': host,
        'port': port,
        'database': dbname,
        'user': user,
        'password': '***',
        'sslmode': sslmode,
    }

    print("🔌 Testing database connection...")
    print(f"   Config: {safe_print}")

    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            sslmode=sslmode,
        )
        cursor = conn.cursor()

        # Test query
        cursor.execute("SELECT COUNT(*) FROM economic_data")
        count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM countries")
        countries = cursor.fetchone()[0]

        cursor.close()
        conn.close()

        print(f"✅ Database connection successful!")
        print(f"📊 Economic data records: {count}")
        print(f"📊 Countries in database: {countries}")

        return True

    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


def test_api_connection():
    """Test Eurostat API connection"""
    import requests

    print("\n🌍 Testing Eurostat API connection...")

    try:
        url = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/demo_pjan"
        params = {
            'format': 'JSON',
            'geo': 'DE',
            'time': '2023',
            'sex': 'T',
            'age': 'TOTAL'
        }

        response = requests.get(url, params=params, timeout=30)

        if response.status_code == 200:
            data = response.json()
            if 'value' in data and data['value']:
                print(f"✅ Eurostat API connection successful!")
                print(f"📊 Got {len(data['value'])} data points")
                return True
            else:
                print(f"⚠️  API connected but no data")
                return False
        else:
            print(f"❌ API returned status {response.status_code}")
            return False

    except Exception as e:
        print(f"❌ API connection failed: {e}")
        return False


def main():
    print("=" * 60)
    print("🔧 CONNECTION TESTER")
    print("=" * 60)

    db_ok = test_database_connection()
    api_ok = test_api_connection()

    print("\n" + "=" * 60)

    if db_ok and api_ok:
        print("🎉 All connections working!")
        print("\n💡 Now try:")
        print("   1. python main.py --test population")
        print("   2. python main.py --indicator population")
    else:
        print("⚠️  Some connections failed")
        if not db_ok:
            print("   • Check database config in config/eurostat_config.yaml")
            print("   • Verify PostgreSQL is running")
            print("   • Try: psql -h localhost -U postgres -d economic_data")
        if not api_ok:
            print("   • Check internet connection")
            print("   • Visit: https://ec.europa.eu/eurostat/api/dissemination")

    print("=" * 60)

    return 0 if (db_ok and api_ok) else 1


if __name__ == "__main__":
    sys.exit(main())