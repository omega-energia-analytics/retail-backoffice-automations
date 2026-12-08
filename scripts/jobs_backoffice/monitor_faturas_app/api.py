"""Ponte JS -> Python do Monitor de Faturas. Cada método devolve {"ok": bool, "data"|"error"}
(mesmo contrato do monitor de NFF) e o JS chama via `window.pywebview.api.<método>`.

Guarda o CACHE da view: a única parte cara. Trocar mês, distribuidora ou tela fatia a base em
memória (`indicadores`); só o botão Atualizar volta ao Snowflake.
"""
import threading
import traceback
from datetime import datetime

import pandas as pd
import webview
from openpyxl.utils import get_column_letter

import fonte
import indicadores
import preferencias
import resumo


def _resposta(nome, fn):
    try:
        return {'ok': True, 'data': fn()}
    except Exception as e:
        print(f'[api] ERRO em {nome}: {type(e).__name__}: {e}', flush=True)
        traceback.print_exc()
        return {'ok': False, 'error': f'{type(e).__name__}: {e}'}


class Api:
    def __init__(self):
        self._window = None
        self._df = None
        self._carregado_em = None
        # O pywebview atende cada chamada do JS numa thread. Na abertura, duas telas pedindo
        # dados ao mesmo tempo disparariam DOIS logins e duas consultas; a trava faz a segunda
        # esperar a primeira e reaproveitar o cache.
        self._trava = threading.Lock()

    def set_window(self, w):
        self._window = w

    def _base(self, force_refresh=False):
        with self._trava:
            if self._df is None or force_refresh:
                print(f'[api] carregando a view (force_refresh={force_refresh})...', flush=True)
                self._df = indicadores.preparar(fonte.carregar_view())
                self._carregado_em = datetime.now().isoformat(timespec='seconds')
            return self._df

    # --- carga ---
    def carregar(self, force_refresh=False):
        """Abre o app (ou recarrega): base + tudo o que os filtros e os cards precisam saber."""
        def _f():
            df = self._base(force_refresh)
            return {
                'meses': indicadores.listar_meses(df),
                'mes_padrao': indicadores.mes_padrao(df),
                'distribuidoras': indicadores.listar_distribuidoras(df),
                'catalogo': indicadores.catalogo(),
                'carregado_em': self._carregado_em,
                'fonte': fonte.nome_fonte(),
                'linhas': int(len(df)),
            }
        return _resposta('carregar', _f)

    # --- telas (todas fatiam o cache; nenhuma vai ao Snowflake) ---
    # `tipo` = filtro de pessoa: '' (todos), 'PF' ou 'PJ'. Vale em todas as telas.
    def painel(self, mes, distribuidoras=None, tipo=None):
        return _resposta('painel', lambda: indicadores.painel(self._base(), mes, distribuidoras, tipo=tipo))

    def por_distribuidora(self, mes, tipo=None):
        return _resposta('por_distribuidora', lambda: indicadores.por_distribuidora(self._base(), mes, tipo=tipo))

    def evolucao(self, coluna, distribuidoras=None, ate_mes=None, n_meses=12, tipo=None):
        return _resposta('evolucao', lambda: indicadores.evolucao(
            self._base(), coluna, distribuidoras, ate_mes, n_meses, tipo=tipo))

    def mes_a_mes(self, distribuidoras=None, ate_mes=None, n_meses=12, tipo=None):
        return _resposta('mes_a_mes', lambda: indicadores.mes_a_mes(
            self._base(), distribuidoras, ate_mes, n_meses, tipo=tipo))

    def resumo_texto(self, mes, distribuidoras=None, tipo=None):
        """Texto do "Copiar resumo" (Visão geral) para colar no Teams. Só lê o cache."""
        return _resposta('resumo_texto', lambda: resumo.texto_resumo(
            self._base(), mes, distribuidoras, base_em=self._carregado_em, tipo=tipo))

    # --- preferências (não dependem da base: respondem mesmo sem Snowflake) ---
    def preferencias(self):
        return _resposta('preferencias', preferencias.ler)

    def salvar_preferencias(self, prefs):
        return _resposta('salvar_preferencias', lambda: preferencias.gravar(prefs))

    # --- exportação ---
    def exportar_excel(self, linhas, nome_sugerido, info=None):
        """Grava `linhas` (montadas na tela, com cabeçalhos legíveis) num .xlsx escolhido no
        diálogo 'Salvar como'. `info` = pares [campo, valor] numa 2ª aba: o arquivo sai da tela,
        e sem dizer de quando é a base e qual recorte estava ativo ninguém consegue conferir."""
        def _f():
            if not linhas:
                raise ValueError('Nada para exportar.')
            resultado = self._window.create_file_dialog(
                webview.SAVE_DIALOG, save_filename=nome_sugerido,
                file_types=('Planilha Excel (*.xlsx)',))
            if not resultado:
                return {'cancelado': True}
            caminho = resultado if isinstance(resultado, str) else resultado[0]
            if not caminho.lower().endswith('.xlsx'):
                caminho += '.xlsx'
            with pd.ExcelWriter(caminho, engine='openpyxl') as xw:
                dados = pd.DataFrame(linhas)
                dados.to_excel(xw, index=False, sheet_name='Dados')
                ws = xw.sheets['Dados']
                ws.freeze_panes = 'B2'   # cabeçalho e 1ª coluna (mês/distribuidora/indicador) fixos
                for i, col in enumerate(dados.columns, start=1):
                    ws.column_dimensions[get_column_letter(i)].width = _largura(col, dados[col])
                if info:
                    pd.DataFrame(info, columns=['Campo', 'Valor']).to_excel(xw, index=False, sheet_name='Info')
                    xw.sheets['Info'].column_dimensions['A'].width = 32
                    xw.sheets['Info'].column_dimensions['B'].width = 90
            return {'caminho': caminho, 'linhas': len(linhas)}
        return _resposta('exportar_excel', _f)


def _largura(cabecalho, valores):
    """Largura da coluna no Excel pelo maior texto (cabeçalho ou valor), entre 10 e 48."""
    maior = max([len(str(cabecalho))] + [len(str(v)) for v in valores if v is not None and v == v])
    return max(10, min(48, maior + 2))
