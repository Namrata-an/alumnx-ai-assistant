#!/bin/sh
# Vercel runs this for every deployment, after it installs the Python packages.
set -e

# 1. Build the web pages.
(cd frontend && npm ci && npm run build)

# 2. Create the tables and index the Knowledge Base.
cd backend
python -m app.prepare
