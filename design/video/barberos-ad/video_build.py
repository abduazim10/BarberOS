"""Собирает HyperFrames-проект ролика BarberOS: index.html и сцены в compositions/.

python video_build.py <папка проекта>
Сцены пишутся обычным HTML — дальше их можно править в HyperFrames руками.
"""

import sys
from pathlib import Path

P = Path(sys.argv[1])
POLE = (P / "assets/pole.svg").read_text(encoding="utf-8").replace('<rect width="100" height="100" rx="22" fill="#0b0b0c"/>', "")

W, H = 1080, 1920
K = 532 / 390  # снимки Mini App сняты в CSS-ширине 390, экран телефона — 532 px

SCENES = [
    # id, начало, длительность
    ("hook", 0.0, 3.6),
    ("logo", 3.6, 1.1),
    ("book", 4.7, 4.8),
    ("remind", 9.5, 4.0),
    ("calendar", 13.5, 3.5),
    ("rating", 17.0, 3.7),
    ("money", 20.7, 3.6),
    ("wheel", 24.3, 3.4),
    ("end", 27.7, 4.3),
]
TOTAL = 32.0

MOON = '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/></svg>'
SUN = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>'
LOOP = '<svg viewBox="0 0 24 24"><path d="M7 8.5a3.5 3.5 0 1 0 0 7c3 0 7-7 10-7a3.5 3.5 0 1 1 0 7c-3 0-7-7-10-7z" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>'
PLANE = '<svg viewBox="0 0 24 24"><path d="M21.5 3.5 2.8 10.8c-.9.4-.9 1.6 0 1.9l4.6 1.6 1.8 5.6c.3.8 1.3 1 1.9.4l2.6-2.4 4.7 3.5c.7.5 1.7.1 1.9-.7l3-15.3c.2-1-.8-1.8-1.8-1.3z" fill="currentColor"/></svg>'
GIFT = '<svg viewBox="0 0 24 24"><path d="M3 9h18v4H3zM5 13h14v8H5zM12 9v12M12 9c-1.5-3-6-4-6-1.5S9.5 9 12 9zm0 0c1.5-3 6-4 6-1.5S14.5 9 12 9z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>'
STATUS_ICONS = (
    '<svg viewBox="0 0 66 16" class="sb-icons"><g fill="currentColor"><rect x="0" y="10" width="3.5" height="6" rx="1"/>'
    '<rect x="5.5" y="7" width="3.5" height="9" rx="1"/><rect x="11" y="4" width="3.5" height="12" rx="1"/>'
    '<rect x="16.5" y="1" width="3.5" height="15" rx="1"/></g>'
    '<path d="M28 6.5a11 11 0 0 1 14 0M31 9.6a6.5 6.5 0 0 1 8 0M34 12.8a2 2 0 0 1 2 0" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'
    '<rect x="46" y="3" width="17" height="10" rx="3" fill="none" stroke="currentColor" stroke-width="1.5"/>'
    '<rect x="48" y="5" width="12" height="6" rx="1.5" fill="currentColor"/></svg>'
)

FONT_FACE = """
@font-face { font-family: 'Manrope'; font-weight: 400 800; font-display: block;
  src: url('assets/fonts/manrope-cyrillic.woff2') format('woff2');
  unicode-range: U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116; }
@font-face { font-family: 'Manrope'; font-weight: 400 800; font-display: block;
  src: url('assets/fonts/manrope-latin.woff2') format('woff2');
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }
"""

COMMON = FONT_FACE + """
.sc { position: absolute; inset: 0; font-family: 'Manrope', sans-serif; color: var(--color-ink, #f4efe6); overflow: hidden; }
.hdr { position: absolute; left: 72px; right: 72px; top: 118px; height: 64px; display: flex; align-items: center; justify-content: space-between; }
.hdr .brand { display: flex; align-items: center; gap: 14px; font-size: 34px; font-weight: 800; letter-spacing: -0.5px; }
.hdr .brand svg { width: 52px; height: 52px; }
.hdr .brand b { color: var(--color-accent, #d9ae73); font-weight: 800; }
.chip { display: flex; align-items: center; gap: 12px; padding: 10px 22px; border-radius: 40px; font-size: 32px; font-weight: 700;
  background: rgba(255,255,255,.06); border: 2px solid rgba(217,174,115,.35); font-variant-numeric: tabular-nums; }
.chip svg { width: 30px; height: 30px; color: var(--color-accent, #d9ae73); }
.ttl { position: absolute; left: 72px; right: 72px; top: 290px; }
.ttl .l { display: block; font-size: 84px; line-height: 1.04; font-weight: 800; letter-spacing: -2px; }
.ttl .l2 { color: var(--color-accent, #d9ae73); }
.ttl .sub { display: block; margin-top: 22px; font-size: 32px; font-weight: 500; color: #a39d92; }
.phone { position: absolute; left: 260px; top: 610px; width: 560px; height: 1235px; border-radius: 86px; padding: 14px;
  background: linear-gradient(150deg, #5a5a61 0%, #232328 20%, #121215 52%, #26262b 80%, #66666d 100%);
  box-shadow: 0 60px 120px rgba(0,0,0,.7), inset 0 0 0 2px rgba(255,255,255,.05);
  -webkit-mask-image: linear-gradient(180deg, #000 0, #000 1110px, rgba(0,0,0,.25) 1235px);
          mask-image: linear-gradient(180deg, #000 0, #000 1110px, rgba(0,0,0,.25) 1235px); }
.screen { position: relative; width: 532px; height: 1207px; border-radius: 72px; overflow: hidden; background: #0b0b0c; }
.island { position: absolute; top: 16px; left: 50%; width: 150px; height: 42px; margin-left: -75px; border-radius: 22px; background: #000; z-index: 9; }
.sbar { position: absolute; left: 0; right: 0; top: 0; height: 74px; display: flex; align-items: center; justify-content: space-between;
  padding: 6px 46px 0 56px; font-size: 25px; font-weight: 700; color: #fff; z-index: 8; }
.sbar .sb-icons { width: 92px; height: 22px; color: #fff; }
.view { position: absolute; left: 0; top: 74px; width: 532px; height: 1133px; overflow: hidden; }
.view img.shot { position: absolute; left: 0; top: -18px; width: 532px; display: block; }
.tap { position: absolute; width: 96px; height: 96px; margin: -48px 0 0 -48px; border-radius: 50%; z-index: 20;
  background: rgba(255,255,255,.28); border: 3px solid rgba(255,255,255,.75); opacity: 0; }
.pop { position: absolute; z-index: 30; border-radius: 36px; box-shadow: 0 50px 110px rgba(0,0,0,.75), 0 0 0 2px rgba(217,174,115,.25); }
.pill { position: absolute; z-index: 31; display: inline-flex; align-items: center; gap: 12px; padding: 14px 28px; border-radius: 40px;
  background: var(--color-accent, #d9ae73); color: #17130d; font-size: 30px; font-weight: 800; box-shadow: 0 16px 40px rgba(0,0,0,.5); }
.pill svg { width: 30px; height: 30px; }
.digits { position: absolute; left: 0; right: 0; top: 640px; text-align: center; font-size: 520px; font-weight: 800; letter-spacing: -20px;
  color: rgba(255,255,255,.035); line-height: 1; }
/* Telegram, тёмная тема: всё в CSS-пикселях экрана 390, масштаб K */
.tg { position: absolute; left: 0; top: 0; width: 390px; height: 831px; transform-origin: 0 0; background: #0f0f11; font-size: 15px; color: #f2f2f2; }
.tg .tg-head { position: absolute; left: 0; right: 0; top: 0; height: 56px; background: #1a1a1d; display: flex; align-items: center; gap: 10px; padding: 0 14px;
  border-bottom: 1px solid #000; }
.tg .tg-back { width: 12px; height: 12px; border-left: 2.5px solid #d9ae73; border-bottom: 2.5px solid #d9ae73; transform: rotate(45deg); margin-right: 4px; }
.tg .tg-ava { width: 38px; height: 38px; border-radius: 50%; background: #0b0b0c; border: 1px solid #2b2b2f; display: grid; place-items: center; }
.tg .tg-ava svg { width: 30px; height: 30px; }
.tg .tg-name { font-weight: 700; font-size: 16px; line-height: 1.2; }
.tg .tg-name small { display: block; font-weight: 500; font-size: 13px; color: #8b8b92; }
.tg .tg-body { position: absolute; left: 0; right: 0; top: 56px; bottom: 0; padding: 12px 10px;
  background: radial-gradient(260px 200px at 80% 20%, rgba(217,174,115,.06), transparent 70%), #0f0f11; }
.tg .day { margin: 4px auto 10px; width: max-content; padding: 3px 10px; border-radius: 12px; background: rgba(255,255,255,.08); font-size: 13px; color: #c9c9cf; }
.tg .msg { max-width: 300px; padding: 8px 11px 7px; border-radius: 16px 16px 16px 6px; background: #212124; line-height: 1.38; white-space: pre-line; margin-bottom: 4px; }
.tg .msg b { font-weight: 700; }
.tg .msg .tm { display: block; text-align: right; font-size: 11.5px; color: #85858c; margin-top: 2px; }
.tg .out { margin-left: auto; border-radius: 16px 16px 6px 16px; background: #5a4a2f; }
.tg .kb { display: flex; gap: 4px; max-width: 300px; margin-bottom: 10px; }
.tg .pkb div { background: #2c2c30 !important; }
.tg .kb div { flex: 1; text-align: center; padding: 8px 0; border-radius: 10px; background: rgba(255,255,255,.10); font-weight: 600; font-size: 14.5px; }
.tg .photo { width: 300px; border-radius: 16px 16px 16px 6px; overflow: hidden; margin-bottom: 4px; background: #212124; }
.tg .photo img { width: 100%; display: block; }
.tg .photo .cap { padding: 7px 11px 8px; line-height: 1.38; }
"""


def header(time: str, icon: str, sid: str) -> str:
    return (
        f'<div class="hdr" id="{sid}-hdr"><div class="brand">{POLE}<span>Barber<b>OS</b></span></div>'
        f'<div class="chip" id="{sid}-chip">{icon}<span>{time}</span></div></div>'
    )


def title(sid: str, l1: str, l2: str, sub: str = "") -> str:
    s = f'<span class="sub" id="{sid}-sub">{sub}</span>' if sub else ""
    return f'<div class="ttl"><span class="l" id="{sid}-l1">{l1}</span><span class="l l2" id="{sid}-l2">{l2}</span>{s}</div>'


def phone(sid: str, inner: str, time: str) -> str:
    return (
        f'<div class="phone" id="{sid}-phone"><div class="screen"><div class="island"></div>'
        f'<div class="sbar"><span>{time}</span>{STATUS_ICONS}</div><div class="view">{inner}</div></div></div>'
    )


def tg(sid: str, body: str) -> str:
    return (
        f'<div class="tg" id="{sid}-tg" style="transform: scale({K:.5f})"><div class="tg-head"><div class="tg-back"></div>'
        f'<div class="tg-ava">{POLE}</div><div class="tg-name">BarberOS<small>бот</small></div></div>'
        f'<div class="tg-body">{body}</div></div>'
    )


def screen_xy(x: float, y: float) -> tuple[float, float]:
    """Точка снимка Mini App (CSS 390×844) → координаты кадра."""
    return 274 + x * K, 610 + 14 + 74 - 18 + y * K


def tap(sid: str, n: int, x: float, y: float) -> str:
    return f'<div class="tap" id="{sid}-tap{n}" style="left:{x:.0f}px; top:{y:.0f}px"></div>'


def enter_js(sid: str, has_sub: bool = True, phone_: bool = True) -> str:
    """Общий вход: заголовок поднимается из размытия, телефон доворачивается из поворота."""
    js = (
        f'tl.fromTo("#{sid}-l1", {{y: 40, opacity: 0, filter: "blur(12px)"}}, {{y: 0, opacity: 1, filter: "blur(0px)", duration: .5, ease: "power3.out"}}, 0);\n'
        f'tl.fromTo("#{sid}-l2", {{y: 40, opacity: 0, filter: "blur(12px)"}}, {{y: 0, opacity: 1, filter: "blur(0px)", duration: .5, ease: "power3.out"}}, .08);\n'
    )
    if has_sub:
        js += f'tl.fromTo("#{sid}-sub", {{opacity: 0}}, {{opacity: 1, duration: .4}}, .2);\n'
    if phone_:
        js += (
            f'tl.fromTo("#{sid}-phone", {{rotationY: -28, x: 140, y: 30, opacity: 0, filter: "blur(10px)", transformPerspective: 1600}},'
            f' {{rotationY: 0, x: 0, y: 0, opacity: 1, filter: "blur(0px)", duration: .55, ease: "power3.out"}}, 0);\n'
        )
    return js


def exit_js(sid: str, at: float, phone_: bool = True) -> str:
    js = (
        f'tl.to(["#{sid}-l1", "#{sid}-l2", "#{sid}-sub"], {{y: -30, opacity: 0, filter: "blur(10px)", duration: .28, ease: "power2.in", stagger: .03}}, {at});\n'
    )
    if phone_:
        js += (
            f'tl.to("#{sid}-phone", {{rotationY: 30, transformPerspective: 1600, x: -160, opacity: 0, filter: "blur(12px)", duration: .32, ease: "power2.in"}}, {at});\n'
        )
    return js


def tap_js(sid: str, n: int, at: float) -> str:
    return (
        f'tl.fromTo("#{sid}-tap{n}", {{scale: .4, opacity: 0}}, {{scale: 1, opacity: 1, duration: .16, ease: "power2.out"}}, {at});\n'
        f'tl.to("#{sid}-tap{n}", {{scale: 1.6, opacity: 0, duration: .32, ease: "power2.out"}}, {at + .18});\n'
    )


def scene(sid: str, dur: float, body: str, js: str, extra_css: str = "") -> str:
    return f"""<template>
  <style>
    {COMMON}
    #root {{ position: absolute; inset: 0; perspective: 1800px; }}
    {extra_css}
  </style>
  <div id="root" data-composition-id="{sid}" data-width="{W}" data-height="{H}" data-start="0" data-duration="{dur}" data-layout-allow-overflow data-layout-allow-overlap>
    <div class="sc" id="{sid}-sc">
{body}
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}
    window.__timelines["{sid}"] = tl;
  </script>
</template>
"""


def img(src: str, cls: str = "shot", sid: str = "", style: str = "") -> str:
    i = f' id="{sid}"' if sid else ""
    return f'<img class="{cls}"{i} src="assets/screens/{src}" style="{style}" alt="">'


CLOCKS = ["14:20", "14:31", "14:52", "15:07", "15:40", "16:12"]
# --- 1. hook -------------------------------------------------------------------------------------------
NOTES = [
    ("Азиз", "Ака, сегодня есть окно?", "14:20"),
    ("Сардор", "Сколько стоит стрижка с бородой?", "14:31"),
    ("Тимур", "На завтра в 18:00 можно?", "14:52"),
    ("Бобур", "Вы до скольки работаете?", "15:07"),
]
hook_css = """
.lock { position: absolute; inset: 0; background: radial-gradient(420px 520px at 30% 70%, rgba(217,174,115,.35), transparent 70%),
  radial-gradient(360px 420px at 85% 25%, rgba(140,100,60,.35), transparent 70%), #0e0c0a; }
.lock .ck { position: absolute; left: 0; right: 0; opacity: 0; }
#hook-ck0 { opacity: 1; }
.lock .clk { position: absolute; left: 0; right: 0; top: 150px; text-align: center; font-size: 150px; font-weight: 700; letter-spacing: -4px; color: #fff; font-variant-numeric: tabular-nums; }
.lock .dt { position: absolute; left: 0; right: 0; top: 116px; text-align: center; font-size: 28px; font-weight: 600; color: rgba(255,255,255,.8); }
.note { position: absolute; left: 110px; width: 860px; height: 118px; border-radius: 34px; background: rgba(38,36,34,.92); z-index: 10;
  display: flex; align-items: center; gap: 22px; padding: 0 28px; box-shadow: 0 24px 60px rgba(0,0,0,.55); border: 1.5px solid rgba(255,255,255,.07); }
.note .av { width: 68px; height: 68px; border-radius: 50%; display: grid; place-items: center; font-weight: 800; font-size: 32px; color: #17130d; background: #d9ae73; flex: none; }
.note .tx { flex: 1; min-width: 0; }
.note .nm { font-size: 29px; font-weight: 800; }
.note .ms { font-size: 27px; font-weight: 500; color: #cfc8bc; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.note .tm2 { font-size: 24px; color: #a39d92; align-self: flex-start; margin-top: 26px; }
.badge { position: absolute; left: 912px; top: 1012px; z-index: 40; min-width: 96px; height: 70px; padding: 0 20px; border-radius: 35px;
  background: #e5484d; color: #fff; font-size: 36px; font-weight: 800; display: grid; place-items: center; box-shadow: 0 10px 30px rgba(229,72,77,.5); }
.burst { position: absolute; left: 540px; top: 1100px; width: 0; height: 0; z-index: 5; }
.burst i { position: absolute; left: 0; top: -2px; width: 900px; height: 4px; transform-origin: 0 50%;
  background: linear-gradient(90deg, transparent, rgba(217,174,115,.65) 40%, transparent); }
"""
notes_html = ""
for i, (nm, ms, tm) in enumerate(NOTES):
    notes_html += (
        f'<div class="note" id="hook-n{i}" style="top:{1040 + i * 134}px; z-index:{20 - i}"><div class="av">{nm[0]}</div>'
        f'<div class="tx"><div class="nm">{nm}</div><div class="ms">{ms}</div></div><div class="tm2">{tm}</div></div>\n'
    )
rays = "".join(f'<i style="transform: rotate({a}deg)"></i>' for a in range(0, 360, 15))
hook_body = (
    title("hook", "Клиенты пишут,", "а вы стрижёте?")
    + f'<div class="burst" id="hook-burst">{rays}</div>'
    + phone(
        "hook",
        '<div class="lock"><div class="dt">Понедельник, 14 декабря</div><div class="clk">' + "".join(f'<span class="ck" id="hook-ck{j}">{t}</span>' for j, t in enumerate(CLOCKS)) + '</div></div>',
        "",
    )
    + notes_html
    + '<div class="badge" id="hook-badge">+27</div>'
)
hook_js = ""
for i in range(len(NOTES)):
    at = 0.3 + i * 0.42
    hook_js += f'tl.fromTo("#hook-n{i}", {{y: -60, scale: .9, opacity: 0}}, {{y: 0, scale: 1, opacity: 1, duration: .38, ease: "back.out(1.6)"}}, {at});\n'
# время на экране блокировки бежит вперёд: клиенты пишут весь день
for j in range(1, len(CLOCKS)):
    hook_js += f'tl.set("#hook-ck{j - 1}", {{opacity: 0}}, {0.3 + j * 0.42:.2f});\n'
    hook_js += f'tl.set("#hook-ck{j}", {{opacity: 1}}, {0.3 + j * 0.42:.2f});\n'
hook_js += (
    'tl.to(["#hook-n0", "#hook-n1", "#hook-n2", "#hook-n3"], {y: (i) => -i * 134 + i * 18, scale: (i) => 1 - i * .05, duration: .4, ease: "power3.inOut"}, 2.3);\n'
    'tl.to(["#hook-n1 .tx", "#hook-n2 .tx", "#hook-n3 .tx", "#hook-n1 .av", "#hook-n2 .av", "#hook-n3 .av", "#hook-n1 .tm2", "#hook-n2 .tm2", "#hook-n3 .tm2"], {opacity: 0, duration: .2}, 2.3);\n'
    'tl.fromTo("#hook-badge", {scale: 0, opacity: 0}, {scale: 1, opacity: 1, duration: .3, ease: "back.out(2.4)"}, 2.55);\n'
    'tl.fromTo("#hook-burst", {scale: .2, opacity: 0}, {scale: 1.4, opacity: 1, duration: .5, ease: "power2.out"}, 3.0);\n'
    'tl.to(["#hook-phone", "#hook-n0", "#hook-n1", "#hook-n2", "#hook-n3", "#hook-badge"], {scale: 1.25, opacity: 0, filter: "blur(16px)", duration: .45, ease: "power2.in"}, 3.1);\n'
    'tl.to(["#hook-l1", "#hook-l2"], {opacity: 0, filter: "blur(12px)", duration: .35, ease: "power2.in"}, 3.15);\n'
    'tl.to("#hook-burst", {opacity: 0, duration: .18}, 3.38);\n'
)

# --- 2. logo -------------------------------------------------------------------------------------------
logo_css = """
.mark { position: absolute; left: 380px; top: 640px; width: 320px; height: 320px; border-radius: 76px; background: #0b0b0c;
  border: 3px solid rgba(217,174,115,.45); box-shadow: 0 0 140px rgba(217,174,115,.35); display: grid; place-items: center; }
.mark svg { width: 250px; height: 250px; }
.word { position: absolute; left: 0; right: 0; top: 1020px; text-align: center; font-size: 128px; font-weight: 800; letter-spacing: -4px; }
.word b { color: #d9ae73; font-weight: 800; }
.ring { position: absolute; left: 540px; top: 800px; width: 400px; height: 400px; margin: -200px 0 0 -200px; border-radius: 50%; border: 3px solid rgba(217,174,115,.5); }
"""
logo_body = (
    '<div class="ring" id="logo-ring"></div>'
    f'<div class="mark" id="logo-mark">{POLE}</div><div class="word" id="logo-word">Barber<b>OS</b></div>'
)
logo_js = (
    'tl.fromTo("#logo-mark", {scale: .3, opacity: 0, rotation: -12}, {scale: 1, opacity: 1, rotation: 0, duration: .45, ease: "back.out(1.8)"}, 0);\n'
    'tl.fromTo("#logo-ring", {scale: .6, opacity: .9}, {scale: 2.2, opacity: 0, duration: .8, ease: "power2.out"}, .15);\n'
    'tl.fromTo("#logo-word", {y: 40, opacity: 0, filter: "blur(10px)"}, {y: 0, opacity: 1, filter: "blur(0px)", duration: .4, ease: "power3.out"}, .2);\n'
    'tl.to(["#logo-mark", "#logo-word"], {scale: .85, opacity: 0, filter: "blur(10px)", duration: .28, ease: "power2.in"}, .8);\n'
)

# --- 3. book -------------------------------------------------------------------------------------------
x1, y1 = screen_xy(195, 802)
x2, y2 = screen_xy(195, 130)
x3, y3 = screen_xy(332, 305)
book_body = (
    header("23:41", MOON, "book")
    + title("book", "Клиент записывается", "сам — даже ночью", "Без звонков и переписки · в Telegram")
    + '<div class="digits" id="book-digits" data-layout-ignore>23:41</div>'
    + phone(
        "book",
        img("p_client_page.png", sid="book-s1")
        + img("p_services.png", sid="book-s2")
        + img("p_time0.png", sid="book-s3")
        + img("p_client_time.png", sid="book-s4"),
        "23:41",
    )
    + tap("book", 1, x1, y1)
    + tap("book", 2, x2, y2)
    + tap("book", 3, x3, y3)
    + tap("book", 4, x1, y1)
    + '<img class="pop" id="book-card" src="assets/screens/booking-card.png" style="left:80px; top:1010px; width:920px" alt="">'
    + f'<div class="pill" id="book-pill" style="left:80px; top:930px">{PLANE}<span>Бот прислал: «Вы записаны»</span></div>'
)
book_js = (
    enter_js("book")
    + 'tl.fromTo("#book-hdr", {opacity: 0, y: -20}, {opacity: 1, y: 0, duration: .4}, 0);\n'
    + 'tl.set(["#book-s2", "#book-s3", "#book-s4"], {xPercent: 100}, 0);\n'
    + tap_js("book", 1, 0.85)
    + 'tl.to("#book-s2", {xPercent: 0, duration: .32, ease: "power3.out"}, 1.12);\n'
    + tap_js("book", 2, 1.7)
    + 'tl.to("#book-s3", {xPercent: 0, duration: .32, ease: "power3.out"}, 1.98);\n'
    + tap_js("book", 3, 2.55)
    + 'tl.set("#book-s4", {xPercent: 0, opacity: 0}, 2.6);\n'
    + 'tl.to("#book-s4", {opacity: 1, duration: .12}, 2.62);\n'
    + tap_js("book", 4, 3.0)
    + 'tl.fromTo("#book-card", {y: 120, scale: .6, opacity: 0, filter: "blur(10px)"}, {y: 0, scale: 1, opacity: 1, filter: "blur(0px)", duration: .5, ease: "back.out(1.3)"}, 3.3);\n'
    + 'tl.fromTo("#book-pill", {scale: 0, opacity: 0}, {scale: 1, opacity: 1, duration: .3, ease: "back.out(2)"}, 3.6);\n'
    + 'tl.to(["#book-card", "#book-pill"], {y: -40, opacity: 0, filter: "blur(10px)", duration: .25, ease: "power2.in"}, 4.52);\n'
    + exit_js("book", 4.5)
)

# --- 4. remind -----------------------------------------------------------------------------------------
REMIND = (
    "Завтра ждём вас\n<b>Ср, 23 декабря · 15:30–16:30</b>\nСтрижка · мастер <b>AzimDev</b>\nТашкент, Чиланзар, 9-й квартал\n\n"
    "Получится прийти?"
)
remind_msg = f'<div class="msg" id="RID-m">{REMIND}<span class="tm">15:30</span></div><div class="kb" id="RID-kb"><div id="RID-yes">Приду</div><div>Не смогу</div></div>'
remind_chat = (
    '<div class="day">21 декабря</div>'
    '<div class="photo"><img src="assets/screens/booking-card.png" alt=""><div class="cap"><b>Вы записаны</b>\n'
    '<span style="color:#c9c9cf">Ср, 23 декабря · 15:30–16:30</span><span class="tm">23:41</span></div></div>'
    '<div class="day">22 декабря</div>'
    + remind_msg.replace("RID", "remind-c")
    + '<div class="msg" id="remind-reply">Спасибо! Мастер знает, что вы придёте. Ждём вас.<span class="tm">15:31</span></div>'
)
remind_body = (
    header("15:30", SUN, "remind")
    + title("remind", "Бот напоминает", "о визите сам", "И спрашивает: «Получится прийти?»")
    + '<div class="digits" data-layout-ignore>15:30</div>'
    + phone("remind", tg("remind", remind_chat), "15:30")
    + f'<div class="pop" id="remind-pop" style="left:90px; top:1000px; width:900px; padding:0; background:transparent; box-shadow:none">'
    f'<div class="tg" style="position:relative; width:390px; height:auto; transform:scale({900 / 390:.4f}); background:transparent">'
    + remind_msg.replace("RID", "remind-p").replace('class="msg"', 'class="msg" style="max-width:390px; box-shadow:0 20px 50px rgba(0,0,0,.6)"').replace('class="kb"', 'class="kb pkb" style="max-width:390px"')
    + "</div></div>"
    + tap("remind", 1, 0, 0)
    + f'<div class="pill" id="remind-pill" style="left:80px; top:1640px">{SUN}<span>Барбер сразу видит ответ</span></div>'
)
remind_css = "#remind-reply, #remind-c-m, #remind-c-kb { }"
# координаты кнопки «Приду» во всплывающей карточке: ширина 900, кнопки — 2 колонки
tap_x, tap_y = 312, 1418
remind_js = (
    enter_js("remind")
    + 'tl.fromTo(["#remind-c-m", "#remind-c-kb"], {y: 40, opacity: 0}, {y: 0, opacity: 1, duration: .35, ease: "power3.out", stagger: .06}, .45);\n'
    + 'tl.set("#remind-reply", {opacity: 0}, 0);\n'
    + 'tl.fromTo("#remind-pop", {y: 140, scale: .55, opacity: 0, filter: "blur(10px)"}, {y: 0, scale: 1, opacity: 1, filter: "blur(0px)", duration: .5, ease: "back.out(1.3)"}, .95);\n'
    + f'tl.set("#remind-tap1", {{left: {tap_x:.0f}, top: {tap_y:.0f}}}, 0);\n'
    + tap_js("remind", 1, 2.0)
    + 'tl.to("#remind-p-yes", {backgroundColor: "rgba(217,174,115,.9)", color: "#17130d", duration: .12}, 2.08);\n'
    + 'tl.to("#remind-pop", {y: 80, scale: .7, opacity: 0, filter: "blur(10px)", duration: .32, ease: "power2.in"}, 2.45);\n'
    + 'tl.fromTo("#remind-reply", {y: 30, opacity: 0}, {y: 0, opacity: 1, duration: .3, ease: "power3.out"}, 2.75);\n'
    + 'tl.fromTo("#remind-pill", {scale: 0, opacity: 0}, {scale: 1, opacity: 1, duration: .3, ease: "back.out(2)"}, 2.95);\n'
    + 'tl.to("#remind-pill", {opacity: 0, duration: .2}, 3.65);\n'
    + exit_js("remind", 3.65)
)

# --- 5. calendar ---------------------------------------------------------------------------------------
BANNER = (
    '<div class="ban-ic">{pole}</div><div class="ban-tx"><div class="ban-top"><b>BarberOS</b><span>сейчас</span></div>'
    "<div><b>Новая запись</b></div><div>Тимур Ахмедов · Стрижка</div><div>Ср, 23 декабря · 15:30–16:30</div></div>"
).replace("{pole}", POLE)
cal_css = """
.ban { position: absolute; display: flex; gap: 16px; padding: 18px 20px; border-radius: 30px; background: rgba(40,38,36,.96);
  border: 1.5px solid rgba(255,255,255,.08); box-shadow: 0 24px 60px rgba(0,0,0,.6); font-size: 24px; line-height: 1.35; color: #e9e3d8; }
.ban-ic { width: 62px; height: 62px; border-radius: 16px; background: #0b0b0c; display: grid; place-items: center; flex: none; border: 1px solid #2b2b2f; }
.ban-ic svg { width: 50px; height: 50px; }
.ban-tx { flex: 1; }
.ban-top { display: flex; justify-content: space-between; color: #a39d92; font-size: 21px; margin-bottom: 2px; }
.ban-top b { color: #e9e3d8; }
"""
cal_body = (
    header("09:00", SUN, "calendar")
    + title("calendar", "Новая запись —", "сразу в календаре", "Уведомление барберу в Telegram")
    + '<div class="digits" data-layout-ignore>09:00</div>'
    + phone(
        "calendar",
        img("p_calendar.png")
        + f'<div class="ban" id="calendar-ban" style="left:14px; right:14px; top:10px">{BANNER}</div>',
        "09:00",
    )
    + f'<div class="ban pop" id="calendar-pop" style="left:70px; width:940px; top:1060px; transform-origin: 50% 0; font-size:34px; padding:28px 30px; border-radius:40px">'
    + BANNER.replace('class="ban-ic"', 'class="ban-ic" style="width:88px; height:88px; border-radius:22px"')
    + "</div>"
)
cal_js = (
    enter_js("calendar")
    + 'tl.fromTo("#calendar-ban", {y: -160, opacity: 0}, {y: 0, opacity: 1, duration: .45, ease: "back.out(1.4)"}, .6);\n'
    + 'tl.fromTo("#calendar-pop", {y: -240, scale: .6, opacity: 0, filter: "blur(10px)"}, {y: 0, scale: 1, opacity: 1, filter: "blur(0px)", duration: .5, ease: "back.out(1.3)"}, 1.05);\n'
    + 'tl.to("#calendar-pop", {y: -60, opacity: 0, filter: "blur(10px)", duration: .3, ease: "power2.in"}, 2.75);\n'
    + 'tl.to("#calendar-ban", {y: -140, opacity: 0, duration: .3, ease: "power2.in"}, 2.85);\n'
    + exit_js("calendar", 3.15)
)

# --- 6. rating -----------------------------------------------------------------------------------------
RATE = "Как прошёл визит к мастеру <b>AzimDev</b>?\nСтрижка · Ср, 23 декабря · 15:30–16:30\n\nОцените одним касанием:"
rate_msg = (
    f'<div class="msg" id="RID-m">{RATE}<span class="tm">17:40</span></div><div class="kb" id="RID-kb">'
    + "".join(f'<div id="RID-s{n}">{n} ★</div>' for n in range(1, 6))
    + "</div>"
)
rate_chat = (
    '<div class="day">23 декабря</div>'
    + rate_msg.replace("RID", "rating-c")
    + '<div class="msg" id="rating-reply">Спасибо за оценку! <span style="color:#d9ae73">★★★★★</span>\n\nХотите добавить пару слов? Просто напишите их сообщением.<span class="tm">17:41</span></div>'
)
rating_body = (
    header("17:40", SUN, "rating")
    + title("rating", "Оценка после визита", "и рейтинг на странице", "Клиенты видят 4,8 ★ ещё до записи")
    + '<div class="digits" data-layout-ignore>17:40</div>'
    + phone("rating", tg("rating", rate_chat), "17:40")
    + f'<div class="pop" id="rating-pop" style="left:90px; top:1040px; width:900px; background:transparent; box-shadow:none">'
    f'<div class="tg" style="position:relative; width:390px; height:auto; transform:scale({900 / 390:.4f}); transform-origin:0 0; background:transparent">'
    + rate_msg.replace("RID", "rating-p").replace('class="msg"', 'class="msg" style="max-width:390px; box-shadow:0 20px 50px rgba(0,0,0,.6)"').replace('class="kb"', 'class="kb pkb" style="max-width:390px"')
    + "</div></div>"
    + tap("rating", 1, 0, 0)
    + '<div class="pill" id="rating-pill" style="left:80px; top:1640px"><span>4,8 ★★★★★ · 69 оценок</span></div>'
)
star_x, star_y = 900, 1362
rating_js = (
    enter_js("rating")
    + 'tl.set("#rating-reply", {opacity: 0}, 0);\n'
    + 'tl.fromTo(["#rating-c-m", "#rating-c-kb"], {y: 40, opacity: 0}, {y: 0, opacity: 1, duration: .35, ease: "power3.out", stagger: .06}, .45);\n'
    + 'tl.fromTo("#rating-pop", {y: 140, scale: .55, opacity: 0, filter: "blur(10px)"}, {y: 0, scale: 1, opacity: 1, filter: "blur(0px)", duration: .5, ease: "back.out(1.3)"}, .9);\n'
    + f'tl.set("#rating-tap1", {{left: {star_x:.0f}, top: {star_y:.0f}}}, 0);\n'
    + tap_js("rating", 1, 1.8)
    + 'tl.to("#rating-p-s5", {backgroundColor: "rgba(217,174,115,.9)", color: "#17130d", duration: .12}, 1.88);\n'
    + 'tl.to("#rating-pop", {y: 80, scale: .7, opacity: 0, filter: "blur(10px)", duration: .32, ease: "power2.in"}, 2.25);\n'
    + 'tl.fromTo("#rating-reply", {y: 30, opacity: 0}, {y: 0, opacity: 1, duration: .3, ease: "power3.out"}, 2.5);\n'
    + 'tl.fromTo("#rating-pill", {scale: 0, opacity: 0}, {scale: 1, opacity: 1, duration: .3, ease: "back.out(2)"}, 2.75);\n'
    + 'tl.to("#rating-pill", {opacity: 0, duration: .2}, 3.35);\n'
    + exit_js("rating", 3.35)
)

# --- 7. money ------------------------------------------------------------------------------------------
money_css = """
.mcard { position: absolute; left: 90px; width: 900px; top: 1020px; padding: 40px 46px; border-radius: 40px; background: #161618;
  border: 2px solid rgba(217,174,115,.3); box-shadow: 0 50px 110px rgba(0,0,0,.75); }
.mcard .lb { font-size: 30px; color: #a39d92; font-weight: 600; }
.mcard .big { font-size: 96px; font-weight: 800; color: #d9ae73; letter-spacing: -2px; margin: 4px 0 18px; font-variant-numeric: tabular-nums; }
.mcard .row { display: flex; justify-content: space-between; font-size: 32px; padding: 14px 0; border-top: 1.5px solid rgba(255,255,255,.07); font-variant-numeric: tabular-nums; }
.mcard .row span:first-child { color: #a39d92; }
"""
money_body = (
    header("21:00", MOON, "money")
    + title("money", "Деньги под контролем", "доход и прибыль", "Средний чек, загрузка, повторные клиенты")
    + '<div class="digits" data-layout-ignore>21:00</div>'
    + phone("money", img("p_finance.png"), "21:00")
    + '<div class="mcard pop" id="money-card"><div class="lb">Прибыль за ноябрь</div><div class="big"><span id="money-num">8 690 000</span> сум</div>'
    '<div class="row"><span>Доход</span><span>13 890 000 сум</span></div><div class="row"><span>Расходы</span><span>− 5 200 000 сум</span></div>'
    '<div class="row"><span>Средний чек</span><span>119 741 сум</span></div></div>'
)
money_js = (
    enter_js("money")
    + 'tl.fromTo("#money-card", {y: 140, scale: .6, opacity: 0, filter: "blur(10px)"}, {y: 0, scale: 1, opacity: 1, filter: "blur(0px)", duration: .5, ease: "back.out(1.3)"}, .8);\n'
    + 'const money = {v: 0};\n'
    + 'tl.fromTo(money, {v: 0}, {v: 8690000, duration: 1.1, ease: "power2.out", onUpdate: () => {'
    + ' document.querySelector("#money-num").textContent = Math.round(money.v / 10000) * 10000 === 0 ? "0" : (Math.round(money.v / 10000) * 10000).toLocaleString("ru-RU").replace(/\\u00a0/g, " "); }}, 1.0);\n'
    + 'tl.to("#money-card", {y: -40, opacity: 0, filter: "blur(10px)", duration: .3, ease: "power2.in"}, 3.25);\n'
    + exit_js("money", 3.25)
)

# --- 8. wheel ------------------------------------------------------------------------------------------
ITEMS = ["Онлайн-запись 24/7", "Напоминания за 24 и 2 часа", "Без приложений — всё в Telegram", "Русский и узбекский", "Календарь, клиенты, финансы"]
wheel_css = """
.wl { position: absolute; left: 90px; right: 90px; top: 960px; height: 0; }
.wi { position: absolute; left: 0; right: 0; height: 120px; margin-top: -60px; display: flex; align-items: center; gap: 24px; padding: 0 40px;
  font-size: 44px; font-weight: 700; color: #f4efe6; }
.wi i { width: 18px; height: 18px; border-radius: 50%; background: #d9ae73; flex: none; }
.wbox { position: absolute; left: 70px; right: 70px; top: 890px; height: 140px; border-radius: 34px; border: 3px solid rgba(217,174,115,.75);
  background: rgba(217,174,115,.10); box-shadow: 0 0 60px rgba(217,174,115,.18); }
"""
wheel_body = (
    header("24/7", LOOP, "wheel")
    + title("wheel", "А вы просто", "делаете своё дело")
    + '<div class="wbox" id="wheel-box"></div><div class="wl" id="wheel-list">'
    + "".join(f'<div class="wi" id="wheel-i{n}"><i></i>{t}</div>' for n, t in enumerate(ITEMS))
    + "</div>"
)
STEP = 150
wheel_js = enter_js("wheel", has_sub=False, phone_=False) + 'tl.fromTo("#wheel-box", {scaleX: .8, opacity: 0}, {scaleX: 1, opacity: 1, duration: .4, ease: "power3.out"}, .25);\n'
# колесо: элемент k в позиции (k - шаг) * STEP; дальние — тусклее, размыты и повёрнуты
for n in range(len(ITEMS)):
    for s in range(len(ITEMS)):
        off = n - s
        y = off * STEP
        state = f'{{y: {y}, opacity: {max(0, 1 - abs(off) * 0.55):.2f}, rotationX: {-off * 28}, transformPerspective: 900, filter: "blur({abs(off) * 3}px)", scale: {1 - abs(off) * .08:.2f}}}'
        if s == 0:
            wheel_js += f'tl.set("#wheel-i{n}", {state}, 0);\n'
            wheel_js += f'tl.fromTo("#wheel-i{n}", {{opacity: 0}}, {{opacity: {max(0, 1 - abs(off) * 0.55):.2f}, duration: .3}}, .3);\n'
        else:
            wheel_js += f'tl.to("#wheel-i{n}", {{...{state}, duration: .38, ease: "power3.inOut"}}, {0.55 + s * 0.6:.2f});\n'
wheel_js += exit_js("wheel", 3.1, phone_=False) + 'tl.to(["#wheel-list", "#wheel-box"], {opacity: 0, filter: "blur(10px)", duration: .28}, 3.1);\n'

# --- 9. end --------------------------------------------------------------------------------------------
end_css = """
.emark { position: absolute; left: 400px; top: 560px; width: 280px; height: 280px; border-radius: 66px; background: #0b0b0c;
  border: 3px solid rgba(217,174,115,.5); box-shadow: 0 0 160px rgba(217,174,115,.35); display: grid; place-items: center; z-index: 3; }
.emark svg { width: 220px; height: 220px; }
.ering { position: absolute; left: 540px; top: 700px; width: 420px; height: 420px; margin: -210px 0 0 -210px; border-radius: 50%; border: 3px solid rgba(217,174,115,.45); }
.eword { position: absolute; left: 0; right: 0; top: 900px; text-align: center; font-size: 132px; font-weight: 800; letter-spacing: -4px; }
.eword b { color: #d9ae73; font-weight: 800; }
.etag { position: absolute; left: 0; right: 0; top: 1060px; text-align: center; font-size: 36px; color: #a39d92; font-weight: 600; }
.ebtn { position: absolute; left: 140px; right: 140px; height: 120px; border-radius: 60px; display: flex; align-items: center; justify-content: center; gap: 18px;
  font-size: 44px; font-weight: 800; }
.ebtn svg { width: 46px; height: 46px; }
.e1 { top: 1180px; background: #d9ae73; color: #17130d; box-shadow: 0 0 70px rgba(217,174,115,.35); }
.e2 { top: 1330px; background: rgba(255,255,255,.06); border: 3px solid rgba(217,174,115,.55); color: #f4efe6; }
.enote { position: absolute; left: 0; right: 0; top: 1480px; text-align: center; font-size: 30px; color: #a39d92; }
"""
end_body = (
    '<div class="ering" id="end-r1"></div><div class="ering" id="end-r2"></div>'
    f'<div class="emark" id="end-mark">{POLE}</div><div class="eword" id="end-word">Barber<b>OS</b></div>'
    '<div class="etag" id="end-tag">Онлайн-запись к барберу в Telegram</div>'
    f'<div class="ebtn e1" id="end-b1">{GIFT}<span>14 дней бесплатно</span></div>'
    f'<div class="ebtn e2" id="end-b2">{PLANE}<span>@Az1zov1ch_A</span></div>'
    '<div class="enote" id="end-note">Напишите — подключим</div>'
)
end_js = (
    'tl.fromTo("#end-mark", {scale: .3, opacity: 0}, {scale: 1, opacity: 1, duration: .5, ease: "back.out(1.7)"}, 0);\n'
    'tl.fromTo("#end-r1", {scale: .6, opacity: .9}, {scale: 2.4, opacity: 0, duration: 1.4, ease: "power2.out"}, .2);\n'
    'tl.fromTo("#end-r2", {scale: .6, opacity: .9}, {scale: 2.4, opacity: 0, duration: 1.4, ease: "power2.out"}, .9);\n'
    'tl.fromTo("#end-word", {y: 40, opacity: 0, filter: "blur(10px)"}, {y: 0, opacity: 1, filter: "blur(0px)", duration: .45, ease: "power3.out"}, .3);\n'
    'tl.fromTo("#end-tag", {opacity: 0}, {opacity: 1, duration: .4}, .55);\n'
    'tl.fromTo("#end-b1", {y: 50, scale: .9, opacity: 0}, {y: 0, scale: 1, opacity: 1, duration: .45, ease: "back.out(1.6)"}, .85);\n'
    'tl.fromTo("#end-b2", {y: 50, scale: .9, opacity: 0}, {y: 0, scale: 1, opacity: 1, duration: .45, ease: "back.out(1.6)"}, 1.05);\n'
    'tl.fromTo("#end-note", {opacity: 0}, {opacity: 1, duration: .4}, 1.35);\n'
    'tl.to("#end-b1", {scale: 1.05, duration: .3, ease: "power2.out"}, 2.3);\n'
    'tl.to("#end-b1", {scale: 1, duration: .3, ease: "power2.in"}, 2.6);\n'
)

BUILD = {
    "hook": (hook_body, hook_js, hook_css),
    "logo": (logo_body, logo_js, logo_css),
    "book": (book_body, book_js, ""),
    "remind": (remind_body, remind_js, remind_css),
    "calendar": (cal_body, cal_js, cal_css),
    "rating": (rating_body, rating_js, ""),
    "money": (money_body, money_js, money_css),
    "wheel": (wheel_body, wheel_js, wheel_css),
    "end": (end_body, end_js, end_css),
}

for sid, start, dur in SCENES:
    body, js, css = BUILD[sid]
    (P / "compositions" / f"{sid}.html").write_text(scene(sid, dur, body, js, css), encoding="utf-8")

hosts = "\n".join(
    f'      <div id="{sid}" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" data-start="{start}" '
    f'data-duration="{dur}" data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>'
    for sid, start, dur in SCENES
)
dots = "".join(
    f'<i style="left:{(i * 397) % 1080}px; top:{(i * 263) % 1920}px; opacity:{0.15 + (i % 5) * 0.07:.2f}; width:{2 + i % 3}px; height:{2 + i % 3}px"></i>'
    for i in range(70)
)
index = f"""<!doctype html>
<html lang="ru" data-resolution="portrait" data-composition-variables='[
  {{"id":"color-ground","type":"color","label":"Фон","default":"#0b0b0c"}},
  {{"id":"color-ink","type":"color","label":"Текст","default":"#f4efe6"}},
  {{"id":"color-accent","type":"color","label":"Акцент","default":"#d9ae73"}}
]'>
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      {FONT_FACE}
      :root {{ --color-ground: #0b0b0c; --color-ink: #f4efe6; --color-accent: #d9ae73; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: var(--color-ground); }}
      #root {{ position: relative; width: 100%; height: 100%; font-family: 'Manrope', sans-serif; }}
      #bg {{ position: absolute; inset: 0; z-index: 0;
        background: radial-gradient(900px 760px at 50% 62%, rgba(217,174,115,.22), transparent 70%),
                    radial-gradient(700px 420px at 50% 0%, rgba(217,174,115,.12), transparent 70%), var(--color-ground); }}
      #bg-dots {{ position: absolute; inset: 0; }}
      #bg-dots i {{ position: absolute; border-radius: 50%; background: #e8d2ae; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
      <div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0"><div id="bg-dots">{dots}</div></div>
{hosts}
      <audio id="music" src="assets/audio/music.wav" data-start="0" data-duration="{TOTAL}" data-track-index="2" data-volume="0.8"></audio>
      <audio id="sfx" src="assets/audio/sfx.wav" data-start="0" data-duration="{TOTAL}" data-track-index="3" data-volume="0.9"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#bg-dots", {{ y: 0 }}, {{ y: -120, duration: {TOTAL}, ease: "none" }}, 0);
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
(P / "index.html").write_text(index, encoding="utf-8")
print("ok", len(SCENES), "scenes")
