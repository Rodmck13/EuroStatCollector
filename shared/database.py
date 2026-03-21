"""
Shared database utilities for all collectors
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import SimpleConnectionPool
from contextlib import contextmanager
import yaml
import os
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Manages database connections and operations"""

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance

    def __init__(self, config_path: str = None):
        # Only initialize once
        if not hasattr(self, 'initialized'):
            self.config = self.load_config(config_path)
            self.pool = None
            self.initialized = True

    def load_config(self, config_path: str = None) -> Dict:
        """Load database configuration (YAML + DB_* env overrides)."""
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    raw = yaml.safe_load(f) or {}
                db_config = dict(raw.get('database') or {})
                if 'database' not in db_config and 'name' in db_config:
                    db_config['database'] = db_config['name']
                if 'name' not in db_config and 'database' in db_config:
                    db_config['name'] = db_config['database']
                db_config.setdefault('host', 'localhost')
                db_config.setdefault('port', 5432)
                db_config.setdefault('database', 'economic_data')
                db_config.setdefault('name', db_config['database'])
                db_config.setdefault('user', 'postgres')
                db_config.setdefault('password', '')
                return self._apply_env_overrides(db_config)
            except UnicodeDecodeError:
                try:
                    with open(config_path, 'r', encoding='latin-1') as f:
                        raw = yaml.safe_load(f) or {}
                    db_config = dict(raw.get('database') or {})
                    return self._apply_env_overrides(db_config)
                except Exception as e:
                    logger.warning(f"Failed to load config with latin-1: {e}")
            except Exception as e:
                logger.warning(f"Failed to load database config: {e}")

        logger.info("Using environment/default database configuration")
        cfg = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', '5432')),
            'database': os.getenv('DB_NAME', 'economic_data'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', ''),
            'min_connections': int(os.getenv('DB_MIN_CONN', '1')),
            'max_connections': int(os.getenv('DB_MAX_CONN', '5')),
        }
        cfg['name'] = cfg['database']
        return self._apply_env_overrides(cfg)

    def _apply_env_overrides(self, db_config: Dict) -> Dict:
        """Override with DB_* (GitHub Actions / Render)."""
        if os.getenv('DB_HOST'):
            db_config['host'] = os.getenv('DB_HOST')
        if os.getenv('DB_PORT'):
            db_config['port'] = int(os.getenv('DB_PORT', '5432'))
        if os.getenv('DB_NAME'):
            db_config['database'] = os.getenv('DB_NAME')
            db_config['name'] = db_config['database']
        if os.getenv('DB_USER'):
            db_config['user'] = os.getenv('DB_USER')
        if os.getenv('DB_PASSWORD') is not None:
            db_config['password'] = os.getenv('DB_PASSWORD', '')
        if os.getenv('DB_SSLMODE'):
            db_config['sslmode'] = os.getenv('DB_SSLMODE')
        if os.getenv('DB_MIN_CONN'):
            db_config['min_connections'] = int(os.getenv('DB_MIN_CONN', '1'))
        if os.getenv('DB_MAX_CONN'):
            db_config['max_connections'] = int(os.getenv('DB_MAX_CONN', '5'))
        if 'sslmode' not in db_config:
            db_config['sslmode'] = 'prefer'
        return db_config

    def _resolve_sslmode(self) -> str:
        allowed = (
            'disable', 'allow', 'prefer', 'require', 'verify-ca', 'verify-full',
        )
        mode = self.config.get('sslmode') or os.getenv('DB_SSLMODE') or 'prefer'
        if isinstance(mode, str) and mode.lower() in allowed:
            return mode.lower()
        return 'prefer'

    def get_connection_string(self) -> str:
        """Get connection string from configuration"""
        dbn = self.config.get('database') or self.config.get('name', 'economic_data')
        sslmode = self._resolve_sslmode()
        return f"""
            host={self.config['host']}
            port={self.config['port']}
            dbname={dbn}
            user={self.config['user']}
            password={self.config['password']}
            sslmode={sslmode}
        """.strip()

    def get_connection_pool(self):
        """Get or create connection pool"""
        if self.pool is None:
            min_conn = self.config.get('min_connections', 1)
            max_conn = self.config.get('max_connections', 10)

            try:
                self.pool = SimpleConnectionPool(
                    minconn=min_conn,
                    maxconn=max_conn,
                    dsn=self.get_connection_string()
                )
                logger.info("Database connection pool created")
            except Exception as e:
                logger.error(f"Failed to create connection pool: {e}")
                raise

        return self.pool

    @contextmanager
    def get_connection(self):
        """Get a database connection from pool (context manager)"""
        pool = self.get_connection_pool()
        conn = None

        try:
            conn = pool.getconn()
            yield conn
        finally:
            if conn:
                pool.putconn(conn)

    @contextmanager
    def get_cursor(self, dict_cursor: bool = False):
        """Get a database cursor (context manager)"""
        with self.get_connection() as conn:
            cursor_class = RealDictCursor if dict_cursor else None
            cursor = conn.cursor(cursor_factory=cursor_class)

            try:
                yield cursor
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                cursor.close()

    def upsert_economic_data(self, record: Dict) -> bool:
        """
        Insert or update economic data record in standardized format
        """
        query = """
        INSERT INTO economic_data 
        (country_code, country_name, indicator_code, indicator_name,
         year, value, unit, frequency, source, source_dataset, collected_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (country_code, indicator_code, year, source, source_dataset) 
        DO UPDATE SET
            value = EXCLUDED.value,
            unit = EXCLUDED.unit,
            last_updated = CURRENT_TIMESTAMP,
            collected_at = EXCLUDED.collected_at
        RETURNING id;
        """

        try:
            with self.get_cursor() as cursor:
                cursor.execute(query, (
                    record['country_code'],
                    record['country_name'],
                    record['indicator_code'],
                    record['indicator_name'],
                    record['year'],
                    record['value'],
                    record.get('unit', ''),
                    record.get('frequency', 'annual'),
                    record['source'],
                    record.get('source_dataset', ''),
                    record.get('collected_at', datetime.now())
                ))
                result = cursor.fetchone()
                return bool(result)
        except Exception as e:
            logger.error(f"Failed to upsert economic data: {e}")
            logger.error(f"Record: {record}")
            return False

    def batch_upsert_economic_data(self, records: List[Dict]) -> int:
        """Insert or update multiple records efficiently"""
        success_count = 0

        for record in records:
            if self.upsert_economic_data(record):
                success_count += 1

        return success_count

    def clear_economic_data(self, source: str, indicator_code: Optional[str] = None) -> int:
        """Delete existing data for a source (optionally one indicator)."""
        if indicator_code:
            query = "DELETE FROM economic_data WHERE source = %s AND indicator_code = %s"
            params = (source, indicator_code)
        else:
            query = "DELETE FROM economic_data WHERE source = %s"
            params = (source,)

        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            deleted = cursor.rowcount

        return deleted

    def get_country_name(self, country_code: str) -> Optional[str]:
        """Get country name by code"""
        query = """
        SELECT name_en FROM countries WHERE country_code = %s;
        """

        try:
            with self.get_cursor() as cursor:
                cursor.execute(query, (country_code,))
                result = cursor.fetchone()
                return result[0] if result else None
        except Exception:
            return None

    def execute_query(self, query: str, params: tuple = None,
                     dict_cursor: bool = False) -> List:
        """Execute a query and return results"""
        with self.get_cursor(dict_cursor) as cursor:
            cursor.execute(query, params)
            if cursor.description:  # Has results
                return cursor.fetchall()
            return []

    def check_connection(self) -> bool:
        """Check if database connection works"""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False


# Global instance
_db_manager = None

def get_db_manager(config_path: str = None) -> DatabaseManager:
    """Get or create database manager instance"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(config_path)
    return _db_manager