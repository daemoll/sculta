#!/usr/bin/env python3
"""Genera un balón de fútbol (icosaedro truncado) para Sculta.

Geometría:
  - 60 vértices: permutaciones cíclicas de las tres familias de coordenadas
    con todas las combinaciones de signos (φ = (1+√5)/2). Arista = 2 antes de escalar.
  - Caras: se agrupan los vértices coplanarios. 12 pentágonos + 20 hexágonos.
  - Escala a radio circunscrito 110 mm (factor ≈ 22,19; arista ≈ 44,4 mm).

Salidas (en el directorio de trabajo):
  balon_esfera.obj  malla cerrada: cada cara se subdivide y se proyecta a la esfera de 110 mm
  balon.sculta      guion: carga el OBJ y corta 90 ranuras de 1,5 mm de ancho y 1 mm de fondo
  geometria.json    vértices y caras con su tipo, para comprobar

Solo librería estándar. Ejecutar: python3 generar_balon.py
"""
import itertools
import json
import math
import sys

PHI = (1 + 5 ** 0.5) / 2
RADIO = 110.0                  # mm, radio circunscrito de la esfera
ARISTA_ESPERADA = 2 * RADIO / math.sqrt(9 * PHI + 10)   # ≈ 44,38 mm
SUB = 6                        # divisiones por lado de cada triángulo de cara
RANURA_ANCHO = 1.5             # mm
RANURA_PROF = 1.0              # mm
SEG_ARISTA = 16                # puntos por arista para la ranura
TOL = 1e-6


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def dist(a, b):
    return norm(sub(a, b))


def comprobar(cond, texto):
    estado = "OK " if cond else "FALLO"
    print(f"[{estado}] {texto}")
    if not cond:
        sys.exit(1)


# ---------- 1. Vértices ----------
familias = [
    (0, 1, 3 * PHI),
    (1, 2 + PHI, 2 * PHI),
    (PHI, 2, 2 * PHI + 1),
]
vertices_crudos = set()
for f in familias:
    a, b, c = f
    for perm in [(a, b, c), (b, c, a), (c, a, b)]:      # permutaciones cíclicas
        for sx, sy, sz in itertools.product([1, -1], repeat=3):
            v = (perm[0] * sx, perm[1] * sy, perm[2] * sz)
            vertices_crudos.add(tuple(round(x, 9) + 0.0 for x in v))
V0 = sorted(vertices_crudos)
comprobar(len(V0) == 60, f"60 vértices distintos (encontrados {len(V0)})")

R0 = norm(V0[0])
comprobar(all(abs(norm(v) - R0) < 1e-7 for v in V0),
          f"todos los vértices a la misma distancia del centro (R sin escalar = {R0:.6f})")
comprobar(abs(R0 - math.sqrt(9 * PHI + 10)) < 1e-6,
          f"R sin escalar = √(9φ+10) = {math.sqrt(9 * PHI + 10):.6f}")

# Aristas sin escalar: pares a distancia exactamente 2
pares_arista = [(i, j) for i, j in itertools.combinations(range(60), 2)
                if abs(dist(V0[i], V0[j]) - 2.0) < 1e-6]
comprobar(len(pares_arista) == 90, f"90 aristas de longitud 2 sin escalar (encontradas {len(pares_arista)})")

# Escalar a radio 110 mm
s = RADIO / R0
V = [tuple(c * s for c in v) for v in V0]
arista_mm = [dist(V[i], V[j]) for i, j in pares_arista]
comprobar(max(abs(a - ARISTA_ESPERADA) for a in arista_mm) < 0.01,
          f"aristas de {min(arista_mm):.4f} a {max(arista_mm):.4f} mm (esperado {ARISTA_ESPERADA:.4f}, tol 0,01)")

# ---------- 2. Caras por coplanaridad ----------
planos = {}
for i, j, k in itertools.combinations(range(60), 3):
    n = cross(sub(V[j], V[i]), sub(V[k], V[i]))
    if norm(n) < 1e-9:
        continue
    n = unit(n)
    d = dot(n, V[i])
    miembros = tuple(m for m in range(60) if abs(dot(n, V[m]) - d) < TOL)
    # Una cara es un plano de soporte: todos los vértices quedan a un mismo lado.
    # Los planos de simetría cortan el cuerpo y se descartan.
    lados = [dot(n, V[m]) - d for m in range(60)]
    de_un_lado = max(lados) <= TOL or min(lados) >= -TOL
    if len(miembros) >= 3 and de_un_lado and miembros not in planos:
        planos[miembros] = n

tamanos = sorted(len(m) for m in planos)
n_pent = sum(1 for m in planos if len(m) == 5)
n_hex = sum(1 for m in planos if len(m) == 6)
comprobar(len(planos) == 32 and n_pent == 12 and n_hex == 20,
          f"32 caras: {n_pent} pentágonos y {n_hex} hexágonos (tamaños encontrados: {sorted(set(tamanos))})")

caras = []   # cada una: (lista de índices ordenados, tipo 'P' o 'H', normal hacia fuera)
for miembros, n in planos.items():
    c = tuple(sum(V[m][q] for m in miembros) / len(miembros) for q in range(3))
    if dot(n, c) < 0:
        n = (-n[0], -n[1], -n[2])
    u = unit(sub(V[miembros[0]], c))
    w = cross(n, u)
    orden = sorted(miembros, key=lambda m: math.atan2(dot(sub(V[m], c), w), dot(sub(V[m], c), u)))
    caras.append((orden, "P" if len(miembros) == 5 else "H", n, c))

# Cada cara: lados consecutivos = aristas de longitud correcta
todos_lados_ok = all(abs(dist(V[o[t]], V[o[(t + 1) % len(o)]]) - ARISTA_ESPERADA) < 0.01
                     for o, _, _, _ in caras for t in range(len(o)))
comprobar(todos_lados_ok, "todos los lados de todas las caras miden la arista (tol 0,01 mm)")

# Cada arista aparece en exactamente 2 caras
conteo_arista = {}
for o, _, _, _ in caras:
    for t in range(len(o)):
        par = tuple(sorted((o[t], o[(t + 1) % len(o)])))
        conteo_arista[par] = conteo_arista.get(par, 0) + 1
comprobar(len(conteo_arista) == 90 and all(v == 2 for v in conteo_arista.values()),
          f"90 aristas únicas, cada una compartida por 2 caras")

# Cada vértice: 2 hexágonos + 1 pentágono
vert_tipos = {i: [] for i in range(60)}
for o, t, _, _ in caras:
    for m in o:
        vert_tipos[m].append(t)
comprobar(all(sorted(v) == ["H", "H", "P"] for v in vert_tipos.values()),
          "en cada vértice se juntan 2 hexágonos y 1 pentágono")

# Ningún par de pentágonos contiguo
pent_vecinos = False
for (par, c) in conteo_arista.items():
    caras_con = [t for o, t, _, _ in caras if par[0] in o and par[1] in o]
    if caras_con.count("P") == 2:
        pent_vecinos = True
comprobar(not pent_vecinos, "ningún par de pentágonos comparte arista")

# ---------- 3. Malla esférica subdividida ----------
pts = []
indice = {}


def punto_en_esfera(p):
    q = unit(p)
    return (q[0] * RADIO, q[1] * RADIO, q[2] * RADIO)


def id_punto(p):
    q = punto_en_esfera(p)
    clave = tuple(round(x, 5) for x in q)
    if clave not in indice:
        indice[clave] = len(pts)
        pts.append(q)
    return indice[clave]


triangulos = []   # (a, b, c, tipo)
for o, tipo, _, c in caras:
    k = len(o)
    for t in range(k):
        A = c
        B = V[o[t]]
        C = V[o[(t + 1) % k]]
        ids = {}
        for i in range(SUB + 1):
            for j in range(SUB + 1 - i):
                w0 = SUB - i - j
                p = tuple((A[q] * w0 + B[q] * i + C[q] * j) / SUB for q in range(3))
                ids[(i, j)] = id_punto(p)
        for i in range(SUB):
            for j in range(SUB - i):
                triangulos.append((ids[(i, j)], ids[(i + 1, j)], ids[(i, j + 1)], tipo))
                if i + j < SUB - 1:
                    triangulos.append((ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)], tipo))

# Orientación hacia fuera
orientados = []
for a, b, cc, tipo in triangulos:
    pa, pb, pc = pts[a], pts[b], pts[cc]
    centro = tuple((pa[q] + pb[q] + pc[q]) / 3 for q in range(3))
    nrm = cross(sub(pb, pa), sub(pc, pa))
    if dot(nrm, centro) < 0:
        b, cc = cc, b
    orientados.append((a, b, cc, tipo))
triangulos = orientados

# Comprobaciones de malla cerrada
aristas_dir = {}
for a, b, cc, _ in triangulos:
    for x, y in ((a, b), (b, cc), (cc, a)):
        aristas_dir[(x, y)] = aristas_dir.get((x, y), 0) + 1
no_cerrada = [k for k in aristas_dir if (k[1], k[0]) not in aristas_dir or aristas_dir[k] != 1]
comprobar(not no_cerrada, "malla cerrada: cada arista dirigida tiene su inversa exacta (sin agujeros ni caras invertidas)")
n_v, n_f = len(pts), len(triangulos)
n_e = len({tuple(sorted(k)) for k in aristas_dir})
comprobar(n_v - n_e + n_f == 2,
          f"Euler V−A+C = 2 en la malla subdividida: V={n_v}, A={n_e}, C={n_f}")
radios = [norm(p) for p in pts]
comprobar(max(abs(r - RADIO) for r in radios) < 1e-6,
          f"todos los vértices de la malla a 110 mm del centro (desviación máx {max(abs(r-RADIO) for r in radios):.2e})")

# ---------- 4. Escritura ----------
with open("balon_esfera.obj", "w") as f:
    f.write("# Balon icosaedro truncado, esfera R=110 mm, unidades mm\no balon\n")
    for x, y, z in pts:
        f.write(f"v {x:.6f} {y:.6f} {z:.6f}\n")
    for a, b, cc, _ in triangulos:
        f.write(f"f {a + 1} {b + 1} {cc + 1}\n")

# Ranuras: arcos de cada arista sobre la esfera, a radio 110 - 0,21875 mm
# con r = 0,78125 mm dan ancho 1,5 mm y fondo 1,0 mm.
delta = 0.21875
r_tubo = 0.78125
radio_centro = RADIO - delta
ranuras = []
for i, j in pares_arista:
    arco = []
    for t in range(SEG_ARISTA + 1):
        f_t = t / SEG_ARISTA
        p = tuple((1 - f_t) * V[i][q] + f_t * V[j][q] for q in range(3))
        q = unit(p)
        arco.append(tuple(round(q[x] * radio_centro, 5) for x in range(3)))
    ranuras.append(arco)

with open("balon.sculta", "w") as f:
    f.write("units(\"mm\")\n")
    f.write("balon = load(\"balon_esfera.obj\")\n")
    for arco in ranuras:
        pts_txt = ", ".join(f"({x},{y},{z})" for x, y, z in arco)
        f.write(f"balon = balon | cut(tube([{pts_txt}], r={r_tubo}))\n")
    # Las tapas de los tubos no cubren el punto de unión en cada vértice:
    # una esfera de radio r_tubo en cada vértice lo elimina y evita islotes.
    for x, y, z in (unit(v) for v in V):
        cx, cy, cz = round(x * radio_centro, 5), round(y * radio_centro, 5), round(z * radio_centro, 5)
        f.write(f"balon = balon | cut(sphere({r_tubo}, segs=16, rings=8, at=({cx},{cy},{cz})))\n")
    f.write("balon = balon | repair(weld_tol=0.01)\n")
    f.write("balon\n")

with open("geometria.json", "w") as f:
    json.dump({
        "vertices_mm": V,
        "aristas": pares_arista,
        "caras": [{"vertices": o, "tipo": t} for o, t, _, _ in caras],
        "malla": {"vertices": n_v, "aristas": n_e, "caras": n_f},
    }, f)

print(f"Ranuras: {len(ranuras)} aristas, ancho {RANURA_ANCHO} mm, fondo {RANURA_PROF} mm")
print("Ficheros: balon_esfera.obj, balon.sculta, geometria.json")
