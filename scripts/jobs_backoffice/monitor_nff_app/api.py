import os
import sys
import re
import pandas as pd
import webview
from datetime import datetime

# sobe 2 níveis: monitor_nff_app -> jobs_backoffice -> retail-apps
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import db
import monitor
import config
import parceiros
import resumo
import anotacoes

class Api:
    def __init__(self):
        self._window = None
        # base cacheada (df_merged, df_projetos) — parte cara (Snowflake). O
        # recorte de mês é feito por cima dela via monitor.montar_mes, barato.
        self._cache_base = None
        self._cache_ts = None
        # planilha de contratos dos parceiros (aba Controle_Emissão)
        self._cache_parceiros = None
        # Quick Invoices Usinas: criado na 1ª vez que a tela é usada (ver _qi)
        self._quick_invoices = None
        # Aba Contratos (validação do aluguel): criado na 1ª validação (ver _contratos)
        self._contratos_svc = None
        # Anotações por fatura (SharePoint compartilhado): criado na 1ª vez que são usadas (ver _anot)
        self._anotacoes = None
        db.init_db()
        # "O que mudou desde a última abertura": a visita anterior é lida UMA vez, aqui, antes
        # de qualquer carga desta sessão a sobrescrever (ver _registrar_visita). Fica fixa a
        # sessão toda — recarregar ou auto-atualizar soma mudanças em vez de zerar o aviso.
        try:
            self._visita_anterior = db.ler_visita()
        except Exception as e:
            print(f"[api] visita anterior nao lida: {type(e).__name__}: {e}", flush=True)
            self._visita_anterior = None

    def _base(self, force_refresh=False):
        """Devolve (df_merged, df_projetos), carregando/recarregando do Snowflake
        só quando necessário. Centraliza o cache pra carregar_faturas,
        meses_disponiveis e resumo_dashboard compartilharem a mesma base."""
        if self._cache_base is None or force_refresh:
            print(f"[api] carregando base (force_refresh={force_refresh})...", flush=True)
            self._cache_base = monitor.carregar_base()
            self._cache_ts = datetime.now().isoformat()
            print("[api] base carregada", flush=True)
            self._registrar_historico()
        return self._cache_base

    def _registrar_historico(self):
        """Grava no histórico o que mudou desde a última carga.

        Roda aqui, e não no carregar_faturas, porque o histórico tem que cobrir
        todos os meses da base — não só o que o usuário estiver olhando. Se
        dependesse da navegação, mês que ninguém abriu nunca entraria no log.

        Falha aqui não derruba a carga: o histórico é um registro paralelo, e
        ficar sem app por causa dele seria pior que ficar sem uma linha de log.
        """
        agora = datetime.now().isoformat(timespec="seconds")
        try:
            df_merged, df_projetos = self._cache_base
            total = 0
            for m in monitor.listar_meses(df_merged):
                linhas = monitor.montar_mes(df_merged, df_projetos, m['ano'], m['mes'])
                # O mês do recorte faz parte da identidade da fatura no log:
                # fatura que ainda não chegou não tem competência nem nota.
                mes_painel = f"{m['ano']:04d}-{m['mes']:02d}"
                total += db.registrar_snapshot(linhas, agora, mes_painel)
            print(f"[api] historico: {total} mudancas registradas", flush=True)
        except Exception as e:
            print(f"[api] historico nao registrado: {type(e).__name__}: {e}", flush=True)
        self._registrar_visita(agora)

    def _registrar_visita(self, agora):
        """Grava o instante desta carga e as faturas vencidas dela, para a PRÓXIMA abertura
        comparar. `agora` é o mesmo `observado_em` do histórico (ver db.gravar_visita). Falha
        aqui só desliga o aviso da próxima vez — nunca derruba a carga."""
        try:
            df_merged, df_projetos = self._cache_base
            atuais = monitor.montar_em_aberto(df_merged, df_projetos)
            db.gravar_visita(agora, [db.chave_vencida(l) for l in atuais
                                     if l['Situação Prazo'] == 'Vencida'])
        except Exception as e:
            print(f"[api] visita nao registrada: {type(e).__name__}: {e}", flush=True)

    def resumo_mudancas(self):
        """O que mudou desde a última abertura do app: faturas que chegaram, foram pagas,
        tiveram o valor alterado e as que ficaram vencidas. `desde` None = não há visita
        anterior (primeira abertura com o recurso) e a UI mostra só uma explicação."""
        import traceback
        try:
            antes = self._visita_anterior
            if not antes:
                return {"ok": True, "data": {"desde": None}}
            df_merged, df_projetos = self._base()
            contagem = db.mudancas_desde(antes['ultima_em'])
            atuais = monitor.montar_em_aberto(df_merged, df_projetos)
            novas = db.novas_vencidas(atuais, antes['vencidas'])
            return {"ok": True, "data": {
                "desde": antes['ultima_em'],
                **contagem,
                "novas_vencidas": [{
                    "ACRONIMO": l['ACRONIMO'], "Mês Painel": l['Mês Painel'], "NFF": l['NFF'],
                    "Valor Fatura": float(l['Valor Fatura']) if l.get('Valor Fatura') is not None else None,
                } for l in novas],
            }}
        except Exception as e:
            print(f"[api] ERRO em resumo_mudancas: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def set_window(self, w):
        self._window = w

    # --- NFF ---
    def listar_nffs(self):
        try:
            return {"ok": True, "data": db.listar_todas()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def buscar_nff(self, numero):
        try:
            r = db.buscar((numero or '').strip())
            return {"ok": True, "data": r}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def total_nffs(self):
        try:
            return {"ok": True, "data": db.total_registros()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # --- Histórico ---
    def buscar_historico(self, termo=None, limite=500, incluir_carga_inicial=False,
                         mes_painel=None, desde=None):
        """Mudanças registradas, mais recentes primeiro. `termo` casa com
        acrônimo, projeto ou NFF. A carga inicial fica de fora por padrão.
        `desde` (ISO): só o que foi observado depois — link do aviso do Dashboard."""
        try:
            return {"ok": True, "data": db.buscar_historico(
                termo, limite, incluir_carga_inicial, mes_painel, desde)}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def meses_historico(self):
        """Meses do painel presentes no log, para o filtro da aba."""
        try:
            return {"ok": True, "data": db.meses_historico()}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def resumo_historico(self):
        """Onde o log mora e o que já tem dentro — a aba mostra isso no rodapé
        porque 'onde isso fica salvo?' é a primeira pergunta de quem abre."""
        try:
            return {"ok": True, "data": {
                "caminho": config.get("db_path"),
                "total": db.total_historico(),
                "carga_inicial_em": db.carga_inicial_em(),
            }}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # --- Configuração ---
    def obter_config(self):
        try:
            return {"ok": True, "data": config.como_dict()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def selecionar_arquivo_excel(self):
        """Abre o diálogo de seleção e persiste o caminho escolhido."""
        try:
            atual = config.get("arquivo_excel")
            dir_inicial = os.path.dirname(atual) if atual else ''
            resultado = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                directory=dir_inicial,
                allow_multiple=False,
                file_types=('Planilha Excel (*.xlsm;*.xlsx)', 'Todos os arquivos (*.*)')
            )
            if not resultado:
                return {"ok": True, "data": {"cancelado": True}}
            caminho = resultado if isinstance(resultado, str) else resultado[0]
            config.set_many({"arquivo_excel": caminho})
            return {"ok": True, "data": {"arquivo_excel": caminho}}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def processar_excel(self):
        try:
            arquivo = config.get("arquivo_excel")
            aba = config.get("aba")
            header_linha = int(config.get("header_linha"))
            if not os.path.exists(arquivo):
                return {"ok": False, "error": f"Arquivo não encontrado: {arquivo}"}
            df = pd.read_excel(arquivo, sheet_name=aba, header=header_linha, engine="openpyxl")
            df.columns = df.columns.astype(str).str.strip()

            col = "*Número da NFF"
            if col not in df.columns:
                return {"ok": False, "error": f"Coluna '{col}' não encontrada."}

            serie = df[df[col].notna()][col].astype(str).str.strip()
            serie = serie[~serie.str.contains("Obrigatório|Alterado|▲", case=False, na=False)]
            serie = serie[serie.str.match(r"^[0-9.\-]+$")]
            nffs_planilha = list(serie.unique())

            existentes = db.nffs_existentes()
            novas = [n for n in nffs_planilha if n not in existentes]

            inseridas = db.inserir_nffs(novas, datetime.now().isoformat())

            return {"ok": True, "data": {
                "total_planilha": len(nffs_planilha),
                "ja_registradas": len(existentes),
                "novas": len(novas),
                "inseridas": inseridas
            }}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # --- Faturas ---
    def carregar_faturas(self, ano=None, mes=None, force_refresh=False):
        """Faturas de um mês (ano/mes; default = corrente). Fatia a base
        cacheada — só bate no Snowflake quando a base está vazia ou force_refresh."""
        import traceback
        try:
            print(f"[api] carregar_faturas(ano={ano}, mes={mes}, force_refresh={force_refresh})", flush=True)
            df_merged, df_projetos = self._base(force_refresh)
            registros = monitor.montar_mes(df_merged, df_projetos, ano, mes)
            print(f"[api] montar_mes retornou {len(registros)} registros", flush=True)
            return {"ok": True, "data": registros}
        except Exception as e:
            print(f"[api] ERRO em carregar_faturas: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def carregar_em_aberto(self, meses=monitor.EM_ABERTO_MESES):
        """Faturas vencidas / a vencer em até 2 dias de todos os meses da janela (ver
        monitor.montar_em_aberto). Fatia a base cacheada; não bate no Snowflake. Não é
        cacheado de propósito: 'vencida' depende de hoje, e a conta é barata."""
        import traceback
        try:
            print(f"[api] carregar_em_aberto(meses={meses})", flush=True)
            df_merged, df_projetos = self._base()
            return {"ok": True, "data": monitor.montar_em_aberto(df_merged, df_projetos, meses)}
        except Exception as e:
            print(f"[api] ERRO em carregar_em_aberto: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def meses_disponiveis(self):
        """Meses disponíveis pro seletor da UI (mais recente primeiro)."""
        import traceback
        try:
            df_merged, _ = self._base()
            return {"ok": True, "data": monitor.listar_meses(df_merged)}
        except Exception as e:
            print(f"[api] ERRO em meses_disponiveis: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def ultima_atualizacao(self):
        # ts = quando ESTE app consultou o Snowflake; carga_fw = quando o Snowflake recebeu
        # o FattureWeb (ISO em BRT, ou None). A fatura que a pessoa acabou de inserir no FW
        # só aparece depois da próxima carga_fw, por mais que o app recarregue.
        return {"ok": True, "data": {"ts": self._cache_ts, "carga_fw": monitor.ULTIMA_CARGA_FW}}

    # --- Exportação ---
    def exportar_excel(self, linhas, nome_sugerido, info=None):
        """Recebe a lista de linhas (já filtrada na UI) e grava um .xlsx no
        caminho escolhido pelo usuário via diálogo 'Salvar como'.

        `info` (opcional): lista de pares [campo, valor] gravada numa 2ª aba 'Info'.
        O export reflete a tela (base cacheada + filtros), então sem isso o arquivo
        não diz de que momento é nem o que estava filtrado — foi o que impediu de
        entender por que uma NFF não aparecia num relatório exportado."""
        try:
            if not linhas:
                return {"ok": False, "error": "Nada para exportar."}

            resultado = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=nome_sugerido,
                file_types=('Planilha Excel (*.xlsx)',)
            )
            if not resultado:
                return {"ok": True, "data": {"cancelado": True}}

            caminho = resultado if isinstance(resultado, str) else resultado[0]
            if not caminho.lower().endswith('.xlsx'):
                caminho += '.xlsx'

            df = pd.DataFrame(linhas)
            with pd.ExcelWriter(caminho, engine='openpyxl') as xw:
                df.to_excel(xw, index=False, sheet_name='Dados')
                if info:
                    pd.DataFrame(info, columns=['Campo', 'Valor']).to_excel(
                        xw, index=False, sheet_name='Info'
                    )
                    xw.sheets['Info'].column_dimensions['A'].width = 28
                    xw.sheets['Info'].column_dimensions['B'].width = 60

            return {"ok": True, "data": {"caminho": caminho, "linhas": len(linhas)}}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # --- Quick Invoices Usinas ---
    def _qi(self):
        """Serviço do Quick Invoices, importado só quando a tela é usada: uma dependência
        faltando ali (xlwings, por exemplo) não pode impedir o monitor de abrir."""
        if self._quick_invoices is None:
            import quick_invoices
            self._quick_invoices = quick_invoices.QuickInvoicesService()
        return self._quick_invoices

    def qi_status(self):
        """Pré-requisitos da tela (planilha, xlwings, limites). Barato: não consulta nada."""
        try:
            return {"ok": True, "data": self._qi().status()}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def qi_buscar(self, dias, ate=None):
        """Passo 1: o que iria para a planilha nos últimos `dias` dias. Não grava nada."""
        import traceback
        try:
            print(f"[api] qi_buscar(dias={dias}, ate={ate})", flush=True)
            return {"ok": True, "data": self._qi().buscar(dias, ate)}
        except Exception as e:
            print(f"[api] ERRO em qi_buscar: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def qi_enviar(self, ids):
        """Passo 2: escreve na planilha ADFDI as linhas escolhidas (ids da última busca)."""
        import traceback
        try:
            print(f"[api] qi_enviar({len(ids or [])} linhas)", flush=True)
            return {"ok": True, "data": self._qi().enviar(ids)}
        except Exception as e:
            print(f"[api] ERRO em qi_enviar: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # --- Contratos (validação do aluguel contra a fórmula do contrato) ---
    def _contratos(self):
        """Serviço da aba Contratos, criado na 1ª validação (a conexão com o Snowflake abre aí)."""
        if self._contratos_svc is None:
            import contratos
            self._contratos_svc = contratos.ContratosService()
        return self._contratos_svc

    def contratos_listar(self):
        """Contratos do seletor e seus parâmetros. Não toca no Snowflake: sai de PARAMETROS (contratos.py)."""
        try:
            import contratos
            return {"ok": True, "data": contratos.listar()}
        except Exception as e:
            print(f"[api] ERRO em contratos_listar: {e}", flush=True)
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def contratos_validar(self, contrato_id):
        """Botão Validar: lê da V_VALIDACAO_CONTRATO os meses do contrato escolhido (a conta já vem feita)."""
        import traceback
        try:
            print(f"[api] contratos_validar({contrato_id!r})", flush=True)
            return {"ok": True, "data": self._contratos().validar(contrato_id)}
        except Exception as e:
            print(f"[api] ERRO em contratos_validar: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def contratos_validar_iniciar(self, contrato_id):
        """Botão Validar: começa a leitura em segundo plano e devolve o id para acompanhar o andamento."""
        try:
            print(f"[api] contratos_validar_iniciar({contrato_id!r})", flush=True)
            return {"ok": True, "data": {"job_id": self._contratos().iniciar(contrato_id)}}
        except Exception as e:
            print(f"[api] ERRO em contratos_validar_iniciar: {e}", flush=True)
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def contratos_validar_status(self, job_id):
        """Andamento da validação (etapa, estado no Snowflake, segundos de fila e de execução). Barato: não consulta o banco."""
        try:
            return {"ok": True, "data": self._contratos().status(job_id)}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def contratos_validar_cancelar(self, job_id):
        """Botão Cancelar da validação em andamento."""
        try:
            return {"ok": True, "data": self._contratos().cancelar(job_id)}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # --- Documentações (como cada contrato funciona e como a conta é feita; conteúdo estático) ---
    def documentacao_listar(self):
        """Contratos do filtro da aba Documentações. Não toca no Snowflake."""
        try:
            import documentacao
            return {"ok": True, "data": documentacao.listar()}
        except Exception as e:
            print(f"[api] ERRO em documentacao_listar: {e}", flush=True)
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def documentacao_obter(self, contrato_id):
        """Seções da documentação de um contrato (texto, fórmulas, tabelas)."""
        try:
            import documentacao
            return {"ok": True, "data": documentacao.obter(contrato_id)}
        except Exception as e:
            print(f"[api] ERRO em documentacao_obter({contrato_id!r}): {e}", flush=True)
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # --- Anotações por fatura (compartilhadas pelo SharePoint) ---
    def _anot(self):
        """Serviço de anotações, criado na 1ª vez. A pasta do SharePoint vem do conf (mesmo
        arquivo do Quick Invoices); sem rede o serviço segue só com o disco deste PC."""
        if self._anotacoes is None:
            self._anotacoes = anotacoes.AnotacoesService(get_conf=monitor._get_conf)
        return self._anotacoes

    def _anot_chamar(self, nome, fn, *args):
        import traceback
        try:
            return {"ok": True, "data": fn(*args)}
        except anotacoes.AnotacaoInvalida as e:     # entrada ruim: mensagem direta, sem stack
            return {"ok": False, "error": str(e)}
        except Exception as e:
            print(f"[api] ERRO em {nome}: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def anotacoes_listar(self):
        """Anotações que já estão neste PC (instantâneo, sem rede). A tela abre com isso e
        chama anotacoes_sincronizar em seguida."""
        return self._anot_chamar("anotacoes_listar", lambda: self._anot().listar())

    def anotacoes_sincronizar(self):
        """Sobe as pendentes e baixa as novas do SharePoint. Falha de rede vem como aviso."""
        return self._anot_chamar("anotacoes_sincronizar", lambda: self._anot().sincronizar())

    def anotacao_salvar(self, acronimo, mes_painel, texto):
        return self._anot_chamar("anotacao_salvar", lambda: self._anot().salvar(acronimo, mes_painel, texto))

    def anotacao_excluir(self, evento_id):
        return self._anot_chamar("anotacao_excluir", lambda: self._anot().excluir(evento_id))

    # --- Faturas Parceiro ---
    def _parceiros(self, force_refresh=False):
        """Lê a planilha de contratos. Cache próprio (arquivo local, barato de
        reler, mas relê a cada clique sem isso)."""
        if self._cache_parceiros is None or force_refresh:
            self._cache_parceiros = parceiros.carregar_planilha()
        return self._cache_parceiros

    def carregar_parceiros(self, ano=None, mes=None, force_refresh=False):
        import traceback
        try:
            regs = self._parceiros(force_refresh)
            return {"ok": True, "data": parceiros.filtrar_mes(regs, ano, mes)}
        except Exception as e:
            print(f"[api] ERRO em carregar_parceiros: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def meses_parceiros(self):
        try:
            return {"ok": True, "data": parceiros.listar_meses(self._parceiros())}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def marcar_chegou(self, chave, chegou):
        """Persiste o check de uma linha e atualiza o cache em memória."""
        try:
            parceiros.salvar_marcacao(chave, bool(chegou))
            if self._cache_parceiros:
                for r in self._cache_parceiros:
                    if r["_chave"] == chave:
                        r["Chegou"] = bool(chegou)
                        r["Marcado Em"] = datetime.now().isoformat(timespec="seconds") if chegou else None
                        r["Marcado Por"] = (os.getenv("USERNAME") or "") if chegou else None
            return {"ok": True, "data": {"chave": chave, "chegou": bool(chegou)}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def selecionar_arquivo_contratos(self):
        try:
            atual = config.get("arquivo_contratos")
            resultado = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                directory=os.path.dirname(atual) if atual else '',
                allow_multiple=False,
                file_types=('Planilha Excel (*.xlsx;*.xlsm)', 'Todos os arquivos (*.*)')
            )
            if not resultado:
                return {"ok": True, "data": {"cancelado": True}}
            caminho = resultado if isinstance(resultado, str) else resultado[0]
            config.set_many({"arquivo_contratos": caminho})
            self._cache_parceiros = None
            return {"ok": True, "data": {"arquivo_contratos": caminho}}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def gerar_resumo_dia(self, ano=None, mes=None, meses_em_aberto=monitor.EM_ABERTO_MESES):
        """Texto do "Resumo do dia" (mês mostrado + vencidas/a vencer de todos os meses da janela +
        o que mudou desde a última abertura) para colar no Teams. Só lê a base cacheada."""
        import traceback
        try:
            print(f"[api] gerar_resumo_dia(ano={ano}, mes={mes}, janela={meses_em_aberto})", flush=True)
            hoje = datetime.today()
            ano, mes = ano or hoje.year, mes or hoje.month
            df_merged, df_projetos = self._base()
            linhas = monitor.montar_mes(df_merged, df_projetos, ano, mes)
            em_aberto = monitor.montar_em_aberto(df_merged, df_projetos, meses_em_aberto)
            mud = self.resumo_mudancas()
            texto = resumo.texto_resumo(
                resumo.contar_mes(linhas), linhas, em_aberto, ano, mes,
                mudancas=mud["data"] if mud.get("ok") else None, hoje=hoje,
                base_em=self._cache_ts, carga_fw=monitor.ULTIMA_CARGA_FW,
                meses_janela=int(meses_em_aberto))
            return {"ok": True, "data": texto}
        except Exception as e:
            print(f"[api] ERRO em gerar_resumo_dia: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def resumo_dashboard(self, ano=None, mes=None):
        import traceback
        try:
            print(f"[api] resumo_dashboard(ano={ano}, mes={mes}) chamado", flush=True)
            df_merged, df_projetos = self._base()
            f = monitor.montar_mes(df_merged, df_projetos, ano, mes)
            # a contagem mora em resumo.py: o texto do "Resumo do dia" usa a mesma, e card e
            # texto não podem discordar
            dados = resumo.contar_mes(f)
            dados["total_nffs_db"] = db.total_registros()
            return {"ok": True, "data": dados}
        except Exception as e:
            print(f"[api] ERRO em resumo_dashboard: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def serie_dashboard(self, ano=None, mes=None, n=12):
        """Contagens dos `n` meses até o escolhido, para a variação e a minilinha dos cards (ver
        resumo.serie_dashboard). Fatia a base cacheada: são `n` montar_mes, o que o histórico já
        faz para TODOS os meses a cada carga."""
        import traceback
        try:
            df_merged, df_projetos = self._base()
            hoje = datetime.today()
            ano, mes = (int(ano), int(mes)) if ano and mes else (hoje.year, hoje.month)
            dados = resumo.serie_dashboard(
                ano, mes, monitor.listar_meses(df_merged, hoje),
                lambda a, m: resumo.contar_mes(monitor.montar_mes(df_merged, df_projetos, a, m, hoje)),
                n=int(n), hoje=hoje)
            return {"ok": True, "data": dados}
        except Exception as e:
            print(f"[api] ERRO em serie_dashboard: {e}", flush=True)
            traceback.print_exc()
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}