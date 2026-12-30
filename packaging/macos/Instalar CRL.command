#!/bin/bash
# Instala a aplicação CRL no macOS como «CRL.app», com Python, bibliotecas e
# modelos próprios. O nome é sempre o mesmo: uma versão nova substitui a anterior
# e a ligação na Dock continua a servir. Não precisa de administrador, não usa nem
# altera o Python do sistema ou do Homebrew, e só escreve na pasta de destino.
# Se já houver uma versão CRL com as mesmas bibliotecas, aproveita-a e não
# descarrega nada.
#
# Uso: duplo clique, ou no Terminal:
#   bash "Instalar CRL <versão>.command" [--destino PASTA] [--modelos PASTA] [--substituir]
set -euo pipefail
export LC_ALL=en_US.UTF-8

AQUI="$(cd "$(dirname "$0")" && pwd)"
COMPONENTES="$AQUI/componentes"
DESTINO="$HOME/Applications"
MODELOS=""
SUBSTITUIR=0
# CPython 3.13.9 autónomo (python-build-standalone). Mais recente com Tk 8.6 e
# sem as regressões do 3.13.10: ver ADR-0034 antes de mudar.
PYTHON_URL="https://github.com/astral-sh/python-build-standalone/releases/download/20251120/cpython-3.13.9%2B20251120-aarch64-apple-darwin-install_only_stripped.tar.gz"
PYTHON_SHA256="29d38bd5fbe267b37cecac990015c662796edcf51c2f5e321d59ec06a1850816"
ESPACO_MINIMO_GB=6
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"

parar() {
  echo
  echo "A instalação não foi concluída: $1"
  exit 1
}

while [ $# -gt 0 ]; do
  case "$1" in
    --destino)    [ $# -ge 2 ] || parar "falta a pasta depois de --destino."; DESTINO="$2"; shift 2 ;;
    --modelos)    [ $# -ge 2 ] || parar "falta a pasta depois de --modelos."; MODELOS="$2"; shift 2 ;;
    --substituir) SUBSTITUIR=1; shift ;;
    *)            parar "opção desconhecida: $1" ;;
  esac
done

[ -f "$COMPONENTES/versao.txt" ] || parar "falta a pasta «componentes». Descompacte o ZIP completo e execute o instalador a partir dessa pasta."
VERSAO="$(cat "$COMPONENTES/versao.txt")"
NOME="CRL.app"
echo "Instalar a aplicação CRL, versão $VERSAO"
echo

MODELOS="${MODELOS%/}"
[ "$(uname -s)" = "Darwin" ] || parar "este instalador é para macOS."
[ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = "1" ] || parar "é preciso um Mac com processador Apple (M1 ou posterior)."
MACOS="$(sw_vers -productVersion)"
[ "${MACOS%%.*}" -ge 14 ] || parar "é preciso o macOS 14 ou posterior (este Mac tem o $MACOS)."
( cd "$COMPONENTES" && shasum -a 256 -c SHA256SUMS.txt >/dev/null 2>&1 ) \
  || parar "há ficheiros do instalador em falta ou alterados. Volte a descompactar o ZIP."

mkdir -p "$DESTINO" || parar "não há permissão para escrever em $DESTINO."
DESTINO="$(cd "$DESTINO" && pwd)"
FINAL="$DESTINO/$NOME"
versao_de() { plutil -extract CFBundleShortVersionString raw "$1/Contents/Info.plist" 2>/dev/null || echo desconhecida; }
aberta() { [ -n "$(ps -axo command= | grep -F "$1/Contents/Resources/python/bin/" | grep -v grep)" ]; }

if [ -e "$FINAL" ] && [ "$SUBSTITUIR" = "0" ]; then
  RESPOSTA=""
  if [ -t 0 ]; then
    read -r -p "A CRL $(versao_de "$FINAL") já está instalada. Passar para a $VERSAO? Os documentos e as definições não mudam. (s/N) " RESPOSTA
  fi
  case "$RESPOSTA" in s|S|sim|Sim) SUBSTITUIR=1 ;; *) parar "a aplicação instalada foi conservada." ;; esac
fi
if aberta "$FINAL"; then parar "a aplicação CRL está aberta. Feche-a e execute de novo o instalador."; fi

REGISTOS="$HOME/Library/Logs/CRL-PDF-Markdown"
mkdir -p "$REGISTOS"
REGISTO="$REGISTOS/instalacao-$VERSAO-$(date +%Y%m%d-%H%M%S).txt"
# Tudo se prepara numa pasta temporária ao lado; só no fim ocupa o nome final.
# «.noindex» e um nome sem «.app» evitam que o macOS mostre a montagem como outra aplicação.
TRABALHO="$(mktemp -d "$DESTINO/.crl-instalacao.XXXXXX")"
mv "$TRABALHO" "$TRABALHO.noindex"
TRABALHO="$TRABALHO.noindex"
CONCLUIDO=0
limpar() {
  # Interrompido a meio da troca: repor a aplicação anterior antes de limpar.
  if [ -n "${ANTIGA:-}" ] && [ ! -e "$FINAL" ]; then mv "$ANTIGA" "$FINAL"; fi
  rm -rf "$TRABALHO"
  # O bash 3.2 do macOS pode chegar aqui com código 0 depois de um erro interno:
  # só a marca posta no fim conta como sucesso.
  if [ "$CONCLUIDO" = "0" ]; then
    echo "A aplicação não ficou instalada. Registo para o apoio: $REGISTO"
    exit 1
  fi
}
trap limpar EXIT
trap 'exit 1' INT TERM

etapa() { echo "$1"; echo "== $(date +%H:%M:%S) $1" >> "$REGISTO"; }

APP="$TRABALHO/montagem"
RAIZ="$APP/Contents/Resources/python"
PY="$RAIZ/bin/python3"
mkdir -p "$APP/Contents/Resources" "$APP/Contents/MacOS"

# Ambiente limpo: nada do Python, do pip ou do Docling do utilizador interfere.
for variavel in $(env | awk -F= '/^(PYTHON|PIP_|HF_|TRANSFORMERS_|DOCLING_ARTIFACTS)/ {print $1}'); do unset "$variavel"; done
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1

# Uma instalação intacta, com as mesmas bibliotecas e modelos, é copiada em vez de
# descarregada. No disco do Mac (APFS) a cópia é imediata e não ocupa mais espaço.
aproveitavel() {
  local python="$1/Contents/Resources/python/bin/python3"
  [ -x "$python" ] && "$python" -I -X utf8 -B "$COMPONENTES/montar_macos.py" reutilizar "$COMPONENTES/bibliotecas.txt" >>"$REGISTO" 2>&1
}
ORIGEM=""
if [ -z "$MODELOS" ]; then
  for candidata in "$FINAL" "$DESTINO"/CRL\ [0-9]*.app; do
    if [ -d "$candidata" ] && aproveitavel "$candidata"; then ORIGEM="$candidata"; break; fi
  done
fi

if [ -n "$ORIGEM" ]; then
  etapa "1 e 2 de 6. Aproveitar o Python, as bibliotecas e os modelos da CRL $(versao_de "$ORIGEM"), já instalada"
  cp -cR "$ORIGEM/Contents/Resources/python" "$APP/Contents/Resources/" 2>>"$REGISTO" \
    || { rm -rf "$RAIZ"; cp -R "$ORIGEM/Contents/Resources/python" "$APP/Contents/Resources/"; } \
    || parar "não foi possível copiar a instalação existente."
  rm -rf "$RAIZ"/lib/python3.13/site-packages/crl_markdown* \
    "$RAIZ"/lib/python3.13/site-packages/crl_pdf_markdown-*.dist-info "$RAIZ"/distribuicao*.json
else
  LIVRE_GB=$(( $(df -k "$DESTINO" | awk 'NR==2 {print $4}') / 1048576 ))
  [ "$LIVRE_GB" -ge "$ESPACO_MINIMO_GB" ] || parar "são precisos $ESPACO_MINIMO_GB GB livres em $DESTINO (há $LIVRE_GB GB)."
  etapa "1 de 6. Descarregar o Python próprio da aplicação (cerca de 20 MB)"
  curl -fL --retry 3 --connect-timeout 30 -sS -o "$TRABALHO/python.tar.gz" "$PYTHON_URL" 2>>"$REGISTO" \
    || parar "não foi possível descarregar o Python. Confirme a ligação à Internet."
  [ "$(shasum -a 256 "$TRABALHO/python.tar.gz" | awk '{print $1}')" = "$PYTHON_SHA256" ] \
    || parar "o Python descarregado não corresponde ao esperado."
  tar -xzf "$TRABALHO/python.tar.gz" -C "$APP/Contents/Resources"
  rm "$TRABALHO/python.tar.gz"
  etapa "2 de 6. Instalar as bibliotecas nas versões ensaiadas (demora alguns minutos)"
  "$PY" -I -m pip install --require-hashes --no-deps --only-binary :all: \
    -r "$COMPONENTES/bibliotecas.txt" >>"$REGISTO" 2>&1 || parar "falhou a instalação das bibliotecas."
fi

etapa "3 de 6. Instalar a aplicação"
"$PY" -I -m pip install --no-deps --no-index "$COMPONENTES"/crl_pdf_markdown-*.whl >>"$REGISTO" 2>&1 \
  || parar "falhou a instalação da aplicação."
"$PY" -I -m pip check >>"$REGISTO" 2>&1 || parar "as bibliotecas instaladas não são compatíveis entre si."

RECURSOS="$RAIZ/recursos"
mkdir -p "$RECURSOS"
modelos_validos() {
  "$PY" -I -X utf8 "$COMPONENTES/montar_macos.py" modelos "$1" >>"$REGISTO" 2>&1
}
if [ -n "$ORIGEM" ]; then
  :
elif [ -n "$MODELOS" ]; then
  modelos_validos "$MODELOS" || parar "a pasta de modelos indicada está incompleta ou é de outra versão: $MODELOS"
else
  # Uma versão CRL já instalada evita nova descarga, se os modelos forem os mesmos.
  for candidata in "$DESTINO"/CRL\ *.app/Contents/Resources/python/recursos/modelos; do
    if [ -d "$candidata" ] && modelos_validos "$candidata"; then MODELOS="$candidata"; break; fi
  done
fi
if [ -n "$ORIGEM" ]; then
  etapa "4 de 6. Modelos de leitura de PDF já incluídos"
elif [ -n "$MODELOS" ]; then
  etapa "4 de 6. Copiar os modelos de $MODELOS"
  cp -R "$MODELOS" "$RECURSOS/modelos"
else
  etapa "4 de 6. Descarregar os modelos de leitura de PDF (cerca de 600 MB)"
  HF_HOME="$TRABALHO/cache-hf" "$PY" -I -X utf8 -m crl_markdown models download --dest "$RECURSOS/modelos" \
    >>"$REGISTO" 2>&1 || parar "falhou a descarga dos modelos. Confirme a ligação à Internet."
fi
modelos_validos "$RECURSOS/modelos" || parar "os modelos ficaram incompletos."

etapa "5 de 6. Montar «${NOME}»"
cp "$COMPONENTES/smoke.pdf" "$COMPONENTES/LICENCA-CRL.txt" "$RECURSOS/"
"$PY" -I -X utf8 "$COMPONENTES/montar_macos.py" aplicacao "$APP" --componentes "$COMPONENTES" >>"$REGISTO" 2>&1 \
  || parar "falhou a montagem da aplicação."
# O ZIP descarregado marca os ficheiros como vindos da Internet; a aplicação foi
# montada aqui, com as descargas conferidas pelo hash.
xattr -cr "$APP" 2>>"$REGISTO" || true

etapa "6 de 6. Ensaiar: janela, conversão de um PDF e OCR, sem rede"
"$PY" -I -X utf8 -B -m crl_markdown.release_check --out "$TRABALHO/ensaio" >>"$REGISTO" 2>&1 \
  || parar "o ensaio de conversão falhou. Nada foi instalado."

ANTIGA=""
if [ -e "$FINAL" ]; then
  ANTIGA="$TRABALHO/anterior.app"
  mv "$FINAL" "$ANTIGA" || parar "não foi possível substituir a aplicação. Feche-a e tente de novo."
fi
if ! mv "$APP" "$FINAL"; then
  parar "não foi possível guardar a aplicação em $DESTINO."
fi
CONCLUIDO=1
"$LSREGISTER" -f "$FINAL" >>"$REGISTO" 2>&1 || true
etapa "Concluído"
echo
echo "A CRL $VERSAO está em: $FINAL"
echo "O ensaio converteu um PDF de teste. As próximas versões aplicam-se na própria"
echo "aplicação, em «Aplicar atualização…», sem voltar a instalar."

# As versões com o número no nome ficavam lado a lado. Só saem com autorização, e para o Lixo.
ANTIGAS=()
for candidata in "$DESTINO"/CRL\ [0-9]*.app; do
  if [ "$(plutil -extract CFBundleIdentifier raw "$candidata/Contents/Info.plist" 2>/dev/null || true)" = "pt.crl.pdf-markdown" ]; then
    ANTIGAS+=("$candidata")
  fi
done
if [ "${#ANTIGAS[@]}" -gt 0 ]; then
  echo
  echo "Ficaram instaladas versões anteriores, que já não são precisas:"
  for candidata in "${ANTIGAS[@]}"; do echo "  $candidata"; done
  RESPOSTA=""
  if [ -t 0 ]; then read -r -p "Mover estas para o Lixo? (s/N) " RESPOSTA; fi
  case "$RESPOSTA" in
    s|S|sim|Sim)
      for candidata in "${ANTIGAS[@]}"; do
        if aberta "$candidata"; then
          echo "Está aberta e ficou onde estava: $candidata"
        elif osascript -e 'on run argv' -e 'tell application "Finder" to delete (POSIX file (item 1 of argv) as alias)' \
            -e 'end run' "$candidata" >>"$REGISTO" 2>&1; then
          "$LSREGISTER" -u "$candidata" >>"$REGISTO" 2>&1 || true
          echo "No Lixo: $candidata"
        else
          echo "Não foi possível mover. Arraste para o Lixo: $candidata"
        fi
      done ;;
    *) echo "Ficaram onde estavam. Pode arrastá-las para o Lixo quando quiser." ;;
  esac
fi
if [ -t 0 ] && [ -t 1 ]; then open -R "$FINAL"; fi
