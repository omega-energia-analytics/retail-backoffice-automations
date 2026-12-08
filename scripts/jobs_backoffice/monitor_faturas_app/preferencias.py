"""Preferências da tela que sobrevivem a fechar o app (hoje: os indicadores escolhidos na aba
Detalhe, o modo das linhas e o período).

O WebView roda em modo privado (padrão do pywebview), então o localStorage some ao fechar. Um JSON
pequeno no perfil do usuário resolve sem mexer nisso. Arquivo ilegível ou ausente = sem
preferência, nunca erro: preferência é conforto, não pode impedir o app de abrir.
"""
import json
import os
from pathlib import Path

CAMINHO = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'MonitorFaturas' / 'preferencias.json'
LIMITE_BYTES = 64 * 1024


def ler(caminho=None):
    caminho = Path(caminho or CAMINHO)
    try:
        dados = json.loads(caminho.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def gravar(prefs, caminho=None):
    """Grava por cima, de uma vez (arquivo temporário + replace): fechar o app no meio da escrita
    não deixa um JSON pela metade."""
    if not isinstance(prefs, dict):
        raise ValueError('Preferências precisam ser um objeto.')
    texto = json.dumps(prefs, ensure_ascii=False, indent=2)
    if len(texto.encode('utf-8')) > LIMITE_BYTES:
        raise ValueError('Preferências grandes demais.')
    caminho = Path(caminho or CAMINHO)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix('.tmp')
    tmp.write_text(texto, encoding='utf-8')
    os.replace(tmp, caminho)
    return str(caminho)
