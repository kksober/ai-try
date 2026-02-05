import os
import time
import uuid
import sqlite3
import shutil
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx

from clients.deepseek import DeepSeekClient
from clients.zimage import ZImageClient
from clients.dashscope_qwen import DashScopeQwenImageEditClient
from clients.tencent_aiart import TencentImageToImageClient
from utils_image import dominant_color_name, basic_image_info

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

def _resolve_path(p: str) -> str:
    if os.path.isabs(p):
        return p
    return os.path.abspath(os.path.join(BASE_DIR, p))

UPLOAD_DIR = _resolve_path(os.getenv("UPLOAD_DIR", "backend/uploads"))
OUTPUT_DIR = _resolve_path(os.getenv("OUTPUT_DIR", "backend/outputs"))
DB_PATH = _resolve_path(os.getenv("HISTORY_DB", "backend/history.db"))
FILE_TTL_HOURS = int(os.getenv("FILE_TTL_HOURS", "24"))

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = FastAPI(title="AI Try-On Agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/files", StaticFiles(directory=OUTPUT_DIR), name="files")

deepseek = DeepSeekClient()
zimage = ZImageClient()
dashscope = DashScopeQwenImageEditClient()
tencent = TencentImageToImageClient()

def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return key[0] + "***"
    return f"{key[:4]}...{key[-4:]}"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS history (
            id TEXT PRIMARY KEY,
            created_at INTEGER,
            person_path TEXT,
            cloth_path TEXT,
            output_path TEXT,
            style TEXT,
            ratio TEXT,
            prompt TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def save_upload(file: UploadFile, prefix: str) -> str:
    ext = os.path.splitext(file.filename)[-1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise HTTPException(400, "仅支持 jpg/png/webp")
    file_id = f"{prefix}_{uuid.uuid4().hex}{ext}"
    path = os.path.join(UPLOAD_DIR, file_id)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return path


def cleanup_files():
    now = int(time.time())
    ttl = FILE_TTL_HOURS * 3600
    for folder in [UPLOAD_DIR, OUTPUT_DIR]:
        for name in os.listdir(folder):
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                if now - int(os.path.getmtime(path)) > ttl:
                    os.remove(path)


def insert_history(person_path, cloth_path, output_path, style, ratio, prompt):
    conn = sqlite3.connect(DB_PATH)
    rid = uuid.uuid4().hex
    conn.execute(
        "INSERT INTO history (id, created_at, person_path, cloth_path, output_path, style, ratio, prompt) VALUES (?,?,?,?,?,?,?,?)",
        (rid, int(time.time()), person_path, cloth_path, output_path, style, ratio, prompt),
    )
    conn.commit()
    conn.close()
    return rid


class GenerateRequest(BaseModel):
    person_id: str
    cloth_id: str
    style: str = "日常"
    style_keywords: str = ""
    ratio: str = "1:1"
    extra_notes: Optional[str] = ""
    model_provider: str = "zimage"
    model_name: Optional[str] = None


@app.on_event("startup")
def on_startup():
    init_db()


@app.post("/api/upload/person")
async def upload_person(file: UploadFile = File(...)):
    path = save_upload(file, "person")
    return {"person_id": os.path.basename(path)}


@app.post("/api/upload/cloth")
async def upload_cloth(file: UploadFile = File(...)):
    path = save_upload(file, "cloth")
    return {"cloth_id": os.path.basename(path)}


@app.post("/api/generate")
async def generate(req: GenerateRequest):
    person_path = os.path.join(UPLOAD_DIR, req.person_id)
    cloth_path = os.path.join(UPLOAD_DIR, req.cloth_id)
    if not os.path.exists(person_path) or not os.path.exists(cloth_path):
        raise HTTPException(404, "人物图或衣服图不存在")

    # 1) 基于图片做轻量特征抽取（颜色/比例/姿态提示）
    person_info = basic_image_info(person_path)
    cloth_color = dominant_color_name(cloth_path)

    # 2) DeepSeek 生成最终提示词
    prompt = deepseek.chat(
        [
            {"role": "system", "content": "你是专业时尚摄影提示词专家。"},
            {
                "role": "user",
                "content": f"""
人物信息: orientation={person_info['orientation']}, body_hint={person_info['body_hint']}
衣服主色: {cloth_color}
风格: {req.style}
额外关键词: {req.style_keywords}
用户补充: {req.extra_notes}

请输出一段英文摄影级提示词，用于生成高质量模特穿搭图，要求写实、清晰、质感好，突出衣服细节与人物比例，背景简洁。
只输出提示词本身。
""",
            },
        ]
    )

    # 3) 根据模型提供方生成
    provider = (req.model_provider or "zimage").lower()
    model_name = req.model_name

    result_url = None
    if provider == "zimage":
        task_id = zimage.generate(prompt=prompt, aspect_ratio=req.ratio)
        result_url = zimage.wait_for_result(task_id)
    elif provider == "dashscope_qwen_edit":
        # DashScope 图像编辑：图1人物，图2衣服
        if not os.getenv("DASHSCOPE_API_KEY"):
            raise HTTPException(400, "DASHSCOPE_API_KEY 未配置，请检查 .env 并重启后端")
        size_map = {"1:1": "1024*1024", "4:3": "1280*960", "16:9": "1280*720"}
        size = size_map.get(req.ratio, "1024*1024")
        instruction = (
            "让图1中的人物穿上图2中的衣服，保持人物外貌和体态不变，"
            "写实摄影风格，背景简洁，强调衣服细节与材质。"
        )
        edit_prompt = f"{instruction} 风格: {req.style}. 关键词: {req.style_keywords}. {req.extra_notes}"
        result_url = dashscope.generate_edit(
            images=[person_path, cloth_path],
            prompt=edit_prompt,
            model=model_name or "qwen-image-edit-max",
            size=size,
        )
    elif provider == "tencent_image_to_image":
        # 腾讯云图生图仅支持单图输入，使用人物图 + 提示词进行风格化
        resolution_map = {"1:1": "768:768", "4:3": "1024:768", "16:9": "1280:720"}
        resolution = resolution_map.get(req.ratio, "")
        result_url = tencent.generate(
            image_path=person_path,
            prompt=prompt,
            rsp_img_type="url",
            style_code=model_name or "",
            resolution=resolution,
        )
    else:
        raise HTTPException(400, f"不支持的模型提供方: {provider}")

    # 4) 拉取结果保存本地
    out_name = f"gen_{uuid.uuid4().hex}.png"
    out_path = os.path.join(OUTPUT_DIR, out_name)
    try:
        with httpx.Client(timeout=120) as client:
            resp = client.get(result_url)
            if resp.status_code != 200:
                raise RuntimeError(f"结果下载失败: {resp.status_code}")
            with open(out_path, "wb") as f:
                f.write(resp.content)
    except Exception as e:
        raise HTTPException(500, f"结果保存失败: {e}")

    # 5) 记录历史
    insert_history(person_path, cloth_path, out_name, req.style, req.ratio, prompt)
    cleanup_files()
    return {"image_url": f"/files/{out_name}", "prompt": prompt}


@app.get("/api/history")
async def history():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, created_at, output_path, style, ratio, prompt FROM history ORDER BY created_at DESC LIMIT 30"
    ).fetchall()
    conn.close()
    items = []
    for r in rows:
        items.append(
            {
                "id": r[0],
                "created_at": r[1],
                "image_url": f"/files/{r[2]}",
                "style": r[3],
                "ratio": r[4],
                "prompt": r[5],
            }
        )
    return {"items": items}


@app.delete("/api/history/{item_id}")
async def delete_history(item_id: str):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT output_path FROM history WHERE id=?", (item_id,)).fetchone()
    if row:
        out_path = os.path.join(OUTPUT_DIR, row[0])
        if os.path.exists(out_path):
            os.remove(out_path)
    conn.execute("DELETE FROM history WHERE id=?", (item_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/diagnostics")
async def diagnostics():
    return {
        "env": {
            "env_path": ENV_PATH,
            "env_exists": os.path.exists(ENV_PATH),
            "cwd": os.getcwd(),
        },
        "deepseek": {
            "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            "api_key": _mask_key(os.getenv("DEEPSEEK_API_KEY", "")),
            "api_key_length": len(os.getenv("DEEPSEEK_API_KEY", "")),
        },
        "zimage": {
            "base_url": os.getenv("ZIMAGE_BASE_URL", "https://api-inference.modelscope.cn/"),
            "api_key": _mask_key(os.getenv("ZIMAGE_API_KEY", "")),
            "api_key_length": len(os.getenv("ZIMAGE_API_KEY", "")),
        },
        "dashscope": {
            "base_url": os.getenv(
                "DASHSCOPE_BASE_URL",
                "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
            ),
            "api_key": _mask_key(os.getenv("DASHSCOPE_API_KEY", "")),
            "api_key_length": len(os.getenv("DASHSCOPE_API_KEY", "")),
        },
        "tencent": {
            "domain": os.getenv("TENCENT_DOMAIN", "aiart.tencentcloudapi.com"),
            "region": os.getenv("TENCENT_REGION", "ap-guangzhou"),
            "secret_id": _mask_key(os.getenv("TENCENT_SECRET_ID", "")),
            "secret_key": _mask_key(os.getenv("TENCENT_SECRET_KEY", "")),
        },
    }
