import os
import json
import base64
import hashlib
import hmac
import datetime
import httpx


TENCENT_DOMAIN_DEFAULT = "aiart.tencentcloudapi.com"
TENCENT_REGION_DEFAULT = "ap-guangzhou"


def _encode_image(path: str) -> str:
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return data


def _sign_tc3(secret_key, date, service, string_to_sign):
    def _hmac(key, msg):
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    secret_date = _hmac(("TC3" + secret_key).encode("utf-8"), date)
    secret_service = _hmac(secret_date, service)
    secret_signing = _hmac(secret_service, "tc3_request")
    signature = hmac.new(secret_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return signature


class TencentImageToImageClient:
    def __init__(self, secret_id: str | None = None, secret_key: str | None = None):
        self.secret_id = secret_id or os.getenv("TENCENT_SECRET_ID", "")
        self.secret_key = secret_key or os.getenv("TENCENT_SECRET_KEY", "")

    def generate(
        self,
        image_path: str,
        prompt: str,
        rsp_img_type: str = "url",
        style_code: str = "",
        resolution: str = "",
        strength: float = 0.6,
    ):
        if not self.secret_id or not self.secret_key:
            raise RuntimeError("TENCENT_SECRET_ID/TENCENT_SECRET_KEY 未配置")

        service = "aiart"
        host = os.getenv("TENCENT_DOMAIN", TENCENT_DOMAIN_DEFAULT)
        endpoint = f"https://{host}"
        action = "ImageToImage"
        version = "2022-12-29"
        region = os.getenv("TENCENT_REGION", TENCENT_REGION_DEFAULT)
        timestamp = int(datetime.datetime.now().timestamp())
        date = datetime.datetime.utcfromtimestamp(timestamp).strftime("%Y-%m-%d")

        payload = {
            "Prompt": prompt,
            "InputImage": _encode_image(image_path),
            "RspImgType": rsp_img_type,
            "Strength": strength,
        }
        if style_code:
            payload["Styles"] = [style_code]
        if resolution:
            payload["ResultConfig"] = {"Resolution": resolution}

        canonical_uri = "/"
        canonical_querystring = ""
        canonical_headers = f"content-type:application/json\nhost:{host}\n"
        signed_headers = "content-type;host"
        payload_str = json.dumps(payload)
        hashed_request_payload = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
        canonical_request = (
            "POST\n"
            + canonical_uri
            + "\n"
            + canonical_querystring
            + "\n"
            + canonical_headers
            + "\n"
            + signed_headers
            + "\n"
            + hashed_request_payload
        )

        algorithm = "TC3-HMAC-SHA256"
        credential_scope = f"{date}/{service}/tc3_request"
        string_to_sign = (
            f"{algorithm}\n{timestamp}\n{credential_scope}\n"
            + hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
        )
        signature = _sign_tc3(self.secret_key, date, service, string_to_sign)

        authorization = (
            f"{algorithm} Credential={self.secret_id}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        headers = {
            "Authorization": authorization,
            "Content-Type": "application/json",
            "Host": host,
            "X-TC-Action": action,
            "X-TC-Version": version,
            "X-TC-Region": region,
            "X-TC-Timestamp": str(timestamp),
        }

        with httpx.Client(timeout=120) as client:
            resp = client.post(endpoint, headers=headers, data=payload_str)
        if resp.status_code != 200:
            raise RuntimeError(f"腾讯云 API 失败: {resp.status_code} {resp.text}")
        data = resp.json()
        if "Response" in data and "ResultImage" in data["Response"]:
            return data["Response"]["ResultImage"]
        raise RuntimeError(f"腾讯云返回结构异常: {data}")
