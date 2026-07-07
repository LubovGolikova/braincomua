FROM python:3.10-slim-bookworm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Playwright's own Chromium build + its system dependencies
# (Selenium uses the separate selenium/standalone-chromium container instead)
RUN playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*

COPY braincomua_project ./braincomua_project
COPY modules ./modules
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

ENV PYTHONUNBUFFERED=1 \
    IN_DOCKER=1

WORKDIR /app/modules

ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["bash"]
