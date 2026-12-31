#!/bin/sh
# Vercel runs this for every deployment.
set -e

# 1. Build the web pages.
(cd frontend && npm ci && npm run build)

# 2. Create the tables and index the Knowledge Base. Vercel's own packages are
#    not ready at this point, so this step uses a temporary environment.
python3 -m venv /tmp/prepare
/tmp/prepare/bin/pip install --quiet --disable-pip-version-check -r requirements.txt
cd backend
/tmp/prepare/bin/python -m app.prepare
