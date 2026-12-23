import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.autosetup import ensure_database
from core.models import Skill


class AutoSetupTests(TestCase):
    def test_disabled_by_env(self):
        with patch.dict(os.environ, {"UNIC_AUTO_SETUP": "0"}):
            self.assertEqual(ensure_database(), [])

    def test_noop_when_data_exists(self):
        owner = get_user_model().objects.create_user(
            username="sanjid", email="sanjidalvi1@gmail.com"
        )
        Skill.objects.create(owner=owner, name="Excel")
        self.assertEqual(ensure_database(), [])

    def test_seeds_when_empty(self):
        actions = ensure_database()
        self.assertIn("seed", actions)
        self.assertTrue(Skill.objects.exists())
