# -*- coding: utf-8 -*-
"""Le a pagina de RECIFE do pacote de 1 vida v2 e confere contra o PDF oficial.

Reusa o parser de build_hapon2311.py (mesmo layout, mesma ancora CÓD. INTERNO),
so que apontado para o arquivo v2 de 26/11 e recortado na pagina do Recife.

Por que o Recife tinha ficado de fora em 23/11: nessa praca o porte de 1 vida
sai ABAIXO do 2 a 29 (ate -22,6% no Nosso Plano AMB Parcial), o que parecia
erro de tabela. O usuario reviu com o PDF oficial em maos (vigencia 23/11 a
31/12, cod. 40016/40017 e 21217-21219/11789-11791) e mandou habilitar.

Os valores de conferencia abaixo foram lidos do PDF que o usuario enviou, e
sao comparados com o que o parser extrai do arquivo — duas leituras
independentes da mesma tabela.
"""
import sys, os, json
sys.path.insert(0, '/Users/marcoscorrea/comparativo-ppo')
import importlib.util

spec = importlib.util.spec_from_file_location(
    'b2311', '/Users/marcoscorrea/comparativo-ppo/build_hapon2311.py')
b = importlib.util.module_from_spec(spec)
b.__dict__['__name__'] = 'b2311'          # evita rodar o main
spec.loader.exec_module(b)

PDF = os.path.expanduser('~/Downloads/20261123 a 20261231 - Super Simples 1 vida v2 (2).pdf')
PRACA = 'Recife - PE'
OUT = '/tmp/recife1v_parsed.json'

# lido do PDF oficial enviado pelo usuario: (plano, acomodacao, copart) -> 00a18, 59+
CONF = {
    ('Nosso Médico', 'Enfermaria', 'Parcial'):      (198.04, 1163.08),
    ('Nosso Médico', 'Enfermaria', 'Completa'):     (157.44, 924.64),
    ('Nosso Plano', 'Ambulatorial', 'Parcial'):     (167.87, 985.89),
    ('Nosso Plano', 'Enfermaria', 'Parcial'):       (232.99, 1368.38),
    ('Nosso Plano', 'Apartamento', 'Parcial'):      (279.59, 1642.09),
    ('Nosso Plano', 'Ambulatorial', 'Completa'):    (115.20, 676.59),
    ('Nosso Plano', 'Enfermaria', 'Completa'):      (185.22, 1087.81),
    ('Nosso Plano', 'Apartamento', 'Completa'):     (222.26, 1305.30),
}

import pdfplumber
with pdfplumber.open(PDF) as doc:
    pg = next(p for p in doc.pages if (b.city_of(p) or '') == PRACA)
    ents = b.parse_city(pg, PRACA, False)

for e in ents:
    e.pop('cod', None)
    e['vmin'], e['vmax'] = 1, 1

print('=== RECIFE · PORTE 1 VIDA · %d entradas lidas' % len(ents))
print('%-24s %-12s %-10s %10s %11s' % ('plano', 'acomodação', 'copart', '00 a 18', '59 ou mais'))
for e in sorted(ents, key=lambda e: (e['plano'], e['coparticipacao'], e['acomodacao'])):
    print('%-24s %-12s %-10s %10.2f %11.2f'
          % (e['label'], e['acomodacao'], e['coparticipacao'],
             e['precos']['00 a 18'], e['precos']['59 ou mais']))

# ---- confere contra o PDF oficial, linha a linha
falhas = 0
for (plano, acom, cop), (a, z) in CONF.items():
    cand = [e for e in ents if e['plano'] == plano and e['acomodacao'] == acom
            and e['coparticipacao'] == cop and '+ Odonto' not in e['label']]
    if not cand:
        print('FALTOU no parser: %s %s %s' % (plano, acom, cop)); falhas += 1; continue
    g = cand[0]['precos']
    ok = abs(g['00 a 18'] - a) < 0.005 and abs(g['59 ou mais'] - z) < 0.005
    if not ok:
        print('DIVERGE %s %s %s: PDF %.2f/%.2f  parser %.2f/%.2f'
              % (plano, acom, cop, a, z, g['00 a 18'], g['59 ou mais'])); falhas += 1
print('\nconferencia contra o PDF oficial: %d de %d combinacoes batem'
      % (len(CONF) - falhas, len(CONF)))
assert not falhas, 'o parser nao reproduz o PDF — nao gravar'

# ---- compara com o porte 2 a 29 que ja esta no catalogo
cat = json.load(open('/Users/marcoscorrea/comparativo-ppo/catalog.json'))
print('\n1 vida x 2 a 29 (faixa 00 a 18), para o usuario conferir:')
for e in sorted(ents, key=lambda e: (e['plano'], e['coparticipacao'], e['acomodacao'])):
    if '+ Odonto' in e['label']:
        continue
    ref = [x for x in cat if x.get('praca') == PRACA and x.get('vmin') == 2
           and x.get('label') == e['label'] and x.get('acomodacao') == e['acomodacao']
           and x.get('coparticipacao') == e['coparticipacao']]
    if ref:
        v1, v2 = e['precos']['00 a 18'], ref[0]['precos']['00 a 18']
        print('   %-16s %-12s %-10s 1 vida %8.2f · 2-29 %8.2f · %+.1f%%'
              % (e['label'], e['acomodacao'], e['coparticipacao'], v1, v2, 100 * (v1 / v2 - 1)))
    else:
        print('   %-16s %-12s %-10s 1 vida %8.2f · sem equivalente em 2-29'
              % (e['label'], e['acomodacao'], e['coparticipacao'], e['precos']['00 a 18']))

json.dump({PRACA: ents}, open(OUT, 'w'), ensure_ascii=False)
print('\ngravado %s (%d entradas)' % (OUT, len(ents)))
