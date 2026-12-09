"""Gravação do .xlsx das exportações (planilha.py), lendo o arquivo de volta com o openpyxl."""
from datetime import datetime

import openpyxl

import planilha


def _ler(caminho):
    return openpyxl.load_workbook(caminho)


def test_grava_dados_e_info_em_duas_abas(tmp_path):
    caminho = tmp_path / 'a.xlsx'
    planilha.gravar_xlsx(str(caminho), [{'Indicador': 'X', 'Valor': 1.5}], [['Fonte', 'V_X']])
    wb = _ler(caminho)
    assert wb.sheetnames == ['Dados', 'Info']
    assert [c.value for c in wb['Dados'][1]] == ['Indicador', 'Valor']
    assert [c.value for c in wb['Dados'][2]] == ['X', 1.5]
    assert [c.value for c in wb['Info'][2]] == ['Fonte', 'V_X']
    assert wb['Dados'].freeze_panes == 'B2'


def test_sem_info_so_a_aba_de_dados(tmp_path):
    caminho = tmp_path / 'a.xlsx'
    planilha.gravar_xlsx(str(caminho), [{'A': 1}])
    assert _ler(caminho).sheetnames == ['Dados']


def test_coluna_de_data_vira_data_de_verdade_em_dd_mm_aaaa(tmp_path):
    caminho = tmp_path / 'a.xlsx'
    linhas = [{'ID': 'A', 'Vencimento': '2026-11-20'}, {'ID': 'B', 'Vencimento': None},
              {'ID': 'C', 'Vencimento': 'texto invalido'}]
    planilha.gravar_xlsx(str(caminho), linhas, colunas_data=['Vencimento'])
    ws = _ler(caminho)['Dados']
    assert ws['B2'].value == datetime(2026, 11, 20)
    assert ws['B2'].number_format == 'DD/MM/YYYY'
    assert ws['B3'].value is None and ws['B4'].value is None     # vazio ou inválido: em branco, sem erro
    assert ws.column_dimensions['B'].width == planilha.LARGURA_DATA


def test_sem_colunas_de_data_o_texto_fica_texto(tmp_path):
    caminho = tmp_path / 'a.xlsx'
    planilha.gravar_xlsx(str(caminho), [{'Vencimento': '2026-11-20'}])
    assert _ler(caminho)['Dados']['A2'].value == '2026-11-20'


def test_coluna_de_data_que_nao_existe_e_ignorada(tmp_path):
    caminho = tmp_path / 'a.xlsx'
    planilha.gravar_xlsx(str(caminho), [{'A': 1}], colunas_data=['Vencimento'])
    assert _ler(caminho)['Dados']['A2'].value == 1


def test_largura_pelo_maior_texto_entre_10_e_48():
    assert planilha._largura('Ab', ['x']) == 10
    assert planilha._largura('Cabeçalho comprido', ['x']) == len('Cabeçalho comprido') + 2
    assert planilha._largura('A', ['y' * 200]) == 48
    assert planilha._largura('A', [None, float('nan'), 'abc']) == 10
