# 阿里云 + Jenkins 部署指南（评估后下一步）

## 目标环境
- 阿里云轻量应用服务器（Linux）
- Docker 已预装（可不使用）
- Jenkins 用于自动部署
- Nginx 作为前端静态服务 + 反向代理
- FastAPI 后端使用 systemd 常驻

## 一次性准备

### 1) 创建目录
```bash
sudo mkdir -p /opt/ai-tryon
sudo mkdir -p /var/www/ai-tryon-frontend
```

### 2) 上传代码
- 方式1：在 Jenkins 中拉取 Git 仓库
- 方式2：手动上传并解压到 `/opt/ai-tryon`

### 3) Python 依赖
```bash
cd /opt/ai-tryon/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4) Nginx 配置
```bash
sudo cp /opt/ai-tryon/deploy/nginx/ai-tryon.conf /etc/nginx/conf.d/ai-tryon.conf
sudo nginx -t
sudo systemctl restart nginx
```

### 5) systemd 服务
```bash
sudo cp /opt/ai-tryon/deploy/systemd/ai-tryon-backend.service /etc/systemd/system/ai-tryon-backend.service
sudo systemctl daemon-reload
sudo systemctl enable ai-tryon-backend
sudo systemctl start ai-tryon-backend
```

### 6) MySQL 初始化（可选）
```bash
mysql -u root -p < /opt/ai-tryon/deploy/sql/init.sql
```

## Jenkins 配置
- 安装插件：Git, SSH, Pipeline
- 新建 Pipeline 项目
- 指向你的 Git 仓库
- Jenkinsfile 使用 `deploy/jenkins/Jenkinsfile`

## 常用命令
```bash
sudo systemctl status ai-tryon-backend
sudo tail -f /var/log/nginx/error.log
```
