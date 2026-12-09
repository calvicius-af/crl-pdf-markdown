# Teste local no Mac: combinações mais rápidas da conversão

Experiência do ramo `experiencia/RADICAL-enxuto-NAO-INTEGRAR` (09/12/2026). Não
altera os PDF originais nem o repositório de trabalho: tudo fica nesta pasta.

## O que compara

Cada variante converte a mesma amostra de PDF da pasta `irct`, sem OCR, com os
modelos do pacote offline. A referência é `main_torch`.

1. `main_torch`: o código de main, como hoje.
2. `enxuto_torch`: o ramo, com a auditoria acelerada.
3. `enxuto_onnx`: o ramo, com o modelo de layout em ONNX.
4. `enxuto_torch_cpu`: como a 2, mas forçando o CPU (sem a placa gráfica do Mac, MPS).
5. `enxuto_onnx_nucleos`: como a 3, com o Docling a usar todos os núcleos físicos.

As variantes 1 a 3 usam 4 threads, como por omissão na estação Windows.
Opcional: `main_torch_cpu` (main só com CPU, o mais parecido com a estação).

## Passos

1. Abrir o Terminal nesta pasta.
2. `./preparar.sh` (precisa de rede uma vez: descarrega o código e as bibliotecas;
   demora alguns minutos).
3. `./correr.sh` (24 PDF e as 5 variantes; pode levar uma a duas horas).
   Para um ensaio curto: `./correr.sh 6 main_torch,enxuto_onnx`.
4. Ler `saidas/resultado.md`.

## Como ler o resultado

1. **Tempo e s/PDF**: o que se quer reduzir.
2. **MD igual à ref.** e **Achados iguais à ref.**: quantos documentos saem
   iguais aos de main. Abaixo do total, abrir os `.md` das duas variantes e
   comparar.
3. **Erros**: achados de gravidade erro (tabelas, montantes, símbolos). Uma
   variante mais rápida com mais erros é pior.

## Notas

1. Pastas usadas por omissão: PDF em
   `/Volumes/Documentos_Casa/Casa_Documentos/400_Casa_Claude/RNC_2026/1_fontes/irct`;
   modelos em `../_claude_modelos_20261209/modelos`. Mudar com as variáveis
   `IRCT=` e `MODELOS=` antes de `./correr.sh`.
2. A amostra é sempre a mesma para o mesmo número: metade convenções PRI, e o
   resto APU, SPE, portarias de extensão e acordos de adesão.
3. Os tempos de cada corrida acumulam em `saidas/tempos.csv`; o resumo usa a
   última de cada variante.
4. Em ensaio prévio (contentor Linux com 4 núcleos, 3 PDF): main 196 s, ramo
   com ONNX 92 s, com o mesmo Markdown e os mesmos achados. No Mac, o MPS pode
   mudar a ordem; é isso que o teste mostra.
5. Para apagar tudo: apagar esta pasta e `../_claude_modelos_20261209`
   (o subdiretório `a_apagar` tem só cópias temporárias).
