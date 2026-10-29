import unittest
import time
from orchestrator.jwt_util import generate_jwt, verify_jwt

class TestJwtAuthentication(unittest.TestCase):

    def test_jwt_generation_and_verification(self):
        token = generate_jwt(user_id=42, username="dr_smith", email="smith@medicare.com", role="DOCTOR")
        self.assertIsInstance(token, str)
        self.assertTrue(len(token.split('.')) == 3)

        result = verify_jwt(token)
        self.assertTrue(result["valid"])
        self.assertEqual(result["userId"], 42)
        self.assertEqual(result["username"], "dr_smith")
        self.assertEqual(result["email"], "smith@medicare.com")
        self.assertEqual(result["role"], "DOCTOR")

    def test_jwt_tampering_detection(self):
        token = generate_jwt(user_id=1, username="alice", email="alice@test.com", role="PATIENT")
        parts = token.split('.')
        # Tamper with the payload
        tampered_token = f"{parts[0]}.eyJzdWIiOiJoYWNrZXIifQ.{parts[2]}"
        result = verify_jwt(tampered_token)
        self.assertFalse(result["valid"])
        self.assertIn("error", result)

    def test_jwt_expiration(self):
        # Generate token with 1 second expiry
        token = generate_jwt(user_id=10, username="temp_user", email="temp@test.com", role="PATIENT", exp_seconds=1)
        # Immediately valid
        res_immediate = verify_jwt(token)
        self.assertTrue(res_immediate["valid"])

        # Sleep past expiration
        time.sleep(2.0)
        res_expired = verify_jwt(token)
        self.assertFalse(res_expired["valid"])
        self.assertEqual(res_expired["error"], "Token expired")

if __name__ == "__main__":
    unittest.main()
