"""Développement avec docker compose : comme en local, mais avec PostgreSQL, Redis et Celery."""

from .development import *

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME', default='ticketflow'),
        'USER': config('DB_USER', default='ticketflow'),
        'PASSWORD': config('DB_PASSWORD', default='ticketflow'),
        'HOST': config('DB_HOST', default='localhost'),
        'PORT': config('DB_PORT', default='5432'),
    }
}

CELERY_TASK_ALWAYS_EAGER = False
