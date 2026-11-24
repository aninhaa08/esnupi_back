FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_APP=wsgi.py

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY migrations ./migrations
COPY wsgi.py .

RUN useradd --create-home --uid 1000 esnupi
USER esnupi

EXPOSE 8000

# Ao iniciar, aplica as migrations e os catálogos (os dois podem rodar de novo sem duplicar)
# e só então sobe o servidor. Serve para hospedagens sem comando de pré-deploy, como o
# plano gratuito do Render. Se a migration falhar, o servidor não sobe e o erro fica no log.
CMD ["sh", "-c", "flask db upgrade && flask seed && exec gunicorn --bind 0.0.0.0:8000 --workers 2 --access-logfile - wsgi:app"]
