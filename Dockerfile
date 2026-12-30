FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libgles2 \
    libegl1 \
    libglib2.0-0 \
    libgomp1 \
    libportaudio2 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-render.txt .

RUN pip install --no-cache-dir -r requirements-render.txt

COPY . .
RUN python scripts/install_browser_pose.py

WORKDIR /app/reverse-fly-ai-coach-web

CMD ["python", "-m", "frontend.web_app"]
