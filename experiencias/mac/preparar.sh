#!/bin/bash
# Prepara o pacote de teste: código de main e do ramo experimental, e um
# ambiente Python próprio. Precisa de rede (GitHub e PyPI) só neste passo.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-/opt/homebrew/bin/python3.11}"
[ -x "$PY" ] || PY="$(command -v python3.11 || command -v python3)"
echo "Python: $PY ($("$PY" --version))"
mkdir -p "$AQUI/codigo"
buscar() {
  if [ -d "$AQUI/codigo/$1/.git" ]; then
    git -C "$AQUI/codigo/$1" fetch -q --depth 1 origin "$2" && git -C "$AQUI/codigo/$1" checkout -q FETCH_HEAD
  else
    git clone -q --depth 1 -b "$2" https://github.com/calvicius-af/crl-pdf-markdown "$AQUI/codigo/$1"
  fi
  echo "Código $1: $(git -C "$AQUI/codigo/$1" log --oneline -1)"
}
buscar main main
buscar enxuto experiencia/RADICAL-enxuto-NAO-INTEGRAR
[ -d "$AQUI/.venv" ] || "$PY" -m venv "$AQUI/.venv"
"$AQUI/.venv/bin/python" -m pip install -q --upgrade pip
# As dependências do ramo incluem as de main e o onnxruntime.
"$AQUI/.venv/bin/python" -m pip install -q -e "$AQUI/codigo/enxuto"
"$AQUI/.venv/bin/python" -c "import docling, onnxruntime, torch; print('docling', docling.__version__ if hasattr(docling,'__version__') else 'ok', '| onnxruntime', onnxruntime.__version__, '| torch', torch.__version__, '| MPS', torch.backends.mps.is_available())"
echo "Pronto. Seguinte: ./correr.sh"
