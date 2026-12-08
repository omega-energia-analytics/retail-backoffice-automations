"""Anotações por fatura — compartilhadas entre quem usa o monitor, pelo SharePoint.

POR QUE EXISTE
    A rotina de cobrança tem coisas que o dado não guarda: "liguei na distribuidora, prometeram
    a 2ª via para quarta", "valor divergente já avisado ao fiscal". Num SQLite local só quem
    anotou enxerga; duas pessoas olhando a mesma fatura precisam ver a mesma coisa.

O PRINCÍPIO É O DO LOG DO QUICK INVOICES (app/quick_invoices_log.py), de propósito
    - UM ARQUIVO JSON IMUTÁVEL POR EVENTO, com nome único (data_usuário_máquina_sufixo). Ninguém
      edita arquivo de ninguém, então não existe conflito de escrita — que é o motivo de NÃO usar
      SQLite em pasta compartilhada/OneDrive (dois escritores corrompem o arquivo).
    - LOCAL PRIMEIRO: grava em `pendentes/`, sobe pelo Graph e move para `enviados/`. Falha de rede
      deixa o arquivo pendente e ele sobe na próxima vez; nunca se perde. Quem escreveu vê a nota
      na hora, mesmo sem SharePoint.
    - LEITURA listando a pasta; o nome do arquivo (com a data) filtra a janela antes de baixar, e
      o que já veio fica em `enviados/` — só o que é novo baixa. O arquivo é imutável, então o
      cache por nome nunca fica velho.
    - AUTH do app (client_credentials, .env): quem escreve é o app. O autor vai dentro do JSON,
      vindo do usuário do Windows — serve para anotação interna, NÃO é trilha de auditoria.

OS EVENTOS (editar/apagar = evento novo, porque arquivo não se altera)
    nota      — texto de uma anotação numa fatura (chave: acrônimo + mês do painel).
    exclusao  — esconde a nota `alvo` (qualquer pessoa pode). O arquivo da nota continua lá; a
                tela é a junção dos eventos (`consolidar`). Para corrigir, escreve-se outra nota.

POR QUE ACRÔNIMO + MÊS DO PAINEL, E NÃO A NFF
    A nota de cobrança nasce ANTES da NFF existir ("a fatura não chegou, cobrei a distribuidora").
    Chave com NFF perderia a anotação no dia em que a nota chega — o mesmo problema de órfã que o
    histórico resolve com `_adotar_sem_nff`. Aqui a chave é só (acrônimo, mês).

PASTA PRÓPRIA NO SHAREPOINT
    Separada de `log_quickinvoices`: o `baixar_logs_sharepoint` baixa TODO .json de lá e o KPI 1
    lê esse log. Misturar formatos desperdiçaria download e arriscaria o KPI.

NUNCA DERRUBA O MONITOR
    Falha de rede/Graph vira aviso e o evento fica pendente. Só deixa de gravar o evento se nem o
    arquivo local pôde ser escrito — e aí a UI mostra o erro.
"""
import getpass
import json
import os
import platform
import re
import sys
import threading
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

# monitor_nff_app -> jobs_backoffice -> scripts (onde mora app/)
_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

from app import quick_invoices_log as qlog  # noqa: E402  (precisa do sys.path acima)

import config  # noqa: E402

VERSAO_FORMATO = 1
TIPO_NOTA = "nota"
TIPO_EXCLUSAO = "exclusao"

# Anotação mais antiga que isso não é lida. O filtro é pelo nome do arquivo (data do evento) e
# acontece ANTES do download. Quem abre um mês antigo dentro da janela ainda vê as notas dele.
JANELA_DIAS = 365
MAX_TEXTO = 1000

_RE_MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class AnotacaoInvalida(ValueError):
    """Entrada que a tela não deveria ter mandado (texto vazio, mês malformado...)."""


# ---------------------------------------------------------------------------
# Lógica pura (testável sem disco nem rede)
# ---------------------------------------------------------------------------

def validar_texto(texto):
    t = (texto or "").strip()
    if not t:
        raise AnotacaoInvalida("A anotação está vazia.")
    if len(t) > MAX_TEXTO:
        raise AnotacaoInvalida(f"A anotação tem {len(t)} caracteres; o limite é {MAX_TEXTO}.")
    return t


def validar_chave(acronimo, mes_painel):
    a = (acronimo or "").strip()
    if not a:
        raise AnotacaoInvalida("Falta o acrônimo da usina.")
    if not _RE_MES.match(mes_painel or ""):
        raise AnotacaoInvalida(f"Mês do painel inválido: {mes_painel!r} (esperado AAAA-MM).")
    return a, mes_painel


def _novo_id(agora, usuario, maquina):
    # Mesmo formato do run_id do Quick Invoices: começa com AAAAMMDDTHHMMSS_, que é o que
    # qlog._data_do_nome lê para filtrar por data sem baixar o arquivo.
    return "_".join([
        agora.strftime("%Y%m%dT%H%M%S"),
        qlog._seguro_para_arquivo(usuario),
        qlog._seguro_para_arquivo(maquina),
        uuid.uuid4().hex[:6],
    ])


def montar_nota(acronimo, mes_painel, texto, usuario=None, maquina=None, agora=None):
    acronimo, mes_painel = validar_chave(acronimo, mes_painel)
    texto = validar_texto(texto)
    agora = agora or datetime.now().astimezone()
    usuario = usuario or getpass.getuser()
    maquina = maquina or platform.node()
    return {
        "versao": VERSAO_FORMATO,
        "tipo": TIPO_NOTA,
        "evento_id": _novo_id(agora, usuario, maquina),
        "criado_em": agora.isoformat(timespec="microseconds"),
        "autor": usuario,
        "maquina": maquina,
        "acronimo": acronimo,
        "mes_painel": mes_painel,
        "texto": texto,
    }


def montar_exclusao(alvo, acronimo, mes_painel, usuario=None, maquina=None, agora=None):
    """Evento que esconde a nota `alvo`. Leva acrônimo/mês só para quem abrir o arquivo entender."""
    acronimo, mes_painel = validar_chave(acronimo, mes_painel)
    if not alvo:
        raise AnotacaoInvalida("Falta o identificador da anotação a excluir.")
    agora = agora or datetime.now().astimezone()
    usuario = usuario or getpass.getuser()
    maquina = maquina or platform.node()
    return {
        "versao": VERSAO_FORMATO,
        "tipo": TIPO_EXCLUSAO,
        "evento_id": _novo_id(agora, usuario, maquina),
        "criado_em": agora.isoformat(timespec="microseconds"),
        "autor": usuario,
        "maquina": maquina,
        "acronimo": acronimo,
        "mes_painel": mes_painel,
        "alvo": alvo,
    }


def consolidar(eventos, pendentes=frozenset()):
    """Junta os eventos na lista de notas que a tela mostra.

    - O mesmo evento vindo de duas fontes (disco e SharePoint) conta uma vez só (por `evento_id`).
    - `exclusao` esconde a nota `alvo`, mesmo que o evento de exclusão chegue antes da nota.
    - Evento que não é dict, sem id ou de tipo desconhecido é ignorado: um arquivo estranho na
      pasta não pode derrubar a tela de todo mundo.
    - Ordem: mais antiga primeiro (`criado_em`, desempate pelo id), que é como se lê uma conversa.
      `criado_em` tem microssegundos de propósito: com precisão de segundo, duas notas seguidas
      empatavam e o desempate pelo id (aleatório) embaralhava a conversa.
    - `pendente`: o arquivo ainda não subiu ao SharePoint (só esta máquina o enxerga).
    """
    unicos = {}
    for ev in eventos:
        if isinstance(ev, dict) and ev.get("evento_id"):
            unicos[ev["evento_id"]] = ev
    excluidas = {ev.get("alvo") for ev in unicos.values() if ev.get("tipo") == TIPO_EXCLUSAO}
    notas = []
    for ev in unicos.values():
        if ev.get("tipo") != TIPO_NOTA or ev["evento_id"] in excluidas:
            continue
        if not ev.get("acronimo") or not ev.get("mes_painel") or not (ev.get("texto") or "").strip():
            continue
        notas.append({
            "evento_id": ev["evento_id"],
            "acronimo": ev["acronimo"],
            "mes_painel": ev["mes_painel"],
            "texto": ev["texto"],
            "autor": ev.get("autor") or "",
            "criado_em": ev.get("criado_em") or "",
            "pendente": ev["evento_id"] in pendentes,
        })
    notas.sort(key=lambda n: (n["criado_em"], n["evento_id"]))
    return notas


# ---------------------------------------------------------------------------
# Disco
# ---------------------------------------------------------------------------

def pasta_local():
    return Path(config.get("pasta_anotacoes"))


def salvar_local(evento, pasta):
    destino = Path(pasta) / "pendentes"
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / f"{evento['evento_id']}.json"
    arquivo.write_text(json.dumps(evento, ensure_ascii=False, indent=2), encoding="utf-8")
    return arquivo


def _ler_dir(pasta, desde=None):
    """{nome do arquivo: evento} de uma subpasta. JSON corrompido é ignorado."""
    saida = {}
    if not Path(pasta).is_dir():
        return saida
    for arquivo in sorted(Path(pasta).glob("*.json")):
        dia = qlog._data_do_nome(arquivo.name)
        if desde and dia and dia < desde:
            continue
        try:
            saida[arquivo.name] = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return saida


# ---------------------------------------------------------------------------
# Serviço (disco + SharePoint). As três dependências de rede são injetáveis: é assim que os testes
# simulam o SharePoint sem rede (ver tests/test_anotacoes.py).
# ---------------------------------------------------------------------------

class AnotacoesService:
    def __init__(self, get_conf, pasta=None, token_fn=None, upload_factory=None, baixar_fn=None,
                 hoje_fn=None):
        self._get_conf = get_conf
        self._pasta = Path(pasta) if pasta else pasta_local()
        self._token_fn = token_fn or qlog.obter_token_graph
        self._upload_factory = upload_factory or qlog.upload_sharepoint
        self._baixar_fn = baixar_fn or qlog.baixar_logs_sharepoint
        self._hoje_fn = hoje_fn or date.today
        self._lock = threading.Lock()   # um sync/gravação por vez (duplo clique, auto-atualizar)
        self._cache_remoto = {}         # nome -> evento (imutável, nunca fica velho)
        self._remoto = []               # eventos que o último sync trouxe do SharePoint
        self._sincronizado_em = None
        self._avisos = []

    # --- infra ---
    def _desde(self):
        return self._hoje_fn() - timedelta(days=JANELA_DIAS)

    def _destino(self):
        """(drive_id, pasta_shp) do conf. KeyError vira mensagem entendível."""
        try:
            mp = self._get_conf()["model_parameters"]
            return mp["input_files"]["shp"]["drive_id"], mp["anotacoes_monitor_nff"]["pasta_shp"]
        except (KeyError, TypeError) as e:
            raise RuntimeError(
                f"Pasta do SharePoint não configurada (falta {e} em conf_cusd_invoices.yml)"
            ) from e

    def _pendentes(self):
        return _ler_dir(self._pasta / "pendentes")

    def _estado(self, status=None):
        """O que a UI precisa para desenhar a coluna Obs e o modal."""
        locais = {}
        locais.update(_ler_dir(self._pasta / "enviados", self._desde()))
        pend = self._pendentes()
        locais.update(pend)
        eventos = list(locais.values()) + list(self._remoto)
        ids_pend = {ev.get("evento_id") for ev in pend.values()}
        out = {
            "notas": consolidar(eventos, pendentes=ids_pend),
            "pendentes": len(pend),
            "sincronizado_em": self._sincronizado_em,
            "avisos": list(self._avisos),
        }
        if status:
            out["status"] = status
        return out

    # --- leitura ---
    def listar(self):
        """Só o que está no disco (instantâneo, sem rede): a tela abre com isso e sincroniza depois."""
        with self._lock:
            return self._estado()

    def sincronizar(self):
        """Sobe o que estiver pendente e baixa o que for novo no SharePoint. Falha de rede vira aviso."""
        with self._lock:
            self._sincronizar()
            return self._estado()

    def _sincronizar(self):
        avisos = []
        try:
            drive_id, pasta_shp = self._destino()
            token = self._token_fn()
            # 1) sobe o que ficou pendente (inclusive de execuções anteriores)
            _, falhas = qlog.enviar_pendentes(self._upload_factory(token, drive_id, pasta_shp), self._pasta)
            for nome, erro in falhas:
                avisos.append(f"{nome} não subiu ({erro}); continua pendente.")
            # 2) baixa o que for novo. O que já está em enviados/ não baixa de novo.
            enviados = self._pasta / "enviados"
            for nome, ev in _ler_dir(enviados, self._desde()).items():
                self._cache_remoto.setdefault(nome, ev)
            antes = set(self._cache_remoto)
            self._remoto = list(self._baixar_fn(token, drive_id, pasta_shp,
                                                desde=self._desde(), cache=self._cache_remoto))
            # persiste o que veio de outras máquinas: na próxima abertura não baixa de novo
            novos = set(self._cache_remoto) - antes
            if novos:
                enviados.mkdir(parents=True, exist_ok=True)
                for nome in novos:
                    try:
                        (enviados / nome).write_text(
                            json.dumps(self._cache_remoto[nome], ensure_ascii=False, indent=2),
                            encoding="utf-8")
                    except OSError:
                        pass  # só perde o cache; baixa de novo na próxima
            self._sincronizado_em = datetime.now().isoformat(timespec="seconds")
        except Exception as e:  # noqa: BLE001 — rede/Graph/conf: o monitor segue com o que tem
            avisos.append(f"Não consegui sincronizar com o SharePoint ({type(e).__name__}: {e}). "
                          "As anotações deste PC continuam salvas e sobem depois.")
        self._avisos = avisos

    # --- escrita ---
    def salvar(self, acronimo, mes_painel, texto):
        evento = montar_nota(acronimo, mes_painel, texto)
        return self._gravar(evento)

    def excluir(self, evento_id):
        with self._lock:
            alvo = next((n for n in self._estado()["notas"] if n["evento_id"] == evento_id), None)
        if alvo is None:
            raise AnotacaoInvalida("Anotação não encontrada (talvez já tenha sido excluída).")
        return self._gravar(montar_exclusao(evento_id, alvo["acronimo"], alvo["mes_painel"]))

    def _gravar(self, evento):
        """Grava local e tenta subir. Levanta só se nem o arquivo local pôde ser escrito.

        status (como o registrar_run do Quick Invoices): 'ok' subiu; 'pendente' ficou só neste PC
        e sobe no próximo sync."""
        with self._lock:
            salvar_local(evento, self._pasta)
            status = "ok"
            try:
                drive_id, pasta_shp = self._destino()
                upload = self._upload_factory(self._token_fn(), drive_id, pasta_shp)
                _, falhas = qlog.enviar_pendentes(upload, self._pasta)
                if falhas:
                    status = "pendente"
                    self._avisos = [f"{n} não subiu ({e}); continua pendente." for n, e in falhas]
                else:
                    self._avisos = []
            except Exception as e:  # noqa: BLE001
                status = "pendente"
                self._avisos = [f"Não consegui enviar ao SharePoint ({type(e).__name__}: {e}). "
                                "A anotação ficou salva neste PC e sobe no próximo sincronismo."]
            return self._estado(status)
