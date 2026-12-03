"""Backup consistente dos bancos SQLite (funciona com o servidor ligado).

Uso: python backup_dados.py <pasta_dados_origem> <pasta_destino>
"""
import sqlite3, sys, os
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
for n in ('resultados.sqlite3', 'ia.sqlite3'):
    p = os.path.join(src, n)
    if not os.path.exists(p): continue
    a = sqlite3.connect(p); b = sqlite3.connect(os.path.join(dst, n)); a.backup(b); b.close(); a.close()
c = sqlite3.connect(os.path.join(dst, 'resultados.sqlite3'))
print('Backup concluído em', dst, '· tentativas:', c.execute('select count(*) from attempts').fetchone()[0])
