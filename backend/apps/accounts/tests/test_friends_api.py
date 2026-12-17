from django.urls import reverse

from apps.accounts.models import FriendRequest, Friendship
from apps.core.models import Place, Review
from apps.core.tests.helpers import ApiTestCase, make_place, make_user


class FriendsApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.awa = make_user('awa', email='awa@example.com')
        self.issa = make_user('issa', email='issa@example.com')
        self.login(self.awa)

    def test_me_includes_invitation_code(self):
        data = self.client.get(reverse('accounts:me')).data
        self.assertTrue(data['invitation_code'])
        self.assertEqual(len(data['invitation_code']), 8)

    def test_rotate_invitation_code(self):
        before = self.awa.invitation_code
        data = self.client.post(reverse('accounts:me-invitation-code-rotate')).data
        self.assertNotEqual(data['invitation_code'], before)
        self.awa.refresh_from_db()
        self.assertEqual(self.awa.invitation_code, data['invitation_code'])

    def test_send_accept_list_and_latest_review(self):
        place = make_place()
        Review.objects.create(place=place, author=self.issa, rating=5, comment='Top')
        Review.objects.create(place=place, author=self.issa, rating=2, comment='Ancien')

        created = self.client.post(
            reverse('accounts:friend-request-list'),
            {'invitation_code': self.issa.invitation_code},
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['status'], 'PENDING')

        self.login(self.issa)
        incoming = self.client.get(reverse('accounts:friend-request-list')).data
        self.assertEqual(len(incoming), 1)
        self.assertEqual(incoming[0]['from_user']['pseudo'], 'awa')

        responded = self.client.patch(
            reverse('accounts:friend-request-respond', args=[incoming[0]['id']]),
            {'accepted': True},
            format='json',
        )
        self.assertEqual(responded.status_code, 200, responded.data)
        self.assertEqual(responded.data['status'], 'ACCEPTED')

        self.login(self.awa)
        friends = self.client.get(reverse('accounts:friend-list')).data
        self.assertEqual(len(friends), 1)
        self.assertEqual(friends[0]['user']['pseudo'], 'issa')
        self.assertEqual(friends[0]['dernier_avis']['rating'], 2)
        self.assertEqual(friends[0]['dernier_avis']['place_name'], place.name)

    def test_reject_request(self):
        req = FriendRequest.objects.create(from_user=self.awa, to_user=self.issa)
        self.login(self.issa)
        response = self.client.patch(
            reverse('accounts:friend-request-respond', args=[req.pk]),
            {'accepted': False},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'REJECTED')
        self.assertEqual(self.client.get(reverse('accounts:friend-list')).data, [])

    def test_remove_friend(self):
        low, high = Friendship.ordered_pair(self.awa, self.issa)
        Friendship.objects.create(user_low=low, user_high=high)
        response = self.client.delete(reverse('accounts:friend-detail', args=[self.issa.pk]))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Friendship.objects.exists())

    def test_cannot_add_self_or_unknown_code(self):
        bad = self.client.post(
            reverse('accounts:friend-request-list'),
            {'invitation_code': self.awa.invitation_code},
        )
        self.assertEqual(bad.status_code, 400)
        unknown = self.client.post(
            reverse('accounts:friend-request-list'),
            {'invitation_code': 'ZZZZZZZZ'},
        )
        self.assertEqual(unknown.status_code, 400)

    def test_already_friends(self):
        low, high = Friendship.ordered_pair(self.awa, self.issa)
        Friendship.objects.create(user_low=low, user_high=high)
        response = self.client.post(
            reverse('accounts:friend-request-list'),
            {'invitation_code': self.issa.invitation_code},
        )
        self.assertEqual(response.status_code, 400)

    def test_inverse_pending_auto_accepts(self):
        FriendRequest.objects.create(from_user=self.issa, to_user=self.awa)
        response = self.client.post(
            reverse('accounts:friend-request-list'),
            {'invitation_code': self.issa.invitation_code},
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['status'], 'ACCEPTED')
        self.assertTrue(
            Friendship.objects.filter(
                user_low=Friendship.ordered_pair(self.awa, self.issa)[0],
                user_high=Friendship.ordered_pair(self.awa, self.issa)[1],
            ).exists(),
        )

    def test_latest_review_ignores_places_not_visible(self):
        Friendship.objects.create(**dict(zip(('user_low', 'user_high'), Friendship.ordered_pair(self.awa, self.issa))))
        Review.objects.create(place=make_place(name='Coin visible'), author=self.issa, rating=4)
        Review.objects.create(
            place=make_place(name='Coin en attente', status=Place.Status.PENDING), author=self.issa, rating=5,
        )

        friends = self.client.get(reverse('accounts:friend-list')).data

        self.assertEqual(friends[0]['dernier_avis']['place_name'], 'Coin visible')
