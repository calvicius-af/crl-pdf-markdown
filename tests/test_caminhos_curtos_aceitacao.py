"""Aceitação da issue #58: caminhos de auditoria dentro do limite do Windows.

Corre os comandos reais numa pasta de saída com o comprimento da estação CRL
(121 caracteres, SharePoint sincronizado) e com o nome crl2026 mais longo do
índice de 2026 (61 caracteres) na família de nome mais longo. Os limites são
os do Windows sem prefixo: 259 caracteres por ficheiro (MAX_PATH 260 com o
terminador) e 247 por pasta (MAX_PATH menos 12, espaço reservado a um nome
8.3). O prefixo `\\\\?\\` resolve a escrita pela aplicação, mas não a
sincronização nem o Explorador do Windows: os caminhos têm de ser curtos por si.
"""

import json
from pathlib import Path
from types import SimpleNamespace

from docling_core.types.doc import DocItemLabel, DoclingDocument, Size

from crl_markdown.caminhos import plain
from crl_markdown.occurrences import history
from crl_markdown.pipeline import Options, run
from crl_markdown.reaudit import reaudit
from crl_markdown.revisions import audit_revision, create_revision
from crl_markdown.validation import decide, deliver

BASE = 121
FICHEIRO_MAX = 259
PASTA_MAX = 247
NOME = '2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB-FEDERACAOXYZW'
FAMILIA = 'portarias_extensao'
LINHAS = ['Convenção de ensaio', 'Cláusula 1.ª', 'Retribuição',
          '1- O saldo é -125,00 euros.', 'Depositado em 1 de janeiro de 2026.']


def _converter():
    document = DoclingDocument(name='Ensaio')
    document.add_page(page_no=1, size=Size(width=595, height=842))
    for value in LINHAS:
        document.add_text(label=DocItemLabel.TEXT, text=value.replace('-125,00', '125,00'))
    return SimpleNamespace(docling_version='fixture',
                           convert=lambda _pdf: SimpleNamespace(status='success', document=document))


def _saida_como_na_estacao(tmp_path):
    # A pasta temporária varia (no macOS passa dos 100 caracteres): os
    # comprimentos medem-se como se `texto` estivesse na pasta da estação.
    return tmp_path / 'texto'


def _na_estacao(path, saida):
    return len(plain(str(path))) - len(plain(str(saida))) + BASE


def _longos(saida, *pastas):
    return sorted((_na_estacao(p, saida), str(p)) for pasta in (saida, *pastas)
                  for p in Path(pasta).rglob('*')
                  if _na_estacao(p, saida) > (PASTA_MAX if p.is_dir() else FICHEIRO_MAX))


def test_fluxo_completo_fica_abaixo_do_limite_do_windows(tmp_path):
    from tests.pdf_sintetico import escrever_pdf, pagina_bte

    assert len(NOME) == 61
    fontes = tmp_path / 'f'
    (fontes / FAMILIA).mkdir(parents=True)
    escrever_pdf(fontes / FAMILIA / (NOME + '.pdf'), [pagina_bte(1, LINHAS)])
    saida = _saida_como_na_estacao(tmp_path)
    relative = f'{FAMILIA}/{NOME}.pdf'

    run(fontes, saida, Options(), converter=_converter(), progress=lambda _: None)
    revisao = create_revision(saida, relative, 'Revisor de ensaio')
    rascunho = revisao / 'correcao.md'
    rascunho.write_text(rascunho.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                        encoding='utf-8')
    audit_revision(revisao)
    decide(saida, relative, reviewer='Revisor de ensaio', decision='aprovado', scope='integral',
           notes='Sinal negativo conferido no PDF.')
    assert history(saida, relative)['current_version_id']
    entrega = deliver(saida, tmp_path / 'entrega')
    # A reauditoria leva consigo o histórico de correções e decisões.
    reauditoria, _ = reaudit(saida, jobs=1, progress=lambda _: None)
    historico = reauditoria / '_auditoria/historico-anterior'
    assert [p.suffix for p in historico.iterdir()] == ['.zip']
    # O trabalho continua na pasta da reauditoria, que tem um nome mais longo.
    nova = create_revision(reauditoria, relative, 'Revisor de ensaio')
    rascunho = nova / 'correcao.md'
    rascunho.write_text(rascunho.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                        encoding='utf-8')
    audit_revision(nova)

    assert _longos(saida, reauditoria, entrega.parent) == []


def test_reauditar_uma_reauditoria_nao_acumula_sufixos(tmp_path):
    from tests.pdf_sintetico import escrever_pdf, pagina_bte

    fontes = tmp_path / 'f'
    (fontes / FAMILIA).mkdir(parents=True)
    escrever_pdf(fontes / FAMILIA / (NOME + '.pdf'), [pagina_bte(1, LINHAS)])
    saida = tmp_path / 'texto'
    run(fontes, saida, Options(), converter=_converter(), progress=lambda _: None)

    primeira, _ = reaudit(saida, jobs=1, progress=lambda _: None)
    segunda, _ = reaudit(primeira, jobs=1, progress=lambda _: None)
    terceira, _ = reaudit(segunda, jobs=1, progress=lambda _: None)

    for pasta in (primeira, segunda, terceira):
        pasta = Path(plain(str(pasta)))
        assert pasta.parent == saida.parent
        assert pasta.name.count('_reauditoria_') == 1, pasta.name
        assert pasta.name.startswith('texto_reauditoria_')
    assert [p.name for p in (primeira, segunda, terceira)] == [
        'texto_reauditoria_01', 'texto_reauditoria_02', 'texto_reauditoria_03']


def test_nomes_de_auditoria_usam_chaves_curtas(tmp_path):
    from tests.pdf_sintetico import escrever_pdf, pagina_bte

    fontes = tmp_path / 'f'
    (fontes / FAMILIA).mkdir(parents=True)
    escrever_pdf(fontes / FAMILIA / (NOME + '.pdf'), [pagina_bte(1, LINHAS)])
    saida = tmp_path / 'texto'
    run(fontes, saida, Options(), converter=_converter(), progress=lambda _: None)
    relative = f'{FAMILIA}/{NOME}.pdf'
    revisao = create_revision(saida, relative, 'Revisor de ensaio')
    rascunho = revisao / 'correcao.md'
    rascunho.write_text(rascunho.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                        encoding='utf-8')
    publicacao, _ = audit_revision(revisao)
    decide(saida, relative, reviewer='Revisor de ensaio', decision='aprovado', scope='integral')

    auditoria = saida / '_auditoria'
    chave = revisao.parent.name
    assert len(chave) == 16 and revisao.parent.parent.name == 'correcoes'
    assert len(revisao.name) == 8
    assert publicacao.parent == revisao and publicacao.name.startswith('pub-')
    assert (publicacao / 'doc.md').is_file()
    assert (publicacao / '_auditoria/documentos/doc.qualidade.json').is_file()
    assert sorted(p.name for p in (revisao / 'cache').iterdir()) == [
        'doc.docling.json', 'doc.docling.md', 'doc.qualidade.json']
    for pasta in ('ocorrencias', 'revisoes'):
        assert [p.name for p in (auditoria / pasta).iterdir()] == [chave]
    assert all(len(p.stem) == 16 for p in (auditoria / 'ocorrencias' / chave / 'versoes').iterdir())
    assert (auditoria / 'versoes' / (chave + '.json')).is_file()
    # O apontador da versão ativa guarda a identidade completa do documento.
    apontador = json.loads((auditoria / 'versoes' / (chave + '.json')).read_text(encoding='utf-8'))
    assert apontador['relative_source'] == relative
    for decisao in (auditoria / 'revisoes' / chave).iterdir():
        assert len(decisao.stem) == len('20261207T102546123456Z-') + 12, decisao.name


def test_ocr_dirigido_publica_com_nomes_curtos(tmp_path, monkeypatch):
    from crl_markdown import page_ocr
    from crl_markdown.revisions import active_version
    from crl_markdown.validation import _load
    from tests import worker_fakes
    from tests.pdf_sintetico import escrever_pdf, pagina_bte

    fontes = tmp_path / 'f'
    (fontes / FAMILIA).mkdir(parents=True)
    escrever_pdf(fontes / FAMILIA / (NOME + '.pdf'), [pagina_bte(1, LINHAS)])
    saida = _saida_como_na_estacao(tmp_path)
    run(fontes, saida, Options(), converter=_converter(), progress=lambda _: None)
    relative = f'{FAMILIA}/{NOME}.pdf'
    # Rotação sem OCR: o ensaio não precisa dos modelos; a releitura vem da cache.
    monkeypatch.setattr(page_ocr, 'check_ocr_models', lambda *a, **k: None)
    monkeypatch.setattr(page_ocr, 'make_page_ocr_converter', worker_fakes.releitura_da_cache)

    publicacao, relatorio = page_ocr.reextract_pages(saida, relative, 'Revisor de ensaio',
                                                     tmp_path, [1], progress=lambda _: None,
                                                     rotation=90, ocr=False)

    assert publicacao.name.startswith('pub-') and (publicacao / 'doc.md').is_file()
    assert not (publicacao / '_auditoria/corridas').exists()
    assert sorted(p.name for p in (publicacao.parent / 'cache_ocr').iterdir()) == [
        'doc.docling.json', 'doc.docling.md', 'doc.qualidade.json']
    documento = next(d for d in _load(saida)['documents'] if d['relative_source'] == relative)
    alvo, _relatorio, ativo = active_version(saida, documento)
    assert alvo == (publicacao / 'doc.md').resolve()
    assert ativo['quality_status'] == relatorio['quality_status']
    assert _longos(saida) == []
