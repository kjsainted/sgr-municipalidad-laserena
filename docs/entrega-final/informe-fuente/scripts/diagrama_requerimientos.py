"""Diagrama de requerimientos (estilo SysML) generado desde docs/trazabilidad/matriz.csv."""
import csv, re, textwrap
from pathlib import Path
R = list(csv.DictReader(open('docs/trazabilidad/matriz.csv', encoding='utf-8-sig')))
COL = {'Completo': ('#e3f1e6', '#1e7e4a'), 'Parcial': ('#fff2d6', '#a86b00'), 'Pendiente': ('#fbe1e3', '#C41230')}
GR = [('Administración y configuración', lambda n: n.startswith('RF-') and (int(n[3:]) <= 8 or int(n[3:]) == 38)),
      ('Registro operativo y evidencias', lambda n: n.startswith('RF-') and 9 <= int(n[3:]) <= 15),
      ('Agenda colectiva y tubo de trabajo', lambda n: n.startswith('RF-') and 16 <= int(n[3:]) <= 21),
      ('Cálculo, semáforo y tableros', lambda n: n.startswith('RF-') and 22 <= int(n[3:]) <= 31),
      ('Consulta, exportación y coordinación', lambda n: n.startswith('RF-') and 32 <= int(n[3:]) <= 37),
      ('Requisitos no funcionales', lambda n: n.startswith('RNF-'))]
def corto(t):
    t = re.sub(r'\[reconstruido: ([^\]]*)\]', r'\1', t); t = re.sub(r'\[[^\]]*\]', '', t).split('.')[0].split(':')[0].strip().replace('«8ore tapas»', 'multietapa')
    return '\\n'.join(textwrap.wrap(t, 24))
L = ['digraph R {', 'graph [rankdir=LR, fontname="Helvetica", nodesep=0.08, ranksep=0.35, pad=0.15, newrank=true];',
     'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=7.5, margin="0.05,0.02", width=1.55];',
     'edge [color="#9d918d", arrowhead=none, style=dashed];',
     'root [label="«requirement»\\nSGR · requisitos de la Guía\\n38 RF + 18 RNF", fillcolor="#C41230", fontcolor=white, color="#8b1d19", fontsize=9];']
for i, (g, f) in enumerate(GR):
    filas = [x for x in R if f(x['ID'])]
    cnt = {e: sum(1 for x in filas if x['Estado'] == e) for e in COL}
    L.append(f'g{i} [label="«requirement»\\n{g}\\n{cnt["Completo"]} C · {cnt["Parcial"]} P · {cnt["Pendiente"]} Pend.", fillcolor="#fbeded", color="#8b1d19", fontsize=8.5, width=2.1];')
    L.append(f'root -> g{i} [style=solid, arrowtail=odiamond, dir=back, color="#8b1d19"];')
    L.append(f'subgraph cluster_{i} {{ style=invis; ')
    prev = None
    for x in filas:
        bg, fg = COL[x['Estado']]; n = x['ID'].replace('-', '_')
        L.append(f'{n} [label="{x["ID"]}\\n{corto(x["Requisito o criterio"])}", fillcolor="{bg}", color="{fg}"];')
    L.append('}')
    # columnas de hasta 7 requisitos por grupo
    for j, x in enumerate(filas):
        n = x['ID'].replace('-', '_')
        if j < 7: L.append(f'g{i} -> {n};')
        else: L.append(f'{filas[j-7]["ID"].replace("-", "_")} -> {n} [style=invis];')
L.append('leyenda [shape=plain, label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="3"><tr><td bgcolor="#e3f1e6">Completo</td><td bgcolor="#fff2d6">Parcial</td><td bgcolor="#fbe1e3">Pendiente</td></tr></table>>];')
L.append('}')
Path('docs/entrega-final/informe-fuente/diagramas/requerimientos.dot').write_text('\n'.join(L)); print('ok')
