from unittest import TestCase
from app.api.auth import derive
import hmac


class PasswordTest(TestCase):
    def test_password_comparison(self):
        expected = derive("Example-123", "test-salt")
        self.assertNotEqual(expected, "Example-123")
        self.assertTrue(hmac.compare_digest(expected, derive("Example-123", "test-salt")))
        self.assertFalse(hmac.compare_digest(expected, derive("Other-123", "test-salt")))
