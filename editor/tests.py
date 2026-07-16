from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from editor.models import Homograph
import json

class HomographModelTest(TestCase):
    def test_default_definition_json(self):
        h = Homograph(
            word="Абра́мович",
            gram_style="іменник чоловічого роду, істота",
            extra_text="",
            comment="по батькові",
            definition=json.dumps(["опис 1", "опис 2"])
        )
        expected = "іменник чоловічого роду, істота, по батькові. \nопис 1\nопис 2"
        self.assertEqual(h.default_definition, expected)

    def test_default_definition_plain(self):
        h = Homograph(
            word="Абра́мович",
            definition="Already plain text"
        )
        self.assertEqual(h.default_definition, "Already plain text")

    def test_default_definition_no_json(self):
        h = Homograph(
            word="Абра́мович",
            gram_style="іменник",
            extra_text="чоловічого роду",
            comment="по батькові",
            definition=None
        )
        expected = "іменник, чоловічого роду, по батькові"
        self.assertEqual(h.default_definition, expected)


class HomographViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='tester', password='testpassword')
        self.client.login(username='tester', password='testpassword')
        
        # Create a few test homographs
        self.h1 = Homograph.objects.create(
            word="Абра́мович",
            gram_style="іменник",
            definition=json.dumps(["опис 1"])
        )
        self.h2 = Homograph.objects.create(
            word="Абрамо́вич",
            gram_style="прізвище",
            definition=json.dumps(["опис 2"])
        )
        self.h3 = Homograph.objects.create(
            word="Авгу́стин",
            gram_style="прикметник"
        )

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(reverse('index'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('index')}")

    def test_index_shows_assignment_dialog_when_no_assignments(self):
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['show_assignment_dialog'])
        self.assertEqual(response.context['total_assigned'], 0)

    def test_assign_batch(self):
        # Request batch of 1 group (which should assign h1 and h2)
        response = self.client.post(reverse('assign_batch'), {'count': 1})
        self.assertRedirects(response, reverse('index'))
        
        # Verify database
        self.h1.refresh_from_db()
        self.h2.refresh_from_db()
        self.h3.refresh_from_db()
        self.assertEqual(self.h1.assigned_to, self.user)
        self.assertEqual(self.h2.assigned_to, self.user)
        self.assertIsNone(self.h3.assigned_to)

    def test_index_displays_assigned_group_and_progress(self):
        # Assign first group
        self.client.post(reverse('assign_batch'), {'count': 1})
        
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['show_assignment_dialog'])
        self.assertEqual(response.context['unstressed_word'], 'Абрамович')
        self.assertEqual(len(response.context['group_items']), 2)
        
        # Progress stats: 0 of 1 processed
        self.assertEqual(response.context['total_assigned'], 1)
        self.assertEqual(response.context['processed_count'], 0)
        self.assertEqual(response.context['progress_percentage'], 0)

    def test_index_post_saves_and_updates_progress_and_dialog_shows_again(self):
        # Assign first group
        self.client.post(reverse('assign_batch'), {'count': 1})
        
        # Post corrections for the group
        data = {
            'ids': [self.h1.id, self.h2.id],
            f'definition_{self.h1.id}': 'Новий опис 1',
            f'priority_{self.h1.id}': 1,
            f'definition_{self.h2.id}': 'Новий опис 2',
            f'priority_{self.h2.id}': 0
        }
        response = self.client.post(reverse('index'), data)
        self.assertRedirects(response, reverse('index'))

        # Verify database was updated
        self.h1.refresh_from_db()
        self.h2.refresh_from_db()
        self.assertEqual(self.h1.definition, 'Новий опис 1')
        self.assertEqual(self.h1.priority, 1)
        self.assertEqual(self.h1.word_unstressed, 'Абрамович')
        
        # Now get index page, since batch is completed, show_assignment_dialog should be True
        response2 = self.client.get(reverse('index'))
        self.assertTrue(response2.context['show_assignment_dialog'])
        self.assertEqual(response2.context['total_assigned'], 1)
        self.assertEqual(response2.context['processed_count'], 1)
        self.assertEqual(response2.context['progress_percentage'], 100)

    def test_index_post_skip(self):
        from editor.models import SkippedHomograph
        
        # Assign first group
        self.client.post(reverse('assign_batch'), {'count': 1})
        
        # Post skip for the group
        data = {
            'action': 'skip',
            'ids': [self.h1.id, self.h2.id],
            f'definition_{self.h1.id}': 'Ці зміни не повинні зберегтися',
            f'priority_{self.h1.id}': 1,
        }
        response = self.client.post(reverse('index'), data)
        self.assertRedirects(response, reverse('index'))
        
        # Verify database: fields are NOT changed but assigned_to is set to None!
        self.h1.refresh_from_db()
        self.h2.refresh_from_db()
        self.assertIsNone(self.h1.assigned_to)
        self.assertIsNone(self.h2.assigned_to)
        # Verify definitions were not modified
        self.assertNotEqual(self.h1.definition, 'Ці зміни не повинні зберегтися')
        self.assertNotEqual(self.h1.priority, 1)
        
        # Verify SkippedHomograph records exist
        self.assertEqual(SkippedHomograph.objects.filter(user=self.user).count(), 2)
        self.assertTrue(SkippedHomograph.objects.filter(user=self.user, homograph=self.h1).exists())
        self.assertTrue(SkippedHomograph.objects.filter(user=self.user, homograph=self.h2).exists())
        
        # Now request a new batch of size 1. Since h1/h2 are skipped, we should get h3!
        self.client.post(reverse('assign_batch'), {'count': 1})
        self.h1.refresh_from_db()
        self.h2.refresh_from_db()
        self.h3.refresh_from_db()
        self.assertIsNone(self.h1.assigned_to)
        self.assertIsNone(self.h2.assigned_to)
        self.assertEqual(self.h3.assigned_to, self.user)

    def test_index_post_validation_errors(self):
        # Assign first group
        self.client.post(reverse('assign_batch'), {'count': 1})
        
        # Post invalid data: empty definition
        data = {
            'ids': [self.h1.id],
            f'definition_{self.h1.id}': '', # Empty definition
            f'priority_{self.h1.id}': 1
        }
        self.client.post(reverse('index'), data)
        self.h1.refresh_from_db()
        self.assertNotEqual(self.h1.definition, '')
        self.assertIsNone(self.h1.word_unstressed)




