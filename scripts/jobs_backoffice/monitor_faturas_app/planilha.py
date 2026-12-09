"""Grava o .xlsx das exportações do Monitor de Faturas. Sem janela e sem rede (o diálogo "Salvar como" fica
na Api): assim o arquivo é testável sozinho."""
import pandas as pd
from openpyxl.utils import get_column_letter

FORMATO_DATA = 'DD/MM/YYYY'
LARGURA_DATA = 12


def gravar_xlsx(caminho, linhas, info=None, colunas_data=None):
    """Grava `linhas` (dicts com cabeçalhos legíveis) na aba 'Dados' e `info` (pares [campo, valor]) na
    aba 'Info'. O arquivo sai da tela, e sem dizer de quando é a base e qual recorte estava ativo ninguém
    consegue conferir.

    `colunas_data` = cabeçalhos cujo texto 'AAAA-MM-DD' vira data de verdade no Excel (formato dd/mm/aaaa),
    para ordenar e filtrar por data; vazio ou texto inválido fica em branco, nunca vira erro."""
    datas = [c for c in (colunas_data or []) if c in (linhas[0] if linhas else {})]
    with pd.ExcelWriter(caminho, engine='openpyxl') as xw:
        dados = pd.DataFrame(linhas)
        for col in datas:
            dados[col] = pd.to_datetime(dados[col], errors='coerce')
        dados.to_excel(xw, index=False, sheet_name='Dados')
        ws = xw.sheets['Dados']
        ws.freeze_panes = 'B2'   # cabeçalho e 1ª coluna (mês/distribuidora/indicador) fixos
        for i, col in enumerate(dados.columns, start=1):
            letra = get_column_letter(i)
            if col in datas:
                ws.column_dimensions[letra].width = LARGURA_DATA
                for celula in ws[letra][1:]:
                    celula.number_format = FORMATO_DATA
            else:
                ws.column_dimensions[letra].width = _largura(col, dados[col])
        if info:
            pd.DataFrame(info, columns=['Campo', 'Valor']).to_excel(xw, index=False, sheet_name='Info')
            xw.sheets['Info'].column_dimensions['A'].width = 32
            xw.sheets['Info'].column_dimensions['B'].width = 90


def _largura(cabecalho, valores):
    """Largura da coluna no Excel pelo maior texto (cabeçalho ou valor), entre 10 e 48."""
    maior = max([len(str(cabecalho))] + [len(str(v)) for v in valores if v is not None and v == v])
    return max(10, min(48, maior + 2))
