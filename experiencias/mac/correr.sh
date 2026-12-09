#!/bin/bash
# Corre as variantes da conversão sobre a mesma amostra e compara-as com main.
#
# Uso: ./correr.sh [número de PDF da amostra] [variantes separadas por vírgulas]
#   ./correr.sh                 24 PDF, variantes por omissão
#   ./correr.sh 8 main_torch,enxuto_onnx
#
# Variáveis opcionais: IRCT (pasta dos PDF), MODELOS (pasta de modelos Docling).
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
N="${1:-24}"
VARIANTES="${2:-main_torch,enxuto_torch,enxuto_onnx,enxuto_torch_cpu,enxuto_onnx_nucleos}"
IRCT="${IRCT:-/Volumes/Documentos_Casa/Casa_Documentos/400_Casa_Claude/RNC_2026/1_fontes/irct}"
MODELOS="${MODELOS:-$AQUI/../_claude_modelos_20261209/modelos}"
PY="$AQUI/.venv/bin/python"
NUCLEOS="$(sysctl -n hw.physicalcpu 2>/dev/null || echo 4)"
[ -x "$PY" ] || { echo "Falta o ambiente: correr primeiro ./preparar.sh"; exit 1; }
[ -d "$MODELOS" ] || { echo "Pasta de modelos inexistente: $MODELOS"; exit 1; }

"$PY" "$AQUI/escolher_amostra.py" "$IRCT" "$AQUI/amostra" "$N" || exit 1
mkdir -p "$AQUI/saidas"
TEMPOS="$AQUI/saidas/tempos.csv"
[ -f "$TEMPOS" ] || echo "variante;segundos;pdf;inicio" > "$TEMPOS"
PDFS="$(find "$AQUI/amostra" -name '*.pdf' | wc -l | tr -d ' ')"

correr() {  # nome, código, opções extra, ambiente extra
  local nome="$1" codigo="$2" extra="$3" ambiente="$4" saida="$AQUI/saidas/$1"
  rm -rf "$saida"
  echo "== $nome ($PDFS PDF) a começar às $(date +%H:%M:%S)"
  local inicio=$SECONDS
  env $ambiente PYTHONPATH="$AQUI/codigo/$codigo/src" "$PY" -m crl_markdown convert "$AQUI/amostra" \
      --out "$saida" --models "$MODELOS" --offline $extra > "$saida.log" 2>&1
  local codigo_saida=$?
  local duracao=$((SECONDS - inicio))
  echo "$nome;$duracao;$PDFS;$(date +%Y-%m-%dT%H:%M:%S)" >> "$TEMPOS"
  echo "   $duracao s (código de saída $codigo_saida; 1 = há documentos bloqueados, é normal)"
  tail -2 "$saida.log" | sed 's/^/   /'
}

IFS=',' read -ra LISTA <<< "$VARIANTES"
for v in "${LISTA[@]}"; do
  case "$v" in
    main_torch)          correr "$v" main   ""                "DOCLING_NUM_THREADS=4" ;;
    main_torch_cpu)      correr "$v" main   ""                "DOCLING_NUM_THREADS=4 DOCLING_DEVICE=cpu" ;;
    enxuto_torch)        correr "$v" enxuto "--layout torch"  "DOCLING_NUM_THREADS=4" ;;
    enxuto_torch_cpu)    correr "$v" enxuto "--layout torch"  "DOCLING_NUM_THREADS=4 DOCLING_DEVICE=cpu" ;;
    enxuto_onnx)         correr "$v" enxuto "--layout onnx"   "DOCLING_NUM_THREADS=4" ;;
    enxuto_onnx_nucleos) correr "$v" enxuto "--layout onnx"   "DOCLING_NUM_THREADS=$NUCLEOS" ;;
    *) echo "Variante desconhecida: $v" ;;
  esac
done
"$PY" "$AQUI/comparar.py" "$AQUI/saidas" "$TEMPOS"
