#!/usr/bin/env python3
"""
Eurostat Data Collector - Main Entry Point
"""

import os
import sys
import logging
import argparse
from datetime import datetime
from src.eurostat_collector import EurostatCollectorFinal


def setup_logging(log_level="INFO"):
    """Setup logging configuration"""
    os.makedirs('logs', exist_ok=True)

    # Create log file with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"logs/eurostat_collector_{timestamp}.log"

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

    return logging.getLogger(__name__)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description='Eurostat Data Collector - Fetch economic data from Eurostat API'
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
        '--list-indicators',
        action='store_true',
        help='List available indicators'
    )

    parser.add_argument(
        '--indicator',
        help='Collect specific indicator only'
    )

    parser.add_argument(
        '--no-clean-db',
        action='store_true',
        help='Do not clean existing Eurostat rows before collection'
    )

    parser.add_argument(
        '--log-level',
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )

    args = parser.parse_args()

    # Setup logging
    logger = setup_logging(args.log_level)

    logger.info("=" * 60)
    logger.info("🚀 EUROSTAT DATA COLLECTOR")
    logger.info("=" * 60)

    try:
        # Initialize collector
        collector = EurostatCollectorFinal(config_dir=args.config_dir)

        if args.list_indicators:
            indicators = collector.get_enabled_indicators()
            logger.info("📋 Available indicators:")
            for idx, (indicator_id, config) in enumerate(indicators.items(), 1):
                logger.info(f"  {idx}. {config['name']} ({indicator_id})")
                logger.info(f"     Dataset: {config.get('dataset', 'N/A')}")
                logger.info(f"     Frequency: {config.get('frequency', 'N/A')}")
                logger.info(f"     Category: {config.get('category', 'N/A')}")
                if 'params' in config:
                    logger.info(f"     Parameters: {config['params']}")
            return 0

        elif args.test:
            logger.info(f"🔧 Testing indicator: {args.test}")
            success = collector.test_indicator(args.test)

            if success:
                logger.info("✅ Test successful!")
            else:
                logger.error("❌ Test failed")
                return 1
            return 0

        elif args.indicator:
            logger.info(f"📊 Collecting specific indicator: {args.indicator}")
            if not args.no_clean_db:
                indicators = collector.get_enabled_indicators()
                if args.indicator not in indicators:
                    logger.error(f"Indicator '{args.indicator}' not found or not enabled")
                    return 1
                deleted = collector.clear_existing_data(
                    indicator_code=indicators[args.indicator]['code']
                )
                logger.info(f"🧹 Cleaned {deleted} existing Eurostat rows for indicator {args.indicator}")
            total = collector.collect_indicator(args.indicator)

            if total > 0:
                logger.info(f"✅ Collected {total} records for {args.indicator}")
            else:
                logger.error(f"❌ No records collected for {args.indicator}")
                return 1

            collector.show_summary()
            return 0

        else:
            # Full collection
            logger.info("🌍 Starting full data collection from Eurostat...")
            if not args.no_clean_db:
                deleted = collector.clear_existing_data()
                logger.info(f"🧹 Cleaned {deleted} existing Eurostat rows")
            results = collector.collect_all()

            # Summary
            total_all = sum(results.values())
            logger.info("=" * 60)
            logger.info(f"✅ COLLECTION COMPLETED")
            logger.info(f"📊 Total indicators: {len(results)}")
            logger.info(f"📊 Total records: {total_all}")

            for indicator_id, count in results.items():
                logger.info(f"  • {indicator_id}: {count} records")

            logger.info("=" * 60)

            return 0

    except KeyboardInterrupt:
        logger.info("⏹️  Collection interrupted by user")
        return 0
    except Exception as e:
        logger.error(f"❌ Error during collection: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())