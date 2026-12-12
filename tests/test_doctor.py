import os
import unittest
from unittest.mock import patch
from backend.doctor import checks

class DoctorTests(unittest.TestCase):
    def test_no_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            result = checks()
        self.assertFalse(result["openai_configured"])
        self.assertFalse(result["luxor_key_configured"])
        self.assertFalse(result["mailbox_seed_configured"])

    def test_configuration_does_not_return_secret_values(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "private-key", "OPENAI_MODEL": "model", "LUXOR_API_KEY": "another-secret"}, clear=True):
            result = checks()
        self.assertTrue(result["openai_configured"])
        self.assertTrue(result["luxor_key_configured"])
        self.assertTrue(all(isinstance(v, bool) for v in result.values()))
