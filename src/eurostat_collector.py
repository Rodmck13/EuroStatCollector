#!/usr/bin/env python3
"""
Final Eurostat collector using configuration files
"""

import yaml
import requests
import psycopg2
from datetime import datetime
import time
import sys
import os
from typing import Dict, List, Optional
import logging
from shared.database import get_db_manager

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EurostatCollectorFinal:
    """Final Eurostat collector using YAML configurations"""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir

        # Load configurations
        self.config = self.load_config()
        self.countries_config = self.load_countries_config()
        self.indicators_config = self.load_indicators_config()

        # Setup API
        self.base_url = self.config.get('api', {}).get('base_url',
                                                       'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'EurostatCollector/1.0'
        })

        # API retry settings from config
        api_cfg = self.config.get('api', {})
        self.timeout = api_cfg.get('timeout', 30)
        self.max_retries = api_cfg.get('max_retries', 3)
        self.delay_between_requests = api_cfg.get('delay_between_requests', 0.5)

        db_config_path = os.path.join(self.config_dir, "eurostat_config.yaml")
        self.db_manager = get_db_manager(db_config_path)
        mc = self.db_manager.config
        self.db_config = {
            'host': mc.get('host', 'localhost'),
            'port': int(mc.get('port', 5432)),
            'database': mc.get('database') or mc.get('name', 'economic_data'),
            'user': mc.get('user', 'postgres'),
            'password': mc.get('password', ''),
            'sslmode': mc.get('sslmode', 'prefer'),
        }

        # Eurostat to ISO mapping
        self.eurostat_to_iso = {
            'AT': 'AUT', 'BE': 'BEL', 'BG': 'BGR', 'CY': 'CYP', 'CZ': 'CZE',
            'DE': 'DEU', 'DK': 'DNK', 'EE': 'EST', 'EL': 'GRC', 'ES': 'ESP',
            'FI': 'FIN', 'FR': 'FRA', 'HR': 'HRV', 'HU': 'HUN', 'IE': 'IRL',
            'IT': 'ITA', 'LT': 'LTU', 'LU': 'LUX', 'LV': 'LVA', 'MT': 'MLT',
            'NL': 'NLD', 'PL': 'POL', 'PT': 'PRT', 'RO': 'ROU', 'SE': 'SWE',
            'SI': 'SVN', 'SK': 'SVK', 'UK': 'GBR', 'NO': 'NOR', 'CH': 'CHE',
            'TR': 'TUR', 'ME': 'MNE', 'MK': 'MKD', 'RS': 'SRB', 'AL': 'ALB',
            'BA': 'BIH', 'XK': 'XK', 'UA': 'UKR',
        }

        logger.info("Eurostat collector initialized")

    def load_config(self) -> Dict:
        """Load main configuration"""
        config_path = os.path.join(self.config_dir, "eurostat_config.yaml")
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            return {}

    def load_countries_config(self) -> Dict:
        """Load countries configuration"""
        config_path = os.path.join(self.config_dir, "countries.yaml")
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading countries config: {e}")
            return {'countries': [], 'years': {'start': 2018, 'end': 2023}}

    def load_indicators_config(self) -> Dict:
        """Load indicators configuration"""
        config_path = os.path.join(self.config_dir, "indicators.yaml")
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading indicators config: {e}")
            return {'indicators': {}}

    def get_countries(self) -> List[Dict]:
        """Get countries from configuration"""
        countries = []
        country_codes = self.countries_config.get('countries', [])

        # Get country names from database if available
        try:
            conn = self.get_db_connection()  # Use the helper method
            cursor = conn.cursor()

            for iso_code in country_codes:
                cursor.execute(
                    "SELECT country_code, name_en FROM countries WHERE country_code = %s",
                    (iso_code,)
                )
                result = cursor.fetchone()

                if result:
                    iso_code_db, name = result
                    # Find Eurostat code
                    eurostat_code = None
                    for euro_code, iso in self.eurostat_to_iso.items():
                        if iso == iso_code_db:
                            eurostat_code = euro_code
                            break

                    if eurostat_code:
                        countries.append({
                            'iso_code': iso_code_db,
                            'name': name,
                            'eurostat_code': eurostat_code
                        })

            cursor.close()
            conn.close()

        except Exception as e:
            logger.error(f"Database error getting countries: {e}")
            # Fallback to hardcoded mapping
            for iso_code in country_codes[:10]:  # Limit to 10 for fallback
                eurostat_code = None
                for euro_code, iso in self.eurostat_to_iso.items():
                    if iso == iso_code:
                        eurostat_code = euro_code
                        break

                if eurostat_code:
                    countries.append({
                        'iso_code': iso_code,
                        'name': iso_code,  # Use code as name fallback
                        'eurostat_code': eurostat_code
                    })

        return countries

    def get_years(self) -> List[int]:
        """Get years from configuration"""
        years_config = self.countries_config.get('years', {})
        start_year = years_config.get('start', 2018)
        end_year = years_config.get('end', 2023)

        return list(range(start_year, end_year + 1))

    def get_enabled_indicators(self) -> Dict:
        """Get enabled indicators from configuration"""
        indicators = self.indicators_config.get('indicators', {})
        enabled_indicators = {}

        for indicator_id, config in indicators.items():
            if config.get('enabled', True):  # Default to enabled if not specified
                enabled_indicators[indicator_id] = config

        return enabled_indicators

    def fetch_indicator_data(self, indicator_config: Dict,
                             eurostat_country: str, year: int) -> Optional[Dict]:
        """Fetch data for a specific indicator"""
        dataset = indicator_config['dataset']

        # Build parameters
        params = {
            'format': 'JSON',
            'geo': eurostat_country,
            'time': str(year)
        }

        # Add indicator-specific parameters
        if 'params' in indicator_config:
            params.update(indicator_config['params'])

        logger.debug(f"Fetching {dataset} for {eurostat_country} {year}")

        for attempt in range(self.max_retries):
            try:
                if attempt > 0:
                    time.sleep(min(2 ** attempt, 8))

                response = self.session.get(
                    f"{self.base_url}/{dataset}",
                    params=params,
                    timeout=self.timeout
                )

                if response.status_code == 200:
                    return response.json()

                logger.error(f"HTTP {response.status_code} for {dataset}")
            except Exception as e:
                logger.error(f"Error fetching {dataset}: {e}")

        return None

    def parse_response(self, data: Dict, indicator_config: Dict,
                       country_info: Dict, year: int) -> List[Dict]:
        """Parse API response into standardized records"""
        records = []

        if not data or 'value' not in data or not data['value']:
            return records

        values = data['value']

        # If we have values, create records
        for key, value in values.items():
            try:
                record = {
                    'country_code': country_info['iso_code'],
                    'country_name': country_info['name'],
                    'indicator_code': indicator_config['code'],
                    'indicator_name': indicator_config['name'],
                    'year': year,
                    'value': float(value),
                    'unit': indicator_config.get('unit', ''),
                    'frequency': indicator_config.get('frequency', 'annual'),
                    'source': 'Eurostat',
                    'source_dataset': indicator_config['dataset'],
                    'collected_at': datetime.now()
                }
                records.append(record)

            except (ValueError, TypeError) as e:
                logger.debug(f"Error parsing value {key}: {e}")
                continue

        return records

    def save_records(self, records: List[Dict]) -> int:
        """Save records to database"""
        if not records:
            return 0
        return self.db_manager.batch_upsert_economic_data(records)

    def clear_existing_data(self, indicator_code: Optional[str] = None) -> int:
        """Clear previous Eurostat data to keep deterministic runs."""
        return self.db_manager.clear_economic_data(source='Eurostat', indicator_code=indicator_code)

    def test_indicator(self, indicator_id: str) -> bool:
        """Test collection for a specific indicator"""
        indicators = self.get_enabled_indicators()

        if indicator_id not in indicators:
            logger.error(f"Indicator {indicator_id} not found or not enabled")
            return False

        indicator_config = indicators[indicator_id]

        # Test with Germany
        test_country = {
            'iso_code': 'DEU',
            'name': 'Germany',
            'eurostat_code': 'DE'
        }

        test_year = 2023

        logger.info(f"🧪 Testing {indicator_config['name']} for Germany {test_year}...")

        data = self.fetch_indicator_data(indicator_config, 'DE', test_year)

        if data:
            records = self.parse_response(data, indicator_config, test_country, test_year)

            if records:
                saved = self.save_records(records)

                if saved > 0:
                    logger.info(f"✅ Test successful! Saved {saved} record(s)")
                    logger.info(f"📊 Value: {records[0]['value']}")
                    return True
                else:
                    logger.error("❌ Test failed: Could not save records")
                    return False
            else:
                logger.error("❌ Test failed: No records parsed")
                return False
        else:
            logger.error("❌ Test failed: No data fetched")
            return False

    def collect_indicator(self, indicator_id: str) -> int:
        """Collect data for a specific indicator"""
        indicators = self.get_enabled_indicators()

        if indicator_id not in indicators:
            logger.error(f"Indicator {indicator_id} not found or not enabled")
            return 0

        indicator_config = indicators[indicator_id]
        countries = self.get_countries()
        years = self.get_years()

        logger.info(f"📈 Collecting: {indicator_config['name']}")
        logger.info(f"   Countries: {len(countries)}")
        logger.info(f"   Years: {len(years)} ({min(years)}-{max(years)})")

        total_saved = 0

        for country in countries:
            country_saved = 0

            for year in years:
                # Fetch data
                data = self.fetch_indicator_data(indicator_config, country['eurostat_code'], year)

                if data:
                    # Parse response
                    records = self.parse_response(data, indicator_config, country, year)

                    # Save to database
                    if records:
                        saved = self.save_records(records)
                        country_saved += saved
                        total_saved += saved

                # Rate limiting
                time.sleep(self.delay_between_requests)

            if country_saved > 0:
                logger.info(f"   ✅ {country['name']}: {country_saved} records")

        logger.info(f"   📊 Total for {indicator_id}: {total_saved} records")
        return total_saved

    def collect_all(self) -> Dict[str, int]:
        """Collect data for all enabled indicators"""
        indicators = self.get_enabled_indicators()

        logger.info("=" * 60)
        logger.info("🚀 EUROSTAT DATA COLLECTOR")
        logger.info("=" * 60)
        logger.info(f"📋 Enabled indicators: {len(indicators)}")

        results = {}

        for indicator_id in indicators.keys():
            logger.info(f"\n{'=' * 40}")
            total_saved = self.collect_indicator(indicator_id)
            results[indicator_id] = total_saved

        return results

    def show_summary(self):
        """Show database summary"""
        try:
            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                dbname=self.db_config['database'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                sslmode=self.db_config.get('sslmode', 'prefer'),
            )
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM economic_data")
            total = cursor.fetchone()[0]

            cursor.execute("""
                SELECT indicator_code, COUNT(*) as count
                FROM economic_data 
                GROUP BY indicator_code
                ORDER BY indicator_code
            """)
            indicators = cursor.fetchall()

            cursor.execute("""
                SELECT COUNT(DISTINCT country_code) as countries,
                       COUNT(DISTINCT year) as years,
                       MIN(year) as earliest,
                       MAX(year) as latest
                FROM economic_data
            """)
            stats = cursor.fetchone()

            cursor.close()
            conn.close()

            logger.info("\n" + "=" * 60)
            logger.info("📊 DATABASE SUMMARY")
            logger.info("=" * 60)
            logger.info(f"Total records: {total}")
            logger.info(f"Countries with data: {stats[0]}")
            logger.info(f"Years covered: {stats[1]} ({stats[2]} to {stats[3]})")

            logger.info("\n📋 Breakdown by indicator:")
            for indicator, count in indicators:
                logger.info(f"  • {indicator}: {count} records")

        except Exception as e:
            logger.error(f"Error getting database summary: {e}")

    def get_db_connection(self):
        """Get database connection with proper configuration"""
        try:
            # Ensure we have the right parameter names
            conn_params = {
                'host': self.db_config.get('host', 'localhost'),
                'port': self.db_config.get('port', 5432),
                'dbname': self.db_config.get('database', 'economic_data'),
                'user': self.db_config.get('user', 'postgres'),
                'password': self.db_config.get('password', ''),
                'sslmode': self.db_config.get('sslmode', 'prefer'),
            }
            return psycopg2.connect(**conn_params)
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise

def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Eurostat Data Collector using configuration files'
    )

    parser.add_argument(
        '--config-dir',
        default='config',
        help='Configuration directory (default: config)'
    )

    parser.add_argument(
        '--test',
        help='Test specific indicator (e.g., --test population)'
    )

    parser.add_argument(
        '--indicator',
        help='Collect specific indicator only'
    )

    parser.add_argument(
        '--list-indicators',
        action='store_true',
        help='List enabled indicators'
    )

    args = parser.parse_args()

    collector = EurostatCollectorFinal(config_dir=args.config_dir)

    if args.list_indicators:
        indicators = collector.get_enabled_indicators()
        print("\n📋 ENABLED INDICATORS:")
        print("=" * 60)
        for i, (indicator_id, config) in enumerate(indicators.items(), 1):
            print(f"{i}. {config['name']} ({indicator_id})")
            print(f"   Dataset: {config['dataset']}")
            print(f"   Unit: {config.get('unit', 'N/A')}")
            print(f"   Frequency: {config.get('frequency', 'N/A')}")
            print(f"   Category: {config.get('category', 'N/A')}")
        return 0

    elif args.test:
        success = collector.test_indicator(args.test)
        return 0 if success else 1

    elif args.indicator:
        total = collector.collect_indicator(args.indicator)
        collector.show_summary()
        return 0 if total > 0 else 1

    else:
        results = collector.collect_all()
        collector.show_summary()

        total_all = sum(results.values())
        print(f"\n✅ Collection complete. Total records: {total_all}")
        return 0



if __name__ == "__main__":
    sys.exit(main())