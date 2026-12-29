from celery import shared_task
from django.core.mail import send_mail


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5)
def send_email(subject: str, message: str, recipient: str) -> None:
    """Envoie un email. Réessaie plus tard si le serveur SMTP ne répond pas (SMTPException est une OSError)."""
    send_mail(subject=subject, message=message, from_email=None, recipient_list=[recipient])
