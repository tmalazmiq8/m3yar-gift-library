#!/usr/bin/env python3
"""🎞️ يبني ملفات LUT (.cube) سينمائية من سلاسل فلاتر ffmpeg — بلا numpy وبلا تنزيل.
   الطريقة: صورة «هوية» 33³ تمر على الفلتر، والناتج يصير LUT جاهز لـ lut3d.
   الاستخدام:  python3 37_make_luts.py            ← يبني كل اللوكات في assets/luts/
              python3 37_make_luts.py NAME "FILTERS"  ← لوك خاص (مثلاً من درجة وافق عليها المستخدم)
   التطبيق:   theme.json ← "grade":"lut:soft-calm"  (أو "lut:cinema-teal:0.6" لقوة 60٪)
"""
import os, sys, struct, subprocess

N = 33
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "luts")

# لوكات هادئة وطبيعية — مو مبالغ فيها (ذوق المستخدم: هادي، عميق، مو «شكل ذكاء اصطناعي»)
LOOKS = {
    # الدرجة المعتمدة لحساب الرسمي (4 نوفمبر) — الجزء اللوني منها بس
    "soft-calm": "curves=master='0/0 0.1/0.035 0.3/0.23 0.5/0.47 0.75/0.77 1/0.97':"
                  "r='0/0 0.5/0.522 1/1':b='0/0.01 0.5/0.485 1/0.97',eq=saturation=1.12",
    # سينمائي: ظلال مايلة للتيل وبشرة دافية — خفيف
    "cinema-teal": "curves=master='0/0.02 0.25/0.21 0.5/0.5 0.75/0.79 1/0.98',"
                   "colorbalance=rs=-0.035:gs=0.01:bs=0.04:rh=0.05:gh=0.01:bh=-0.05,eq=saturation=1.05",
    # فيلم دافي: أسود مرفوع شوي، دفء ناعم
    "warm-film": "curves=master='0/0.05 0.3/0.29 0.6/0.62 1/0.95':r='0/0.02 0.5/0.53 1/1':b='0/0.03 0.5/0.47 1/0.94',"
                 "eq=saturation=0.92",
    # أكل طازج (Home Made Sweet): مشرق، ألوان حيّة، دفء خفيف
    "food-fresh": "curves=master='0/0 0.25/0.26 0.5/0.54 0.8/0.84 1/1':r='0/0 0.5/0.51 1/1',"
                  "eq=saturation=1.18",
    # درامي هادي: أغمق وأقل تشبع وتباين عميق
    "moody-dark": "curves=master='0/0 0.2/0.12 0.5/0.44 0.8/0.78 1/0.95':b='0/0.03 0.5/0.5 1/0.97',"
                  "eq=saturation=0.85",
    # نظيف ومشرق: محايد، يرفع الإضاءة بس
    "clean-bright": "curves=master='0/0 0.3/0.34 0.6/0.65 1/1',eq=saturation=1.04",
}


# ── محرّك بايثون صافي يحاكي فلاتر ffmpeg (curves · eq=saturation · colorbalance) ──
#    يشتغل حتى لو ما في ffmpeg (الماك)؛ أي فلتر غيرها يحتاج ffmpeg.
def _spline(pts):
    """spline طبيعي تكعيبي — نفس curves=interp=natural في ffmpeg."""
    xs, ys = zip(*pts); n = len(xs)
    if n == 2:
        return lambda x: ys[0] + (ys[1]-ys[0]) * (x-xs[0]) / (xs[1]-xs[0])
    h = [xs[i+1]-xs[i] for i in range(n-1)]
    al = [0]*n
    for i in range(1, n-1):
        al[i] = 3/h[i]*(ys[i+1]-ys[i]) - 3/h[i-1]*(ys[i]-ys[i-1])
    l, mu, z = [1]+[0]*(n-1), [0]*n, [0]*n
    for i in range(1, n-1):
        l[i] = 2*(xs[i+1]-xs[i-1]) - h[i-1]*mu[i-1]; mu[i] = h[i]/l[i]; z[i] = (al[i]-h[i-1]*z[i-1])/l[i]
    c, b, d = [0]*n, [0]*(n-1), [0]*(n-1)
    for j in range(n-2, -1, -1):
        c[j] = z[j] - mu[j]*c[j+1]
        b[j] = (ys[j+1]-ys[j])/h[j] - h[j]*(c[j+1]+2*c[j])/3; d[j] = (c[j+1]-c[j])/(3*h[j])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        j = max(i for i in range(n-1) if xs[i] <= x); t = x-xs[j]
        return ys[j] + b[j]*t + c[j]*t*t + d[j]*t*t*t
    return f


def _opts(s):
    out, cur, q = [], "", False
    for ch in s:
        if ch == "'": q = not q
        elif ch == ":" and not q: out.append(cur); cur = ""; continue
        cur += ch
    out.append(cur)
    return dict(o.split("=", 1) for o in out if "=" in o)


def _split_chain(vf):
    out, cur, q = [], "", False
    for ch in vf:
        if ch == "'": q = not q
        if ch == "," and not q: out.append(cur); cur = ""; continue
        cur += ch
    return out + [cur]


def _compile(vf):
    ops = []
    for flt in _split_chain(vf):
        name, _, args = flt.partition("=")
        o = _opts(args)
        if name == "curves":
            cv = {k: _spline([tuple(map(float, p.split("/"))) for p in v.strip("'").split()]) for k, v in o.items()
                  if k in ("master", "r", "g", "b")}
            def op(rgb, cv=cv):
                rgb = [cv[k](x) if k in cv else x for k, x in zip("rgb", rgb)]
                return [cv["master"](x) for x in rgb] if "master" in cv else rgb
        elif name == "eq" and set(o) <= {"saturation"}:
            s = float(o.get("saturation", 1))
            def op(rgb, s=s):
                y = 0.299*rgb[0] + 0.587*rgb[1] + 0.114*rgb[2]
                return [y + s*(x-y) for x in rgb]
        elif name == "colorbalance":
            v = {k: float(o.get(k, 0)) for k in ("rs", "gs", "bs", "rm", "gm", "bm", "rh", "gh", "bh")}
            def op(rgb, v=v):   # نفس معادلة ffmpeg (get_component)
                L = (max(rgb) + min(rgb)) / 2; A, B, S = 4, 0.333, 0.7
                cl = lambda t: min(max(t, 0), 1)
                ws, wm, wh = cl((B-L)*A+.5)*S, cl((L-B)*A+.5)*cl((1-L-B)*A+.5)*S, cl((L+B-1)*A+.5)*S
                return [x + v[c+"s"]*ws + v[c+"m"]*wm + v[c+"h"]*wh for c, x in zip("rgb", rgb)]
        else:
            return None   # فلتر ما ندعمه ← نحتاج ffmpeg
        ops.append(op)
    def run(rgb):
        for op in ops:
            rgb = [min(max(x, 0.0), 1.0) for x in op(rgb)]
        return rgb
    return run


def build(name, vf, out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    fn = _compile(vf)
    if fn:
        path = os.path.join(out_dir, name + ".cube")
        with open(path, "w") as f:
            f.write(f'TITLE "{name}"\nLUT_3D_SIZE {N}\n')
            for b in range(N):
                for g in range(N):
                    for r in range(N):
                        f.write("%.5f %.5f %.5f\n" % tuple(fn([r/(N-1), g/(N-1), b/(N-1)])))
        print("✅", path); return
    # الترتيب: r الأسرع ثم g ثم b — صف لكل b، عرض = 33×33
    ident = bytearray()
    m = 65535 / (N - 1)
    for b in range(N):
        for g in range(N):
            for r in range(N):
                ident += struct.pack("<HHH", round(r * m), round(g * m), round(b * m))
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{N*N}x{N}", "-i", "-",
         "-vf", f"format=gbrp16le,{vf},format=gbrp16le", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
        input=bytes(ident), capture_output=True)
    if p.returncode or len(p.stdout) != len(ident):
        sys.exit(f"❌ {name}: {p.stderr.decode()[-300:]}")
    vals = struct.unpack(f"<{N*N*N*3}H", p.stdout)
    path = os.path.join(out_dir, name + ".cube")
    with open(path, "w") as f:
        f.write(f'TITLE "{name}"\nLUT_3D_SIZE {N}\n')
        for i in range(0, len(vals), 3):
            f.write("%.5f %.5f %.5f\n" % (vals[i] / 65535, vals[i+1] / 65535, vals[i+2] / 65535))
    print("✅", path)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        build(sys.argv[1], sys.argv[2])
    else:
        for k, v in LOOKS.items():
            build(k, v)
