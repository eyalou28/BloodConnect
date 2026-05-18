from django.test import TestCase
from django.core import mail
from django.contrib.auth.models import User
from datetime import date, timedelta
from miniprojet.models import Donneur, Hopital, DemandeUrgente, Don

class EmailAlerteTests(TestCase):
    def setUp(self):
        # Hôpital
        self.user_hopital = User.objects.create_user(username='hopital', password='123', email='hopital@test.com')
        self.hopital = Hopital.objects.create(user=self.user_hopital, nom='Hopital Test', adresse='Test', ville='Test', agrement='123', valide=True)
        
        # Donneur 1 : O- (Donneur universel), Homme, jamais donné -> Éligible et très compatible
        self.user_d1 = User.objects.create_user(username='d1', email='d1@test.com')
        self.donneur_eligible_compatible = Donneur.objects.create(
            user=self.user_d1, groupe_sanguin='O-', sexe='M', date_naissance=date(1990, 1, 1), ville='Test'
        )

        # Donneur 2 : A+, Femme, a donné il y a 10 jours -> NON éligible (besoin de 84 jours)
        self.user_d2 = User.objects.create_user(username='d2', email='d2@test.com')
        self.donneur_non_eligible = Donneur.objects.create(
            user=self.user_d2, groupe_sanguin='A+', sexe='F', date_naissance=date(1990, 1, 1), ville='Test'
        )
        Don.objects.create(donneur=self.donneur_non_eligible, hopital=self.hopital, date_don=date.today() - timedelta(days=10))

        # Donneur 3 : AB+, Homme, jamais donné -> Éligible mais NON compatible pour une demande O- ou A+
        self.user_d3 = User.objects.create_user(username='d3', email='d3@test.com')
        self.donneur_incompatible = Donneur.objects.create(
            user=self.user_d3, groupe_sanguin='AB+', sexe='M', date_naissance=date(1990, 1, 1), ville='Test'
        )

    def test_alerte_email_donneur_eligible_compatible(self):
        """Un donneur éligible et compatible reçoit l'email"""
        # Création de la demande urgente pour du A+
        # O- peut donner à A+. A+ (d2) est non éligible. AB+ (d3) ne peut pas donner à A+.
        # Donc SEUL d1 (O-) doit recevoir l'alerte.
        DemandeUrgente.objects.create(
            hopital=self.hopital,
            groupe_sanguin='A+',
            quantite=5,
            delai=date.today() + timedelta(days=5),
            statut='active',
            description='Urgent'
        )

        # Vérifier qu'un seul email a été envoyé
        self.assertEqual(len(mail.outbox), 1)
        
        # Vérifier que l'email est bien pour d1
        email = mail.outbox[0]
        self.assertEqual(email.to, ['d1@test.com'])
        self.assertIn('Groupe A+', email.subject)

    def test_alerte_email_donneur_non_eligible(self):
        """Un donneur non éligible ne reçoit pas l'email même s'il est compatible"""
        # Demande pour du AB+.
        # d2 (A+) peut donner à AB+, mais d2 n'est pas éligible.
        # d1 (O-) peut donner à AB+, d1 est éligible.
        # d3 (AB+) peut donner à AB+, d3 est éligible.
        # Donc on devrait avoir 2 emails envoyés (d1 et d3), et d2 ne doit PAS l'avoir.
        DemandeUrgente.objects.create(
            hopital=self.hopital,
            groupe_sanguin='AB+',
            quantite=2,
            delai=date.today() + timedelta(days=5),
            statut='active',
            description='Urgent'
        )

        # Vérifier qu'on a bien 2 emails envoyés
        self.assertEqual(len(mail.outbox), 2)
        emails_envoyes = [email.to[0] for email in mail.outbox]
        
        # d2 ne doit pas être dans la liste des destinataires
        self.assertNotIn('d2@test.com', emails_envoyes)

    def test_alerte_email_donneur_incompatible(self):
        """Un donneur éligible mais de groupe incompatible ne reçoit pas l'email"""
        # Demande pour du O-
        # Seul O- peut donner à O-. Donc seul d1 doit recevoir. d3 (AB+) est éligible mais incompatible.
        DemandeUrgente.objects.create(
            hopital=self.hopital,
            groupe_sanguin='O-',
            quantite=1,
            delai=date.today() + timedelta(days=5),
            statut='active',
            description='Urgent'
        )

        # Vérifier qu'un seul email a été envoyé
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['d1@test.com'])
        self.assertNotIn('d3@test.com', [email.to[0] for email in mail.outbox])
