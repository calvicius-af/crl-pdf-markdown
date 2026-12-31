"""Encontra a extração da aplicação que corresponde a um PDF, pelo SHA-256.

Procura nas conversões do ano (`2_processamento/texto` e as suas reauditorias) e na área
das comparações (`2_processamento/comparacoes`), que guarda as versões anteriores sem as
misturar com as convenções do ano (ADR-0038). Devolve a versão em vigor: a correção
humana ativa, quando existe.
"""

import json
import re
from pathlib import Path

from .caminhos import display, longpath

AREA = "2_processamento/comparacoes"
CONFERENCIA = {"aprovado": "aprovada", "rejeitado": "rejeitada", "por_decidir": "por conferir",
               "concorrente": "com decisões por reconciliar"}


class Extracoes:
    def __init__(self, root, pastas=()):
        self.root = Path(root)
        self.avisos: list[str] = []
        self._por_sha: dict[str, list[tuple[Path, dict]]] = {}
        self._lidas: dict[str, dict | None] = {}
        processamento = longpath(self.root / "2_processamento")
        candidatas = sorted(processamento.iterdir()) if processamento.is_dir() else []
        vistas = set()
        for pasta in [*candidatas, *map(longpath, pastas)]:
            if pasta.resolve() not in vistas and (pasta / "_auditoria/manifest.json").is_file():
                vistas.add(pasta.resolve())
                self._ler(pasta)

    def _ler(self, pasta: Path):
        from .validation import _load
        try:
            documentos = _load(pasta)["documents"]
        except (ValueError, OSError) as erro:
            self.avisos.append(f"{pasta.name}: conversões não lidas ({erro})")
            return
        for documento in documentos:
            if documento.get("source_sha256") and documento.get("quality_status"):
                self._por_sha.setdefault(documento["source_sha256"], []).append((pasta, documento))

    def obter(self, sha: str) -> dict | None:
        """A extração em vigor de um PDF, ou `None` se ainda não foi convertido."""
        if sha not in self._lidas:
            validas, falhas = [], []
            for pasta, documento in self._por_sha.get(sha, []):
                try:
                    validas.append(self._abrir(pasta, documento))
                except (ValueError, OSError, KeyError) as erro:
                    falhas.append(f"{documento['relative_source']}: {erro}")
            if not validas:
                self.avisos += falhas
            self._lidas[sha] = max(validas, key=lambda v: v["ordem"]) if validas else None
        return self._lidas[sha]

    def _abrir(self, pasta: Path, documento: dict) -> dict:
        from .revisions import current_pointer
        from .validation import _verified, decision_state

        alvo, caminho, relatorio = _verified(pasta, documento)
        if not relatorio.get("structure_nodes") or not relatorio.get("structured_text"):
            raise ValueError("a conversão não guardou a estrutura; use Reauditar lote")
        estado, decisao = decision_state(pasta, {**documento, "source_sha256": relatorio["source_sha256"],
                                                 "markdown_sha256": relatorio["markdown_sha256"]})
        integral = estado == "aprovado" and decisao["scope"] == "integral"
        corrigida = current_pointer(pasta, documento["relative_source"]).exists()
        reauditoria = re.search(r"_reauditoria_(\d+)$", pasta.name)
        try:
            fonte = pasta.resolve().relative_to(longpath(self.root).resolve()).as_posix()
        except ValueError:
            fonte = display(pasta)
        return {
            "nos": relatorio["structure_nodes"], "texto": relatorio["structured_text"], "sha256": documento["source_sha256"],
            "extracao": "aplicação (Docling)", "markdown_sha256": relatorio["markdown_sha256"], "markdown": alvo,
            "documento": Path(documento["relative_source"]).stem, "pasta": pasta,
            "relative_source": documento["relative_source"],
            "conferencia": ("aprovada só por amostra" if estado == "aprovado" and not integral else CONFERENCIA[estado])
            + (", com correção humana" if corrigida else ""),
            "aprovada": integral, "bloqueada": relatorio.get("quality_status") == "blocked",
            "regras": relatorio.get("pipeline_fingerprint"), "fonte": f"{fonte}/{documento['relative_source']}",
            "docling": caminho.with_name(caminho.name.removesuffix(".qualidade.json") + ".docling.json"),
            # Entre várias conversões do mesmo PDF: a aprovada, depois a corrigida, depois a reauditoria mais recente.
            "ordem": (integral, corrigida, int(reauditoria[1]) if reauditoria else 0, pasta.name == "texto", pasta.name),
        }


def ler_docling(versao: dict) -> dict | None:
    caminho = versao.get("docling")
    if not caminho or not longpath(caminho).is_file():
        return None
    return json.loads(longpath(caminho).read_text(encoding="utf-8"))
