#!/bin/sh
set -eu
umask 077

: "${DB_HOST:?DB_HOST requerido}"
: "${DB_NAME:?DB_NAME requerido}"
: "${DB_USER:?DB_USER requerido}"
: "${DB_PASSWORD:?DB_PASSWORD requerido}"

directorio=${SGR_BACKUP_DIR:-/respaldos/operativo}
media=${SGR_BACKUP_MEDIA:-/media}
propietario=${SGR_BACKUP_OWNER:-}
operacion=${SGR_OPERACION_DIR:-}
intervalo=${1:-}

publicar_estado() (
    [ -n "$operacion" ] || exit 0
    temporal_estado=$(mktemp "$operacion/.respaldo.XXXXXXXX") || exit 1
    trap 'rm -f -- "$temporal_estado"' EXIT
    uso=$(df -P "$directorio" | awk 'NR == 2 {sub(/%/, "", $5); print $5}')
    case "$uso" in
        ''|*[!0-9]*) uso=null ;;
    esac
    printf '{"ok":%s,"fecha":"%s","uso_disco":%s}\n' "$1" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$uso" > "$temporal_estado" &&
        chown -- "${SGR_OPERACION_OWNER:-$(id -u)}" "$temporal_estado" &&
        mv -f -- "$temporal_estado" "$operacion/respaldo.json"
)

trap 'resultado=$?; if [ "$resultado" -ne 0 ]; then
    publicar_estado false || echo "No se pudo registrar el fallo del respaldo." >&2
fi' EXIT

if [ -n "$intervalo" ]; then
    case "$intervalo" in
        *[!0-9]*|0) echo 'El intervalo de respaldo debe ser mayor que cero.' >&2; exit 2 ;;
    esac
    [ "$intervalo" -gt 0 ] || exit 2
fi
[ -d "$media" ] || { echo 'El volumen de archivos privados no está montado.' >&2; exit 1; }
mkdir -p "$directorio"
if [ -n "$propietario" ]; then
    chown -- "$propietario" "$directorio"
fi

respaldar() (
    temporal=$(mktemp -d "$directorio/.incompleto.XXXXXXXX")
    trap 'rm -rf -- "$temporal"' EXIT
    trap 'exit 1' HUP INT TERM
    inicio=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    identificador="sgr-$(date -u +%Y%m%dT%H%M%SZ)-${temporal##*.}"

    MYSQL_PWD="$DB_PASSWORD" mysqldump --host="$DB_HOST" --port="${DB_PORT:-3306}" --user="$DB_USER" \
        --single-transaction --quick --no-tablespaces --set-gtid-purged=OFF "$DB_NAME" > "$temporal/base.sql"
    [ -s "$temporal/base.sql" ]
    gzip "$temporal/base.sql"
    tar -czf "$temporal/archivos.tar.gz" -C "$media" .
    printf 'Inicio UTC: %s\nTérmino UTC: %s\n' "$inicio" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$temporal/metadata.txt"
    (
        cd "$temporal"
        gzip -t base.sql.gz
        tar -tzf archivos.tar.gz > /dev/null
        sha256sum base.sql.gz archivos.tar.gz metadata.txt > SHA256SUMS
    )
    if [ -n "$propietario" ]; then
        chown -R -- "$propietario" "$temporal"
    fi
    mv "$temporal" "$directorio/$identificador"
    printf 'Respaldo publicado: %s\n' "$identificador"
)

while true; do
    respaldar
    publicar_estado true || echo 'No se pudo registrar la ejecución del respaldo.' >&2
    [ -n "$intervalo" ] || exit 0
    sleep "$intervalo"
done
