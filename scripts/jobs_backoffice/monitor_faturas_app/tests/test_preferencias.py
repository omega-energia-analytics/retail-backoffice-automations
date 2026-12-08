"""Preferências da tela: nunca podem impedir o app de abrir."""
import pytest

import preferencias


def test_sem_arquivo_e_sem_preferencia(tmp_path):
    assert preferencias.ler(tmp_path / 'nao_existe.json') == {}


def test_grava_e_le_de_volta_com_acento(tmp_path):
    arq = tmp_path / 'sub' / 'preferencias.json'      # cria a pasta
    prefs = {'detalhe_colunas': ['PCT_FATURADO', 'VALOR_PAGO'], 'detalhe_modo': 'mes', 'nota': 'compensação'}
    preferencias.gravar(prefs, arq)
    assert preferencias.ler(arq) == prefs
    assert not arq.with_suffix('.tmp').exists()       # o temporário vira o arquivo final


@pytest.mark.parametrize('conteudo', ['{quebrado', '["lista", "nao", "objeto"]', ''])
def test_arquivo_ilegivel_vira_sem_preferencia(tmp_path, conteudo):
    arq = tmp_path / 'preferencias.json'
    arq.write_text(conteudo, encoding='utf-8')
    assert preferencias.ler(arq) == {}


def test_recusa_o_que_nao_e_objeto_ou_e_grande_demais(tmp_path):
    with pytest.raises(ValueError):
        preferencias.gravar(['x'], tmp_path / 'p.json')
    with pytest.raises(ValueError):
        preferencias.gravar({'x': 'a' * (preferencias.LIMITE_BYTES + 1)}, tmp_path / 'p.json')
