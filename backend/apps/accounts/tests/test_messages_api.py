from unittest import mock

from django.urls import reverse
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import DirectMessage, Friendship
from apps.core.models import Place
from apps.core.tests.helpers import ApiTestCase, make_place, make_user


class MessagesApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.awa = make_user('awa', email='awa@example.com')
        self.issa = make_user('issa', email='issa@example.com')
        low, high = Friendship.ordered_pair(self.awa, self.issa)
        Friendship.objects.create(user_low=low, user_high=high)
        self.place = make_place(name='Maquis Test')
        self.login(self.awa)

    def test_send_text_and_list_thread(self):
        url = reverse('accounts:friend-messages', args=[self.issa.pk])
        created = self.client.post(url, {'text': 'Salut, on sort ?'})
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['text'], 'Salut, on sort ?')
        self.assertTrue(created.data['is_mine'])

        stored = DirectMessage.objects.get()
        self.assertNotEqual(stored.text, 'Salut, on sort ?')
        self.assertTrue(stored.text.startswith('enc:v1:'))

        data = self.client.get(url).data
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['text'], 'Salut, on sort ?')

    def test_share_place(self):
        url = reverse('accounts:friend-messages', args=[self.issa.pk])
        created = self.client.post(url, {'place': str(self.place.pk), 'text': 'Regarde ça'})
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['place']['name'], 'Maquis Test')
        self.assertEqual(created.data['text'], 'Regarde ça')

    def test_cannot_message_non_friend(self):
        stranger = make_user('stranger', email='s@example.com')
        url = reverse('accounts:friend-messages', args=[stranger.pk])
        response = self.client.post(url, {'text': 'Hey'})
        self.assertEqual(response.status_code, 400)

    def test_conversations_list(self):
        DirectMessage.objects.create(sender=self.awa, recipient=self.issa, text='Yo')
        data = self.client.get(reverse('accounts:conversation-list')).data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['user']['pseudo'], 'issa')
        self.assertEqual(data[0]['last_message']['text'], 'Yo')

    def test_rejects_empty_message(self):
        url = reverse('accounts:friend-messages', args=[self.issa.pk])
        self.assertEqual(self.client.post(url, {'text': '  '}).status_code, 400)

    def test_conversations_keep_the_latest_message_and_count_unread(self):
        for text in ('Un', 'Deux', 'Trois'):
            DirectMessage.objects.create(sender=self.issa, recipient=self.awa, text=text)
        DirectMessage.objects.create(sender=self.awa, recipient=self.issa, text='Quatre')

        with self.assertNumQueries(3):
            row = self.client.get(reverse('accounts:conversation-list')).data[0]

        self.assertEqual(row['last_message']['text'], 'Quatre')
        self.assertEqual(row['unread_count'], 3)

    def test_opening_a_thread_marks_messages_as_read(self):
        DirectMessage.objects.create(sender=self.issa, recipient=self.awa, text='Yo')

        self.client.get(reverse('accounts:friend-messages', args=[self.issa.pk]))

        self.assertIsNotNone(DirectMessage.objects.get().read_at)

    def test_reading_a_thread_does_not_use_the_sending_quota(self):
        url = reverse('accounts:friend-messages', args=[self.issa.pk])
        rates = {**ScopedRateThrottle.THROTTLE_RATES, 'messages': '2/hour'}
        with mock.patch.object(ScopedRateThrottle, 'THROTTLE_RATES', rates):
            for _ in range(5):
                self.assertEqual(self.client.get(url).status_code, 200)
            statuses = [self.client.post(url, {'text': 'Yo'}).status_code for _ in range(3)]

        self.assertEqual(statuses, [201, 201, 429])
