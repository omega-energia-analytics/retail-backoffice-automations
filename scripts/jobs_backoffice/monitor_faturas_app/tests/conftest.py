"""Testes do Monitor de Faturas. O app usa imports "flat" (`import indicadores`), contando com o
próprio diretório no sys.path quando roda como app; aqui a gente replica isso."""
import os
import sys

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
