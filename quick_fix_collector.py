#!/usr/bin/env python3
"""
Quick fix collector that works with current setup
"""

import yaml
import requests
import psycopg2
from datetime import datetime
import time
import sys
import os


def load_config():
    """Load configuration"""
    with open('config/eurostat_config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def load_indicators():
    """Load indicators configuration"""
    with open('config/indicators.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def load_countries():
    """Load countries configuration"""
    with open('config/countries.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def get_db_connection():
    """Get database connection"""
    config = load_config()
    db_config = config.get('database', {})

    # Use correct parameter names for psycopg2
    return psycopg2.connect(
        host=db_config.get('host', 'localhost'),
        port=db_config.get('port', 5432),
        database=db_config.get('database') or db_config.get('name', 'economic_data'),
        user=db_config.get('user', 'postgres'),
        password=db_config.get('password', 'admin')
    )


def test_population():
    """Quick test of population data collection"""
    print("🧪 Testing population collection...")

    # Eurostat to ISO mapping
    eurostat_to_iso = {'DE': 'DEU', 'FR': 'FRA', 'IT': 'ITA', 'ES': 'ESP'}

    # Parameters for population
    params = {
        'format': 'JSON',
        'geo': 'DE',
        'time': '2023',
        'sex': 'T',
        'age': 'TOTAL'
    }

    url = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/demo_pjan"

    try:
        response = requests.get(url, params=params, timeout=30)

        if response.status_code == 200:
            data = response.json()

            if 'value' in data and data['value']:
                # Get the value
                for key, value in data['value'].items():
                    print(f"✅ Got data: {value}")

                    # Save to database
                    conn = get_db_connection()
                    cursor = conn.cursor()

                    insert_query = """
                    INSERT INTO economic_data 
                    (country_code, country_name, indicator_code, indicator_name,
                     year, value, unit, frequency, source, source_dataset, collected_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (country_code, indicator_code, year, source, source_dataset) 
                    DO UPDATE SET
                        value = EXCLUDED.value,
                        unit = EXCLUDED.unit,
                        last_updated = CURRENT_TIMESTAMP
                    RETURNING id;
                    """

                    cursor.execute(insert_query, (
                        'DEU',
                        'Germany',
                        'population',
                        'Population on 1 January',
                        2023,
                        float(value),
                        'Number',
                        'annual',
                        'Eurostat',
                        'demo_pjan',
                        datetime.now()
                    ))

                    result = cursor.fetchone()
                    conn.commit()
                    cursor.close()
                    conn.close()

                    if result:
                        print(f"✅ Saved record ID: {result[0]}")
                        return True

        print("❌ No data received")
        return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    print("=" * 60)
    print("🔧 QUICK FIX COLLECTOR")
    print("=" * 60)

    # Test database connection
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        conn.close()
        print("✅ Database connection successful")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return 1

    # Test population collection
    if test_population():
        print("\n🎉 Quick test successful!")
        print("\n💡 Now run:")
        print("   python main.py --test population")
        return 0
    else:
        print("\n❌ Quick test failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())