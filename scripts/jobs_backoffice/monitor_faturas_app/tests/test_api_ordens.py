"""Api do botão do card Cadastro divergente, com o Snowflake simulado (monkeypatch em `fonte`).

A Api é a camada pywebview, sem teste de janela; aqui se testa a parte que não é janela: o cache da lista,
a conferência com o card, a falha isolada da lista e o Excel gravado pelo `exportar_excel`."""
from types import SimpleNamespace

import openpyxl
import pandas as pd
import pytest

pytest.importorskip('webview')

import api as api_mod                      # noqa: E402
import fonte                               # noqa: E402
from test_ordens import card, ordem        # noqa: E402


class Snow:
    """Dobra de `fonte`: devolve a view agregada e a lista, e conta quantas vezes cada uma foi lida."""

    def __init__(self, monkeypatch, cards, ordens_):
        self.leituras_view = self.leituras_ordens = 0
        self.erro_ordens = None
        self.cards, self.ordens_ = cards, ordens_
        monkeypatch.setattr(fonte, 'carregar_view', self._view)
        monkeypatch.setattr(fonte, 'carregar_ordens', self._lista)

    def _view(self):
        self.leituras_view += 1
        return pd.DataFrame(self.cards)

    def _lista(self):
        self.leituras_ordens += 1
        if self.erro_ordens:
            raise self.erro_ordens
        return pd.DataFrame(self.ordens_)


CARDS = [card('2026-11', 'COELBA', 'PF', 2), card('2026-11', 'CELPE', 'PJ', 1)]
ORDENS = [ordem(id_='A', dist='COELBA', tipo='PF'), ordem(id_='B', dist='COELBA', tipo='PF', venc='2026-11-05'),
          ordem(id_='C', dist='CELPE', tipo='PJ')]


@pytest.fixture
def snow(monkeypatch):
    return Snow(monkeypatch, CARDS, ORDENS)


def test_devolve_a_lista_do_recorte_conferida_com_o_card(snow):
    r = api_mod.Api().ordens_cadastro_divergente('2026-11')
    assert r['ok']
    d = r['data']
    assert (d['qtd'], d['card'], d['confere'], d['aviso']) == (3, 3, True, '')
    assert d['rotulo'] == 'nov/2026'
    assert d['colunas_data'] == ['Vencimento']
    assert d['fonte'] == 'RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS_CADASTRO_DIVERGENTE'
    # mais urgente primeiro (B vence antes); no mesmo dia, por distribuidora (CELPE antes de COELBA)
    assert [l['ID da ordem de pagamento'] for l in d['linhas']] == ['B', 'C', 'A']
    assert d['valor_total'] == 300.0


def test_respeita_distribuidora_e_tipo_da_tela(snow):
    a = api_mod.Api()
    d = a.ordens_cadastro_divergente('2026-11', ['COELBA'], 'PF')['data']
    assert (d['qtd'], d['card'], d['confere']) == (2, 2, True)
    d = a.ordens_cadastro_divergente('2026-11', None, 'PJ')['data']
    assert (d['qtd'], d['card'], d['confere']) == (1, 1, True)


def test_mes_sem_ordem_devolve_lista_vazia_que_confere(snow):
    d = api_mod.Api().ordens_cadastro_divergente('2026-09')['data']
    assert (d['qtd'], d['card'], d['confere'], d['linhas'], d['valor_total']) == (0, 0, True, [], None)


def test_avisa_quando_o_card_nao_bate_com_a_lista(monkeypatch):
    # card com a base antiga (2 ordens) e a lista já com a 3ª
    snow = Snow(monkeypatch, [card('2026-11', 'COELBA', 'PF', 2)], ORDENS[:3])
    d = api_mod.Api().ordens_cadastro_divergente('2026-11', ['COELBA'])['data']
    assert (d['qtd'], d['card'], d['confere']) == (2, 2, True)
    d = api_mod.Api().ordens_cadastro_divergente('2026-11')['data']
    assert (d['qtd'], d['card'], d['confere']) == (3, 2, False)
    assert '3' in d['aviso'] and '2' in d['aviso'] and 'Atualizar' in d['aviso']
    assert snow.leituras_ordens == 2        # duas Api, duas leituras (cache é por Api)


def test_a_lista_e_lida_uma_vez_e_o_atualizar_a_descarta(snow):
    a = api_mod.Api()
    a.ordens_cadastro_divergente('2026-11')
    a.ordens_cadastro_divergente('2026-11', ['CELPE'])
    assert (snow.leituras_view, snow.leituras_ordens) == (1, 1)
    a.carregar(force_refresh=True)
    a.ordens_cadastro_divergente('2026-11')
    assert (snow.leituras_view, snow.leituras_ordens) == (2, 2)


def test_abrir_o_app_nao_le_a_lista(snow):
    r = api_mod.Api().carregar()
    assert r['ok'] and snow.leituras_ordens == 0
    assert [c for c in r['data']['catalogo']['cards'] if c['lista']][0]['col'] == 'QTD_FATURAS_CADASTRO_DIVERGENTE'


def test_falha_na_lista_nao_derruba_o_resto_do_app(snow):
    snow.erro_ordens = RuntimeError('sem acesso a V_MONITOR_FATURAS_CADASTRO_DIVERGENTE')
    a = api_mod.Api()
    r = a.ordens_cadastro_divergente('2026-11')
    assert not r['ok'] and 'sem acesso' in r['error']
    assert a.painel('2026-11')['ok']                  # cards e telas seguem de pé
    snow.erro_ordens = None
    assert a.ordens_cadastro_divergente('2026-11')['ok']   # e o botão volta a funcionar na próxima


def test_exportar_excel_grava_a_lista_com_data_de_verdade(snow, tmp_path):
    a = api_mod.Api()
    d = a.ordens_cadastro_divergente('2026-11')['data']
    destino = tmp_path / 'lista.xlsx'
    a.set_window(SimpleNamespace(create_file_dialog=lambda *args, **kw: str(destino)))
    r = a.exportar_excel(d['linhas'], 'x.xlsx', [['Fonte', d['fonte']]], d['colunas_data'])
    assert r['ok'] and r['data']['linhas'] == 3
    ws = openpyxl.load_workbook(destino)['Dados']
    cab = [c.value for c in ws[1]]
    col = cab.index('Vencimento') + 1
    assert ws.cell(row=2, column=col).number_format == 'DD/MM/YYYY'
    assert ws.cell(row=2, column=col).value.date().isoformat() == '2026-11-05'


def test_exportar_excel_cancelado_nao_grava(snow, tmp_path):
    a = api_mod.Api()
    a.set_window(SimpleNamespace(create_file_dialog=lambda *args, **kw: None))
    assert a.exportar_excel([{'A': 1}], 'x.xlsx')['data'] == {'cancelado': True}
    assert not list(tmp_path.iterdir())


def test_a_lista_nao_muda_o_que_os_cards_mostram(snow):
    a = api_mod.Api()
    antes = a.painel('2026-11')['data']['valores']
    a.ordens_cadastro_divergente('2026-11')
    assert a.painel('2026-11')['data']['valores'] == antes
