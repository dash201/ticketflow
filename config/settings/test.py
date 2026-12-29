from .development import *

# Hachage rapide : le hachage normal, volontairement lent, représente l'essentiel du temps des tests
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
