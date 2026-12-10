FROM python:3.13-slim

WORKDIR /app

# TZ: l'hora local dels scripts i dels registres, la del centre. «Avui» de
# l'aplicació no en depèn: rellotge.py fa servir sempre Europe/Madrid.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Madrid

COPY requirements.txt /app/requirements.txt
# --only-binary=:all: instal·la només paquets ja compilats. Totes les
# dependències en publiquen, de manera que la imatge no necessita compilador ni
# capçaleres de desenvolupament. Si algun dia se n'afegeix una que no en tingui,
# la construcció s'aturarà aquí amb un error clar en lloc de fallar de forma
# críptica; aleshores caldrà tornar a instal·lar les eines de compilació (millor
# en una etapa a part, perquè no acabin a la imatge final).
RUN pip install --no-cache-dir --only-binary=:all: -r /app/requirements.txt

COPY . /app

# UID/GID estables per als volums. El codi continua sent de root; l’aplicació
# només escriu dades. Els bind mounts existents s’han de preparar al servidor
# (sudo chown -R 10001:10001 data, vegeu el README): la propietat de la imatge
# no canvia la del volum.
RUN groupadd --gid 10001 gestor \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin gestor \
    && mkdir -p /app/data \
    && chown 10001:10001 /app/data

ENV DATA_DIR=/app/data \
    AUTH_DB_PATH=/app/data/auth.db \
    APP_INSTITUCIO=exemple

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
