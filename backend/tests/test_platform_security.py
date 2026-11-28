"""Platform/security upgrade coverage: auth rotation, caching, limits, FCM."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import app as flask_app  # noqa: E402
from services import analysis_cache, auth_service, redis_bus  # noqa: E402
from services.auth_service import (  # noqa: E402
    create_refresh_token, decode_token, is_refresh_token_revoked,
    revoke_refresh_token, rotate_refresh_token,
)
from services.notification_service import (  # noqa: E402
    NotificationService, SKIPPED_STATUS,
)


class RefreshRotationTest(unittest.TestCase):
    def setUp(self):
        auth_service.reset_revocation_cache()
        self.env = patch.dict(os.environ, {"REDIS_URL": ""})
        self.env.start()
        self.client = flask_app.app.test_client()

    def tearDown(self):
        self.env.stop()
        auth_service.reset_revocation_cache()

    def test_tokens_carry_unique_jti(self):
        token_a = create_refresh_token("user_a")
        token_b = create_refresh_token("user_a")
        self.assertTrue(decode_token(token_a)["jti"])
        self.assertNotEqual(
            decode_token(token_a)["jti"], decode_token(token_b)["jti"]
        )

    def test_rotation_revokes_old_token_and_keeps_new_valid(self):
        old_token = create_refresh_token("user_rotate")
        new_token = rotate_refresh_token(old_token)

        self.assertIsNotNone(new_token)
        self.assertNotEqual(old_token, new_token)
        self.assertTrue(is_refresh_token_revoked(old_token))
        self.assertFalse(is_refresh_token_revoked(new_token))
        self.assertEqual(decode_token(new_token)["sub"], "user_rotate")

        # Replay of the rotated token must not yield another refresh token.
        self.assertIsNone(rotate_refresh_token(old_token))

    def test_revoke_refresh_token_blocks_refresh_endpoint(self):
        token = create_refresh_token("patient_mrs_kulkarni_01")
        self.assertTrue(revoke_refresh_token(token))
        self.assertTrue(is_refresh_token_revoked(token))

        response = self.client.post(
            "/api/auth/refresh", json={"refresh_token": token}
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"],
                         "Invalid or expired refresh token")

    def test_login_sets_httponly_cookie_and_logout_revokes_it(self):
        with patch.dict(os.environ, {"FLASK_DEBUG": "1", "TESTING": ""}):
            login = self.client.post("/api/auth/login", json={
                "email": "demo@medguard.ai", "password": "MedGuard2026!",
            })
        self.assertEqual(login.status_code, 200)
        token = login.get_json()["refresh_token"]
        cookie_header = login.headers["Set-Cookie"]
        self.assertIn("refresh_token=", cookie_header)
        self.assertIn("HttpOnly", cookie_header)
        self.assertIn("SameSite=Lax", cookie_header)
        self.assertNotIn("Secure", cookie_header)  # debug build

        logout = self.client.post(
            "/api/auth/logout", json={"refresh_token": token}
        )
        self.assertTrue(logout.get_json()["refresh_token_revoked"])
        self.assertIn("refresh_token=;", logout.headers["Set-Cookie"])
        self.assertTrue(is_refresh_token_revoked(token))

    def test_refresh_cookie_is_secure_outside_debug(self):
        with patch.dict(os.environ, {"FLASK_DEBUG": "0", "TESTING": ""}):
            login = self.client.post("/api/auth/login", json={
                "email": "admin@medguard.ai", "password": "MedGuard2026!",
            })
        self.assertIn("Secure", login.headers["Set-Cookie"])


class AnalysisCacheTest(unittest.TestCase):
    def setUp(self):
        analysis_cache.clear_cache()

    def tearDown(self):
        analysis_cache.clear_cache()

    def test_key_normalizes_drug_order_context_and_duplicates(self):
        first = analysis_cache.make_cache_key(
            ["Warfarin", "Aspirin"], {"age": 60}
        )
        reordered = analysis_cache.make_cache_key(
            ["aspirin", "warfarin", "Warfarin"], {"age": 60}
        )
        self.assertEqual(first, reordered)
        different_context = analysis_cache.make_cache_key(
            ["Warfarin", "Aspirin"], {"age": 61}
        )
        self.assertNotEqual(first, different_context)

    def test_get_or_compute_hit_miss_and_copy_isolation(self):
        compute = Mock(return_value={"overall_status": "SAFE", "drugs": []})
        report, hit = analysis_cache.get_or_compute(
            ["Warfarin"], {"age": 60}, compute
        )
        self.assertFalse(hit)
        self.assertEqual(compute.call_count, 1)

        report["drugs"].append("mutated")
        cached, hit = analysis_cache.get_or_compute(
            ["Warfarin"], {"age": 60}, compute
        )
        self.assertTrue(hit)
        self.assertEqual(compute.call_count, 1)
        self.assertEqual(cached["drugs"], [])

    def test_cached_reports_never_retain_phi(self):
        analysis_cache.cache_report("phi-key", {
            "context": {"patient_id": "patient_secret", "age": 72},
            "patient_name": "Mrs. Kulkarni",
            "drugs": [{"name": "Warfarin"}],
        })
        cached = analysis_cache.get_cached("phi-key")
        self.assertNotIn("patient_name", cached)
        self.assertNotIn("patient_id", cached["context"])
        self.assertEqual(cached["context"]["age"], 72)

    def test_safety_endpoint_reports_cache_hit_on_second_request(self):
        client = flask_app.app.test_client()
        report = {"overall_status": "SAFE", "context": {}, "drugs": []}
        with patch.object(flask_app.safety_engine, "analyze_regimen",
                          return_value=report) as analyze:
            first = client.post("/api/safety/analyze", json={
                "medications": ["Warfarin"], "patient_context": {"age": 60},
            })
            second = client.post("/api/safety/analyze", json={
                "medications": ["Warfarin"], "patient_context": {"age": 60},
            })
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.get_json()["cache_hit"])
        self.assertTrue(second.get_json()["cache_hit"])
        self.assertEqual(analyze.call_count, 1)


class RateLimitAndValidationTest(unittest.TestCase):
    def test_rate_limiting_disabled_in_debug_or_testing(self):
        original = flask_app.app.config["RATELIMIT_ENABLED"]
        try:
            with patch.dict(os.environ, {"TESTING": "1", "FLASK_DEBUG": "0"}):
                self.assertFalse(flask_app._rate_limit_enabled())
            with patch.dict(os.environ, {"TESTING": "", "FLASK_DEBUG": "1"}):
                self.assertFalse(flask_app._rate_limit_enabled())
            with patch.dict(os.environ, {"TESTING": "", "FLASK_DEBUG": "0"}):
                flask_app.app.config["RATELIMIT_ENABLED"] = True
                self.assertTrue(flask_app._rate_limit_enabled())
        finally:
            flask_app.app.config["RATELIMIT_ENABLED"] = original

    def test_test_client_is_not_rate_limited(self):
        self.assertTrue(
            flask_app.limiter is None or not flask_app.limiter.enabled
        )
        client = flask_app.app.test_client()
        statuses = [
            client.post("/api/auth/login", json={
                "email": "demo@medguard.ai", "password": "MedGuard2026!",
            }).status_code
            for _ in range(25)
        ]
        self.assertEqual(set(statuses), {200})

    def test_payload_size_cap_returns_json_error(self):
        self.assertEqual(flask_app.app.config["MAX_CONTENT_LENGTH"], 8 * 1024 * 1024)
        client = flask_app.app.test_client()
        response = client.post(
            "/api/safety/analyze",
            data="x" * (8 * 1024 * 1024 + 10),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json()["code"], "PAYLOAD_TOO_LARGE")


class RedisBusAndNotificationTest(unittest.TestCase):
    def test_redis_bus_degrades_gracefully_without_url(self):
        with patch.dict(os.environ, {"REDIS_URL": ""}):
            redis_bus.reset_client()
            self.assertFalse(redis_bus.publish_alert({"type": "TEST"}))
            self.assertEqual(list(redis_bus.alert_listener()), [])

    def test_broadcast_reaches_local_queues_when_redis_is_down(self):
        import queue
        q = queue.Queue(maxsize=4)
        with patch.dict(os.environ, {"REDIS_URL": ""}), \
                patch.object(redis_bus, "publish_alert", return_value=False) as publish:
            flask_app.caregiver_event_queues.append(q)
            try:
                flask_app.broadcast_caregiver_alert({"type": "TEST_ALERT"})
            finally:
                flask_app.caregiver_event_queues.remove(q)
        publish.assert_called_once()
        alert = q.get_nowait()
        self.assertEqual(alert["type"], "TEST_ALERT")
        self.assertTrue(alert["_event_id"])

    def test_notification_without_credentials_is_skipped(self):
        env = {
            "FCM_SERVER_KEY": "",
            "FCM_PROJECT_ID": "",
            "FCM_SERVICE_ACCOUNT_JSON": "",
            "GOOGLE_APPLICATION_CREDENTIALS": "",
        }
        with patch.dict(os.environ, env), \
                patch("services.notification_service.requests.post") as post:
            result = NotificationService().send_caregiver_push(
                caregiver_id="cg_test", patient_name="Test",
                drug_name="Warfarin", criticality="HIGH",
            )
        self.assertEqual(result["status"], SKIPPED_STATUS)
        self.assertIsNone(result["http_status"])
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
