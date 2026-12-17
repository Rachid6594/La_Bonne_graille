from datetime import timedelta

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.core.models import CrowdReport, HungryReaction, Place, Review

from .helpers import ApiTestCase, make_place, make_user


class ReviewCriteriaTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user('awa')
        self.place = make_place()
        self.url = reverse('core:place-review-list', args=[self.place.pk])

    def test_les_notes_par_critere_sont_gardees_et_renvoyees(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url, {'rating': 4, 'criteria': {' Cuisson ': 5, 'Piment': 2}}, format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['criteria'], {'Cuisson': 5, 'Piment': 2})
        self.assertEqual(Review.objects.get().criteria, {'Cuisson': 5, 'Piment': 2})

        listing = self.client.get(self.url)
        self.assertEqual(listing.data['results'][0]['criteria'], {'Cuisson': 5, 'Piment': 2})

    def test_un_avis_sans_criteres_reste_possible(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {'rating': 3}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['criteria'], {})

    def test_note_de_critere_hors_limites_refusee(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {'rating': 3, 'criteria': {'Cuisson': 6}}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('criteria', response.data)

    @override_settings(MAX_REVIEW_CRITERIA=2)
    def test_trop_de_criteres_refuses(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url, {'rating': 3, 'criteria': {'a': 1, 'b': 2, 'c': 3}}, format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_nom_de_critere_vide_refuse(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {'rating': 3, 'criteria': {'  ': 3}}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_l_auteur_peut_corriger_ses_criteres(self):
        review = Review.objects.create(author=self.user, place=self.place, rating=3, criteria={'Prix': 2})
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            reverse('core:review-detail', args=[review.pk]), {'criteria': {'Prix': 4}}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
        review.refresh_from_db()
        self.assertEqual(review.criteria, {'Prix': 4})


class HungryTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.author = make_user('awa')
        self.reader = make_user('ali')
        self.place = make_place()
        self.review = Review.objects.create(author=self.author, place=self.place, rating=5)
        self.url = reverse('core:review-hungry', args=[self.review.pk])

    def test_j_ai_faim_puis_plus_faim(self):
        self.client.force_authenticate(self.reader)
        response = self.client.put(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'hungry_count': 1, 'i_am_hungry': True})

        # Deux fois de suite : toujours une seule réaction.
        self.assertEqual(self.client.put(self.url).data['hungry_count'], 1)
        self.assertEqual(HungryReaction.objects.count(), 1)

        response = self.client.delete(self.url)
        self.assertEqual(response.data, {'hungry_count': 0, 'i_am_hungry': False})
        self.assertFalse(HungryReaction.objects.exists())

    def test_la_liste_des_avis_donne_le_compte_et_ma_reaction(self):
        HungryReaction.objects.create(user=self.reader, review=self.review)
        HungryReaction.objects.create(user=make_user('moussa'), review=self.review)
        url = reverse('core:place-review-list', args=[self.place.pk])

        anonymous = self.client.get(url).data['results'][0]
        self.assertEqual(anonymous['hungry_count'], 2)
        self.assertFalse(anonymous['i_am_hungry'])

        self.client.force_authenticate(self.reader)
        mine = self.client.get(url).data['results'][0]
        self.assertEqual(mine['hungry_count'], 2)
        self.assertTrue(mine['i_am_hungry'])

        author_view = self.client.get(reverse('core:review-detail', args=[self.review.pk])).data
        self.assertEqual(author_view['hungry_count'], 2)

    def test_mes_avis_donnent_le_compte(self):
        HungryReaction.objects.create(user=self.reader, review=self.review)
        self.client.force_authenticate(self.author)
        response = self.client.get(reverse('core:my-reviews'))
        self.assertEqual(response.data['results'][0]['hungry_count'], 1)

    def test_connexion_obligatoire(self):
        self.assertEqual(self.client.put(self.url).status_code, 401)

    def test_avis_masque_introuvable(self):
        self.review.status = Review.Status.HIDDEN
        self.review.save()
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.put(self.url).status_code, 404)

    def test_le_compte_des_signalements_admin_n_est_pas_fausse(self):
        # with_hungry passe par une sous-requête : pas de jointure qui multiplierait les lignes.
        for pseudo in ('a1', 'a2', 'a3'):
            HungryReaction.objects.create(user=make_user(pseudo), review=self.review)
        from apps.core.repositories import ReviewRepository

        repository = ReviewRepository()
        review = repository.with_hungry(repository.with_open_report_count()).get(pk=self.review.pk)
        self.assertEqual(review.hungry_count, 3)
        self.assertEqual(review.open_report_count, 0)


class CrowdTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user('awa')
        self.place = make_place()
        self.url = reverse('core:place-crowd', args=[self.place.pk])

    def test_signaler_l_affluence(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {'level': 'BUSY'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['crowd_level'], 'BUSY')

        detail = self.client.get(reverse('core:place-detail', args=[self.place.pk])).data
        self.assertEqual(detail['crowd_level'], 'BUSY')
        self.assertIsNotNone(detail['crowd_reported_at'])
        listing = self.client.get(reverse('core:place-list')).data
        self.assertEqual(listing[0]['crowd_level'], 'BUSY')

    def test_le_dernier_signalement_compte(self):
        other = make_user('ali')
        CrowdReport.objects.create(place=self.place, user=other, level=CrowdReport.Level.FULL)
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {'level': 'CALM'}, format='json')
        listing = self.client.get(reverse('core:place-list')).data
        self.assertEqual(listing[0]['crowd_level'], 'CALM')

    def test_une_seule_affluence_par_personne_et_par_lieu(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {'level': 'CALM'}, format='json')
        self.client.post(self.url, {'level': 'FULL'}, format='json')
        self.assertEqual(CrowdReport.objects.count(), 1)
        self.assertEqual(CrowdReport.objects.get().level, 'FULL')

    def test_une_vieille_affluence_ne_compte_plus(self):
        report = CrowdReport.objects.create(place=self.place, user=self.user, level=CrowdReport.Level.FULL)
        CrowdReport.objects.filter(pk=report.pk).update(created_at=timezone.now() - timedelta(hours=3))
        listing = self.client.get(reverse('core:place-list')).data
        self.assertIsNone(listing[0]['crowd_level'])
        self.assertIsNone(listing[0]['crowd_reported_at'])

    def test_la_moyenne_des_notes_n_est_pas_faussee(self):
        for pseudo, rating in (('a1', 2), ('a2', 4)):
            Review.objects.create(author=make_user(pseudo), place=self.place, rating=rating)
        CrowdReport.objects.create(place=self.place, user=self.user, level=CrowdReport.Level.BUSY)
        place = self.client.get(reverse('core:place-list')).data[0]
        self.assertEqual(place['review_count'], 2)
        self.assertEqual(place['average_rating'], 3.0)

    def test_niveau_inconnu_refuse(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(self.url, {'level': 'BOF'}, format='json').status_code, 400)

    def test_lieu_non_publie_introuvable(self):
        self.place.status = Place.Status.PENDING
        self.place.save()
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(self.url, {'level': 'CALM'}, format='json').status_code, 404)

    def test_connexion_obligatoire(self):
        self.assertEqual(self.client.post(self.url, {'level': 'CALM'}, format='json').status_code, 401)


class DirectMessageAdminTests(ApiTestCase):
    def test_l_admin_ne_voit_pas_le_contenu_des_messages(self):
        from apps.accounts.models import DirectMessage, User
        from apps.accounts.message_crypto import encrypt_message_text

        admin = User.objects.create_superuser('chef', email='chef@example.com', password='x')
        message = DirectMessage.objects.create(
            sender=make_user('awa'), recipient=make_user('ali'), text=encrypt_message_text('rendez-vous secret'),
        )
        self.client.force_login(admin)
        listing = self.client.get(reverse('admin:accounts_directmessage_changelist'))
        self.assertEqual(listing.status_code, 200)
        self.assertNotContains(listing, 'rendez-vous secret')
        page = self.client.get(reverse('admin:accounts_directmessage_change', args=[message.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'rendez-vous secret')
        self.assertNotContains(page, message.text)
