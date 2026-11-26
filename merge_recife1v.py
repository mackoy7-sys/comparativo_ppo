# -*- coding: utf-8 -*-
"""Habilita o porte de 1 VIDA em RECIFE - PE no catalogo.

Em 23/11 o Recife ficou de fora da carga de 1 vida porque la o preco de 1 vida
sai ABAIXO do porte 2 a 29 (ate -22,7% no Nosso Plano AMB Parcial), o que
parecia erro de tabela. O usuario reviu com o PDF oficial em maos (vigencia
23/11/2026 a 31/12/2026, cod. interno 40016/40017 e 21217-21219 / 11789-11791)
e mandou habilitar em 26/11.

Fonte: ~/Downloads/20261123 a 20261231 - Super Simples 1 vida v2 (2).pdf, pg 2,
lida pelo parser do build_hapon2311.py e conferida celula a celula contra o PDF
(scratchpad/recife_1vida.py: 8 de 8 combinacoes).

As 8 linhas da tabela viram 16 entradas: cada uma ganha a gemea "+ Odonto" com
o MESMO preco. E a convencao do catalogo — a tabela de 1 vida nao tem a linha
ASSISTENCIA (Medica1/Medica2), entao nao ha desconto por levar odonto junto, e
o premio odontologico entra a parte, pelo odonto.json. Conferido: em Fortaleza
(mesma remessa) e no proprio Recife 2 a 29, as 14 gemeas tem preco identico.

Use --apply para gravar.
"""
import json, sys, shutil, datetime, collections

CAT = '/Users/marcoscorrea/comparativo-ppo/catalog.json'
NOVO = '/tmp/recife1v_parsed.json'
PRACA = 'Recife - PE'
APPLY = '--apply' in sys.argv
BANDS = ["00 a 18", "19 a 23", "24 a 28", "29 a 33", "34 a 38", "39 a 43",
         "44 a 48", "49 a 53", "54 a 58", "59 ou mais"]

cat = json.load(open(CAT))
lidas = json.load(open(NOVO))[PRACA]
assert len(lidas) == 8, 'esperava 8 linhas lidas do PDF, vieram %d' % len(lidas)
assert not [e for e in cat if e.get('praca') == PRACA and e.get('vmin') == 1], \
    'Recife ja tem porte 1-1 no catalogo'

maxid = max(int(e['id']) for e in cat if str(e.get('id')).isdigit())
novos = []
for e in sorted(lidas, key=lambda x: (x['plano'], x['coparticipacao'], x['acomodacao'])):
    pr = {b: e['precos'][b] for b in BANDS}
    assert all(isinstance(pr[b], (int, float)) and pr[b] > 0 for b in BANDS), \
        'faixa zerada em %s' % e
    for odo in (False, True):
        maxid += 1
        novos.append(dict(
            id=maxid, operadora='Hapvida', plano=e['plano'],
            label=e['plano'] + (' + Odonto' if odo else ''),
            acomodacao=e['acomodacao'], coparticipacao=e['coparticipacao'],
            mei=False, categoria='Geral', tipo='Empresarial', praca=PRACA,
            vmin=1, vmax=1, precos=dict(pr)))

print('=== RECIFE · PORTE 1 VIDA')
print('%-24s %-12s %-10s %10s %11s' % ('produto', 'acomodação', 'copart', '00 a 18', '59 ou mais'))
for n in novos:
    print('%-24s %-12s %-10s %10.2f %11.2f'
          % (n['label'], n['acomodacao'], n['coparticipacao'],
             n['precos']['00 a 18'], n['precos']['59 ou mais']))

saida = cat + novos
# ---- travas
def chave(e):
    return (e.get('praca'), e.get('label'), e.get('acomodacao'), e.get('coparticipacao'),
            e.get('tipo'), bool(e.get('mei')), e.get('vmin'), e.get('vmax'),
            e.get('categoria'), e.get('contratacao'), e.get('codint'))
dup = [k for k, n in collections.Counter(chave(e) for e in saida).items() if n > 1]
assert not dup, 'chave duplicada apos o merge: %s' % dup[:3]
r1 = [e for e in saida if e.get('praca') == PRACA and e.get('vmin') == 1]
assert len(r1) == 16, 'esperava 16 entradas de 1 vida em Recife, ficaram %d' % len(r1)
# gemeas "+ Odonto" com preco identico, como no resto do catalogo
for n in novos:
    if '+ Odonto' not in n['label']:
        continue
    base = next(x for x in novos if x['label'] == n['label'].replace(' + Odonto', '')
                and x['acomodacao'] == n['acomodacao'] and x['coparticipacao'] == n['coparticipacao'])
    assert base['precos'] == n['precos'], 'gemea com preco diferente: %s' % n['label']
# o Recife nao tem tabela MEI — a correcao de hoje nao pode escondê-lo
assert not any(e.get('mei') for e in saida if e.get('praca') == PRACA), \
    'Recife passou a ter entrada MEI — rever a regra naoVendeMei'

print('\ncatálogo: %d -> %d entradas · Recife: %d -> %d'
      % (len(cat), len(saida),
         len([e for e in cat if e.get('praca') == PRACA]),
         len([e for e in saida if e.get('praca') == PRACA])))
print('praças com porte 1 vida: %d -> %d'
      % (len({e['praca'] for e in cat if e.get('vmin') == 1}),
         len({e['praca'] for e in saida if e.get('vmin') == 1})))

if APPLY:
    shutil.copy(CAT, CAT + '.bak_recife1v_' + datetime.datetime.now().strftime('%Y%m%d_%H%M'))
    json.dump(saida, open(CAT, 'w'), ensure_ascii=False)
    print('\nGRAVADO: %s' % CAT)
else:
    print('\n(simulacao — use --apply)')
