from .base import ME_URL, REFRESH_URL, AuthAPITestCase


class ThrottlingTests(AuthAPITestCase):
    def count_accepted(self, send, attempts):
        """Nombre de requêtes acceptées avant le premier refus."""
        for accepted in range(attempts):
            if send().status_code == 429:
                return accepted
        return attempts

    def test_user_can_browse_intensively(self):
        """Une page du frontend envoie plusieurs requêtes : la limite est par minute, pas par jour."""
        self.create_user()
        self.authenticate(self.login()['access'])
        self.assertEqual(self.count_accepted(lambda: self.client.get(ME_URL), 130), 120)

    def test_refresh_is_not_limited_like_login(self):
        """Une équipe partage souvent une seule adresse IP, et chacun renouvelle sa session."""
        send = lambda: self.client.post(REFRESH_URL, {'refresh': 'invalide'})  # noqa: E731
        self.assertEqual(self.count_accepted(send, 70), 60)
        # Les renouvellements n'entament pas la limite des connexions.
        self.create_user()
        self.login()
