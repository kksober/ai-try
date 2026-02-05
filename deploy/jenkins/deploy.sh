#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/ai-tryon
BACKEND_DIR=$APP_DIR/backend
FRONTEND_DIR=$APP_DIR/frontend
FRONTEND_DIST=/var/www/ai-tryon-frontend

# 1) Backend
cd $BACKEND_DIR
source .venv/bin/activate
pip install -r requirements.txt
systemctl restart ai-tryon-backend

# 2) Frontend
cd $FRONTEND_DIR
npm install
npm run build
rm -rf $FRONTEND_DIST/*
cp -r dist/* $FRONTEND_DIST/

# 3) Nginx reload
nginx -t
systemctl reload nginx

