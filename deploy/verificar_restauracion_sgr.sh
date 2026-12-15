#!/bin/sh
set -eu
umask 077

[ "$#" -eq 1 ] || { echo 'Uso: sh deploy/verificar_restauracion_sgr.sh RUTA_DEL_RESPALDO' >&2; exit 2; }
respaldo=$(cd "$1" && pwd -P)
inicio=$(date +%s)
contenedor=''
limpiar() {
    if [ -n "$contenedor" ]; then
        docker rm -f -v "$contenedor" > /dev/null 2>&1 || true
    fi
}
trap limpiar EXIT
trap 'exit 1' HUP INT TERM

contenedor=$(docker run -d --network none \
    -e MYSQL_ROOT_PASSWORD="$(openssl rand -hex 24)" -e MYSQL_DATABASE=sgr_restauracion \
    --mount "type=bind,source=$respaldo,target=/copia,readonly" mysql:8.4)

docker exec "$contenedor" sh -c 'cd /copia && sha256sum -c SHA256SUMS'
intentos=0
until docker exec "$contenedor" sh -c '
    [ "$(cat /proc/1/comm)" = mysqld ] &&
        MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot --batch -e "SELECT 1" sgr_restauracion
' > /dev/null 2>&1; do
    intentos=$((intentos + 1))
    if [ "$intentos" -ge 90 ]; then
        echo 'No inició la instancia aislada de MySQL.' >&2
        exit 1
    fi
    sleep 2
done

docker exec "$contenedor" sh -ec '
    gzip -cd /copia/base.sql.gz > /tmp/copia.sql
    MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot sgr_restauracion < /tmp/copia.sql
    mkdir -p /tmp/media-restaurada
    tar -xzf /copia/archivos.tar.gz --no-same-owner --no-same-permissions -C /tmp/media-restaurada
    MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot --batch --raw --skip-column-names sgr_restauracion -e "
        SELECT archivo FROM gestion_evidencia
        UNION ALL SELECT foto FROM cuentas_perfil WHERE LENGTH(foto) > 0;
    " > /tmp/referencias-media
    verificados=0
    while IFS= read -r ruta; do
        archivo=$(realpath -e -- "/tmp/media-restaurada/$ruta") || {
            echo "Falta un archivo privado referenciado en la base restaurada." >&2
            exit 1
        }
        case "$archivo" in
            /tmp/media-restaurada/*) [ -f "$archivo" ] || exit 1 ;;
            *) echo "Una referencia de media sale del directorio restaurado." >&2; exit 1 ;;
        esac
        verificados=$((verificados + 1))
    done < /tmp/referencias-media
    printf "Base restaurada y %s referencias de media comprobadas.\n" "$verificados"
'
printf 'Tiempo del ensayo aislado: %s s.\n' "$(( $(date +%s) - inicio ))"
