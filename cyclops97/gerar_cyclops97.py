#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cinto + bandoleira "Cyclops X-Men '97" – gerador PARAMÉTRICO (modelo original, 1:1).

Você informa as suas medidas (cm); o script cria um manequim-proxy do seu tronco,
traça as tiras sobre ele e exporta os STLs (em mm) prontos para imprimir.

Uso:
  python3 gerar_cyclops97.py --cintura 86 --peito 100 --ombros 46 --pescoco 39 \
        --costas 47 --altura-peito 27 --saida minha_saida

Requer: numpy, trimesh  (pip install numpy trimesh matplotlib)
"""
import argparse, math, os, sys, json
import numpy as np
import trimesh

# --------------------------------------------------------------------------- utilidades
def norm(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

def ramanujan(a, b):
    return math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))

def ellipse_from_ratio(circ, ratio):
    A = circ / ramanujan(1.0, ratio)
    return A, A * ratio

def ellipse_from_depth(circ, depth):
    b = depth / 2.0
    if ramanujan(b, b) >= circ:       # profundidade >= círculo: usa círculo
        r = circ / (2 * math.pi); return r, r
    lo, hi = b, circ
    for _ in range(80):
        mid = (lo + hi) / 2
        if ramanujan(mid, b) < circ: lo = mid
        else: hi = mid
    return (lo + hi) / 2, b

def smooth_open(P, h):
    """média móvel que preserva as extremidades (janela encolhe nas pontas)"""
    N = len(P); out = np.empty_like(P)
    for i in range(N):
        k = min(h, i, N - 1 - i)
        out[i] = P[i - k:i + k + 1].mean(0)
    return out

def resample(P, ds):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(int(round(s[-1] / ds)), 2)
    sg = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(sg, s, P[:, k]) for k in range(3)], 1)

def catmull(pts, n=40, alpha=0.5):
    pts = np.asarray(pts, float)
    P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** alpha
        t2 = t1 + np.linalg.norm(p2 - p1) ** alpha
        t3 = t2 + np.linalg.norm(p3 - p2) ** alpha
        ts = np.linspace(t1, t2, n, endpoint=False)[:, None]
        A1 = (t1 - ts) / (t1 - t0) * p0 + (ts - t0) / (t1 - t0) * p1
        A2 = (t2 - ts) / (t2 - t1) * p1 + (ts - t1) / (t2 - t1) * p2
        A3 = (t3 - ts) / (t3 - t2) * p2 + (ts - t2) / (t3 - t2) * p3
        B1 = (t2 - ts) / (t2 - t0) * A1 + (ts - t0) / (t2 - t0) * A2
        B2 = (t3 - ts) / (t3 - t1) * A2 + (ts - t1) / (t3 - t1) * A3
        out.append((t2 - ts) / (t2 - t1) * B1 + (ts - t1) / (t2 - t1) * B2)
    out.append(pts[-1][None])
    return np.vstack(out)

# --------------------------------------------------------------------------- malhas
def triangulate(poly):
    """Ear clipping de polígono simples anti-horário -> lista de (i,j,k)."""
    P = np.asarray(poly, float); idx = list(range(len(P)))
    def cr(a, b, c):
        return (P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1]) - (P[b, 1] - P[a, 1]) * (P[c, 0] - P[a, 0])
    def inside(p, a, b, c):
        d1, d2, d3 = [(p[0] - q[0]) * (r[1] - q[1]) - (r[0] - q[0]) * (p[1] - q[1])
                      for q, r in ((a, b), (b, c), (c, a))]
        return not ((d1 < -1e-12 or d2 < -1e-12 or d3 < -1e-12) and (d1 > 1e-12 or d2 > 1e-12 or d3 > 1e-12))
    tris = []
    while len(idx) > 3:
        for i in range(len(idx)):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            if cr(a, b, c) <= 1e-12: continue
            if any(inside(P[j], P[a], P[b], P[c]) for j in idx if j not in (a, b, c)): continue
            tris.append((a, b, c)); idx.pop(i); break
        else:
            raise RuntimeError('triangulação falhou')
    tris.append(tuple(idx))
    return tris

def loft(rings, tris=None):
    """Sólido fechado a partir de anéis (cada anel: M pontos, sentido anti-horário
    visto da direção do loft). Primeira e última seção viram tampas.
    tris: triangulação (índices do anel) p/ perfis não-convexos; senão leque."""
    rings = [np.asarray(r, float) for r in rings]
    M, K = len(rings[0]), len(rings)
    V = np.vstack(rings); F = []
    for k in range(K - 1):
        for j in range(M):
            j2 = (j + 1) % M
            a, b, c, d = k * M + j, k * M + j2, (k + 1) * M + j2, (k + 1) * M + j
            F += [[a, b, c], [a, c, d]]
    if tris is not None:
        for (i, j, k) in tris:
            F.append([i, k, j])
            F.append([(K - 1) * M + i, (K - 1) * M + j, (K - 1) * M + k])
    else:
        c0 = len(V)
        V = np.vstack([V, rings[0].mean(0), rings[-1].mean(0)]); c1 = c0 + 1
        for j in range(M):
            j2 = (j + 1) % M
            F.append([c0, j2, j])
            F.append([c1, (K - 1) * M + j, (K - 1) * M + j2])
    m = trimesh.Trimesh(V, np.array(F), process=True)
    if m.volume < 0: m.invert()
    return m

def rrect(w, h, cr, z):
    """retângulo com cantos chanfrados (8 pts), anti-horário, em z"""
    x, y = w / 2, h / 2
    p = [(x - cr, -y), (x, -y + cr), (x, y - cr), (x - cr, y),
         (-x + cr, y), (-x, y - cr), (-x, -y + cr), (-x + cr, -y)]
    return np.array([[a, b, z] for a, b in p])

def circle(r, z, n=64):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([r * np.cos(t), r * np.sin(t), np.full(n, z)], 1)

def x_polygon(h, a):
    """contorno de um 'X' (sinal de + girado 45°), anti-horário, 12 vértices"""
    q = a / 2
    plus = [(h, -q), (h, q), (q, q), (q, h), (-q, h), (-q, q),
            (-h, q), (-h, -q), (-q, -q), (-q, -h), (q, -h), (q, -q)]
    c, s = math.cos(math.pi / 4), math.sin(math.pi / 4)
    return [(c * x - s * y, s * x + c * y) for x, y in plus]

def x_prism(h, a, thick):
    pts = x_polygon(h, a)
    r0 = np.array([[x, y, 0.0] for x, y in pts]); r1 = r0.copy(); r1[:, 2] = thick
    return loft([r0, r1])

def to_mm_export(mesh, path):
    m = mesh.copy(); m.apply_scale(10.0)
    m.export(path)

# --------------------------------------------------------------------------- corpo-proxy
class Body:
    """Tronco simplificado: seções elípticas cintura→peito→ombros + calota dos ombros."""
    def __init__(s, a):
        if a.prof_cintura: s.Aw, s.Bw = ellipse_from_depth(a.cintura, a.prof_cintura)
        else:              s.Aw, s.Bw = ellipse_from_ratio(a.cintura, 0.70)
        if a.prof_peito:   s.Ac, s.Bc = ellipse_from_depth(a.peito, a.prof_peito)
        else:              s.Ac, s.Bc = ellipse_from_ratio(a.peito, 0.68)
        s.zc = a.altura_peito
        s.z_c7 = a.costas
        s.C = 6.0                              # queda da nuca até a ponta do ombro
        s.z_sh0 = s.z_c7 - s.C
        s.Ash = max(a.ombros / 2 * 0.94, s.Ac + 0.8)
        s.Bsh = s.Bc * 0.82
        if s.zc > s.z_sh0 - 4:
            sys.exit("ERRO: --altura-peito precisa ser menor que --costas - 10 cm.")
        s.zn = np.array([-15.0, 0.0, s.zc, s.z_sh0])
        s.An = np.array([s.Aw, s.Aw, s.Ac, s.Ash])
        s.Bn = np.array([s.Bw, s.Bw, s.Bc, s.Bsh])
    def AB(s, z):
        z = np.clip(z, s.zn[0], s.zn[-1])
        i = np.clip(np.searchsorted(s.zn, z, side='right') - 1, 0, len(s.zn) - 2)
        t = (z - s.zn[i]) / (s.zn[i + 1] - s.zn[i]); t = t * t * (3 - 2 * t)
        return (s.An[i] + (s.An[i + 1] - s.An[i]) * t,
                s.Bn[i] + (s.Bn[i + 1] - s.Bn[i]) * t)
    def F(s, p):
        p = np.asarray(p, float); x, y, z = p[..., 0], p[..., 1], p[..., 2]
        A, B = s.AB(z)
        low = (x / A) ** 2 + (y / B) ** 2
        cap = (x / s.Ash) ** 2 + (y / s.Bsh) ** 2 + ((z - s.z_sh0) / s.C) ** 2
        return np.where(z <= s.z_sh0, low, cap)
    def grad(s, p, h=1e-3):
        g = np.zeros_like(p)
        for k in range(3):
            d = np.zeros(3); d[k] = h
            g[..., k] = (s.F(p + d) - s.F(p - d)) / (2 * h)
        return g
    def normal(s, p): return norm(s.grad(np.asarray(p, float)))
    def project(s, P, it=8):
        P = np.array(P, float)
        for _ in range(it):
            f = s.F(P); g = s.grad(P)
            P = P - ((f - 1) / np.maximum((g ** 2).sum(-1), 1e-12))[..., None] * g
        return P
    def front(s, x, z, sign=1):
        if z <= s.z_sh0:
            A, B = s.AB(z); r = 1 - (x / A) ** 2
        else:
            B = s.Bsh; r = 1 - (x / s.Ash) ** 2 - ((z - s.z_sh0) / s.C) ** 2
        return np.array([x, sign * B * math.sqrt(max(r, 1e-4)), z])
    def up(s, x, y):
        r = 1 - (x / s.Ash) ** 2 - (y / s.Bsh) ** 2
        return np.array([x, y, s.z_sh0 + s.C * math.sqrt(max(r, 1e-4))])
    def hint(s, h):
        k, a, b = h
        return {'f': lambda: s.front(a, b, 1), 'b': lambda: s.front(a, b, -1),
                'u': lambda: s.up(a, b)}[k]()
    def mesh(s):
        rings = []
        for z in np.linspace(-12, s.z_sh0, 40):
            A, B = s.AB(z); t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
            rings.append(np.stack([A * np.cos(t), B * np.sin(t), np.full_like(t, z)], 1))
        for ph in np.linspace(0, math.pi / 2 * 0.985, 10)[1:]:
            t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
            rings.append(np.stack([s.Ash * math.cos(ph) * np.cos(t), s.Bsh * math.cos(ph) * np.sin(t),
                                   np.full_like(t, s.z_sh0 + s.C * math.sin(ph))], 1))
        return loft(rings)

# --------------------------------------------------------------------------- caminhos com referencial
class FPath:
    """Curva com referencial (t,w,n): t = tangente, n = normal p/ fora, w = largura."""
    def __init__(s, P, n, periodic=False):
        s.P = P; s.periodic = periodic
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        s.s = np.concatenate([[0], np.cumsum(seg)])
        s.L = s.s[-1]
        t = np.gradient(P, s.s, axis=0)
        t = norm(t)
        n = norm(n)
        t = norm(t - (t * n).sum(1, keepdims=True) * n)
        s.t, s.n = t, n
        s.w = np.cross(n, t)
    def at(s, sq):
        if s.periodic: sq = sq % s.L
        sq = float(np.clip(sq, 0, s.L))
        i = np.interp(sq, s.s, np.arange(len(s.s)))
        i0 = int(math.floor(i)); i1 = min(i0 + 1, len(s.s) - 1); f = i - i0
        P = s.P[i0] * (1 - f) + s.P[i1] * f
        t = norm(s.t[i0] * (1 - f) + s.t[i1] * f)
        n = norm(s.n[i0] * (1 - f) + s.n[i1] * f)
        t = norm(t - (t @ n) * n); w = np.cross(n, t)
        return P, t, w, n

class SurfPath(FPath):
    def __init__(s, body, hints, sg, gap, ds=0.1):
        pts = [body.hint((k, a * sg if k != 'x' else a, b)) for k, a, b in hints]
        c = resample(catmull(pts), ds)
        h = int(round(1.2 / ds))
        for _ in range(2):
            c = body.project(smooth_open(c, h))
        n = body.normal(c)
        n = norm(smooth_open(n, int(round(1.5 / ds))))
        s.surf = c
        FPath.__init__(s, c + gap * n, n)

def belt_path(body, circ, gap, ratio_from_body=True):
    A, B = (body.Aw, body.Bw)
    k = B / A
    A0, B0 = ellipse_from_ratio(circ - 2 * math.pi * gap, k)   # elipse-base; offset acrescenta 2*pi*gap
    th = np.linspace(math.pi / 2, math.pi / 2 + 2 * math.pi, 6001)
    E = np.stack([A0 * np.cos(th), B0 * np.sin(th)], 1)
    tg = np.stack([-A0 * np.sin(th), B0 * np.cos(th)], 1); tg = norm(tg)
    nn = np.stack([tg[:, 1], -tg[:, 0]], 1)
    P = np.c_[E + gap * nn, np.zeros(len(th))]
    N3 = np.c_[nn, np.zeros(len(th))]
    return FPath(P, N3, periodic=True)

# --------------------------------------------------------------------------- perfis e peças
def plate_profile(W, T, c, ch_w=0.0, ch_d=0.0):
    """placa com canal (rebaixo) nas costas p/ a fita passar"""
    hw = W / 2; cw = ch_w / 2
    back = [(-hw, 0), (-cw, 0), (-cw, ch_d), (cw, ch_d), (cw, 0), (hw, 0)] if ch_w > 0 else [(-hw, 0), (hw, 0)]
    return np.array(back + [(hw, T - c), (hw - c, T), (-hw + c, T), (-hw, T - c)])

def pouch_profile(W, T, flap_h, ext, c):
    hw = W / 2; Tf = T + ext; wf = hw - flap_h
    return np.array([(-hw, 0), (hw, 0), (hw, Tf - c), (hw - c, Tf), (wf, Tf), (wf, T),
                     (-hw + c, T), (-hw, T - c)])

def scaled(prof, ins):
    hw = np.abs(prof[:, 0]).max(); T = prof[:, 1].max()
    return prof * np.array([max(1 - ins / hw, 0.05), max(1 - ins / T, 0.05)])

def ring_at(P, w, n, prof, off_t=0.0, t=None, shift=0.0):
    pts = P + shift * n
    if t is not None: pts = pts + off_t * t
    return pts + prof[:, 0:1] * w + prof[:, 1:2] * n

def curved_part(path, s0, s1, prof, bev=0.2, step=0.25):
    ss = [s0, s0 + bev] + list(np.arange(s0 + bev + step, s1 - bev - 1e-6, step)) + [s1 - bev, s1]
    ins = [bev] + [0] * (len(ss) - 2) + [bev]
    rings = []
    for sv, iv in zip(ss, ins):
        P, t, w, n = path.at(sv)
        rings.append(ring_at(P, w, n, scaled(prof, iv)))
    return loft(rings, triangulate(prof))

def deviation(path, s0, s1, smid):
    Pm, tm, wm, nm = path.at(smid)
    d = np.array([(path.at(x)[0] - Pm) @ nm for x in np.linspace(s0, s1, 25)])
    return (d.max() + d.min()) / 2, (d.max() - d.min()) / 2     # deslocamento, tolerância (±)

def flat_part_local(L, prof, shift, bev=0.2):
    """peça reta no referencial local (x=ao longo, y=largura, z=para fora)"""
    xs = [-L / 2, -L / 2 + bev, L / 2 - bev, L / 2]; ins = [bev, 0, 0, bev]
    rings = []
    for x, iv in zip(xs, ins):
        p = scaled(prof, iv)
        rings.append(np.stack([np.full(len(p), x), p[:, 0], p[:, 1] + shift], 1))
    return loft(rings, triangulate(prof))

def to_world(local, Pm, t, w, n):
    m = local.copy()
    R = np.stack([t, w, n], 1)           # colunas
    m.vertices = m.vertices @ R.T + Pm
    return m

def to_local_from_world(mesh, Pm, t, w, n):
    m = mesh.copy(); R = np.stack([t, w, n], 1)
    m.vertices = (m.vertices - Pm) @ R
    return m

def drop_to_bed(m):
    m = m.copy(); m.apply_translation([0, 0, -m.bounds[0][2]]); return m

# --------------------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description="Gerador Cyclops X-Men'97 (cinto + bandoleira)")
    ap.add_argument('--cintura', type=float, default=86, help='circunferência da cintura (cm)')
    ap.add_argument('--peito', type=float, default=100, help='circunferência do peito (cm)')
    ap.add_argument('--ombros', type=float, default=46, help='largura osso-a-osso dos ombros (cm)')
    ap.add_argument('--pescoco', type=float, default=39, help='circunferência do pescoço (cm)')
    ap.add_argument('--costas', type=float, default=47, help='nuca (C7) → linha da cintura (cm)')
    ap.add_argument('--altura-peito', type=float, default=27, help='linha da cintura → mamilo (cm)')
    ap.add_argument('--prof-cintura', type=float, default=0, help='[opc] profundidade frente-costas na cintura (cm)')
    ap.add_argument('--prof-peito', type=float, default=0, help='[opc] profundidade frente-costas no peito (cm)')
    ap.add_argument('--folga', type=float, default=2.0, help='folga do cinto sobre a cintura (cm)')
    ap.add_argument('--emblema-x', type=float, default=4.0, help='distância do centro do peito ao emblema (cm)')
    ap.add_argument('--lado', choices=['direito', 'esquerdo'], default='direito',
                    help='lado do corpo onde fica a tira vertical/emblema')
    ap.add_argument('--fita-bandoleira', type=float, default=3.2, help='largura da fita da bandoleira (cm); 1,25" = 3,2')
    ap.add_argument('--fita-cinto', type=float, default=5.0, help='largura da fita do cinto (cm); 2" = 5,08')
    ap.add_argument('--placa', type=float, default=5.0, help='comprimento alvo das placas da bandoleira (cm); maior = menos peças')
    ap.add_argument('--curvas-todas', action='store_true', help='exporta TODAS as placas da bandoleira curvas (como no original)')
    ap.add_argument('--saida', default='STLS_saida')
    ap.add_argument('--sem-preview', action='store_true')
    a = ap.parse_args()

    sg = 1 if a.lado == 'direito' else -1
    out = a.saida
    d_band = os.path.join(out, 'CYCLOPS_97_BANDOLEIRA'); d_belt = os.path.join(out, 'CYCLOPS_97_CINTO')
    for d in (d_band, d_belt): os.makedirs(d, exist_ok=True)

    body = Body(a)
    parts_world = []       # (mesh, cor) p/ montagem
    report = {}
    quant = []             # (arquivo, qtd, descrição)

    # ------------------------------------------------------------------ constantes de projeto (cm)
    GAP = 0.10                  # folga entre corpo/roupa e as paredes da peça
    STRAP_W = a.fita_bandoleira
    PLATE_W, PLATE_T, PLATE_L = STRAP_W + 1.0, 0.6, a.placa
    CH_W, CH_D = STRAP_W + 0.15, 0.25      # canal nas costas p/ a fita (folga 1,5 mm)
    EMB_R, JUN_R = 2.9, 2.6
    BELT_W = a.fita_cinto
    BELT_T, FLAP_H, FLAP_EXT, POUCH_L = 1.5, 0.38 * a.fita_cinto, 0.12, 4.6
    BUCKLE_L, BUCKLE_T = 8.6, 0.95
    FLAT_TOL = 0.15             # tolerância (cm) p/ aceitar placa reta

    # ------------------------------------------------------------------ CINTO
    belt_circ = a.cintura + a.folga + 2 * math.pi * GAP
    belt = belt_path(body, belt_circ, GAP)
    Cb = belt.L
    pgap = 0.25
    avail = Cb - BUCKLE_L - 2 * pgap
    N = int(round((avail + pgap) / (POUCH_L + pgap)))
    N += N % 2                                   # par => simétrico em volta da fivela
    Lp = (avail - (N - 1) * pgap) / N
    pprof = pouch_profile(BELT_W, BELT_T, FLAP_H, FLAP_EXT, 0.25)
    centers = [BUCKLE_L / 2 + pgap + Lp / 2 + k * (Lp + pgap) for k in range(N)]

    # bolso reto (todos iguais)
    flat_pouch_local = None; pouch_tols = []
    for sc in centers:
        shift, tol = deviation(belt, sc - Lp / 2, sc + Lp / 2, sc); pouch_tols.append(tol)
    shift_f = 0.0
    flat_pouch_local = flat_part_local(Lp, pprof, shift_f)
    to_mm_export(drop_to_bed(flat_pouch_local), os.path.join(d_belt, 'CINTO_BOLSO_RETO.stl'))
    quant.append(('CYCLOPS_97_CINTO/CINTO_BOLSO_RETO.stl', N, 'amarelo – costas planas, imprime sem suporte'))
    for sc in centers:
        sh, tol = deviation(belt, sc - Lp / 2, sc + Lp / 2, sc)
        Pm, t, w, n = belt.at(sc)
        parts_world.append((to_world(flat_part_local(Lp, pprof, sh), Pm, t, w, n), 'amarelo'))
    # bolsos curvos (alternativa): k e N-1-k são idênticos
    os.makedirs(os.path.join(d_belt, 'ALTERNATIVA_CURVA'), exist_ok=True)
    for k in range(N // 2):
        sc = centers[k]
        m = curved_part(belt, sc - Lp / 2, sc + Lp / 2, pprof)
        Pm, t, w, n = belt.at(sc)
        loc = drop_to_bed(to_local_from_world(m, Pm, t, w, n))
        to_mm_export(loc, os.path.join(d_belt, 'ALTERNATIVA_CURVA', f'CINTO_BOLSO_CURVO_{k + 1:02d}.stl'))
    quant.append(('CYCLOPS_97_CINTO/ALTERNATIVA_CURVA/CINTO_BOLSO_CURVO_01..%02d.stl' % (N // 2), 2,
                  'cada arquivo ×2 (lado direito e esquerdo); seguem a curva exata, exigem suporte'))

    # fivela
    Pm, t, w, n = belt.at(0.0)
    sh, tolb = deviation(belt, -BUCKLE_L / 2, BUCKLE_L / 2, 0.0)
    bz = [(BUCKLE_L, BELT_W, 0.0), (BUCKLE_L, BELT_W, BUCKLE_T - 0.2),
          (BUCKLE_L - 0.4, BELT_W - 0.4, BUCKLE_T), (BUCKLE_L - 1.0, BELT_W - 1.0, BUCKLE_T),
          (BUCKLE_L - 1.1, BELT_W - 1.1, 0.45)]
    buckle_base = loft([rrect(wd, ht, 0.5, z) for wd, ht, z in bz])
    buckle_black = loft([rrect(BUCKLE_L - 1.15, BELT_W - 1.15, 0.4, 0.0),
                         rrect(BUCKLE_L - 1.15, BELT_W - 1.15, 0.4, 0.20)])
    buckle_x = x_prism(2.0, 0.95, 0.30)
    to_mm_export(buckle_base, os.path.join(d_belt, 'CINTO_FIVELA_BASE_amarelo.stl'))
    to_mm_export(buckle_black, os.path.join(d_belt, 'CINTO_FIVELA_FUNDO_preto.stl'))
    to_mm_export(buckle_x, os.path.join(d_belt, 'CINTO_FIVELA_X_vermelho.stl'))
    quant += [('CYCLOPS_97_CINTO/CINTO_FIVELA_BASE_amarelo.stl', 1, 'cola/encaixa na frente do cinto'),
              ('CYCLOPS_97_CINTO/CINTO_FIVELA_FUNDO_preto.stl', 1, 'encaixa no rebaixo da base'),
              ('CYCLOPS_97_CINTO/CINTO_FIVELA_X_vermelho.stl', 1, 'cola sobre o fundo preto')]
    for m_loc, off, col in ((buckle_base, 0, 'amarelo'), (buckle_black, 0.45, 'preto'), (buckle_x, 0.65, 'vermelho')):
        mm = m_loc.copy(); mm.apply_translation([0, 0, off + sh])
        parts_world.append((to_world(mm, Pm, t, w, n), col))

    # ------------------------------------------------------------------ BANDOLEIRA
    r_nk = a.pescoco / (2 * math.pi)
    xs = r_nk + 4.0                           # x onde as tiras passam sobre os ombros
    zE = min(a.altura_peito + 2.5, body.z_sh0 - 6)
    xE = a.emblema_x
    zJ = body.z_c7 - 13.0
    xJ = xE
    z_belt_top = BELT_W / 2 + 0.3
    Bs = body.Bsh
    zs = body.z_sh0 - 0.5
    E = ('f', xE, zE); J = ('b', xJ, zJ)
    hint_A = [E, ('f', (xE + xs) / 2 + 1.0, (zE + zs) / 2 + 1.0), ('f', xs, zs),
              ('u', xs, 0.4 * Bs), ('u', xs, -0.4 * Bs), ('b', xs - 0.4, zs),
              ('b', (xs + xJ) / 2, (zs + zJ) / 2), J]
    xf = 0.62 * body.Ash                     # onde a barra do peito passa sobre o outro ombro
    hint_B = [E, ('f', -3.0, zE + 3.0), ('f', -xf + 4.5, zE + 7.0), ('f', -xf, zs),
              ('u', -(xf + 0.5), 0.4 * Bs), ('u', -(xf + 0.5), -0.4 * Bs), ('b', -xf, zs),
              ('b', -3.5, zs - 3.5), J]
    hint_D = [E, ('f', xE, (zE + z_belt_top) / 2), ('f', xE, z_belt_top)]
    hint_C = [J, ('b', xJ, (zJ + z_belt_top) / 2), ('b', xJ, z_belt_top)]
    paths = {n_: SurfPath(body, h_, sg, GAP) for n_, h_ in
             (('A', hint_A), ('B', hint_B), ('C', hint_C), ('D', hint_D))}
    En, Jn = paths['A'].n[0], paths['C'].n[0]
    Ec = paths['A'].P[0] + 0.30 * En         # 3 fitas se cruzam sob o emblema/junção: sobe 3 mm
    Jc = paths['C'].P[0] + 0.30 * Jn

    def clearance(path, centre, r, from_start=True):
        d = np.linalg.norm(path.P - centre, axis=1)
        if from_start:
            idx = np.where(d >= r)[0][0]; return path.s[idx]
        k = len(d) - 1
        while k > 0 and d[k] < r: k -= 1
        return path.s[k]

    rEc, rJc = EMB_R + 0.30, JUN_R + 0.30
    ranges = {
        'A': (clearance(paths['A'], Ec, rEc), clearance(paths['A'], Jc, rJc, False)),
        'B': (clearance(paths['B'], Ec, rEc), clearance(paths['B'], Jc, rJc, False)),
        'D': (clearance(paths['D'], Ec, rEc), paths['D'].L),
        'C': (clearance(paths['C'], Jc, rJc), paths['C'].L),
    }
    prof = plate_profile(PLATE_W, PLATE_T, 0.15, CH_W, CH_D)
    os.makedirs(os.path.join(d_band, 'ALTERNATIVA_CURVA'), exist_ok=True)
    plate_rows = []; n_flat = 0; n_curved = 0
    G0 = 0.20                                   # vão fixo entre placas (cm)
    flat_by_branch = {}
    for name in 'ABCD':
        pth = paths[name]; lo, hi = ranges[name]
        av = hi - lo
        nn = max(int(round((av + G0) / (PLATE_L + G0))), 1)
        Lb = (av - (nn - 1) * G0) / nn          # comprimento da placa neste trecho
        g = G0
        cnt = 0
        for k in range(nn):
            s0 = lo + k * (Lb + g); s1 = s0 + Lb; sm = (s0 + s1) / 2
            shift, tol = deviation(pth, s0, s1, sm)
            Pm, t, w, n = pth.at(sm)
            if tol <= FLAT_TOL and not a.curvas_todas:
                n_flat += 1; cnt += 1
                parts_world.append((to_world(flat_part_local(Lb, prof, shift), Pm, t, w, n), 'amarelo'))
                plate_rows.append((name, k + 1, 'reta', tol, g, Lb))
            else:
                n_curved += 1
                m = curved_part(pth, s0, s1, prof)
                parts_world.append((m, 'amarelo'))
                loc = drop_to_bed(to_local_from_world(m, Pm, t, w, n))
                fn = f'BANDOLEIRA_PLACA_CURVA_{n_curved:02d}_trecho{name}{k + 1}.stl'
                to_mm_export(loc, os.path.join(d_band, 'ALTERNATIVA_CURVA', fn))
                plate_rows.append((name, k + 1, 'CURVA', tol, g, Lb))
        if cnt:
            fn = f'BANDOLEIRA_PLACA_RETA_trecho{name}_{Lb * 10:.1f}mm.stl'
            to_mm_export(drop_to_bed(flat_part_local(Lb, prof, 0.0)), os.path.join(d_band, fn))
            quant.append((f'CYCLOPS_97_BANDOLEIRA/{fn}', cnt,
                          f'amarelo – trecho {name}; costas planas, sem suporte'))
    if n_curved:
        quant.append(('CYCLOPS_97_BANDOLEIRA/ALTERNATIVA_CURVA/BANDOLEIRA_PLACA_CURVA_xx.stl', 1,
                      f'{n_curved} placas diferentes (cada uma ×1) – só nos trechos de curva forte (ombros)'))

    # emblema
    up = np.array([0, 0, 1.0]); tu = norm(up - (up @ En) * En)
    Rg = np.stack([np.cross(tu, En), tu, En], 1)        # colunas: x=direita, y=cima, z=normal
    if np.linalg.det(Rg) < 0: Rg[:, 0] *= -1
    emb_base = loft([circle(r, z) for r, z in ((EMB_R, 0), (EMB_R, 0.60), (EMB_R - 0.15, 0.75),
                                               (2.40, 0.75), (2.35, 0.30))])
    emb_black = loft([circle(2.30, 0), circle(2.30, 0.20)])
    emb_x = x_prism(1.9, 0.85, 0.25)
    to_mm_export(emb_base, os.path.join(d_band, 'BANDOLEIRA_EMBLEMA_BASE_amarelo.stl'))
    to_mm_export(emb_black, os.path.join(d_band, 'BANDOLEIRA_EMBLEMA_FUNDO_preto.stl'))
    to_mm_export(emb_x, os.path.join(d_band, 'BANDOLEIRA_EMBLEMA_X_vermelho.stl'))
    quant += [('CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_BASE_amarelo.stl', 1, 'disco do peito'),
              ('CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_FUNDO_preto.stl', 1, 'encaixa no rebaixo'),
              ('CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_X_vermelho.stl', 1, 'cola sobre o fundo preto')]
    for m_loc, off, col in ((emb_base, 0, 'amarelo'), (emb_black, 0.30, 'preto'), (emb_x, 0.50, 'vermelho')):
        mm = m_loc.copy(); mm.apply_translation([0, 0, off])
        mw = mm.copy(); mw.vertices = mm.vertices @ Rg.T + Ec
        parts_world.append((mw, col))
    # junção das costas
    tuJ = norm(up - (up @ Jn) * Jn); RgJ = np.stack([np.cross(tuJ, Jn), tuJ, Jn], 1)
    if np.linalg.det(RgJ) < 0: RgJ[:, 0] *= -1
    jun = loft([circle(r, z) for r, z in ((JUN_R, 0), (JUN_R, 0.45), (JUN_R - 0.15, 0.6))])
    to_mm_export(jun, os.path.join(d_band, 'BANDOLEIRA_JUNCAO_COSTAS_amarelo.stl'))
    quant.append(('CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_JUNCAO_COSTAS_amarelo.stl', 1, 'disco liso onde as 3 tiras se encontram nas costas'))
    mw = jun.copy(); mw.vertices = jun.vertices @ RgJ.T + Jc
    parts_world.append((mw, 'amarelo'))

    # ------------------------------------------------------------------ extras e relatório
    bm = body.mesh(); to_mm_export(bm, os.path.join(out, 'REFERENCIA_CORPO_proxy.stl'))
    asm = trimesh.util.concatenate([m for m, _ in parts_world])
    to_mm_export(asm, os.path.join(out, 'MONTAGEM_PREVIA_COMPLETA.stl'))

    L = {k: round(v.L, 1) for k, v in paths.items()}
    webbing = round(sum(L.values()), 1)
    webbing_total = round(webbing + 12 + 8, 1)    # +12 pontas sob o cinto, +8 costura
    rep = {
        'medidas': {k: getattr(a, k) for k in ('cintura', 'peito', 'ombros', 'pescoco', 'costas',
                                                'altura_peito', 'prof_cintura', 'prof_peito', 'folga', 'emblema_x', 'lado')},
        'cinto': {'comprimento_fita_cm': round(Cb, 1), 'fita_com_sobra_velcro_cm': round(Cb + 10, 1),
                  'largura_fita_cm': BELT_W, 'bolsos': N, 'comprimento_bolso_cm': round(Lp, 2),
                  'fivela_cm': [BUCKLE_L, BELT_W], 'tolerancia_bolso_reto_mm': round(max(pouch_tols) * 10, 1)},
        'bandoleira': {'largura_fita_cm': STRAP_W, 'trechos_cm': L, 'fita_total_cm': webbing,
                       'fita_total_com_sobra_cm': webbing_total,
                       'placas_retas': n_flat, 'placas_curvas': n_curved},
    }
    with open(os.path.join(out, 'resumo.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    md = ["# Resumo da geração", "", "## Medidas usadas (cm)", ""]
    md += [f"- {k}: {v}" for k, v in rep['medidas'].items()]
    md += ["", "## O que comprar / cortar", "",
           f"- **Fita do cinto ({BELT_W:g} cm de largura):** {rep['cinto']['comprimento_fita_cm']} cm + ~10 cm de sobra p/ velcro "
           f"= **{rep['cinto']['fita_com_sobra_velcro_cm']} cm**",
           f"- **Fita da bandoleira ({STRAP_W:g} cm):** trechos A(ombro dir.) {L['A']} | B(colar/ombro esq.) {L['B']} | "
           f"C(costas↓) {L['C']} | D(frente↓) {L['D']} → total **{rep['bandoleira']['fita_total_com_sobra_cm']} cm** (inclui 12 cm p/ as pontas passarem por baixo do cinto e 8 cm de costura)",
           "", "## Lista de impressão", "", "| Arquivo | Qtd | Obs |", "|---|---|---|"]
    md += [f"| {f} | {q} | {o} |" for f, q, o in quant]
    md += ["", "## Dicas de impressão e montagem", "",
           f"- Cada placa da bandoleira tem um **canal nas costas de {CH_W:.2f} cm** para a fita de {STRAP_W:g} cm passar; pré-fure/ costure a fita antes de colar as placas.",
           "- Para peças flexíveis, imprima em **TPU** (principalmente as curvas dos ombros e os bolsos do cinto).",
           "- Prender a bandoleira no cinto: alongue as pontas internas da fita (D e C) e fixe por baixo dos bolsos com **fivela ou ímãs**.",
           "- O velcro/fivela de fechamento do cinto fica atrás da fivela com o X (frente).",
           "- Trocar `--placa 9` gera menos peças (mais longas); `--curvas-todas` exporta tudo curvo.",
           "", "## Placas da bandoleira (trecho, nº, tipo, tolerância ±mm, vão mm)", ""]
    md += [f"- {n_} #{k}: {tp}, {Lb*10:.1f} mm de comprimento, ±{tol*10:.1f} mm de desvio, vão {g*10:.1f} mm" for n_, k, tp, tol, g, Lb in plate_rows]
    open(os.path.join(out, 'RESUMO.md'), 'w', encoding='utf-8').write("\n".join(md) + "\n")

    # ------------------------------------------------------------------ preview
    if not a.sem_preview:
        try: render(bm, parts_world, os.path.join(out, 'PREVIEW.png'))
        except Exception as e: print('preview falhou:', e)

    print(json.dumps(rep, ensure_ascii=False, indent=2))
    print(f"\nSTLs em: {os.path.abspath(out)}  (unidades: mm)")

CORES = {'amarelo': (0.98, 0.80, 0.05), 'preto': (0.08, 0.08, 0.10), 'vermelho': (0.85, 0.05, 0.08)}

def render(body_mesh, parts, path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    meshes = [(body_mesh, (0.74, 0.74, 0.77))] + [(m, CORES[c]) for m, c in parts]
    tris = np.concatenate([m.triangles for m, _ in meshes])
    nrm = np.concatenate([m.face_normals for m, _ in meshes])
    cols = np.concatenate([np.tile(np.array(c)[None, :], (len(m.faces), 1)) for m, c in meshes])
    fig = plt.figure(figsize=(14, 14), dpi=100)
    views = ((90, 8, 'FRENTE'), (-90, 8, 'COSTAS'), (55, 25, '3/4 FRENTE (lado do emblema)'), (90, 80, 'DE CIMA'))
    for i, (az, el, ttl) in enumerate(views):
        ax = fig.add_subplot(2, 2, i + 1, projection='3d')
        a_, e_ = math.radians(az), math.radians(el)
        cam = np.array([math.cos(e_) * math.cos(a_), math.cos(e_) * math.sin(a_), math.sin(e_)])
        light = norm(cam + np.array([0.0, 0.0, 0.6]) + np.array([-math.sin(a_), math.cos(a_), 0]) * 0.4)
        sh = 0.30 + 0.70 * np.clip(nrm @ light, 0, 1)
        fc = np.clip(cols * sh[:, None], 0, 1)
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc, edgecolors='none'))
        ax.set_xlim(-25, 25); ax.set_ylim(-25, 25); ax.set_zlim(-12, 50)
        ax.set_box_aspect((50, 50, 62)); ax.view_init(elev=el, azim=az); ax.set_axis_off()
        ax.set_title(ttl)
    plt.tight_layout(); plt.savefig(path); plt.close(fig)

if __name__ == '__main__':
    main()
