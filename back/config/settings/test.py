from .docker import DATABASES as DOCKER_DATABASES
from .development import *

# Hachage rapide : le hachage normal, volontairement lent, représente l'essentiel du temps des tests
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

# SQLite par défaut ; TEST_DATABASE=postgresql pour tester sur le moteur de production
if config('TEST_DATABASE', default='sqlite') == 'postgresql':
    DATABASES = DOCKER_DATABASES

# Les tests n'ont pas besoin du dossier créé par collectstatic
WHITENOISE_AUTOREFRESH = True
