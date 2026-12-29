from .base import *

# En dev : tout est permissif
DEBUG = True
ALLOWED_HOSTS = ['*']

# SQLite en dev — zéro config
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': config('SQLITE_PATH', default=BASE_DIR / 'db.sqlite3'),
        # Réserve l'écriture dès le début d'une transaction : les écritures simultanées attendent
        # leur tour, au lieu d'échouer avec « database is locked ».
        'OPTIONS': {'transaction_mode': 'IMMEDIATE'},
    }
}

# CORS ouvert en dev (le frontend tourne sur un autre port)
CORS_ALLOW_ALL_ORIGINS = True

# Ajouter la browsable API en dev
REST_FRAMEWORK['DEFAULT_RENDERER_CLASSES'] = [
    'rest_framework.renderers.JSONRenderer',
    'rest_framework.renderers.BrowsableAPIRenderer',
]

# Les emails s'affichent dans la console
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Les tâches Celery s'exécutent tout de suite, sans Redis ni worker
CELERY_TASK_ALWAYS_EAGER = True
