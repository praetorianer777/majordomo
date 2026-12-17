FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --system --uid 10001 majordomo
USER majordomo
ENV MAJORDOMO_CONFIG=/config/config.yaml
ENTRYPOINT ["majordomo"]
