"""Testes das anotações por fatura (anotacoes.py).

Nada aqui toca rede nem a pasta real do SharePoint: o SharePoint é um dict em memória (`FakeSP`) e
cada "máquina" é uma pasta local diferente — é assim que se simula duas pessoas vendo a mesma coisa.

O que estes testes protegem, em uma frase: **duas pessoas olhando a mesma fatura veem as mesmas
anotações, e nenhuma anotação se perde por falha de rede**.
"""
import json
import re
from datetime import date

import pytest

import anotacoes
from anotacoes import AnotacaoInvalida, AnotacoesService
from app import quick_invoices_log as qlog

CONF = {"model_parameters": {
    "input_files": {"shp": {"drive_id": "drive-x"}},
    "anotacoes_monitor_nff": {"pasta_shp": "pasta/anotacoes"},
}}


class FakeSP:
    """SharePoint em memória: nome do arquivo -> bytes. Conta downloads e simula queda de rede."""

    def __init__(self):
        self.arquivos = {}
        self.sem_rede = False
        self.upload_falha = False
        self.downloads = []

    def token(self):
        if self.sem_rede:
            raise ConnectionError("sem rede")
        return "token"

    def upload_factory(self, token, drive_id, pasta_shp):
        def upload(nome, conteudo):
            if self.upload_falha:
                raise OSError("PUT falhou")
            self.arquivos[nome] = conteudo
        return upload

    def baixar(self, token, drive_id, pasta_shp, desde=None, cache=None):
        saida = []
        for nome in sorted(self.arquivos):
            dia = qlog._data_do_nome(nome)
            if desde and dia and dia < desde:
                continue
            if nome not in cache:
                self.downloads.append(nome)
                cache[nome] = json.loads(self.arquivos[nome])
            saida.append(cache[nome])
        return saida


@pytest.fixture
def sp():
    return FakeSP()


def maquina(tmp_path, sp, nome, conf=CONF, **kw):
    """Uma 'máquina': pasta local própria + o mesmo SharePoint."""
    return AnotacoesService(
        get_conf=lambda: conf, pasta=tmp_path / nome, token_fn=sp.token,
        upload_factory=sp.upload_factory, baixar_fn=sp.baixar, **kw)


def textos(estado):
    return [n["texto"] for n in estado["notas"]]


# ---------------------------------------------------------------------------
# Lógica pura
# ---------------------------------------------------------------------------

def test_nota_tem_id_que_o_filtro_por_data_do_sharepoint_entende():
    n = anotacoes.montar_nota("GO-RIQ-01", "2026-11", "  cobrei a distribuidora  ", usuario="ana", maquina="pc1")
    assert re.match(r"^\d{8}T\d{6}_ana_pc1_[0-9a-f]{6}$", n["evento_id"])
    assert qlog._data_do_nome(n["evento_id"] + ".json") is not None   # é o que filtra a janela sem baixar
    assert (n["tipo"], n["acronimo"], n["mes_painel"], n["texto"], n["autor"]) == (
        "nota", "GO-RIQ-01", "2026-11", "cobrei a distribuidora", "ana")


def test_ids_de_notas_no_mesmo_segundo_nao_colidem():
    ids = {anotacoes.montar_nota("A", "2026-11", "x")["evento_id"] for _ in range(50)}
    assert len(ids) == 50


@pytest.mark.parametrize("acr,mes,texto", [
    ("A", "2026-11", ""),            # vazia
    ("A", "2026-11", "   \n "),      # só espaço
    ("A", "2026-11", "x" * 1001),    # acima do limite
    ("A", "2026-13", "ok"),          # mês inexistente
    ("A", "11/2026", "ok"),          # formato da tela, não o da chave
    ("", "2026-11", "ok"),           # sem acrônimo
    (None, "2026-11", "ok"),
])
def test_nota_invalida_e_recusada(acr, mes, texto):
    with pytest.raises(AnotacaoInvalida):
        anotacoes.montar_nota(acr, mes, texto)


def test_texto_no_limite_passa():
    assert len(anotacoes.montar_nota("A", "2026-11", "x" * 1000)["texto"]) == 1000


def _ev(i, texto="t", acr="A", mes="2026-11", criado="2026-12-01T10:00:00-03:00", **kw):
    base = {"tipo": "nota", "evento_id": i, "acronimo": acr, "mes_painel": mes, "texto": texto,
            "autor": "ana", "criado_em": criado}
    base.update(kw)
    return base


def test_consolidar_ordena_da_mais_antiga_para_a_mais_nova():
    notas = anotacoes.consolidar([_ev("b", "segunda", criado="2026-12-01T11:00:00-03:00"),
                                  _ev("a", "primeira", criado="2026-12-01T10:00:00-03:00")])
    assert [n["texto"] for n in notas] == ["primeira", "segunda"]


def test_consolidar_conta_o_mesmo_evento_uma_vez_so():
    # o mesmo arquivo lido do disco e do SharePoint
    assert len(anotacoes.consolidar([_ev("a"), _ev("a")])) == 1


def test_consolidar_exclusao_esconde_a_nota_e_vale_mesmo_chegando_antes():
    exclusao = {"tipo": "exclusao", "evento_id": "z", "alvo": "a", "acronimo": "A", "mes_painel": "2026-11"}
    assert anotacoes.consolidar([_ev("a"), exclusao]) == []
    assert anotacoes.consolidar([exclusao, _ev("a")]) == []     # ordem de chegada não importa
    assert [n["evento_id"] for n in anotacoes.consolidar([_ev("a"), _ev("b"), exclusao])] == ["b"]


def test_consolidar_ignora_arquivo_estranho_sem_derrubar_a_tela():
    lixo = [None, "texto", 3, {}, {"evento_id": "x"}, {"evento_id": "y", "tipo": "nota"},
            _ev("t", tipo="outra_coisa"), _ev("v", texto="   "), _ev("ok", "boa")]
    assert [n["texto"] for n in anotacoes.consolidar(lixo)] == ["boa"]


def test_consolidar_marca_as_pendentes():
    notas = anotacoes.consolidar([_ev("a"), _ev("b")], pendentes={"b"})
    assert {n["evento_id"]: n["pendente"] for n in notas} == {"a": False, "b": True}


# ---------------------------------------------------------------------------
# Serviço: disco + SharePoint
# ---------------------------------------------------------------------------

def test_salvar_sobe_ao_sharepoint_e_move_para_enviados(tmp_path, sp):
    m = maquina(tmp_path, sp, "isra")
    est = m.salvar("GO-RIQ-01", "2026-11", "prometeram a 2ª via para quarta")
    assert est["status"] == "ok" and est["pendentes"] == 0 and est["avisos"] == []
    assert textos(est) == ["prometeram a 2ª via para quarta"]
    assert est["notas"][0]["pendente"] is False
    assert len(sp.arquivos) == 1                                   # chegou ao SharePoint
    assert not list((tmp_path / "isra" / "pendentes").glob("*.json"))
    assert len(list((tmp_path / "isra" / "enviados").glob("*.json"))) == 1


def test_sem_rede_a_nota_fica_salva_e_visivel_para_quem_escreveu(tmp_path, sp):
    sp.sem_rede = True
    m = maquina(tmp_path, sp, "isra")
    est = m.salvar("GO-RIQ-01", "2026-11", "liguei hoje")
    assert est["status"] == "pendente"
    assert textos(est) == ["liguei hoje"] and est["notas"][0]["pendente"] is True
    assert est["pendentes"] == 1 and est["avisos"]
    assert sp.arquivos == {}
    # mesmo reabrindo o app (serviço novo na mesma pasta), a nota continua lá
    assert textos(maquina(tmp_path, sp, "isra").listar()) == ["liguei hoje"]


def test_pendente_sobe_no_proximo_sincronismo_e_nao_duplica(tmp_path, sp):
    sp.sem_rede = True
    m = maquina(tmp_path, sp, "isra")
    m.salvar("GO-RIQ-01", "2026-11", "liguei hoje")
    sp.sem_rede = False
    est = m.sincronizar()
    assert est["pendentes"] == 0 and est["avisos"] == []
    assert len(sp.arquivos) == 1
    assert textos(est) == ["liguei hoje"] and est["notas"][0]["pendente"] is False   # uma só, não duas
    assert est["sincronizado_em"]


def test_falha_do_upload_deixa_pendente_sem_perder(tmp_path, sp):
    sp.upload_falha = True
    est = maquina(tmp_path, sp, "isra").salvar("A", "2026-11", "x")
    assert est["status"] == "pendente" and est["pendentes"] == 1
    assert "continua pendente" in est["avisos"][0]


def test_duas_pessoas_veem_as_mesmas_anotacoes(tmp_path, sp):
    isra, neiva = maquina(tmp_path, sp, "isra"), maquina(tmp_path, sp, "neiva")
    isra.salvar("GO-RIQ-01", "2026-11", "da isra")
    # a Neiva só vê depois de sincronizar — não é ao vivo
    assert textos(neiva.listar()) == []
    assert textos(neiva.sincronizar()) == ["da isra"]
    neiva.salvar("GO-RIQ-01", "2026-11", "da neiva")
    ambas = isra.sincronizar()
    assert textos(ambas) == ["da isra", "da neiva"]
    assert textos(neiva.listar()) == ["da isra", "da neiva"]


def test_excluir_vale_para_todos_e_o_arquivo_da_nota_continua_no_sharepoint(tmp_path, sp):
    isra, neiva = maquina(tmp_path, sp, "isra"), maquina(tmp_path, sp, "neiva")
    isra.salvar("A", "2026-11", "errada")
    isra.salvar("A", "2026-11", "certa")
    errada = next(n for n in neiva.sincronizar()["notas"] if n["texto"] == "errada")
    est = neiva.excluir(errada["evento_id"])
    assert est["status"] == "ok" and textos(est) == ["certa"]
    assert textos(isra.sincronizar()) == ["certa"]                       # a Isra também deixa de ver
    assert len(sp.arquivos) == 3                                          # 2 notas + 1 exclusão: nada foi apagado
    assert any(json.loads(c)["tipo"] == "nota" and json.loads(c)["texto"] == "errada"
               for c in sp.arquivos.values())


def test_excluir_nota_inexistente_diz_o_que_houve(tmp_path, sp):
    with pytest.raises(AnotacaoInvalida, match="não encontrada"):
        maquina(tmp_path, sp, "isra").excluir("nao-existe")


def test_o_que_ja_foi_baixado_nao_baixa_de_novo_nem_reabrindo_o_app(tmp_path, sp):
    isra, neiva = maquina(tmp_path, sp, "isra"), maquina(tmp_path, sp, "neiva")
    isra.salvar("A", "2026-11", "um")
    isra.salvar("A", "2026-11", "dois")
    neiva.sincronizar()
    assert len(sp.downloads) == 2
    neiva.sincronizar()
    assert len(sp.downloads) == 2                                         # cache em memória
    reaberto = maquina(tmp_path, sp, "neiva")                             # serviço novo, mesma pasta
    assert textos(reaberto.sincronizar()) == ["um", "dois"]
    assert len(sp.downloads) == 2                                         # cache em disco (enviados/)
    isra.salvar("A", "2026-11", "tres")
    reaberto.sincronizar()
    assert len(sp.downloads) == 3                                         # só o novo baixa


def test_o_que_a_propria_maquina_enviou_nao_e_baixado_de_volta(tmp_path, sp):
    m = maquina(tmp_path, sp, "isra")
    m.salvar("A", "2026-11", "x")
    m.sincronizar()
    assert sp.downloads == []


def test_listar_nao_usa_rede(tmp_path, sp):
    m = maquina(tmp_path, sp, "isra")
    m.salvar("A", "2026-11", "x")
    sp.sem_rede = True       # token_fn passa a levantar: listar() não pode chamá-lo
    assert textos(maquina(tmp_path, sp, "isra").listar()) == ["x"]


def test_sincronizar_sem_rede_avisa_e_mantem_o_que_ja_tem(tmp_path, sp):
    m = maquina(tmp_path, sp, "isra")
    m.salvar("A", "2026-11", "x")
    sp.sem_rede = True
    est = m.sincronizar()
    assert textos(est) == ["x"]
    assert "Não consegui sincronizar" in est["avisos"][0] and est["sincronizado_em"] is None


def test_conf_sem_a_pasta_nova_vira_aviso_entendivel_e_nota_fica_pendente(tmp_path, sp):
    conf_antigo = {"model_parameters": {"input_files": {"shp": {"drive_id": "d"}}}}
    m = maquina(tmp_path, sp, "isra", conf=conf_antigo)
    est = m.salvar("A", "2026-11", "x")
    assert est["status"] == "pendente" and textos(est) == ["x"]
    assert "não configurada" in est["avisos"][0] and "anotacoes_monitor_nff" in est["avisos"][0]


def test_anotacao_fora_da_janela_nao_e_lida_nem_baixada(tmp_path, sp):
    antiga = _ev("20240101T100000_ana_pc_abc123", "de 2024")
    recente = _ev("20261201T100000_ana_pc_def456", "de ontem")
    sp.arquivos["20240101T100000_ana_pc_abc123.json"] = json.dumps(antiga).encode()
    sp.arquivos["20261201T100000_ana_pc_def456.json"] = json.dumps(recente).encode()
    m = maquina(tmp_path, sp, "isra", hoje_fn=lambda: date(2026, 12, 2))
    assert textos(m.sincronizar()) == ["de ontem"]
    assert sp.downloads == ["20261201T100000_ana_pc_def456.json"]        # a antiga nem foi baixada


def test_arquivo_corrompido_na_pasta_local_nao_derruba(tmp_path, sp):
    m = maquina(tmp_path, sp, "isra")
    m.salvar("A", "2026-11", "x")
    (tmp_path / "isra" / "pendentes").mkdir(exist_ok=True)
    (tmp_path / "isra" / "pendentes" / "20261201T100000_ana_pc_zzzzzz.json").write_text("{nao e json", encoding="utf-8")
    assert textos(m.listar()) == ["x"]


def test_texto_com_acento_e_quebra_de_linha_sobrevive_ao_ciclo_completo(tmp_path, sp):
    isra, neiva = maquina(tmp_path, sp, "isra"), maquina(tmp_path, sp, "neiva")
    isra.salvar("A", "2026-11", "Ligação às 14h\nprometeram a 2ª via — conferir")
    assert textos(neiva.sincronizar()) == ["Ligação às 14h\nprometeram a 2ª via — conferir"]
