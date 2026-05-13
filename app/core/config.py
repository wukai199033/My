from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="Youzan Lite Backend", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    app_cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000", alias="APP_CORS_ORIGINS")
    export_client_api_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("EXPORT_CLIENT_API_BASE_URL", "API_BASE_URL"),
    )
    export_client_template_dir: str = Field(default="frontend/storefront", alias="EXPORT_CLIENT_TEMPLATE_DIR")
    database_url: str = Field(alias="DATABASE_URL")
    redis_url: str = Field(alias="REDIS_URL")
    jwt_secret_key: str = Field(alias="JWT_SECRET_KEY")
    jwt_refresh_secret_key: str = Field(alias="JWT_REFRESH_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_minutes: int = Field(default=10080, alias="REFRESH_TOKEN_EXPIRE_MINUTES")
    security_password_expire_days: int = Field(default=90, alias="SECURITY_PASSWORD_EXPIRE_DAYS")
    default_admin_enabled: bool = Field(default=True, alias="DEFAULT_ADMIN_ENABLED")
    default_admin_username: str = Field(default="admin", alias="DEFAULT_ADMIN_USERNAME")
    default_admin_email: str = Field(default="admin@example.com", alias="DEFAULT_ADMIN_EMAIL")
    default_admin_password: str = Field(default="Admin@123456", alias="DEFAULT_ADMIN_PASSWORD")
    minio_endpoint: str = Field(alias="MINIO_ENDPOINT")
    minio_public_endpoint: str | None = Field(default=None, alias="MINIO_PUBLIC_ENDPOINT")
    minio_bucket: str = Field(alias="MINIO_BUCKET")
    minio_access_key: str = Field(alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(alias="MINIO_SECRET_KEY")
    minio_region: str = Field(default="us-east-1", alias="MINIO_REGION")
    minio_secure: bool = Field(default=False, alias="MINIO_SECURE")
    object_storage_driver: str = Field(default="filesystem", alias="OBJECT_STORAGE_DRIVER")
    object_storage_presign_expire_seconds: int = Field(default=900, alias="OBJECT_STORAGE_PRESIGN_EXPIRE_SECONDS")
    wechat_pay_mch_id: str = Field(alias="WECHAT_PAY_MCH_ID")
    wechat_pay_app_id: str | None = Field(default=None, alias="WECHAT_PAY_APP_ID")
    wechat_pay_api_key: str = Field(alias="WECHAT_PAY_API_KEY")
    wechat_pay_private_key: str | None = Field(default=None, alias="WECHAT_PAY_PRIVATE_KEY")
    wechat_pay_private_key_path: str | None = Field(default=None, alias="WECHAT_PAY_PRIVATE_KEY_PATH")
    wechat_pay_platform_public_key: str | None = Field(default=None, alias="WECHAT_PAY_PLATFORM_PUBLIC_KEY")
    wechat_pay_platform_public_key_path: str | None = Field(default=None, alias="WECHAT_PAY_PLATFORM_PUBLIC_KEY_PATH")
    wechat_pay_merchant_serial_no: str | None = Field(default=None, alias="WECHAT_PAY_MERCHANT_SERIAL_NO")
    wechat_pay_platform_serial_no: str | None = Field(default=None, alias="WECHAT_PAY_PLATFORM_SERIAL_NO")
    wechat_pay_api_v3_key: str | None = Field(default=None, alias="WECHAT_PAY_API_V3_KEY")
    wechat_pay_gateway_base_url: str = Field(default="https://api.mch.weixin.qq.com", alias="WECHAT_PAY_GATEWAY_BASE_URL")
    wechat_pay_callback_url: str = Field(alias="WECHAT_PAY_CALLBACK_URL")
    alipay_app_id: str = Field(alias="ALIPAY_APP_ID")
    alipay_private_key: str | None = Field(default=None, alias="ALIPAY_PRIVATE_KEY")
    alipay_private_key_path: str | None = Field(default=None, alias="ALIPAY_PRIVATE_KEY_PATH")
    alipay_public_key: str | None = Field(default=None, alias="ALIPAY_PUBLIC_KEY")
    alipay_public_key_path: str | None = Field(default=None, alias="ALIPAY_PUBLIC_KEY_PATH")
    alipay_gateway_url: str = Field(default="https://openapi.alipay.com/gateway.do", alias="ALIPAY_GATEWAY_URL")
    alipay_sign_type: str = Field(default="RSA2", alias="ALIPAY_SIGN_TYPE")
    alipay_callback_url: str = Field(alias="ALIPAY_CALLBACK_URL")
    payment_dynamic_config_enabled: bool = Field(default=False, alias="PAYMENT_DYNAMIC_CONFIG_ENABLED")
    payment_secret_key: str | None = Field(default=None, alias="PAYMENT_SECRET_KEY")
    payment_asset_storage_root: str = Field(default=".storage/payment-secrets", alias="PAYMENT_ASSET_STORAGE_ROOT")
    public_asset_storage_root: str = Field(default=".storage/uploads", alias="PUBLIC_ASSET_STORAGE_ROOT")
    payment_request_timeout_seconds: int = Field(default=15, alias="PAYMENT_REQUEST_TIMEOUT_SECONDS")
    payment_http_max_connections: int = Field(default=50, alias="PAYMENT_HTTP_MAX_CONNECTIONS")
    payment_http_max_keepalive_connections: int = Field(default=20, alias="PAYMENT_HTTP_MAX_KEEPALIVE_CONNECTIONS")
    payment_callback_tolerance_seconds: int = Field(default=300, alias="PAYMENT_CALLBACK_TOLERANCE_SECONDS")
    payment_callback_replay_ttl_seconds: int = Field(default=600, alias="PAYMENT_CALLBACK_REPLAY_TTL_SECONDS")
    refund_retry_max_attempts: int = Field(default=3, alias="REFUND_RETRY_MAX_ATTEMPTS")
    refund_retry_backoff_seconds: int = Field(default=300, alias="REFUND_RETRY_BACKOFF_SECONDS")
    logistics_tracking_provider: str = Field(default="mock", alias="LOGISTICS_TRACKING_PROVIDER")
    logistics_tracking_endpoint: str = Field(
        default="https://api.kdniao.com/Ebusiness/EbusinessOrderHandle.aspx",
        alias="LOGISTICS_TRACKING_ENDPOINT",
    )
    logistics_tracking_ebusiness_id: str | None = Field(default=None, alias="LOGISTICS_TRACKING_EBUSINESS_ID")
    logistics_tracking_api_key: str | None = Field(default=None, alias="LOGISTICS_TRACKING_API_KEY")
    logistics_tracking_callback_secret: str | None = Field(default=None, alias="LOGISTICS_TRACKING_CALLBACK_SECRET")
    logistics_tracking_request_timeout_seconds: int = Field(default=10, alias="LOGISTICS_TRACKING_REQUEST_TIMEOUT_SECONDS")
    logistics_tracking_callback_replay_ttl_seconds: int = Field(default=600, alias="LOGISTICS_TRACKING_CALLBACK_REPLAY_TTL_SECONDS")
    celery_timezone: str = Field(default="UTC", alias="CELERY_TIMEZONE")
    celery_worker_concurrency: int = Field(default=4, alias="CELERY_WORKER_CONCURRENCY")
    celery_worker_prefetch_multiplier: int = Field(default=1, alias="CELERY_WORKER_PREFETCH_MULTIPLIER")
    celery_worker_max_tasks_per_child: int = Field(default=200, alias="CELERY_WORKER_MAX_TASKS_PER_CHILD")
    celery_task_acks_late: bool = Field(default=True, alias="CELERY_TASK_ACKS_LATE")
    celery_default_queue: str = Field(default="celery", alias="CELERY_DEFAULT_QUEUE")
    celery_refund_queue: str = Field(default="after_sales_refund", alias="CELERY_REFUND_QUEUE")
    celery_finalize_queue: str = Field(default="after_sales_finalize", alias="CELERY_FINALIZE_QUEUE")
    celery_finalize_side_effects_queue: str = Field(default="after_sales_finalize_side_effects", alias="CELERY_FINALIZE_SIDE_EFFECTS_QUEUE")
    asset_audit_default_hot_threshold: int = Field(default=3, alias="ASSET_AUDIT_DEFAULT_HOT_THRESHOLD")
    asset_audit_digest_max_issues: int = Field(default=10, alias="ASSET_AUDIT_DIGEST_MAX_ISSUES")
    asset_audit_notify_severity: str = Field(default="warning", alias="ASSET_AUDIT_NOTIFY_SEVERITY")
    asset_audit_daily_recipients: str = Field(default="ops@example.com,dev@example.com", alias="ASSET_AUDIT_DAILY_RECIPIENTS")
    asset_audit_webhook_enabled: bool = Field(default=False, alias="ASSET_AUDIT_WEBHOOK_ENABLED")
    asset_audit_webhook_url: str | None = Field(default=None, alias="ASSET_AUDIT_WEBHOOK_URL")
    asset_audit_webhook_timeout_seconds: int = Field(default=10, alias="ASSET_AUDIT_WEBHOOK_TIMEOUT_SECONDS")
    asset_audit_webhook_auth_header: str = Field(default="Authorization", alias="ASSET_AUDIT_WEBHOOK_AUTH_HEADER")
    asset_audit_webhook_auth_token: str | None = Field(default=None, alias="ASSET_AUDIT_WEBHOOK_AUTH_TOKEN")
    asset_audit_webhook_max_retries: int = Field(default=2, alias="ASSET_AUDIT_WEBHOOK_MAX_RETRIES")
    asset_audit_webhook_backoff_seconds: int = Field(default=2, alias="ASSET_AUDIT_WEBHOOK_BACKOFF_SECONDS")
    asset_audit_delivery_log_prefix: str = Field(default="_ops/asset-audit-deliveries", alias="ASSET_AUDIT_DELIVERY_LOG_PREFIX")
    asset_audit_daily_report_hour: int = Field(default=9, alias="ASSET_AUDIT_DAILY_REPORT_HOUR")
    asset_audit_daily_report_minute: int = Field(default=0, alias="ASSET_AUDIT_DAILY_REPORT_MINUTE")

    @property
    def cors_origins(self) -> list[str]:
        if self.app_cors_origins == "*":
            return ["*"]
        return [item.strip() for item in self.app_cors_origins.split(",") if item.strip()]

    @property
    def asset_audit_recipients(self) -> list[str]:
        return [item.strip() for item in self.asset_audit_daily_recipients.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
