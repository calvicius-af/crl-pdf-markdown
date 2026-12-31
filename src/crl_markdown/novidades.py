"""O que muda em cada versão, em poucas palavras, mostrado na atividade ao abrir a aplicação."""

NOVIDADES = {
    "0.4.0rc14": (
        "Responder aos alertas…: uma resposta e uma nota por alerta, com «Corrigido à mão» separado de «Falso alarme».",
        "Nas comparações, a versão anterior tem nome próprio, com o seu ano e BTE.",
        "O passo 7 das comparações explica para que serve a cópia do projeto do MAXQDA.",
        "Os textos de ajuda têm quebras de linha.",
    ),
    "0.4.0rc13": (
        "No Mac há uma só aplicação, «CRL», que se atualiza em Aplicar atualização….",
        "Ao abrir, a atividade diz a versão, desde quando e o que mudou.",
        "A aplicação tem o logótipo da equipa como ícone.",
        "Uma tabela larga já não prende a janela de correção.",
    ),
    "0.4.0rc12": ("Comparar versões… compara cada revisão global com a versão completa anterior.",),
}


def linhas(versao, atualizacoes=()):
    """Versão em uso, a anterior (se veio de uma atualização) e as novidades."""
    ultima = atualizacoes[-1] if atualizacoes else {}
    data = ultima.get("applied_utc", "")
    origem = (f", atualizada da {ultima['from_version']} em {data[6:8]}/{data[4:6]}/{data[:4]}"
              if ultima.get("version") == versao and len(data) >= 8 else "")
    return [f"CRL {versao}{origem}."] + [f"  Novo: {texto}" for texto in NOVIDADES.get(versao, ())]
