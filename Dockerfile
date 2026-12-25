FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services services
COPY backend backend
COPY agent agent
COPY anomaly_detection anomaly_detection
COPY knowledge_base knowledge_base
COPY evaluation evaluation
ARG INSTALL_RETRIEVAL=0
RUN if [ "$INSTALL_RETRIEVAL" = "1" ]; then pip install --no-cache-dir -r knowledge_base/requirements.txt; fi
ENV PYTHONUNBUFFERED=1
