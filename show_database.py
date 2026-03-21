#!/usr/bin/env python3
"""
Show what's in the database
"""

import os
import psycopg2
import sys
import yaml
import csv


def get_db_connection():
    """Get database connection"""
    with open('config/eurostat_config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    db_config = config.get('database', {})

    host = os.getenv('DB_HOST', db_config.get('host', 'localhost'))
    port = int(os.getenv('DB_PORT', str(db_config.get('port', 5432))))
    dbname = os.getenv('DB_NAME') or db_config.get('database') or db_config.get('name', 'economic_data')
    user = os.getenv('DB_USER', db_config.get('user', 'postgres'))
    password = os.getenv('DB_PASSWORD') if os.getenv('DB_PASSWORD') is not None else db_config.get('password', '')
    sslmode = os.getenv('DB_SSLMODE', db_config.get('sslmode', 'prefer'))

    return psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        sslmode=sslmode,
    )


def show_database_summary():
    """Show database summary"""
    print("=" * 60)
    print("📊 DATABASE SUMMARY")
    print("=" * 60)

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Overall summary
        cursor.execute("SELECT COUNT(*) FROM economic_data")
        total = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT country_code) as countries,
                   COUNT(DISTINCT indicator_code) as indicators,
                   COUNT(DISTINCT year) as years,
                   MIN(year) as earliest,
                   MAX(year) as latest
            FROM economic_data
        """)
        stats = cursor.fetchone()

        print(f"\n📈 Overall Statistics:")
        print(f"   Total records: {total:,}")
        print(f"   Countries: {stats[0]}")
        print(f"   Indicators: {stats[1]}")
        print(f"   Years: {stats[2]} ({stats[3]} to {stats[4]})")

        # Breakdown by indicator
        cursor.execute("""
            SELECT indicator_code, indicator_name, COUNT(*) as count,
                   COUNT(DISTINCT country_code) as countries,
                   MIN(year) as first_year, MAX(year) as last_year
            FROM economic_data 
            GROUP BY indicator_code, indicator_name
            ORDER BY indicator_code
        """)

        print(f"\n📋 Breakdown by Indicator:")
        print("-" * 80)
        print(f"{'Indicator':<15} {'Name':<40} {'Records':>10} {'Countries':>10} {'Years':>15}")
        print("-" * 80)

        for row in cursor.fetchall():
            indicator_code, name, count, countries, first_year, last_year = row
            years = f"{first_year}-{last_year}"
            print(f"{indicator_code:<15} {name[:40]:<40} {count:>10,} {countries:>10} {years:>15}")

        # Breakdown by country
        cursor.execute("""
            SELECT c.country_code, c.name_en, 
                   COUNT(e.id) as records,
                   COUNT(DISTINCT e.indicator_code) as indicators
            FROM countries c
            LEFT JOIN economic_data e ON c.country_code = e.country_code
            WHERE c.continent = 'Europe'
            GROUP BY c.country_code, c.name_en
            ORDER BY c.name_en
        """)

        print(f"\n🌍 Breakdown by Country:")
        print("-" * 60)
        print(f"{'Code':<5} {'Country':<30} {'Records':>10} {'Indicators':>10}")
        print("-" * 60)

        european_countries = []
        for row in cursor.fetchall():
            code, name, records, indicators = row
            print(f"{code:<5} {name[:30]:<30} {records:>10} {indicators:>10}")
            european_countries.append((code, name, records))

        # Latest data sample
        cursor.execute("""
            SELECT country_code, indicator_name, year, value, unit
            FROM economic_data 
            WHERE year = (SELECT MAX(year) FROM economic_data)
            ORDER BY country_code, indicator_code
            LIMIT 10
        """)

        print(f"\n📅 Sample of Latest Data (Most Recent Year):")
        print("-" * 70)
        for row in cursor.fetchall():
            country, indicator, year, value, unit = row
            print(f"{country} {year}: {indicator[:30]:<30} {value:>15,.2f} {unit}")

        cursor.close()
        conn.close()

        print(f"\n✅ Database query complete")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


def show_indicator_details(indicator_code):
    """Show details for a specific indicator"""
    print(f"\n📊 Details for indicator: {indicator_code}")
    print("=" * 60)

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT indicator_name, unit, frequency, COUNT(*) as count
            FROM economic_data 
            WHERE indicator_code = %s
            GROUP BY indicator_name, unit, frequency
        """, (indicator_code,))

        result = cursor.fetchone()
        if result:
            name, unit, frequency, count = result
            print(f"Name: {name}")
            print(f"Unit: {unit}")
            print(f"Frequency: {frequency}")
            print(f"Records: {count:,}")

        # Show countries with this indicator
        cursor.execute("""
            SELECT e.country_code, c.name_en, 
                   COUNT(e.id) as records,
                   MIN(e.year) as first_year,
                   MAX(e.year) as last_year
            FROM economic_data e
            JOIN countries c ON e.country_code = c.country_code
            WHERE e.indicator_code = %s
            GROUP BY e.country_code, c.name_en
            ORDER BY c.name_en
            LIMIT 15
        """, (indicator_code,))

        print(f"\n🌍 Countries with data (first 15):")
        print("-" * 60)
        for row in cursor.fetchall():
            code, name, records, first, last = row
            print(f"{code} {name[:25]:<25} {records:>3} records ({first}-{last})")

        # Show yearly summary
        cursor.execute("""
            SELECT year, COUNT(*) as countries, 
                   AVG(value) as avg_value,
                   MIN(value) as min_value,
                   MAX(value) as max_value
            FROM economic_data 
            WHERE indicator_code = %s
            GROUP BY year
            ORDER BY year
        """, (indicator_code,))

        print(f"\n📅 Yearly Summary:")
        print("-" * 70)
        print(f"{'Year':<6} {'Countries':>10} {'Average':>15} {'Min':>15} {'Max':>15}")
        print("-" * 70)

        for row in cursor.fetchall():
            year, countries, avg, min_val, max_val = row
            print(f"{year:<6} {countries:>10} {avg:>15,.2f} {min_val:>15,.2f} {max_val:>15,.2f}")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Error: {e}")


def export_to_csv(output_path: str = "economic_data_export.csv"):
    """Export economic_data table to a CSV file."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT country_code, country_name, indicator_code, indicator_name,
                   year, value, unit, frequency, source, source_dataset, collected_at
            FROM economic_data
            ORDER BY source, indicator_code, country_code, year
        """)
        rows = cursor.fetchall()

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "country_code", "country_name", "indicator_code", "indicator_name",
                "year", "value", "unit", "frequency", "source", "source_dataset", "collected_at"
            ])
            writer.writerows(rows)

        cursor.close()
        conn.close()
        print(f"✅ Exported {len(rows):,} rows to {output_path}")
    except Exception as e:
        print(f"❌ Export failed: {e}")


def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(description='Show database contents')
    parser.add_argument('--indicator', help='Show details for specific indicator')
    parser.add_argument('--export', action='store_true', help='Export to CSV')

    args = parser.parse_args()

    show_database_summary()

    if args.indicator:
        show_indicator_details(args.indicator)

    if args.export:
        export_to_csv()

    print("\n" + "=" * 60)
    print("✅ Done")


if __name__ == "__main__":
    main()