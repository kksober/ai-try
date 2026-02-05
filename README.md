# AI 模特换装生成 Agent

## 运行方式

1. 进入后端目录并安装依赖：
```bash
cd /Users/ethan/workspace/codex/ai-tryon-agent/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. 启动后端：
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

3. 进入前端目录并安装依赖：
```bash
cd /Users/ethan/workspace/codex/ai-tryon-agent/frontend
npm install
npm run dev
```

访问 `http://localhost:5173`

## 模型切换

前端可选择不同模型提供方，后端会根据 `model_provider` 调用对应模型。

- `zimage`：Z-Image Turbo 文本生图
- `dashscope_qwen_edit`：通义万相（Qwen Image Edit）图像编辑/图生图
- `tencent_image_to_image`：腾讯混元图生图（单图风格化）

> 注意：腾讯图生图当前仅支持单图输入（人物图），无法直接使用“人物+衣服”双图；会根据提示词生成风格化结果。

## 环境变量（`.env`）

```env
DEEPSEEK_API_KEY=你的DeepSeekKey
DEEPSEEK_BASE_URL=https://api.deepseek.com

ZIMAGE_API_KEY=你的ZImageKey
ZIMAGE_BASE_URL=https://zimageturbo.ai

DASHSCOPE_API_KEY=你的DashScopeKey
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation

TENCENT_SECRET_ID=你的腾讯云SecretId
TENCENT_SECRET_KEY=你的腾讯云SecretKey
TENCENT_REGION=ap-guangzhou
TENCENT_DOMAIN=aiart.tencentcloudapi.com

UPLOAD_DIR=./backend/uploads
OUTPUT_DIR=./backend/outputs
HISTORY_DB=./backend/history.db
FILE_TTL_HOURS=24
```

## 接口说明

- `POST /api/upload/person` 上传人物图
- `POST /api/upload/cloth` 上传衣服图
- `POST /api/generate` 生成结果
  - 传参示例：
  ```json
  {
    "person_id": "person_xxx.jpg",
    "cloth_id": "cloth_xxx.jpg",
    "style": "日常",
    "style_keywords": "简洁, 干净",
    "ratio": "1:1",
    "extra_notes": "人物气质清冷，衣服为白色针织",
    "model_provider": "dashscope_qwen_edit",
    "model_name": "qwen-image-edit-max"
  }
  ```
- `GET /api/diagnostics` 查看后端加载的环境变量摘要（已脱敏）

## 说明
- Z-Image Turbo 为文本生成图像 API，不支持图生图/换装。
- 通义万相（Qwen Image Edit）支持图像编辑，适合双图换装场景。
- 腾讯混元图生图为单图风格化（目前不支持双图输入换装）。
- 腾讯图生图如需指定风格，可在 `model_name` 中填入官方风格 code（对应 `Styles` 参数）。

## 部署（阿里云 + Jenkins）
部署相关文件已生成在 `deploy/`：
- `deploy/nginx/ai-tryon.conf`
- `deploy/systemd/ai-tryon-backend.service`
- `deploy/jenkins/deploy.sh`
- `deploy/jenkins/Jenkinsfile`
- `deploy/sql/init.sql`
- `deploy/README-deploy-aliyun.md`
