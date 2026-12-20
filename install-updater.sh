#!/usr/bin/env bash
# Instala solamente el actualizador, sin tocar MIDI, configuración ni servicio.
set -euo pipefail
CARPETA="$(cd "$(dirname "$0")" && pwd)"
CONFIG="$HOME/.config/goa/config.toml"
if [ "$(id -u)" = 0 ]; then
  echo "Ejecuta este script como el usuario que instaló Yantra, sin sudo."
  exit 1
fi
sudo install -d -m 755 /usr/local/lib/goa
sudo install -m 644 "$CARPETA/goa/actualizar.py" /usr/local/lib/goa/actualizar.py
# La copia independiente sigue funcionando incluso al restaurar una versión antigua.
{
  echo '#!/usr/bin/env bash'
  printf 'exec /usr/bin/python3 /usr/local/lib/goa/actualizar.py --carpeta %q --config %q "$@"\n' "$CARPETA" "$CONFIG"
} | sudo tee /usr/local/bin/goa-update >/dev/null
sudo chmod 755 /usr/local/bin/goa-update
echo "Actualizador instalado. Usa goa-update --help."
