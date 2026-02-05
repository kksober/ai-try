import os
import time
import httpx


class ZImageClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        # ModelScope inference endpoint
        self.base_url = (base_url or os.getenv("ZIMAGE_BASE_URL", "https://api-inference.modelscope.cn/")).rstrip("/") + "/"
        self.api_key = api_key or os.getenv("ZIMAGE_API_KEY", "")
        self.model_id = os.getenv("ZIMAGE_MODEL_ID", "Tongyi-MAI/Z-Image-Turbo")

    def generate(self, prompt: str, aspect_ratio: str = "1:1"):
        if not self.api_key:
            raise RuntimeError("ZIMAGE_API_KEY 未配置")
        url = f"{self.base_url}v1/images/generations"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-ModelScope-Async-Mode": "true",
        }
        payload = {
            "model": self.model_id,
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
        }
        with httpx.Client(timeout=120) as client:
            resp = client.post(url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise RuntimeError(f"Z-Image 生成请求失败: {resp.status_code} {resp.text}")
        data = resp.json()
        return data["task_id"]

    def wait_for_result(self, task_id: str, timeout_sec: int = 180, poll_interval: float = 3.0):
        if not self.api_key:
            raise RuntimeError("ZIMAGE_API_KEY 未配置")
        url = f"{self.base_url}v1/tasks/{task_id}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-ModelScope-Task-Type": "image_generation",
        }
        start = time.time()
        while True:
            with httpx.Client(timeout=120) as client:
                resp = client.get(url, headers=headers)
            if resp.status_code != 200:
                raise RuntimeError(f"Z-Image 状态查询失败: {resp.status_code} {resp.text}")
            data = resp.json()
            status = data.get("task_status")
            if status == "SUCCEED":
                images = data.get("output_images") or []
                if not images:
                    raise RuntimeError(f"Z-Image 返回为空: {data}")
                return images[0]
            if status == "FAILED":
                raise RuntimeError(f"Z-Image 生成失败: {data}")
            if time.time() - start > timeout_sec:
                raise RuntimeError("Z-Image 生成超时")
            time.sleep(poll_interval)
