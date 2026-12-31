"""Árvore RNC para dados; o código e o ambiente Python ficam separados."""

from importlib.resources import files
from pathlib import Path

from .caminhos import like, longpath
from .pipeline import atomic_write

DOCUMENT_FOLDERS = {
    "convencao": "convencoes", "extensao": "portarias_extensao", "adesao": "acordos_adesao",
    "acordao": "acordaos", "cessacao": "cessacoes_vigencia", "aviso": "avisos", "todos": "",
}


def document_source(root, family="convencao"):
    if family not in DOCUMENT_FOLDERS:
        raise ValueError("Família documental desconhecida.")
    return Path(root) / "1_fontes/irct" / DOCUMENT_FOLDERS[family]


FOLDERS = (
    "0_gestao/roteiro", "0_gestao/livro_codigos", "0_gestao/catalogo",
    "0_gestao/vocabularios", "0_gestao/atas", "0_gestao/procedimentos",
    "1_fontes/indices_bte", "1_fontes/bte_completo", "1_fontes/externas",
    # Pastas planas por família desde 30/11/2026: o âmbito está no nome (crl2026).
    "1_fontes/irct/convencoes", "1_fontes/irct/portarias_extensao",
    "1_fontes/irct/acordos_adesao", "1_fontes/irct/acordaos",
    "1_fontes/irct/cessacoes_vigencia", "1_fontes/irct/avisos",
    "2_processamento/texto", "2_processamento/validacao", "2_processamento/recolha_original",
    "3_analise/master", "3_analise/mqex", "3_analise/comparacoes",
    "3_analise/logs_integracao", "3_analise/revisao_textual",
    "3_analise/corpus_aprovado", "4_temas", "5_redacao", "6_relatorio",
    "7_divulgacao", "9_arquivo",
)


def workspace_root(folder):
    """A raiz RNC, mesmo que a pessoa tenha escolhido uma subpasta.

    Escolher `RNC_Dados_2026/0_gestao` criava uma segunda árvore lá dentro, e a
    conversão deixava de encontrar o catálogo. Abaixo do primeiro nível, só conta
    como raiz uma pasta que já tenha `0_gestao`.
    """
    folder = Path(folder)
    phases = {name.split("/")[0] for name in FOLDERS}
    if folder.name in phases:
        return folder.parent
    for ancestor in folder.parents:
        if ancestor.name in phases and (ancestor.parent / "0_gestao").is_dir():
            return ancestor.parent
    return folder


# Derivados das siglas: nunca se copiam do pacote; são gerados na pasta a partir
# da semente e do diário da equipa (siglas_decisoes.sincronizar_pasta).
NAO_COPIAR = {"lista_siglas_global.csv", "siglas.csv", "siglas.manifest.json"}


def initialize(root: Path, *, relatar=None):
    """Inicializar a partir de recursos instalados, conservando edições da equipa.

    `relatar`, se indicado, recebe uma frase quando as siglas da pasta foram
    regeradas (semente nova, diário alterado ou siglas.csv de versão anterior)."""
    pedido = Path(root)
    root = longpath(pedido)  # a pasta sincronizada do SharePoint pode ser longa
    for folder in FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    resources = files("crl_markdown").joinpath("vocabularios")
    for source in resources.iterdir():
        if not source.is_file() or not source.name.endswith((".csv", ".json", ".md")):
            continue
        if source.name in NAO_COPIAR:
            continue
        target = root / "0_gestao/vocabularios" / source.name
        if not target.exists():
            atomic_write(target, source.read_text(encoding="utf-8-sig"))
    from . import siglas_decisoes
    try:
        rel = siglas_decisoes.sincronizar_pasta(root)
    except ValueError:
        rel = None  # pacote sem semente: fica o siglas.csv do pacote
    if rel and relatar:
        frase = f"Siglas da pasta de trabalho regeradas ({rel['motivo']})."
        if rel.get("pasta_anteriores"):
            frase += f" Versão anterior em {rel['pasta_anteriores']}."
        relatar(frase)
    # O aviso repete-se sempre que a pasta abre, até a equipa voltar a decidir.
    aviso = siglas_decisoes.texto_por_resolver(siglas_decisoes.decisoes_por_resolver(root))
    if aviso and relatar:
        relatar(aviso)
    return like(root, pedido)
