# ─── Étape 1 : installation des dépendances ───────────────
FROM python:3.13-slim AS builder

RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ─── Étape 2 : image finale, sans les outils d'installation ─
FROM python:3.13-slim

ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.production

RUN useradd --create-home app
WORKDIR /app
COPY --from=builder /venv /venv
COPY . .

# Fichiers statiques de l'admin. Cette commande n'a besoin d'aucun vrai secret.
RUN SECRET_KEY=build DJANGO_SETTINGS_MODULE=config.settings.development \
    python manage.py collectstatic --noinput

USER app
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
