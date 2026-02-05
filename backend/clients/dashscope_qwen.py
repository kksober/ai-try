import os
import base64
import httpx


def _encode_image(path: str) -> str:
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{data}"


class DashScopeQwenImageEditClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY", "")
        self.base_url = base_url or os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        )

    def generate_edit(self, images, prompt: str, model: str = "qwen-image-edit-max", size: str = "1024*1024"):
        if not self.api_key:
            raise RuntimeError("DASHSCOPE_API_KEY 未配置（请确认 .env 中已设置，并重启后端）")

        content = []
        for path in images:
            content.append({"image": _encode_image(path)})
        content.append({"text": prompt})

        payload = {
            "model": model,
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": content,
                    }
                ]
            },
            "parameters": {
                "n": 1,
                "negative_prompt": "low quality, blurry, deformed, extra fingers",
                "prompt_extend": True,
                "watermark": False,
                "size": size,
            },
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        with httpx.Client(timeout=120) as client:
            resp = client.post(self.base_url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise RuntimeError(f"DashScope 生成失败: {resp.status_code} {resp.text}")

        data = resp.json()
        try:
            contents = data["output"]["choices"][0]["message"]["content"]
            for item in contents:
                if "image" in item:
                    return item["image"]
        except Exception:
            pass

        raise RuntimeError(f"DashScope 返回结构异常: {data}")
