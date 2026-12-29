from .base import *

DEBUG = False

# Postgres en prod — performant, fiable
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST'),
        'PORT': config('DB_PORT', default='5432'),
    }
}

# CORS restrictif en prod
CORS_ALLOWED_ORIGINS = config('CORS_ORIGINS', cast=Csv())

# Sécurité HTTPS. Le proxy (nginx, Traefik...) gère le certificat et doit toujours définir
# lui-même X-Forwarded-Proto. Sans cette ligne, la redirection vers HTTPS bouclerait sans fin.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000         # 1 an
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Pas de browsable API en prod
REST_FRAMEWORK['DEFAULT_RENDERER_CLASSES'] = [
    'rest_framework.renderers.JSONRenderer',
]

# Emails (invitations) envoyés par SMTP
FRONTEND_URL = config('FRONTEND_URL').rstrip('/')
EMAIL_HOST = config('EMAIL_HOST')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL')

# Celery
CELERY_BROKER_URL = config('CELERY_BROKER_URL')

# Cache partagé entre les processus : sans lui, chacun compterait ses propres requêtes
# et les limites du throttling seraient multipliées
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': config('CACHE_URL'),
    }
}
# Nombre de proxys devant l'application, pour retrouver la vraie adresse IP du client
REST_FRAMEWORK['NUM_PROXIES'] = config('NUM_PROXIES', default=1, cast=int)
