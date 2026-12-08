import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
A = f'{D}/assets'
W, H, FPS = 1080, 1920, 30
DUR = 63.0
FONT = f'{D}/jua.ttf'
PREVIEW = [float(x) for x in sys.argv[1:]]  # times -> png previews instead of video

def font(sz): return ImageFont.truetype(FONT, sz)

# ---------- easing ----------
def clamp(x, a=0, b=1): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a))
def ease(x): return x * x * (3 - 2 * x)
def back(x):
    c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def lerp(a, b, x): return a + (b - a) * x

# ---------- assets ----------
bg_src = Image.open(f'{A}/bg_clean.png').convert('RGB')
BGH = int(H * 1.06)
bg = bg_src.resize((int(bg_src.width * BGH / bg_src.height), BGH), Image.LANCZOS)

def load(name, s):
    im = Image.open(f'{A}/{name}.png').convert('RGBA')
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)

def shadowed(im):
    a = im.split()[3]
    sh = Image.new('RGBA', (im.width + 24, im.height + 24), (0, 0, 0, 0))
    blk = Image.new('RGBA', im.size, (60, 30, 20, 0)); blk.putalpha(a.point(lambda v: v * 0.35))
    sh.alpha_composite(blk, (14, 16)); sh = sh.filter(ImageFilter.GaussianBlur(6))
    sh.alpha_composite(im, (6, 6))
    return sh

SPR = {
    'monster': shadowed(load('monster', 0.62)),
    'clown': shadowed(load('clown', 1.5)),
    'lamprey': shadowed(load('lamprey', 1.4)),
    'hammer': shadowed(load('hammer', 1.0)),
    'jelly': shadowed(load('jelly', 0.68)),
    'coral': load('coral', 0.66),
}
cache = {}
def sprite(name, scale=1.0, angle=0.0, flip=False, alpha=1.0):
    q = (name, round(scale, 2), round(angle, 1), flip, round(alpha, 2))
    if q in cache: return cache[q]
    im = SPR[name]
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if abs(scale - 1) > 0.005:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if abs(angle) > 0.05:
        im = im.rotate(angle, Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = im.split()[3].point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    if len(cache) > 3000: cache.clear()
    cache[q] = im
    return im

def place(frame, name, x, y, **kw):
    im = sprite(name, **kw)
    frame.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))
    return im.width, im.height

# ---------- gas puffs (crayon hatch clouds) ----------
def make_puff(seed, size=240):
    r = random.Random(seed)
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    blobs = [(size / 2 + r.uniform(-40, 40), size / 2 + r.uniform(-30, 30), r.uniform(45, 75)) for _ in range(5)]
    fill = Image.new('L', (size, size), 0); fd = ImageDraw.Draw(fill)
    for (cx, cy, rr) in blobs: fd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=255)
    base = Image.new('RGBA', (size, size), (170, 215, 70, 0)); base.putalpha(fill.point(lambda v: v * 0.38))
    im.alpha_composite(base)
    hatch = Image.new('RGBA', (size, size), (0, 0, 0, 0)); hd = ImageDraw.Draw(hatch)
    cols = [(120, 185, 40), (160, 200, 50), (95, 150, 35), (190, 210, 70)]
    for _ in range(140):
        x0, y0 = r.uniform(0, size), r.uniform(0, size); L = r.uniform(20, 55); ang = r.uniform(-0.9, -0.5)
        c = r.choice(cols)
        hd.line((x0, y0, x0 + L * math.cos(ang), y0 + L * math.sin(ang)), fill=c + (r.randint(150, 230),), width=r.randint(3, 5))
    m = fill.filter(ImageFilter.GaussianBlur(3))
    ha = Image.fromarray((np.asarray(hatch.split()[3]).astype(np.float32) * np.asarray(m) / 255).astype(np.uint8))
    hatch.putalpha(ha)
    im.alpha_composite(hatch)
    return im
PUFFS = [make_puff(i) for i in range(4)]

# fart events: (time, strength)
FARTS = [(22.0, 1.3), (23.6, 0.6), (24.4, 0.5), (24.8, 0.5), (26.3, 1.0), (30.8, 0.5), (35.5, 0.6), (44.6, 0.9)]
rnd = random.Random(7)
PARTICLES = []
for (ft, st) in FARTS:
    n = int(4 + 6 * st)
    for i in range(n):
        PARTICLES.append(dict(t0=ft + i * 0.06, life=rnd.uniform(3.0, 5.0) * (0.8 + 0.3 * st),
                              vx=rnd.uniform(-170, 120), vy=rnd.uniform(-240, -80), s0=rnd.uniform(0.35, 0.6) * (0.7 + 0.4 * st),
                              s1=rnd.uniform(0.9, 1.3) * (0.7 + 0.3 * st), k=rnd.randrange(4), rot=rnd.uniform(-40, 40),
                              late=ft > 28))

# ---------- text widgets ----------
INK = (70, 40, 30)
def text_size(txt, f):
    d = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    b = d.multiline_textbbox((0, 0), txt, font=f, spacing=10, align='center')
    return int(b[2] - b[0]), int(b[3] - b[1]), b

bubble_cache = {}
def bubble(txt, shout=False, size=58):
    key = (txt, shout, size)
    if key in bubble_cache: return bubble_cache[key]
    f = font(size); tw, th, b = text_size(txt, f)
    pad = 36 if not shout else 70
    w, h = tw + pad * 2, th + pad * 2
    im = Image.new('RGBA', (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if shout:
        pts = []; n = 22; cx, cy = (w + 20) / 2, (h + 20) / 2
        for i in range(n * 2):
            a = math.pi * 2 * i / (n * 2); rr = 1.0 if i % 2 == 0 else 0.82
            pts.append((cx + math.cos(a) * (w / 2) * rr, cy + math.sin(a) * (h / 2) * rr))
        d.polygon(pts, fill=(255, 250, 200), outline=INK, width=7)
    else:
        d.rounded_rectangle((10, 10, w + 10, h + 10), radius=44, fill=(255, 255, 255), outline=INK, width=7)
    d.multiline_text(((w + 20) / 2, (h + 20) / 2), txt, font=f, fill=(225, 60, 40) if shout else INK,
                     anchor='mm', align='center', spacing=10)
    bubble_cache[key] = im
    return im

def draw_bubble(frame, txt, t, t0, t1, ax, ay, side='up', shout=False, size=58):
    if not (t0 <= t < t1): return
    im = bubble(txt, shout, size)
    k = back(seg(t, t0, t0 + 0.3)) * (1 - ease(seg(t, t1 - 0.2, t1)))
    if k <= 0.01: return
    sc = max(0.05, k)
    bi = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
    # bubble centre relative to anchor
    if side == 'up':   cx, cy = ax, ay - 70 - im.height / 2
    elif side == 'down': cx, cy = ax, ay + 70 + im.height / 2
    elif side == 'left': cx, cy = ax - 60 - im.width / 2, ay - 60
    else: cx, cy = ax + 60 + im.width / 2, ay - 60
    cx = clamp(cx, im.width / 2 + 20, W - im.width / 2 - 20)
    cy = clamp(cy, 480 + im.height / 2, H - 330 - im.height / 2)
    if not shout and k > 0.6:
        d = ImageDraw.Draw(frame)
        # tail
        bx, by = cx, cy + (im.height / 2 - 14) * (1 if ay > cy else -1)
        if abs(ax - cx) > im.width / 2 - 40 and side in ('left', 'right'):
            bx = cx + (im.width / 2 - 14) * (1 if ax > cx else -1); by = cy
        tipx, tipy = lerp(bx, ax, 0.75), lerp(by, ay, 0.75)
        if side in ('left', 'right') and abs(ax - cx) > im.width / 2 - 40:
            poly = [(bx, by - 26), (bx, by + 26), (tipx, tipy)]
        else:
            poly = [(bx - 28, by), (bx + 28, by), (tipx, tipy)]
        d.polygon(poly, fill=(255, 255, 255), outline=INK, width=7)
    frame.alpha_composite(bi, (int(cx - bi.width / 2), int(cy - bi.height / 2)))
    if not shout and k > 0.6:  # cover tail seam
        d = ImageDraw.Draw(frame)

def outlined(frame, txt, x, y, size, fill, stroke=(70, 40, 30), sw=10, scale=1.0, angle=0):
    f = font(int(size * max(scale, 0.05)))
    tw, th, b = text_size(txt, f)
    im = Image.new('RGBA', (tw + sw * 4 + 20, th + sw * 4 + 30), (0, 0, 0, 0))
    ImageDraw.Draw(im).multiline_text((im.width / 2, im.height / 2), txt, font=f, fill=fill, anchor='mm',
                                      align='center', stroke_width=sw, stroke_fill=stroke, spacing=12)
    if angle: im = im.rotate(angle, Image.BICUBIC, expand=True)
    frame.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

banner_cache = {}
def banner(frame, txt, t, t0, t1):
    if not (t0 <= t < t1): return
    k = ease(seg(t, t0, t0 + 0.35)) * (1 - ease(seg(t, t1 - 0.3, t1)))
    if txt not in banner_cache:
        f = font(54); tw, th, b = text_size(txt, f)
        w, h = 980, th + 64
        im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((4, 4, w - 4, h - 4), radius=36, fill=(255, 248, 225, 235), outline=(150, 90, 50), width=6)
        d.multiline_text((w / 2, h / 2), txt, font=f, fill=INK, anchor='mm', align='center', spacing=12)
        banner_cache[txt] = im
    im = banner_cache[txt]
    if k < 0.999:
        im = im.copy(); im.putalpha(im.split()[3].point(lambda v: int(v * k)))
    frame.alpha_composite(im, (int(W / 2 - im.width / 2), int(250 + (1 - k) * -30)))

# ---------- bubbles (ambient) ----------
AMB = [(rnd.uniform(40, W - 40), rnd.uniform(0, 30), rnd.uniform(10, 26), rnd.uniform(60, 130)) for _ in range(28)]
def ambient(frame, t):
    d = ImageDraw.Draw(frame)
    for (x, ph, r, sp) in AMB:
        y = H + 60 - ((t + ph) * sp) % (H + 200)
        xx = x + math.sin((t + ph) * 1.7) * 18
        d.ellipse((xx - r, y - r, xx + r, y + r), outline=(255, 255, 255, 200), width=4)
        d.arc((xx - r * 0.55, y - r * 0.55, xx + r * 0.2, y + r * 0.2), 190, 260, fill=(255, 255, 255, 230), width=3)

# ---------- character motion ----------
def states(t):
    S = {}
    bob = lambda f, a=14, ph=0: math.sin(t * f + ph) * a
    # ---- intro: friends (4.5 - 16) ----
    if 0.4 <= t < 4.5:  # clownfish crosses title
        x = lerp(-200, W + 200, seg(t, 0.4, 4.5)); S['clown'] = dict(x=x, y=1440 + bob(5, 30), flip=True, angle=bob(5, 8))
    intro = [('clown', 4.5, 260, 1020), ('lamprey', 7.2, 740, 1000), ('hammer', 9.8, 800, 1420), ('jelly', 12.2, 540, 650)]
    for (n, t0, x, y) in intro:
        if t0 <= t < 16.2:
            k = back(seg(t, t0, t0 + 0.5))
            exitk = ease(seg(t, 14.6, 16.2))
            ex = {'clown': -400, 'lamprey': -500, 'hammer': W + 400, 'jelly': W / 2}[n]
            ey = {'jelly': -400}.get(n, y)
            xx = lerp(x, ex, exitk); yy = lerp(y, ey, exitk)
            st = dict(x=xx, y=yy + bob(2.4, 16, t0), scale=max(0.05, k), angle=bob(3, 4, t0))
            if n == 'clown': st['flip'] = exitk == 0
            if n == 'lamprey': st['flip'] = False
            if n == 'hammer': st['angle'] += 0
            S[n] = st
    # ---- monster ----
    if t >= 14.5 and t < 57:
        y = lerp(H + 500, 1180, back(seg(t, 14.5, 15.6)))
        x = 540; sc = 1.0; ang = math.sin(t * 2) * 3
        if 18.5 <= t < 21.5:  # gulp squash
            g = math.sin(seg(t, 18.6, 19.6) * math.pi * 3) * (1 - seg(t, 18.6, 20.2))
            sc = 1 + 0.06 * g
        for (ft, st_) in FARTS:
            if ft <= t < ft + 0.5 and ft < 29:
                p = seg(t, ft, ft + 0.5); x += math.sin(t * 90) * 14 * st_ * (1 - p); sc *= 1 + 0.07 * st_ * math.sin(p * math.pi)
        if 21.5 <= t < 28: ang += math.sin(t * 13) * 2
        hide = ease(seg(t, 28.0, 29.3)) * (1 - ease(seg(t, 50.0, 51.5)))
        y = lerp(y, 1560, hide); sc *= lerp(1, 0.82, hide)
        if 30 <= t < 50: x += math.sin(t * 1.3) * 25; y += math.sin(t * 2.6) * 10  # peeking
        if 46.0 <= t < 48.5: x += math.sin(t * 70) * 10 * (1 - seg(t, 46, 48.5))
        if t >= 50:  # sad
            ang = -7 + math.sin(t * 1.4) * 2; y = lerp(y, 1240, ease(seg(t, 50, 51.5))) + math.sin(t * 1.4) * 10
        S['monster'] = dict(x=x, y=y, scale=sc, angle=ang)
    # ---- friends swim by (33 - 43) ----
    if 33 <= t < 43.5:
        flee = ease(seg(t, 38.9, 42.0))
        for (n, base_y, delay, tx) in [('clown', 820, 0.0, 280), ('lamprey', 1000, 0.5, 560), ('hammer', 700, 1.0, 820)]:
            sw = ease(seg(t, 33 + delay, 37 + delay * 0.4))
            x = lerp(-300, tx, sw)
            x = lerp(x, -600 - delay * 300, flee)
            y = base_y + bob(3, 18, delay) - flee * 200 * (1 + delay)
            right = flee == 0
            jit = math.sin(t * 40) * 6 if 38.6 <= t < 39.2 else 0
            if n == 'clown': st = dict(flip=right, angle=bob(5, 6) + flee * 25)
            elif n == 'lamprey': st = dict(flip=right, angle=bob(4, 5) - flee * 15)
            else: st = dict(angle=(-90 if right else 90) + bob(4, 5))
            st.update(x=x + jit, y=y, scale=1.0)
            S[n] = st
    # ---- jellyfish (43 - 50) ----
    if 43 <= t < 50:
        y = lerp(-300, 760, ease(seg(t, 43, 45.3)))
        x = 540 + math.sin(t * 1.2) * 40
        out = ease(seg(t, 47.9, 49.6)); x = lerp(x, W + 600, out); y = lerp(y, -400, out)
        sh = math.sin(t * 60) * 12 if 45.6 <= t < 47.8 else 0
        S['jelly'] = dict(x=x + sh, y=y + math.sin(t * 2) * 15, angle=math.sin(t * 1.6) * 5 + out * 20)
    return S

def zap(frame, cx, cy, t):
    d = ImageDraw.Draw(frame)
    r = random.Random(int(t * 12))
    for i in range(7):
        a = r.uniform(0, math.tau); R0 = r.uniform(150, 220); R1 = R0 + r.uniform(140, 260)
        pts = []
        for j in range(6):
            rr = lerp(R0, R1, j / 5); aa = a + (r.uniform(-0.12, 0.12))
            pts.append((cx + math.cos(aa) * rr * 1.6, cy + math.sin(aa) * rr * 0.8))
        d.line(pts, fill=(255, 225, 40), width=14, joint='curve')
        d.line(pts, fill=(255, 255, 200), width=5, joint='curve')

def gas(frame, t, mon):
    for p in PARTICLES:
        a = t - p['t0']
        if a < 0 or a > p['life']: continue
        u = a / p['life']
        if mon is None: continue
        bx = mon['x'] + 0.15 * 727 * mon['scale']; by = mon['y'] + 0.32 * 775 * mon['scale']
        if p['late']: bx = mon['x'] + 60; by = mon['y'] - 220
        x = bx + p['vx'] * a * (1 - u * 0.4) + math.sin(a * 2 + p['rot']) * 30
        y = by + p['vy'] * a * (1 - u * 0.3)
        s = lerp(p['s0'], p['s1'], ease(clamp(u * 1.5)))
        al = 0.8 * clamp(u * 8) * (1 - ease(seg(u, 0.45, 1.0)))
        im = PUFFS[p['k']]
        sz = int(240 * s)
        if sz < 4 or al < 0.03: continue
        im = im.resize((sz, sz), Image.BILINEAR).rotate(p['rot'] + a * 20)
        if al < 0.99: im.putalpha(im.split()[3].point(lambda v: int(v * al)))
        frame.alpha_composite(im, (int(x - sz / 2), int(y - sz / 2)))

# ---------- frame ----------
NARR = [
    (4.5, 14.4, '태평양 깊은 바닷속,\n알록달록 무지개바다에 친구들이 살았어요.'),
    (14.6, 18.5, '어느 날, 눈이 열 개! 이빨이 네 개!\n방귀몬스터가 나타났어요.'),
    (18.5, 21.6, '방귀몬스터가 백상아리를\n꿀꺽 잡아먹었대요!'),
    (21.6, 28.0, '그런데... 지독한 방귀가\n뿡뿡 나오기 시작했어요!'),
    (28.0, 33.0, '방귀몬스터는 부끄러워서\n산호 속에 꼭꼭 숨었어요.'),
    (33.0, 43.0, '흰동가리, 칠성장어, 귀상어가\n산호 옆을 지나가다가...'),
    (43.0, 50.0, '사자갈기해파리는 깜짝 놀라\n독을 쏘고 도망가 버렸어요.'),
    (50.0, 57.0, '혼자 남은 방귀몬스터는\n친구들에게 사과했어요.'),
]
SAYS = [  # (who, t0, t1, text, side, shout)
    ('clown', 4.9, 7.2, '안녕! 나는 흰동가리야~', 'up', False),
    ('lamprey', 7.5, 9.8, '난 칠성장어! 길쭉길쭉~', 'up', False),
    ('hammer', 10.1, 12.2, '나는 귀상어! 헤엄 최고!', 'up', False),
    ('jelly', 12.5, 14.6, '난 사자갈기해파리야~\n하늘하늘~', 'down', False),
    ('monster', 18.7, 21.5, '냠냠! 백상아리 꿀꺽~\n아~ 배부르다!', 'up', False),
    ('monster', 25.0, 27.9, '어? 어어?\n방귀가 안 멈춰~!', 'up', False),
    ('monster', 29.6, 32.9, '쉿! 산호 속에 숨으면\n아무도 모르겠지?', 'up', False),
    ('clown', 34.2, 36.8, '오늘도 신나게\n헤엄치자~!', 'down', False),
    ('hammer', 37.0, 38.7, '킁킁...\n이게 무슨 냄새지?', 'down', False),
    ('jelly', 43.4, 45.4, '룰루랄라~ 하늘하늘~', 'down', False),
    ('monster', 47.0, 49.6, '아야야! 따끔해~', 'up', False),
    ('monster', 50.8, 53.6, '흑흑... 친구들아, 미안해~', 'up', False),
    ('monster', 53.8, 57.0, '이제 방귀 안 뀔게!\n약속!', 'up', False),
]
POPS = [(22.0, 23.4, '부와아앙~!', 300, 900, -8, 110), (23.6, 24.3, '뿡!', 820, 880, 10, 120),
        (24.4, 25.0, '뿡뿡!', 250, 1050, -6, 110), (26.3, 27.6, '뿌우웅~', 790, 1060, 8, 100),
        (30.8, 31.9, '뽀옹~', 330, 1250, 6, 90), (35.5, 36.6, '뽀옹~', 700, 1180, -6, 90)]

def render(t):
    off = lerp(0, bg.width - W, ease(seg(t, 0, DUR)))
    yoff = (BGH - H) / 2 + math.sin(t * 0.5) * 20
    frame = bg.crop((int(off), int(yoff), int(off) + W, int(yoff) + H)).convert('RGBA')
    ambient(frame, t)
    S = states(t)
    end = t >= 57
    if not end:
        mon = S.get('monster')
        # coral (back half sway) appears with monster's world
        if 'monster' in S:
            place(frame, 'monster', mon['x'], mon['y'], scale=mon['scale'], angle=mon['angle'])
        gas(frame, t, mon)
        ck = ease(seg(t, 4.0, 5.0))
        cy = lerp(1330, 1300, ease(seg(t, 28, 29.5)))
        cor = sprite('coral', alpha=ck) if ck < 1 else SPR['coral']
        frame.alpha_composite(cor, (int(W / 2 - cor.width / 2 + math.sin(t * 1.1) * 10), int(cy - cor.height / 2 + 120)))
        for n in ('clown', 'lamprey', 'hammer', 'jelly'):
            if n in S:
                s = S[n]
                place(frame, n, s['x'], s['y'], scale=s.get('scale', 1.0), angle=s.get('angle', 0), flip=s.get('flip', False))
        if 'jelly' in S and 45.7 <= t < 47.8: zap(frame, S['jelly']['x'], S['jelly']['y'], t)
        for (a, b, txt, x, y, ang, sz) in POPS:
            if a <= t < b:
                k = back(seg(t, a, a + 0.25)) * (1 - ease(seg(t, b - 0.2, b)))
                outlined(frame, txt, x + math.sin(t * 50) * 5, y, sz, (190, 230, 60), scale=k, angle=ang)
        for (n, a, b, txt, side, shout) in SAYS:
            if a <= t < b and n in S:
                s = S[n]; ay = s['y'] - (300 if n == 'monster' else 60) if side == 'up' else s['y'] + 60
                draw_bubble(frame, txt, t, a, b, s['x'], ay, side, shout)
        if 38.7 <= t < 41.8:
            draw_bubble(frame, '으악!\n독가스다~!!', t, 38.7, 41.8, 540, 900, 'down', True, 84)
        if 45.6 <= t < 47.9 and 'jelly' in S:
            draw_bubble(frame, '깜짝이야!!\n찌릿찌릿!', t, 45.6, 47.9, S['jelly']['x'], S['jelly']['y'] + 180, 'down', True, 70)
        for (a, b, txt) in NARR: banner(frame, txt, t, a, b)
        if t < 4.6:  # title
            k = back(seg(t, 0.2, 0.9)) * (1 - ease(seg(t, 4.1, 4.6)))
            outlined(frame, '방귀몬스터와', 540, 720, 120, (255, 220, 60), scale=k, angle=math.sin(t * 3) * 3)
            outlined(frame, '무지개바다', 540, 900, 150, (255, 255, 255), stroke=(230, 90, 60), sw=12,
                     scale=back(seg(t, 0.6, 1.3)) * (1 - ease(seg(t, 4.1, 4.6))), angle=-math.sin(t * 3) * 3)
            outlined(frame, '우리 아이가 그린 바닷속 동화', 540, 1080, 56, (255, 255, 255), sw=7,
                     scale=ease(seg(t, 1.2, 1.8)) * (1 - ease(seg(t, 4.1, 4.6))))
    else:
        k = back(seg(t, 57.2, 58.0))
        outlined(frame, '끝!', 540, 470, 210, (255, 225, 60), scale=k, angle=math.sin(t * 3) * 4)
        cast = [('jelly', 560, 650, 0.75, '사자갈기해파리'), ('monster', 540, 1190, 0.55, '방귀몬스터'),
                ('clown', 170, 1500, 0.7, '흰동가리'), ('lamprey', 530, 1540, 0.6, '칠성장어'),
                ('hammer', 880, 1470, 0.55, '귀상어')]
        for i, (n, x, y, sc, label) in enumerate(cast):
            kk = back(seg(t, 57.6 + i * 0.25, 58.1 + i * 0.25))
            if kk <= 0.02: continue
            yy = y + math.sin(t * 3 + i) * 14
            w, h = place(frame, n, x, yy, scale=sc * kk, angle=math.sin(t * 2 + i) * 4)
            outlined(frame, label, x, yy + h / 2 + 10, 44, (255, 255, 255), sw=6, scale=kk)
        outlined(frame, '그림 & 이야기 : 우리 아이', 540, 1720, 54, (255, 255, 255), sw=7, scale=ease(seg(t, 59, 59.6)))
    # fade in/out
    fk = min(seg(t, 0, 0.4), 1 - seg(t, DUR - 0.6, DUR))
    out = frame.convert('RGB')
    if fk < 1: out = Image.blend(Image.new('RGB', out.size, (0, 0, 0)), out, fk)
    return out

if PREVIEW:
    for tt in PREVIEW: render(tt).save(f'{D}/prev_{tt:05.1f}.png')
else:
    n = int(DUR * FPS)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', f'{D}/video_noaudio.mp4'],
                         stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(render(i / FPS).tobytes())
        if i % 150 == 0: print(i, n, flush=True)
    p.stdin.close(); p.wait()
