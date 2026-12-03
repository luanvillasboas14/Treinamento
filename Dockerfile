FROM python:3.12-slim
WORKDIR /app
COPY . .
# Roda como root dentro do container: volumes do EasyPanel (/app/dados) são criados com dono root,
# e um usuário sem privilégios não conseguiria criar os bancos SQLite.
RUN mkdir -p /app/dados
ENV PORT=8080 HOST=0.0.0.0 BWIPO_DB=/app/dados/resultados.sqlite3 BWIPO_AI_DB=/app/dados/ia.sqlite3 PYTHONUNBUFFERED=1
EXPOSE 8080
VOLUME ["/app/dados"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.getenv('PORT','8080'),timeout=4)"
CMD ["python","server.py"]
