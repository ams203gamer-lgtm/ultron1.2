import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from app import instagram
from app import config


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
        with patch.object(config, "TOKEN", "ultron-test-token"):
            status = instagram.instagram_status(x_ultron_token="ultron-test-token")
        self.assertTrue(status["connected"])
        self.assertNotIn("access_token", status)
        self.assertNotIn("token", status)
        with instagram._db() as db:
            stored = db.execute("SELECT encrypted_token FROM meta_credentials WHERE provider='instagram'").fetchone()[0]
        self.assertNotIn(b"another-secret-token", bytes(stored))


    def test_environment_suat_takes_precedence_without_exposing_it(self):
        token = "render-secret-suat"
        with patch.object(instagram, "META_INSTAGRAM_ACCESS_TOKEN", token):
            self.assertEqual(instagram.get_instagram_access_token(), token)
            with patch.object(config, "TOKEN", "ultron-test-token"):
                status = instagram.instagram_status(x_ultron_token="ultron-test-token")
        self.assertTrue(status["connected"])
        self.assertFalse(status["verified"])
        self.assertNotIn(token, str(status))
        self.assertNotIn("access_token", status)

    def test_verify_checks_configured_instagram_account(self):
        payload = json.dumps({"id": "17841453731951280", "username": "whatifyou98"}).encode()
        class FakeResponse(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.close()
        def fake_urlopen(request, timeout=20):
            self.assertEqual(request.get_header("Authorization"), "Bearer render-secret-suat")
            self.assertIn("17841453731951280", request.full_url)
            return FakeResponse(payload)
        with patch.object(instagram, "META_INSTAGRAM_ACCESS_TOKEN", "render-secret-suat"), \
             patch.object(instagram, "META_INSTAGRAM_ACCOUNT_ID", "17841453731951280"), \
             patch.object(instagram, "urlopen", side_effect=fake_urlopen), \
             patch.object(config, "TOKEN", "ultron-test-token"):
            result = instagram.instagram_verify(x_ultron_token="ultron-test-token")
        self.assertTrue(result["verified"])
        self.assertEqual(result["username"], "whatifyou98")


    def test_reel_publish_requires_explicit_confirmation(self):
        request = instagram.InstagramReelPublishRequest(
            video_url="https://cdn.example.com/reel.mp4",
            caption="Test Reel",
            confirm=False,
        )
        with patch.object(config, "TOKEN", "ultron-test-token"):
            with self.assertRaises(Exception) as raised:
                instagram.instagram_publish_reel(request, x_ultron_token="ultron-test-token")
        self.assertIn("confirm=true", str(raised.exception))

    def test_reel_publish_waits_for_finished_container_then_publishes(self):
        request = instagram.InstagramReelPublishRequest(
            video_url="https://cdn.example.com/reel.mp4",
            caption="Test Reel",
            confirm=True,
        )
        responses = [
            {"id": "container-123"},
            {"status_code": "FINISHED", "status": "Finished"},
            {"id": "media-456"},
        ]
        with patch.object(instagram, "META_INSTAGRAM_ACCOUNT_ID", "17841453731951280"):
            with patch.object(instagram, "_graph_call", side_effect=responses) as graph:
                with patch.object(config, "TOKEN", "ultron-test-token"):
                    result = instagram.instagram_publish_reel(request, x_ultron_token="ultron-test-token")
        self.assertTrue(result["published"])
        self.assertEqual(result["media_id"], "media-456")
        self.assertEqual(graph.call_count, 3)
        self.assertEqual(graph.call_args_list[0].args[0], "POST")
        self.assertEqual(graph.call_args_list[2].args[1], "17841453731951280/media_publish")

    def test_insights_calls_graph_api_with_configured_account(self):
        with patch.object(instagram, "META_INSTAGRAM_ACCOUNT_ID", "17841453731951280"):
            with patch.object(instagram, "_graph_call", return_value={"data": []}) as graph:
                with patch.object(config, "TOKEN", "ultron-test-token"):
                    result = instagram.instagram_insights(period="day", x_ultron_token="ultron-test-token")
        self.assertEqual(result, {"data": []})
        self.assertEqual(graph.call_args.args[1], "17841453731951280/insights")


if __name__ == "__main__":
    unittest.main()
