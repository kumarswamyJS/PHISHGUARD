from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from starlette.responses import Response

from backend.app.config import settings
from backend.app.database import initialize_database
from backend.app.main import _clear_cookies, _set_cookies
from backend.app.security import digest, hash_password, secret, verify_password
from ml.url_features import extract_url_features, get_hostname


class URLFeatureTests(unittest.TestCase):
    def test_extracts_fixed_url_only_features(self) -> None:
        features = extract_url_features("https://login.example.test/a?x=1")
        self.assertEqual(features["uses_https"], 1)
        self.assertEqual(features["hostname_length"], len("login.example.test"))
        self.assertEqual(features["query_parameter_count"], 1)
        self.assertEqual(features["has_suspicious_keyword"], 1)
        self.assertEqual(get_hostname("HTTPS://Example.Test/path"), "example.test")

    def test_rejects_non_text_input(self) -> None:
        with self.assertRaises(TypeError):
            extract_url_features(None)  # type: ignore[arg-type]


class SecurityPrimitiveTests(unittest.TestCase):
    def test_password_hash_verifies_only_matching_password(self) -> None:
        stored = hash_password("long-enough-example-password")
        self.assertTrue(verify_password("long-enough-example-password", stored))
        self.assertFalse(verify_password("different-password", stored))
        self.assertFalse(verify_password("anything", "invalid"))

    def test_secrets_are_random_and_digests_are_one_way_format(self) -> None:
        first, second = secret(), secret()
        self.assertNotEqual(first, second)
        self.assertNotEqual(first, digest(first))
        self.assertEqual(len(digest(first)), 64)

    def test_cookie_paths_match_frontend_csrf_usage_and_logout(self) -> None:
        response = Response()
        _set_cookies(response, "session-value", "csrf-value")
        headers = response.headers.getlist("set-cookie")
        csrf_cookie = next(item for item in headers if item.startswith("phishguard_csrf="))
        session_cookie = next(item for item in headers if item.startswith("phishguard_session="))
        self.assertIn("Path=/;", csrf_cookie)
        self.assertIn("Path=/api/v1;", session_cookie)
        self.assertIn("httponly", session_cookie.lower())

        cleared = Response()
        _clear_cookies(cleared)
        delete_headers = cleared.headers.getlist("set-cookie")
        deleted_csrf = next(item for item in delete_headers if item.startswith("phishguard_csrf="))
        self.assertIn("Path=/;", deleted_csrf)
        self.assertIn("Max-Age=0", deleted_csrf)


class DatabaseSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "test.sqlite3"
        self.original_db_path = settings.database_path
        object.__setattr__(settings, "database_path", self.db_path)
        initialize_database()

    def tearDown(self) -> None:
        object.__setattr__(settings, "database_path", self.original_db_path)
        self.tempdir.cleanup()

    def test_analysis_history_schema_omits_raw_user_inputs(self) -> None:
        db = sqlite3.connect(self.db_path)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(analysis_history)")}
        finally:
            db.close()
        self.assertTrue({"classification", "risk_level", "summary_json", "created_at"} <= columns)
        self.assertFalse({"url", "message", "screenshot", "ocr_text"} & columns)


if __name__ == "__main__":
    unittest.main()
