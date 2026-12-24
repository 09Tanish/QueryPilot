FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd -m pilot && mkdir /state && chown pilot /state
COPY querypilot/ querypilot/
USER pilot
ENV QP_STATE=/state PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","querypilot.main:create_app","--factory","--host","0.0.0.0","--port","8000"]
