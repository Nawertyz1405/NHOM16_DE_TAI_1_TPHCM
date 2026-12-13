import base64
import os
import unittest
from unittest.mock import patch

os.environ.pop("RENDER", None)
os.environ.pop("PM25_DEMO_PASSWORD", None)
import app as web


class WebTests(unittest.TestCase):
    def setUp(self):
        self.client = web.app.test_client()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_auth(self):
        with patch.object(web, "REQUIRE_LOGIN", True), patch.object(web, "DEMO_PASSWORD", "test-only-password"):
            self.assertEqual(self.client.get("/health").status_code, 200)
            self.assertEqual(self.client.get("/").status_code, 401)
            wrong = base64.b64encode(b"demo:wrong").decode()
            self.assertEqual(self.client.get("/", headers={"Authorization": "Basic " + wrong}).status_code, 401)
            right = base64.b64encode(b"demo:test-only-password").decode()
            self.assertEqual(self.client.get("/", headers={"Authorization": "Basic " + right}).status_code, 200)

    def test_public_access(self):
        with patch.object(web, "REQUIRE_LOGIN", False), patch.object(web, "DEMO_PASSWORD", "test-only-password"):
            self.assertEqual(self.client.get("/").status_code, 200)
            self.assertEqual(self.client.post("/", data={"day": web.DEMO_DAY}).status_code, 303)

    def test_invalid_date(self):
        for day in ("", "not-a-date", "1900-01-01", "9999-12-31"):
            with self.subTest(day=day):
                self.assertEqual(self.client.post("/", data={"day": day}).status_code, 400)

    def test_demo_result(self):
        response = self.client.post("/", data={"day": web.DEMO_DAY})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.client.get(response.headers["Location"]).status_code, 200)
        station, result = web.forecast_for_day(web.DEMO_DAY, False)
        self.assertIn(station, web.STATIONS)
        self.assertGreaterEqual(result["value"], 0)
        self.assertEqual(result["day"], "23/11/2026")
        self.assertIn(result["model"], ("OLS", "Ridge", "Lasso", "Elastic Net", "Persistence", "Climatology"))

    def test_no_observation(self):
        valid = set(web.df.loc[web.VALID_OBSERVATIONS, "date"].dt.strftime("%Y-%m-%d"))
        missing = next((d.strftime("%Y-%m-%d") for d in web.pd.date_range(web.MIN_DATE, web.MAX_DATE) if d.strftime("%Y-%m-%d") not in valid), None)
        if missing is None:
            self.skipTest("No missing date in snapshot")
        self.assertEqual(self.client.post("/", data={"day": missing}).status_code, 422)

    def test_feature_count(self):
        self.assertEqual(len(web.features), 37)
        self.assertNotIn("target_pm25_t1", web.features)
        self.assertNotIn("target_date", web.features)


if __name__ == "__main__":
    unittest.main()
