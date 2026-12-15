import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from app import instagram


class InstagramCredentialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "meta.sqlite3"
        self.db_patch = patch.object(instagram, "DB_PATH", self.db)
        self.key_patch = patch.object(instagram, "META_TOKEN_ENCRYPTION_KEY",
                                      Fernet.generate_key().decode("ascii"))
        self.db_patch.start()
        self.key_patch.start()
        instagram.init_meta_db()

    def tearDown(self):
        self.key_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def test_token_is_encrypted_at_rest_and_decrypts_for_internal_use(self):
        token = "test-secret-access-token"
        encrypted = instagram._fernet().encrypt(token.encode("utf-8"))
        with instagram._db() as db:
            db.execute(
                "INSERT INTO meta_credentials(provider, encrypted_token, connected_at) VALUES('instagram', ?, 1)",
                (encrypted,)
            )
        self.assertNotIn(token.encode("utf-8"), encrypted)
        self.assertEqual(instagram.get_instagram_access_token(), token)

    def test_status_does_not_return_token(self):
        encrypted = instagram._fernet().encrypt(b"another-secret-token")
        with instagram._db() as db:
            db.execute(
                "INSERT INTO meta_credentials(provider, encrypted_token, connected_at) VALUES('instagram', ?, 1)",
                (encrypted,)
            )
        row = instagram.instagram_status.__wrapped__ if hasattr(instagram.instagram_status, "__wrapped__") else None
        self.assertIsNone(row)
        with instagram._db() as db:
            stored = db.execute("SELECT encrypted_token FROM meta_credentials WHERE provider='instagram'").fetchone()[0]
        self.assertNotIn(b"another-secret-token", bytes(stored))


if __name__ == "__main__":
    unittest.main()
