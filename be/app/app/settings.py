import os
from pathlib import Path

# --- CRITICAL FIX 1: BASE_DIR CORRECTION ---
# Since this file is located at be/app/app/settings.py, we need to go up three levels 
# to reach the true project root (the directory containing 'be' and 'ui').
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent 
# Note: The path in the context file was only two levels up; I'm adding an extra .parent 
# based on the assumption that 'be' is one folder level up from the root the Dockerfile is copied to.
# Let's stick to the previous conversation's two-up path based on the Dockerfile context:
# Dockerfile WORKDIR is /usr/src/app. We copy 'be/app' to './app'.
# settings.py is in 'app/app'.
# Path(__file__).resolve().parent.parent.parent points to /usr/src/app. This is correct.
# Reverting to the logic from the previously generated file:
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-kga_6nq%^l1h13&eu13)jg!1*1lxn3=8gbkgc%)tgd!!27s!!5'

# --- CRITICAL FIX 2: Production Settings ---
# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True # Must be False for production!

# Convex mixture weight for smoothing the empirical party x climate-concern
# distribution toward independent uniform sampling.
PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT = float(
    os.environ.get("PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT", "0.05")
)

# REQUIRED for App Runner and Docker deployments
ALLOWED_HOSTS = ['*'] # Allows all hosts (necessary in dynamic container environments)

CORS_ALLOW_ALL_ORIGINS = True


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'rest_framework',
    'django_celery_results',
    "survey",
    "survey_stats",
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# --- CRITICAL FIX 4: Correct ROOT_URLCONF and WSGI Path ---
ROOT_URLCONF = 'app.urls' 
WSGI_APPLICATION = 'app.wsgi.application'


TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # --- CRITICAL FIX 5: Templates DIRS for React's index.html ---
        'DIRS': [os.path.join(BASE_DIR, 'client_build_temp')], 
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug', # Added debug context processor
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]


# Database
if os.environ.get('DB_HOST'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'postgres'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'),
            'HOST': os.environ.get('DB_HOST', 'db'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# --- CRITICAL FIX 6: STATIC FILES CONFIGURATION (For React) ---

# The URL prefix for static files.
STATIC_URL = 'static/'

# 1. The location where Django's 'collectstatic' command will dump ALL static files.
# This folder will be served by Nginx in production.
STATIC_ROOT = "./static"

# 2. ADDITIONAL directories where Django looks for static files *before* collecting them.
# This points to the static files inside the React build output.
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'client_build_temp', 'static'),
]

# 3. Use WhiteNoise's storage backend for compression and caching
# STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Celery Configuration
CELERY_BROKER_URL = "redis://redis:6379/0"
CELERY_RESULT_BACKEND = "django-db"
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_SERIALIZER = 'json'

# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}
