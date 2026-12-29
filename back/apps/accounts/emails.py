from django.db import transaction

from .tasks import send_email


def queue_email(*, subject: str, message: str, recipient: str) -> None:
    """Confie l'email à Celery une fois la transaction validée.

    Si le broker est injoignable, l'erreur est journalisée sans faire échouer la requête :
    les données sont déjà enregistrées.
    """
    subject = ' '.join(subject.split())  # un sujet tient sur une ligne
    transaction.on_commit(lambda: send_email.delay(subject, message, recipient), robust=True)
