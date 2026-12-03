FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN mkdir -p /app/dados && useradd -u 10001 -M bwipo && chown -R 10001:10001 /app/dados
USER 10001
ENV PORT=8080 BWIPO_DB=/app/dados/resultados.sqlite3 BWIPO_AI_DB=/app/dados/ia.sqlite3 PYTHONUNBUFFERED=1
EXPOSE 8080
VOLUME ["/app/dados"]
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.getenv('PORT','8080'),timeout=4)"
CMD ["python","server.py"]
