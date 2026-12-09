"""Ponte JS -> Python do Monitor de Faturas. Cada método devolve {"ok": bool, "data"|"error"}
(mesmo contrato do monitor de NFF) e o JS chama via `window.pywebview.api.<método>`.

Guarda o CACHE da view: a única parte cara. Trocar mês, distribuidora ou tela fatia a base em
memória (`indicadores`); só o botão Atualizar volta ao Snowflake. A única outra ida ao Snowflake é a
lista de ordens do botão do card Cadastro divergente (`ordens_cadastro_divergente`), na 1ª vez que alguém
clica; ela tem cache próprio e o Atualizar também o zera.
"""
import threading
import traceback
from datetime import datetime

import webview

import fonte
import indicadores
import ordens
import planilha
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
        # Lista de ordens do botão do card (lida só no 1º clique). O Atualizar a descarta, para a lista
        # seguinte nascer da mesma hora do card.
        self._ordens_df = None
        self._ordens_em = None
        self._trava_ordens = threading.Lock()

    def set_window(self, w):
        self._window = w

    def _base(self, force_refresh=False):
        with self._trava:
            if self._df is None or force_refresh:
                print(f'[api] carregando a view (force_refresh={force_refresh})...', flush=True)
                self._df = indicadores.preparar(fonte.carregar_view())
                self._carregado_em = datetime.now().isoformat(timespec='seconds')
                if force_refresh:
                    self._ordens_df = None   # só o Atualizar: a 1ª carga da base não derruba uma lista já lida
            return self._df

    def _ordens(self):
        with self._trava_ordens:
            if self._ordens_df is None:
                print('[api] carregando a lista de ordens com cadastro divergente...', flush=True)
                self._ordens_df = ordens.preparar(fonte.carregar_ordens())
                self._ordens_em = datetime.now().isoformat(timespec='seconds')
            return self._ordens_df, self._ordens_em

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

    def ordens_cadastro_divergente(self, mes, distribuidoras=None, tipo=None):
        """Botão do card Cadastro divergente: as ordens do mês e do recorte da tela, prontas para o Excel.

        É a única tela que vai ao Snowflake fora da carga da base (1ª vez só; depois usa o cache da lista).
        Confere com o card: `confere` é falso quando as ordens do recorte não são as que o card mostra, e
        a tela avisa em vez de entregar uma lista que contradiz o número."""
        def _f():
            base = self._base()          # a base do card primeiro; a lista é lida depois dela
            lista, lista_em = self._ordens()
            rec = ordens.recortar(lista, mes, distribuidoras, tipo)
            card = ordens.valor_do_card(base, mes, distribuidoras, tipo)
            confere, aviso = ordens.conferir(len(rec), card)
            return {
                'mes': mes,
                'rotulo': indicadores.rotulo_mes(mes),
                'linhas': ordens.linhas_excel(rec),
                'qtd': int(len(rec)),
                'valor_total': ordens.valor_total(rec),
                'card': card,
                'confere': confere,
                'aviso': aviso,
                'lista_em': lista_em,
                'fonte': fonte.nome_fonte(fonte.ler_sql(fonte.SQL_ORDENS_PATH)),
                'colunas_data': ordens.COLUNAS_DATA,
            }
        return _resposta('ordens_cadastro_divergente', _f)

    # --- preferências (não dependem da base: respondem mesmo sem Snowflake) ---
    def preferencias(self):
        return _resposta('preferencias', preferencias.ler)

    def salvar_preferencias(self, prefs):
        return _resposta('salvar_preferencias', lambda: preferencias.gravar(prefs))

    # --- exportação ---
    def exportar_excel(self, linhas, nome_sugerido, info=None, colunas_data=None):
        """Grava `linhas` (montadas na tela, com cabeçalhos legíveis) num .xlsx escolhido no
        diálogo 'Salvar como'. `info` = pares [campo, valor] numa 2ª aba. `colunas_data` = cabeçalhos
        que viram data de verdade no Excel (ver `planilha.gravar_xlsx`)."""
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
            planilha.gravar_xlsx(caminho, linhas, info, colunas_data)
            return {'caminho': caminho, 'linhas': len(linhas)}
        return _resposta('exportar_excel', _f)
