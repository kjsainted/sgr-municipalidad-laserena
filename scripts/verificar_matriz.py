"""Verifica la matriz SGR y genera su presentación Markdown desde el CSV."""

import argparse
import csv
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX_DIR = ROOT / 'docs/trazabilidad'
LOG_PATH = 'docs/entrega-final/bitacora-pruebas.md'
INVENTORY = ROOT / '.private/claude-sync/codex-2-filas-base.csv'
SUPPLEMENT = MATRIX_DIR / 'inventario-encargo-4.csv'
SOURCE_FIELDS = ('ID', 'Grupo', 'Fuente', 'Requisito o criterio')
FIELDS = (*SOURCE_FIELDS, 'Estado', 'Código', 'Prueba pytest', 'Ejecución', 'Alcance o brecha', 'Referencias')
STATES = ('Completo', 'Parcial', 'Pendiente', 'Fuera de alcance')
PENDING = 'pendiente de ejecución'


def read_csv(path, fields):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(fields):
            raise ValueError(f'{path.name}: se esperaban las columnas {", ".join(fields)}')
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f'{path.name}: hay filas con columnas faltantes o adicionales')
    return rows


def references(value):
    return [reference.strip() for reference in value.split(';') if reference.strip()]


def collected_nodes():
    env = os.environ.copy()
    env_path = INVENTORY.with_name('entorno-pruebas.env')
    if env_path.is_file():
        match = re.fullmatch(r'DB_PORT=([0-9]+)', env_path.read_text(encoding='utf-8').strip())
        if not match:
            raise ValueError(f'{env_path.name}: se esperaba DB_PORT con un puerto numérico')
        env['DB_PORT'] = match[1]
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', '--collect-only', '-q', '-p', 'no:cacheprovider'],
        cwd=ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode:
        raise ValueError(f'Falló la recolección de pytest\n{result.stdout}')
    return {line for line in result.stdout.splitlines() if '::' in line}


def cited_path(reference):
    path = (ROOT / reference).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError(f'ruta inválida o inexistente: {reference}')
    return path


def validate_code(reference):
    match = re.fullmatch(r'([^:#]+):([1-9][0-9]*)', reference)
    if not match:
        raise ValueError(f'se esperaba una referencia de código ruta:línea: {reference}')
    path = cited_path(match[1])
    if path.suffix not in {'.py', '.js', '.css', '.html', '.sh', '.yaml', '.conf'}:
        raise ValueError(f'la referencia debe apuntar a código o configuración: {reference}')
    with path.open(encoding='utf-8') as stream:
        if not any(i == int(match[2]) for i, _ in enumerate(stream, start=1)):
            raise ValueError(f'línea inexistente: {reference}')


def manual_cases():
    content = cited_path(LOG_PATH).read_text(encoding='utf-8')
    return {
        match[1]: match[2]
        for match in re.finditer(r'^#### (DEMO-[0-9]{2}) · [^\n]+\n(.*?)(?=^#{1,4} |\Z)', content, re.M | re.S)
    }


def validate_rows(inventory, rows, nodes, cases):
    expected = Counter(row['ID'] for row in inventory)
    actual = Counter(row['ID'] for row in rows)
    if len(expected) != len(inventory) or '' in expected:
        raise ValueError('El inventario y su suplemento deben tener IDs únicos y no vacíos')
    bad_ids = [identifier for identifier, count in actual.items() if count != 1]
    if actual != expected:
        raise ValueError(
            f'IDs faltantes: {", ".join(sorted(expected.keys() - actual.keys())) or "ninguno"}. '
            f'IDs ajenos: {", ".join(sorted(actual.keys() - expected.keys())) or "ninguno"}. '
            f'IDs repetidos: {", ".join(sorted(bad_ids)) or "ninguno"}.'
        )
    by_id = {row['ID']: row for row in inventory}
    errors = []
    for row in rows:
        identifier, state = row['ID'], row['Estado']
        try:
            if any(row[field] != by_id[identifier][field] for field in SOURCE_FIELDS):
                raise ValueError('la fuente, el grupo o el texto difieren del inventario')
            if state not in STATES or not row['Alcance o brecha'].strip():
                raise ValueError('falta un estado válido o su justificación')
            if state == 'Parcial' and not re.search(r'\bfalta:\s+\S', row['Alcance o brecha'], re.I):
                raise ValueError('se requiere una brecha concreta introducida por «falta:»')
            code = references(row['Código'])
            for reference in code:
                validate_code(reference)
            tests = references(row['Prueba pytest'])
            for node in tests:
                cited_path(node.split('::', 1)[0])
                if node not in nodes:
                    raise ValueError(f'nodo pytest no recolectado: {node}')
            manual_results = []
            for reference in references(row['Referencias']):
                if re.fullmatch(r'DEMO-[0-9]{2}', reference):
                    if reference not in cases:
                        raise ValueError(f'caso manual ausente de la bitácora: {reference}')
                    result = re.search(r'^- \*\*Obtenido\*\* (.+)$', cases[reference], re.M)
                    if not result:
                        raise ValueError(f'caso manual sin resultado: {reference}')
                    if result[1] != 'por ejecutar (humano)':
                        manual_results.append(reference)
                else:
                    cited_path(reference.split('#', 1)[0])
            execution = row['Ejecución']
            if execution != PENDING and (
                not re.fullmatch(r'\d{4}-\d{2}-\d{2} · .+', execution) or not (tests or manual_results)
            ):
                raise ValueError('la ejecución requiere fecha, resultado y prueba o caso ejecutado')
            if state == 'Completo' and (
                not code or not (tests or manual_results)
                or (execution != PENDING and not re.search(r'\baprobadas?\b', execution))
            ):
                raise ValueError('Completo exige código y prueba pertinente o caso manual con resultado aprobatorio')
        except ValueError as error:
            errors.append(f'{identifier} · {error}')
    if errors:
        raise ValueError('\n'.join(errors))


def markdown_cell(value):
    return value.replace('|', r'\|').replace('\n', '<br>')


def repository_link(reference):
    path, _, anchor = reference.partition('#')
    url = f'../../{path}' + (f'#{anchor}' if anchor else '')
    return f'[{reference}](<{url}>)'


def render_markdown(rows):
    totals = Counter(row['Estado'] for row in rows)
    complete_pending = sum(row['Estado'] == 'Completo' and row['Ejecución'] == PENDING for row in rows)
    content = [
        '# Matriz de trazabilidad del SGR',
        '',
        'Aplicación revisada en `06c6372` el 14 de diciembre de 2026. '
        'El inventario sigue la Guía SGR, la segunda evaluación, las indicaciones de cierre y las diez reglas de la matriz. '
        'El [suplemento del encargo 4](inventario-encargo-4.csv) incorpora requisitos y mockups de la segunda evaluación.',
        '',
        '| Estado | Filas |',
        '| --- | ---: |',
        f'| Completo, ejecutado | {totals["Completo"] - complete_pending} |',
        f'| Completo, pendiente de ejecución | {complete_pending} |',
        *(f'| {state} | {totals[state]} |' for state in STATES[1:]),
        f'| **Total** | **{len(rows)}** |',
        '',
        '«Ejecución» corresponde a las pruebas o al caso citados en la fila. En una fila Parcial, '
        'una prueba aprobada respalda solo la parte descrita. Los casos con ejecución humana pendiente '
        'se identifican en la bitácora. La configuración del despliegue requiere [COMPLETAR: confirmación de despliegue].',
        '',
        '[Matriz CSV](matriz.csv) · [Decisiones](decisiones.md) · [Bitácora y OWASP](../entrega-final/bitacora-pruebas.md)',
    ]
    display_fields = [field for field in FIELDS if field != 'Grupo']
    for group in dict.fromkeys(row['Grupo'] for row in rows):
        content += [
            '',
            f'## {group}',
            '',
            '| ' + ' | '.join(display_fields) + ' |',
            '| ' + ' | '.join('---' for _ in display_fields) + ' |',
        ]
        for row in rows:
            if row['Grupo'] != group:
                continue
            display = dict(row)
            code_links = []
            for ref in references(row['Código']):
                path, line = ref.rsplit(':', 1)
                code_links.append(f'[{ref}](<../../{path}#L{line}>)')
            display['Código'] = '<br>'.join(code_links)
            display['Prueba pytest'] = '<br>'.join(f'`{node}`' for node in references(row['Prueba pytest']))
            display['Referencias'] = '<br>'.join(
                f'[{ref}](../entrega-final/bitacora-pruebas.md#{ref.lower()})'
                if ref.startswith('DEMO-') else repository_link(ref)
                for ref in references(row['Referencias'])
            )
            content.append('| ' + ' | '.join(markdown_cell(display[field]) or '—' for field in display_fields) + ' |')
    return '\n'.join(content) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventario', type=Path, default=INVENTORY, help='CSV de las 148 filas base de trazabilidad')
    parser.add_argument('--generar-md', action='store_true', help='regenerar matriz.md después de validar matriz.csv')
    args = parser.parse_args()
    try:
        inventory = read_csv(args.inventario, SOURCE_FIELDS)
        supplement = read_csv(SUPPLEMENT, SOURCE_FIELDS)
        if len(inventory) != 148 or len(supplement) != 13:
            raise ValueError('Se esperaban 148 filas base y 13 filas en el suplemento del encargo 4')
        rows = read_csv(MATRIX_DIR / 'matriz.csv', FIELDS)
        nodes = collected_nodes()
        validate_rows([*inventory, *supplement], rows, nodes, manual_cases())
        markdown = render_markdown(rows)
        markdown_path = MATRIX_DIR / 'matriz.md'
        if args.generar_md:
            markdown_path.write_text(markdown, encoding='utf-8')
        elif markdown_path.read_text(encoding='utf-8') != markdown:
            raise ValueError('matriz.md difiere de matriz.csv; ejecuta el verificador con --generar-md')
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f'{len(rows)} filas verificadas y {len(nodes)} nodos pytest recolectados.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
