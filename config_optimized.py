"""Optimized configuration settings."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class CacheConfig:
    """Cache configuration."""
    enabled: bool = True
    user_ttl: int = 600  # 10 minutes
    invite_ttl: int = 300  # 5 minutes
    admin_ttl: int = 3600  # 1 hour
    profile_ttl: int = 1800  # 30 minutes
    max_size: int = 1000


@dataclass
class RateLimitConfig:
    """Rate limit configuration."""
    enabled: bool = True
    api_max_requests: int = 100
    api_window_seconds: int = 60
    invite_creation_max: int = 10
    invite_creation_window: int = 3600
    accept_max: int = 30
    accept_window: int = 60
    db_max: int = 1000
    db_window: int = 60
    admin_max: int = 20
    admin_window: int = 60


@dataclass
class LoggingConfig:
    """Logging configuration."""
    level: str = "INFO"
    json_format: bool = True
    file_path: Optional[str] = None
    max_file_size: int = 10 * 1024 * 1024  # 10 MB
    backup_count: int = 5


@dataclass
class MonitoringConfig:
    """Monitoring configuration."""
    enabled: bool = True
    health_check_interval: int = 60  # seconds
    metrics_collection_interval: int = 30  # seconds
    slow_request_threshold: float = 1.0  # seconds


@dataclass
class DatabaseConfig:
    """Database configuration."""
    cleanup_enabled: bool = True
    cleanup_interval_hours: int = 24
    retention_days_invites: int = 90
    retention_days_logs: int = 180
    retention_days_activity: int = 365
    optimize_interval_hours: int = 168  # 1 week


@dataclass
class OptimizedConfig:
    """Complete optimized configuration."""
    cache: CacheConfig = CacheConfig()
    rate_limit: RateLimitConfig = RateLimitConfig()
    logging: LoggingConfig = LoggingConfig()
    monitoring: MonitoringConfig = MonitoringConfig()
    database: DatabaseConfig = DatabaseConfig()

    @classmethod
    def from_env(cls):
        """Load configuration from environment variables."""
        import os

        cache = CacheConfig(
            enabled=os.getenv('CACHE_ENABLED', 'true').lower() == 'true',
            user_ttl=int(os.getenv('CACHE_USER_TTL', '600')),
            invite_ttl=int(os.getenv('CACHE_INVITE_TTL', '300')),
            admin_ttl=int(os.getenv('CACHE_ADMIN_TTL', '3600')),
            profile_ttl=int(os.getenv('CACHE_PROFILE_TTL', '1800')),
            max_size=int(os.getenv('CACHE_MAX_SIZE', '1000'))
        )

        rate_limit = RateLimitConfig(
            enabled=os.getenv('RATE_LIMIT_ENABLED', 'true').lower() == 'true',
            api_max_requests=int(os.getenv('API_RATE_LIMIT', '100')),
            api_window_seconds=int(os.getenv('API_RATE_WINDOW', '60')),
            invite_creation_max=int(os.getenv('INVITE_RATE_LIMIT', '10')),
            invite_creation_window=int(os.getenv('INVITE_RATE_WINDOW', '3600')),
            accept_max=int(os.getenv('ACCEPT_RATE_LIMIT', '30')),
            accept_window=int(os.getenv('ACCEPT_RATE_WINDOW', '60')),
            db_max=int(os.getenv('DB_RATE_LIMIT', '1000')),
            db_window=int(os.getenv('DB_RATE_WINDOW', '60')),
            admin_max=int(os.getenv('ADMIN_RATE_LIMIT', '20')),
            admin_window=int(os.getenv('ADMIN_RATE_WINDOW', '60'))
        )

        logging = LoggingConfig(
            level=os.getenv('LOG_LEVEL', 'INFO'),
            json_format=os.getenv('LOG_JSON', 'true').lower() == 'true',
            file_path=os.getenv('LOG_FILE'),
            max_file_size=int(os.getenv('LOG_MAX_SIZE', str(10 * 1024 * 1024))),
            backup_count=int(os.getenv('LOG_BACKUP_COUNT', '5'))
        )

        monitoring = MonitoringConfig(
            enabled=os.getenv('MONITORING_ENABLED', 'true').lower() == 'true',
            health_check_interval=int(os.getenv('HEALTH_CHECK_INTERVAL', '60')),
            metrics_collection_interval=int(os.getenv('METRICS_INTERVAL', '30')),
            slow_request_threshold=float(os.getenv('SLOW_REQUEST_THRESHOLD', '1.0'))
        )

        database = DatabaseConfig(
            cleanup_enabled=os.getenv('DB_CLEANUP_ENABLED', 'true').lower() == 'true',
            cleanup_interval_hours=int(os.getenv('DB_CLEANUP_INTERVAL', '24')),
            retention_days_invites=int(os.getenv('DB_RETENTION_INVITES', '90')),
            retention_days_logs=int(os.getenv('DB_RETENTION_LOGS', '180')),
            retention_days_activity=int(os.getenv('DB_RETENTION_ACTIVITY', '365')),
            optimize_interval_hours=int(os.getenv('DB_OPTIMIZE_INTERVAL', '168'))
        )

        return cls(cache, rate_limit, logging, monitoring, database)
