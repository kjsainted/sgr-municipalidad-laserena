"""Genera el ER y el diagrama de clases (DOT) desde los modelos Django vigentes.
Uso: python manage.py shell < docs/entrega-final/informe-fuente/scripts/diagramas_modelo.py"""
import inspect
from pathlib import Path
from django.apps import apps
from django.db import models
OUT = Path('docs/entrega-final/informe-fuente/diagramas')
OUT.mkdir(parents=True, exist_ok=True)
MODS = [m for m in apps.get_models() if m._meta.app_label in ('gestion', 'cuentas')]
USER = apps.get_model('auth', 'User'); GROUP = apps.get_model('auth', 'Group')
def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
def tipo(f):
    t = f.get_internal_type().replace('Field', '')
    if getattr(f, 'max_length', None) and t in ('Char', 'Email', 'Slug'): t += f'({f.max_length})'
    return t
COLOR = {'cuentas': '#fbeded', 'gestion': '#ffffff'}
def tabla(m, todos=True):
    filas = []
    for f in m._meta.concrete_fields:
        mark = 'PK' if f.primary_key else 'FK' if f.is_relation else 'UQ' if f.unique else ''
        nombre = f.column if f.is_relation else f.name
        if not todos and not mark: continue
        cel = f'<font color="#8b1d19"><b>{mark}</b></font>' if mark else ' '
        filas.append(f'<tr><td align="left">{cel}</td><td align="left">{esc(nombre)}</td><td align="left"><font color="#6e6360">{esc(tipo(f))}{"" if f.null is False else " (null)"}</font></td></tr>')
    for f in m._meta.many_to_many:
        filas.append(f'<tr><td align="left"><font color="#8b1d19"><b>M:N</b></font></td><td align="left">{esc(f.name)}</td><td align="left"><font color="#6e6360">→ {f.related_model.__name__}</font></td></tr>')
    for c in m._meta.constraints:
        if isinstance(c, models.UniqueConstraint):
            filas.append(f'<tr><td align="left"><font color="#1f4e79"><b>UQ</b></font></td><td align="left" colspan="2"><font color="#1f4e79">({esc(" + ".join(c.fields))})</font></td></tr>')
        elif isinstance(c, models.CheckConstraint):
            filas.append(f'<tr><td align="left"><font color="#1f4e79"><b>CK</b></font></td><td align="left" colspan="2"><font color="#1f4e79">{esc(c.name)}</font></td></tr>')
    for i in m._meta.indexes:
        filas.append(f'<tr><td align="left"><font color="#1f4e79"><b>IX</b></font></td><td align="left" colspan="2"><font color="#1f4e79">({esc(", ".join(i.fields))})</font></td></tr>')
    bg = COLOR.get(m._meta.app_label, '#f4f4f4')
    return (f'"{m.__name__}" [label=<<table border="0" cellborder="0" cellspacing="0" cellpadding="3" bgcolor="{bg}">'
            f'<tr><td colspan="3" bgcolor="#C41230"><font color="white"><b>{m._meta.db_table}</b></font></td></tr>{"".join(filas)}</table>>];')
def rel_card(f):
    if f.one_to_one: return '1', '0..1'
    return '1' if not f.null else '0..1', '*'
# ---------- ER
L = ['digraph ER {', 'graph [rankdir=LR, splines=true, nodesep=0.35, ranksep=0.9, fontname="Helvetica", bgcolor="white"];',
     'node [shape=plain, fontname="Helvetica", fontsize=9];', 'edge [fontname="Helvetica", fontsize=8, color="#8b1d19", arrowhead=none];']
L.append(f'"User" [label=<<table border="0" cellborder="0" cellpadding="3" bgcolor="#eeeeee"><tr><td colspan="3" bgcolor="#6e6360"><font color="white"><b>auth_user</b></font></td></tr><tr><td align="left"><b>PK</b></td><td align="left">id</td><td align="left">Auto</td></tr><tr><td align="left"><b>UQ</b></td><td align="left">username</td><td align="left">Char(150)</td></tr><tr><td> </td><td align="left">password (hash)</td><td align="left">Char(128)</td></tr><tr><td> </td><td align="left">email, nombres, is_active</td><td> </td></tr></table>>];')
L.append('"Group" [label=<<table border="0" cellborder="0" cellpadding="3" bgcolor="#eeeeee"><tr><td colspan="3" bgcolor="#6e6360"><font color="white"><b>auth_group</b></font></td></tr><tr><td align="left"><b>PK</b></td><td align="left">id</td><td align="left">Auto</td></tr><tr><td align="left"><b>UQ</b></td><td align="left">name</td><td align="left">Char(150)</td></tr></table>>];')
for m in MODS: L.append(tabla(m))
names = {m.__name__ for m in MODS} | {'User', 'Group'}
for m in MODS:
    for f in m._meta.concrete_fields:
        if f.is_relation and f.related_model.__name__ in names:
            a, b = rel_card(f)
            L.append(f'"{f.related_model.__name__}" -> "{m.__name__}" [taillabel="{a}", headlabel="{b}", label="{f.name}", fontcolor="#6e6360"];')
    for f in m._meta.many_to_many:
        if f.related_model.__name__ in names:
            L.append(f'"{m.__name__}" -> "{f.related_model.__name__}" [taillabel="*", headlabel="*", style=dashed, label="{f.name}"];')
L.append('}'); (OUT / 'er.dot').write_text('\n'.join(L))
# ---------- Clases
def metodos(cls):
    out = []
    for n, v in cls.__dict__.items():
        if n.startswith('_') and n not in ('__str__',): continue
        if inspect.isfunction(v) or isinstance(v, (property, classmethod, staticmethod)):
            out.append(n + ('' if isinstance(v, property) else '()'))
    return out[:9]
def clase(cls, abstract=False):
    heredados = {f.name for b in cls.__mro__[1:] if hasattr(b, '_meta') and getattr(b._meta, 'abstract', False) for f in b._meta.fields}
    attrs = [f'{f.name}: {f.get_internal_type().replace("Field","")}' for f in cls._meta.local_fields if not f.is_relation and f.name != 'id' and f.name not in heredados][:9] if not abstract else \
            [f'{f.name}: {f.get_internal_type().replace("Field","")}' for f in cls._meta.fields if f.name != 'id' and not f.is_relation][:6]
    ms = metodos(cls)
    head = f'<i>«abstract»<br/>{cls.__name__}</i>' if abstract else f'<b>{cls.__name__}</b>'
    a = ''.join(f'<tr><td align="left">{esc(x)}</td></tr>' for x in attrs) or '<tr><td> </td></tr>'
    mm = ''.join(f'<tr><td align="left">+ {esc(x)}</td></tr>' for x in ms) or '<tr><td> </td></tr>'
    return (f'"{cls.__name__}" [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="3" color="#8b1d19">'
            f'<tr><td bgcolor="#fbeded">{head}</td></tr><tr><td><table border="0" cellpadding="1">{a}</table></td></tr>'
            f'<tr><td><table border="0" cellpadding="1">{mm}</table></td></tr></table>>];')
C = ['digraph Clases {', 'graph [rankdir=BT, nodesep=0.3, ranksep=0.7, fontname="Helvetica"];', 'node [shape=plain, fontname="Helvetica", fontsize=8.5];', 'edge [fontname="Helvetica", fontsize=7.5, color="#6e6360"];']
abst = set()
for m in MODS:
    for base in m.__mro__[1:]:
        if base is models.Model: break
        if hasattr(base, '_meta') and base._meta.abstract and base.__module__.startswith('gestion'):
            abst.add(base)
for base in abst: C.append(clase(base, True))
for m in MODS: C.append(clase(m))
for m in MODS:
    parent = next((b for b in m.__bases__ if b in abst), None)
    if parent: C.append(f'"{m.__name__}" -> "{parent.__name__}" [arrowhead=empty, color="#8b1d19"];')
for base in abst:
    for b in base.__bases__:
        if b in abst: C.append(f'"{base.__name__}" -> "{b.__name__}" [arrowhead=empty, color="#8b1d19"];')
for m in MODS:
    for f in m._meta.local_fields:
        if f.is_relation and f.related_model.__name__ in {x.__name__ for x in MODS}:
            a, b = rel_card(f)
            C.append(f'"{m.__name__}" -> "{f.related_model.__name__}" [arrowhead=vee, style=solid, headlabel="{a}", taillabel="{b}", label="{f.name}"];')
C.append('}'); (OUT / 'clases.dot').write_text('\n'.join(C))
print('ok', len(MODS), 'modelos;', len(abst), 'abstractas')
# ---------- ER por dominio (legible en una página)
POR = {m.__name__: m for m in MODS}
def ref(n):
    return f'"{n}" [label=<<table border="0" cellborder="0" cellpadding="4" bgcolor="#f1ecea"><tr><td><font color="#6e6360"><b>{n}</b></font></td></tr></table>>];'
DOM = {
 'er-cuentas': (['Delegacion', 'Perfil', 'Rol', 'RecuperacionClave', 'Secuencia'], ['User', 'Group']),
 'er-atencion': (['TipoAtencion', 'SubAtencion', 'Atencion', 'GestionTubo', 'HistorialEstado', 'Carta', 'CasoSocial', 'Organizacion'], ['Delegacion', 'User']),
 'er-sgr': (['ItemMeta', 'ActividadSGR', 'MetaFuncionario', 'AusenciaSGR', 'ReclamoSGR', 'Evidencia', 'RevisionPertinenciaSGR'], ['Delegacion', 'User', 'GestionTubo', 'CasoSocial']),
 'er-operacion': (['PeriodoSGR', 'MovimientoPeriodoSGR', 'AlertaSGR', 'PoliticaAlertasSGR'], ['Delegacion', 'User']),
}
for nombre, (full, refs) in DOM.items():
    D = ['digraph ER {', 'graph [rankdir=LR, nodesep=0.3, ranksep=1.1, fontname="Helvetica", concentrate=false];',
         'node [shape=plain, fontname="Helvetica", fontsize=9];', 'edge [fontname="Helvetica", fontsize=8, color="#8b1d19", arrowhead=none, fontcolor="#6e6360"];']
    for n in full: D.append(tabla(POR[n]))
    for n in refs: D.append(ref(n))
    inc = set(full) | set(refs)
    for n in full:
        for f in POR[n]._meta.concrete_fields:
            t = f.related_model.__name__ if f.is_relation else None
            if t in inc:
                a, b = rel_card(f)
                D.append(f'"{t}" -> "{n}" [taillabel="{a}", headlabel="{b}", label="{f.name}"];')
    D.append('}'); (OUT / f'{nombre}.dot').write_text('\n'.join(D))
print('dominios ok')
