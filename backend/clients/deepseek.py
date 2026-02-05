import os
import time
import httpx

class DeepSeekClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = (base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")).rstrip("/")
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY", "")

    def chat(self, messages, model="deepseek-chat", temperature=0.7, max_tokens=800, retries=3):
        if not self.api_key:
            raise RuntimeError("DEEPSEEK_API_KEY 未配置")
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        last_err = None
        for i in range(retries):
            try:
                with httpx.Client(timeout=60) as client:
                    resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"]
                last_err = RuntimeError(f"DeepSeek API错误: {resp.status_code} {resp.text}")
            except Exception as e:
                last_err = e
            time.sleep(1 + i)
        raise last_err
