import base64
import json
import hmac
import hashlib
import time

SECRET_KEY = "MediCareHealthAlliancesSecretKeyForJWTSigningAndVerification2026SecureKey!"

def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')

def _base64url_decode(data: str) -> bytes:
    padding = '=' * (4 - (len(data) % 4)) if len(data) % 4 != 0 else ''
    return base64.urlsafe_b64decode((data + padding).encode('utf-8'))

def generate_jwt(user_id: int, username: str, email: str, role: str, exp_seconds: int = 86400) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": username,
        "userId": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + exp_seconds
    }
    
    header_b64 = _base64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))
    payload_b64 = _base64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))
    
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _base64url_encode(signature)
    
    return f"{header_b64}.{payload_b64}.{sig_b64}"

def verify_jwt(token: str) -> dict:
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return {"valid": False, "error": "Invalid token structure"}
        
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
        expected_sig = hmac.new(SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
        actual_sig = _base64url_decode(sig_b64)
        
        if not hmac.compare_digest(expected_sig, actual_sig):
            return {"valid": False, "error": "Signature mismatch"}
        
        payload = json.loads(_base64url_decode(payload_b64).decode('utf-8'))
        now = int(time.time())
        if payload.get("exp", 0) <= now:
            return {"valid": False, "error": "Token expired"}
        
        return {
            "valid": True,
            "username": payload.get("sub"),
            "userId": payload.get("userId"),
            "email": payload.get("email"),
            "role": payload.get("role")
        }
    except Exception as e:
        return {"valid": False, "error": str(e)}
