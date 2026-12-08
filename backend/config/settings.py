"""Django settings for Nexşe.

All deployment-specific values come from environment variables (see
``.env.example`` at the repository root). Privacy-relevant defaults are strict:
no IP logging, no third-party services, no analytics.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, "1" if default else "0").lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in env(name, default).split(",") if x.strip()]


DEBUG = env_bool("NEXSE_DEBUG", False)
SECRET_KEY = env("NEXSE_SECRET_KEY", "dev-insecure-change-me" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("NEXSE_SECRET_KEY must be set when NEXSE_DEBUG is off")

ALLOWED_HOSTS = env_list("NEXSE_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("NEXSE_CSRF_TRUSTED_ORIGINS", "")

# --- Project-level configuration (single source of truth) -------------------
NEXSE = {
    # Shown in the UI and in PRIVACY.md. A legal data controller must be
    # named before public launch ([LEGAL_REVIEW_NEEDED]).
    "OPERATOR_NAME": env("NEXSE_OPERATOR_NAME", "Nexşe community project"),
    "CONTACT_EMAIL": env("NEXSE_CONTACT_EMAIL", "info@kurdolingo.com"),
    "REPOSITORY_URL": env("NEXSE_REPOSITORY_URL", "https://github.com/keyakser/nexse"),
    # One switch for the dataset licence. See docs/decisions/0004.
    "DATASET_LICENSE": env("NEXSE_DATASET_LICENSE", "CC-BY-SA-4.0"),
    "K_MIN_CONTRIBUTORS": int(env("NEXSE_K_MIN_CONTRIBUTORS", "3")),
    "REQUIRED_APPROVALS": int(env("NEXSE_REQUIRED_APPROVALS", "2")),
    "FOCUS_REGIONS_FILE": env("NEXSE_FOCUS_REGIONS_FILE", str(REPO_DIR / "config" / "focus_regions.yaml")),
    "GAZETTEER_SOURCES_FILE": env(
        "NEXSE_GAZETTEER_SOURCES_FILE",
        str(REPO_DIR / "config" / "gazetteer_sources.yaml"),
    ),
    "GAZETTEER_CACHE_DIR": env("NEXSE_GAZETTEER_CACHE_DIR", str(REPO_DIR / "data" / "gazetteer-cache")),
    # Self-hosted aggregate counters only, and off by default.
    # Project-wide totals on the home page. Shown only once the project has at
    # least AGGREGATE_MIN_CONTRIBUTORS approved contributors (see ADR 0008).
    "AGGREGATE_COUNTERS_ENABLED": env_bool("NEXSE_AGGREGATE_COUNTERS", True),
    "AGGREGATE_MIN_CONTRIBUTORS": int(env("NEXSE_AGGREGATE_MIN_CONTRIBUTORS", "30")),
    # Daily cap on votes per member (abuse limit).
    "MEMBER_DAILY_VOTES": int(env("NEXSE_MEMBER_DAILY_VOTES", "300")),
    # Optional map layer: the Kurdistan Region as the union of these provinces.
    "KRI_PROVINCES": env_list("NEXSE_KRI_PROVINCES", "iq.dohuk,iq.erbil,iq.al-sulaimaniyah"),
    # Optional self-hosted MapLibre style (e.g. PMTiles basemap). Empty: no basemap.
    "BASEMAP_STYLE_URL": env("NEXSE_BASEMAP_STYLE_URL", ""),
}

# UI languages. Order = language switcher order.
LANGUAGES = [
    ("kmr", "Kurmancî"),
    ("tr", "Türkçe"),
    ("en", "English"),
    ("ckb", "Soranî"),
    ("zza", "Zazaki"),
    ("ar", "العربية"),
    ("fa", "فارسی"),
]
LANGUAGES_BIDI = ["ckb", "ar", "fa"]
LANGUAGE_CODE = "en"
USE_I18N = True
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_TZ = True

INSTALLED_APPS = [
    # First, so its admin/base_site.html and admin/index.html (theme, dashboard) win.
    "nexse.core",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "django.contrib.postgres",
    "rest_framework",
    "nexse.gazetteer",
    "nexse.prompts",
    "nexse.contributions",
    "nexse.validation",
    "nexse.releases",
    "nexse.members",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "nexse.core.middleware.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env("POSTGRES_DB", "nexse"),
        "USER": env("POSTGRES_USER", "nexse"),
        "PASSWORD": env("POSTGRES_PASSWORD", "nexse"),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if env("GDAL_LIBRARY_PATH"):
    GDAL_LIBRARY_PATH = env("GDAL_LIBRARY_PATH")
if env("GEOS_LIBRARY_PATH"):
    GEOS_LIBRARY_PATH = env("GEOS_LIBRARY_PATH")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

STATIC_URL = "/static/"
MEDIA_URL = "/media/"
STATIC_ROOT = Path(env("NEXSE_STATIC_ROOT", str(REPO_DIR / "data" / "static")))
MEDIA_ROOT = Path(env("NEXSE_MEDIA_ROOT", str(REPO_DIR / "data" / "media")))

# --- Security ---------------------------------------------------------------
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
# "same-origin": nothing is sent to other sites. ("no-referrer" makes browsers send
# "Origin: null" on same-site form posts, which breaks CSRF checks.)
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
# Strict CSP: everything self-hosted, no inline scripts, no external origins.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; "
    "connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; "
    "base-uri 'self'; form-action 'self'"
)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# --- Background jobs ---------------------------------------------------------
CELERY_BROKER_URL = env("REDIS_URL", "redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)

# --- Logging: never log IP addresses or request bodies -----------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"no_ip": {"()": "nexse.core.logging.DropClientAddressFilter"}},
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "plain",
            "filters": ["no_ip"],
        }
    },
    "root": {"handlers": ["console"], "level": env("NEXSE_LOG_LEVEL", "INFO")},
    "loggers": {
        # django.request includes the request object; keep only the message.
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        "django.server": {"handlers": [], "level": "CRITICAL", "propagate": False},
        # GEOS prints a notice for every invalid source polygon it repairs.
        "django.contrib.gis": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}

# --- Cache (rate limiting) ----------------------------------------------------
CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": CELERY_BROKER_URL}
        if env("REDIS_URL")
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}

# --- Email: only used to send a withdrawal link once (address never stored) ---
EMAIL_BACKEND = env(
    "NEXSE_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env("NEXSE_EMAIL_HOST", "")
EMAIL_PORT = int(env("NEXSE_EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("NEXSE_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = env("NEXSE_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = env_bool("NEXSE_EMAIL_TLS", True)
DEFAULT_FROM_EMAIL = env("NEXSE_EMAIL_FROM", NEXSE["CONTACT_EMAIL"])
EMAIL_ENABLED = bool(EMAIL_HOST) or DEBUG

# --- Audio storage: local filesystem (default) or S3-compatible -------------
# For S3 (MinIO, Garage, an EU provider): pip install "django-storages[s3]" and
# set NEXSE_STORAGE=s3 plus the NEXSE_S3_* variables. Data must stay in the EU
# for the hosted instance (docs/decisions/0002).
AUDIO_ROOT = Path(env("NEXSE_AUDIO_ROOT", str(REPO_DIR / "data" / "audio")))
UPLOAD_TMP_DIR = Path(env("NEXSE_UPLOAD_TMP_DIR", str(REPO_DIR / "data" / "uploads")))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "audio": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(AUDIO_ROOT)},
    },
}
if env("NEXSE_STORAGE") == "s3":
    STORAGES["audio"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("NEXSE_S3_BUCKET"),
            "endpoint_url": env("NEXSE_S3_ENDPOINT"),
            "region_name": env("NEXSE_S3_REGION", "eu-central-1"),
            "access_key": env("NEXSE_S3_ACCESS_KEY"),
            "secret_key": env("NEXSE_S3_SECRET_KEY"),
            "default_acl": None,
            "querystring_auth": True,
        },
    }

AUDIO = {
    "MAX_UPLOAD_BYTES": 25 * 1024 * 1024,
    "CHUNK_BYTES": 1024 * 1024,
    "FREE_SPEECH_MIN_MS": 30_000,
    "FREE_SPEECH_MAX_MS": 180_000,
    "UPLOAD_KEY_DAYS": 14,
}

LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/validate/"
LOGOUT_REDIRECT_URL = "/accounts/login/"
