#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""APLICA a remessa HMO (linha Smart) de 09/12/2026 a 31/12/2026 no catalog.json.

Entrada: /tmp/hmo1209_parsed.json (build_hmo1209.py) — 797 entradas, 10 praças.
A linha Metais/Tradicional (build_ppo1209.py, 1.512 entradas) saiu IGUAL ao
catálogo nas 1.512 — esta remessa não mexe nela.

MUDAM 96 entradas, em dois fatos distintos:

  A) SOROCABA, 16 combinações do porte 30-99 (Nosso Médico, Smart 300,
     Smart UP). É uma TROCA: o novo valor do Compulsório é exatamente o antigo
     da Adesão, e vice-versa, nas 10 faixas. Não é reajuste. Três medições
     mostram que é correção da FONTE, não erro de parse:
       1. Em 09/11 o cód. 45231 (arquivo de ADESÃO) valia 102,52 e o 45232
          (COMPULSÓRIO) valia 107,92; em 09/12 valem 107,92 e 102,52. Os
          códigos ficaram no mesmo arquivo; os VALORES trocaram de lado.
       2. Na tabela nova a Adesão é a mais cara nas NOVE praças.
       3. No catálogo de hoje Sorocaba é a ÚNICA exceção. Aplicar põe Sorocaba
          na mesma regra das outras oito (trava 7).

  B) SMART FLEX, 80 combinações em Americana, Campinas, Jundiaí e Sorocaba.
     A remessa de 09/11 NÃO trazia coluna Smart Flex nessas praças; a de 09/12
     traz (20 páginas em cada). Os valores do catálogo vinham de carga antiga,
     por isso a variação é larga (-17,6% a +13,1%) e NÃO cabe numa faixa
     estreita — quem garante estes números é a trava 6, que confere TODAS as
     entradas no PDF pelo CÓD. INTERNO.

⚠ POR QUE ISTO QUASE PASSOU EM BRANCO: o PROD_MAP do build_hmo só tinha
"SMART FLEX SP". Nessas quatro praças o PDF escreve só "SMART FLEX", e as 80
colunas caíam em "produto sem mapa" — um aviso no meio de centenas. O mapa foi
corrigido no build_hmo1209.py.

Casamento por `plano`, não por `label`; cada grupo leva o par simples /
"+ Odonto", que nestas praças tem o mesmo preço médico.

NÃO cria produto novo: "Basic Referência" (45 entradas) segue de fora e só
entra com --com-novos. As 10 sem par (Pleno Vale do Paraíba em SJC e duas
lacunas de Smart Prime) são listadas, não engolidas.

Ensaio por padrão; grava só com --gravar (backup com carimbo de hora).
"""
import collections, datetime, json, os, re, shutil, sys, unicodedata

NOVO = "/tmp/hmo1209_parsed.json"
CAT = "/Users/marcoscorrea/comparativo-ppo/catalog.json"
PDFS = "/Users/marcoscorrea/Downloads/remessa_0912/"
BANDS = ["00 a 18", "19 a 23", "24 a 28", "29 a 33", "34 a 38",
         "39 a 43", "44 a 48", "49 a 53", "54 a 58", "59 ou mais"]

ESPERADO_MUDA = 96
SWAP_PRACAS = {"Sorocaba - SP"}
SWAP_PROD = {"Nosso Médico", "Smart 300", "Smart UP"}
SWAP_N = 16
FLEX_PRACAS = {"Americana - SP", "Campinas - SP", "Jundiaí - SP", "Sorocaba - SP"}
FLEX_N = 80
LIMITE = 0.25
# porte -> trecho do nome do arquivo, para a conferência no PDF
ARQ_DE = {(1, False, ""): "Super Simples 1 Vida",
          (2, True, ""): "2 a 29 vidas - MEI",
          (2, False, ""): "2 a 29 vidas - Demais Empresas",
          (30, False, "Compulsório"): "PME - Compulsório",
          (30, False, "Adesão"): "PME - Adesão"}


def sq(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode()
    return s.upper().replace(" ", "")


def chave(e, praca=None):
    return (praca or e.get("praca") or "SP / RMSP", e["plano"], e["acomodacao"],
            e["coparticipacao"], e.get("vmin"), e.get("vmax"),
            bool(e.get("mei")), e.get("contratacao") or "")


def le_pdfs():
    """(arquivo, cód. interno) -> valores da faixa '00 a 18' lidos do PDF."""
    import pdfplumber
    out = collections.defaultdict(set)
    for f in sorted(os.listdir(PDFS)):
        if not f.lower().endswith(".pdf"): continue
        with pdfplumber.open(PDFS + f) as pdf:
            for pg in pdf.pages:
                ls = [l.strip() for l in (pg.extract_text() or "").split("\n") if l.strip()]
                for j, l in enumerate(ls):
                    if not sq(l).startswith("COD.INTERNO"): continue
                    cods = re.findall(r"\b\d{5}\b", l)
                    v = next((ls[k] for k in range(j + 1, min(j + 3, len(ls)))
                              if ls[k].startswith("00 a 18")), None)
                    if not v or not cods: continue
                    vals = [float(x.replace(" ", "").replace(".", "").replace(",", "."))
                            for x in re.findall(r"R\$\s*([\d\s.]+,\d{2})", v)]
                    if len(vals) != len(cods): continue   # linha que nao casou
                    for c, x in zip(cods, vals):
                        out[(f, c)].add(round(x, 2))
    return out


bruto = json.load(open(NOVO))
cat = json.load(open(CAT))

grupos = collections.defaultdict(list)
for e in cat:
    if e.get("operadora") == "Hapvida" and (e.get("tipo") or "Empresarial") == "Empresarial":
        grupos[chave(e)].append(e)

muda, iguais, sem_par, split, novos = [], 0, [], [], []
for praca, ents in bruto.items():
    for n in ents:
        if n["plano"].startswith("__NOVO__"):
            novos.append((praca, n)); continue
        g = grupos.get(chave(n, praca))
        if not g:
            sem_par.append(chave(n, praca)); continue
        base = g[0]["precos"]
        if any(any(abs(x["precos"][b] - base[b]) >= 0.005 for b in BANDS) for x in g[1:]):
            split.append(chave(n, praca)); continue
        if all(abs(base[b] - n["precos"][b]) < 0.005 for b in BANDS):
            iguais += 1
        else:
            muda.append((g, n, praca))

print("tabela nova: %d entradas em %d praças" % (sum(len(v) for v in bruto.values()), len(bruto)))
print("  iguais: %d · mudam: %d · sem par: %d · produto novo: %d · grupo Médica1/2: %d\n"
      % (iguais, len(muda), len(sem_par), len(novos), len(split)))

erros = []
print("travas:")

print("  1. o par simples / \"+ Odonto\" tem o MESMO preço médico nestas praças")
if split:
    erros.append("%d grupos com Médica1 != Médica2 — uma coluna só não resolve as duas: %s"
                 % (len(split), split[:3]))

print("  2. a mudança é exatamente a medida: %d (%d da troca + %d do Smart Flex)"
      % (ESPERADO_MUDA, SWAP_N, FLEX_N))
if len(muda) != ESPERADO_MUDA:
    erros.append("esperava %d mudanças, achei %d" % (ESPERADO_MUDA, len(muda)))

print("  3. toda mudança é da TROCA de Sorocaba ou do Smart Flex das 4 praças")
swap, flex = [], []
for g, n, p in muda:
    if n["plano"] == "Smart Flex" and p in FLEX_PRACAS:
        flex.append((g, n, p))
    elif p in SWAP_PRACAS and n["plano"] in SWAP_PROD and (n.get("vmin"), n.get("vmax")) == (30, 99):
        swap.append((g, n, p))
    else:
        erros.append("mudança fora dos dois grupos: %s %s %s %s %s-%s"
                     % (p, n["plano"], n["acomodacao"], n["coparticipacao"],
                        n.get("vmin"), n.get("vmax")))
if len(swap) != SWAP_N:
    erros.append("esperava %d da troca, achei %d" % (SWAP_N, len(swap)))
if len(flex) != FLEX_N:
    erros.append("esperava %d do Smart Flex, achei %d" % (FLEX_N, len(flex)))

print("  4. as %d de Sorocaba são TROCA exata com o outro lado (Compulsório<->Adesão)" % SWAP_N)
atual = {k: g[0]["precos"] for k, g in grupos.items()}
for g, n, p in swap:
    k = list(chave(n, p))
    if k[7] not in ("Compulsório", "Adesão"):
        erros.append("troca fora do eixo contratação: %s" % str(tuple(k))); continue
    k[7] = "Adesão" if k[7] == "Compulsório" else "Compulsório"
    o = atual.get(tuple(k))
    if not o or any(abs(o[b] - n["precos"][b]) >= 0.005 for b in BANDS):
        erros.append("NÃO é troca: %s %s %s %s" % (p, n["plano"], n["acomodacao"], n["coparticipacao"]))

print("  5. o Smart Flex só muda nas 4 praças que a remessa reabriu")
for g, n, p in flex:
    if p not in FLEX_PRACAS:
        erros.append("Smart Flex mudando fora das 4 praças: %s" % p)

print("  6. TODA entrada a gravar confere no PDF pelo CÓD. INTERNO (faixa 00 a 18)")
if not os.path.isdir(PDFS):
    erros.append("pasta dos PDFs ausente (%s) — sem ela não há como conferir; nada gravado" % PDFS)
else:
    pdfval = le_pdfs()
    conf = nao = 0
    for g, n, p in muda:
        t = ARQ_DE.get((n.get("vmin"), bool(n.get("mei")), n.get("contratacao") or ""))
        k = next((x for x in pdfval if t and t in x[0] and x[1] == str(n.get("cod"))), None)
        if not k:
            nao += 1
            erros.append("sem conferência no PDF: %s %s %s %s cód %s"
                         % (p, n["plano"], n["acomodacao"], n["coparticipacao"], n.get("cod")))
            continue
        v = round(n["precos"]["00 a 18"], 2)
        if v in pdfval[k]:
            conf += 1
        else:
            erros.append("DIVERGE do PDF: %s %s %s %s cód %s parse %.2f pdf %s"
                         % (p, n["plano"], n["acomodacao"], n["coparticipacao"],
                            n.get("cod"), v, sorted(pdfval[k])))
    print("     %d de %d conferidas no PDF" % (conf, len(muda)))

print("  7. depois de aplicar, a Adesão fica acima do Compulsório em TODAS as praças")
fut = dict(atual)
for g, n, p in muda:
    fut[chave(n, p)] = n["precos"]
inv = [k[:4] for k in fut if k[7] == "Compulsório"
       and fut.get(k[:7] + ("Adesão",))
       and any(fut[k[:7] + ("Adesão",)][b] < fut[k][b] - 0.005 for b in BANDS)]
if inv:
    erros.append("%d combinações com Adesão ABAIXO do Compulsório depois de aplicar: %s"
                 % (len(inv), inv[:4]))

print("  8. toda variação cabe em ±%d%%" % (LIMITE * 100))
for g, n, p in muda:
    for b in BANDS:
        v = g[0]["precos"][b]
        if v and abs((n["precos"][b] - v) / v) > LIMITE:
            erros.append("variação fora de ±%d%%: %s %s %s %.2f->%.2f"
                         % (LIMITE * 100, p, n["plano"], b, v, n["precos"][b]))

print("  9. a curva de faixa etária não decresce em nenhuma entrada gravada")
for g, n, p in muda:
    v = [n["precos"][b] for b in BANDS]
    if any(v[i + 1] < v[i] - 0.005 for i in range(len(v) - 1)):
        erros.append("curva decrescente: %s %s %s" % (p, n["plano"], n["acomodacao"]))

print(" 10. o parse não tem duas combinações com a mesma chave")
cnt = collections.Counter()
for praca, ents in bruto.items():
    for n in ents:
        if not n["plano"].startswith("__NOVO__"): cnt[chave(n, praca)] += 1
dup = [k for k, v in cnt.items() if v > 1]
if dup:
    erros.append("%d chaves duplicadas no parse: %s" % (len(dup), dup[:3]))

print(" 11. nada é criado sem pedido explícito")
if novos and "--com-novos" not in sys.argv:
    print("     %d entradas de produto NOVO ficam de fora: %s"
          % (len(novos), sorted({n["plano"].replace("__NOVO__", "") for _, n in novos})))

if erros:
    print("\n" + "!" * 70)
    for x in erros[:12]:
        print("!! " + x)
    if len(erros) > 12:
        print("!! ... e mais %d" % (len(erros) - 12))
    print("!! NADA GRAVADO")
    sys.exit(1)

if sem_par:
    print("\n%d combinações da tabela SEM par no catálogo (não serão gravadas):" % len(sem_par))
    for x in sorted(set(sem_par)):
        print("   %s · %s · %s · %s · %sv%s%s" % (x[0], x[1], x[2], x[3], x[4],
                                                 " MEI" if x[6] else "", " " + x[7] if x[7] else ""))

print("\nmudanças a gravar, por praça e produto:")
afet = collections.Counter()
for g, n, p in muda:
    afet[(p, n["plano"])] += len(g)
for k, v in sorted(afet.items()):
    print("   %-22s %-14s %3d entradas" % (k[0], k[1], v))
print("   %-37s %3d entradas em %d combinações" % ("TOTAL", sum(afet.values()), len(muda)))

if "--gravar" not in sys.argv:
    print("\n(ensaio — nada gravado. Rode com --gravar.)")
    sys.exit(0)

bak = CAT + ".bak_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy(CAT, bak)
n_ent = 0
for g, n, _ in muda:
    for e in g:
        e["precos"] = dict(n["precos"]); n_ent += 1
json.dump(cat, open(CAT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("\nbackup: %s" % bak)
print("gravado: %d entradas do catálogo atualizadas" % n_ent)
