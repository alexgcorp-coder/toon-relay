#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Draws the paintings of the demo in code, so that you can try Toon Relay before you make your own.
In a real film they come from a picture tool: one painting for every scene, and edits of it that change only the mouth, the eyes or an arm."""
import math
import random
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from editor.draw import Chrome  # noqa: E402

INK = 'stroke="#1d1536" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"'


def layer(depth, art, soft=0):
    """Everything in one layer is equally far away: 0 is the sky, 1 is right in front of us."""
    blur = f' style="filter:blur({soft}px)"' if soft else ""
    return f'<g class="z" data-z="{depth}"><g{blur}>{art}</g></g>'


def at(x, y, size, art, turn=0):
    return f'<g transform="translate({x} {y}) rotate({turn}) scale({size})">{art}</g>'


def sky(moon):
    dice = random.Random(3)
    stars = "".join(f'<circle cx="{dice.uniform(0, 1080):.0f}" cy="{dice.uniform(0, 1100):.0f}" r="{dice.uniform(1.2, 4):.1f}" fill="#fff" opacity="{dice.uniform(.3, .95):.2f}"/>'
                    for _ in range(90))
    x, y, r = moon
    return (f'<rect width="1080" height="1920" fill="url(#night)"/>{stars}<circle cx="{x}" cy="{y}" r="{r * 3}" fill="url(#halo)"/>'
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff3d0"/><g fill="#eedcae"><circle cx="{x - r * .35}" cy="{y - r * .2}" r="{r * .2}"/>'
            f'<circle cx="{x + r * .3}" cy="{y + r * .32}" r="{r * .27}"/><circle cx="{x + r * .32}" cy="{y - r * .42}" r="{r * .11}"/></g>')


def hills(y, colour, seed):
    dice = random.Random(seed)
    tops = [(x, y + dice.uniform(-60, 60)) for x in range(-100, 1300, 200)]
    path = f"M-100,1920 L{tops[0][0]},{tops[0][1]:.0f} " + " ".join(f"S{b[0] - 100},{b[1]:.0f} {b[0]},{b[1]:.0f}" for b in tops[1:])
    return f'<path d="{path} L1300,1920Z" fill="{colour}"/>'


def pine(x, y, size, colour):
    rows = "".join(f'<path d="M0,{-620 + i * 130} C{-60 - i * 26},{-520 + i * 130} {-100 - i * 34},{-450 + i * 130} {-130 - i * 38},{-400 + i * 130} '
                   f'Q0,{-350 + i * 130} {130 + i * 38},{-400 + i * 130} C{100 + i * 34},{-450 + i * 130} {60 + i * 26},{-520 + i * 130} 0,{-620 + i * 130}Z"/>' for i in range(4))
    return at(x, y, size, f'<g fill="{colour}"><rect x="-22" y="-60" width="44" height="90"/>{rows}</g>')


def grass(y, colour, seed, tall=70):
    dice = random.Random(seed)
    blades = "".join(f"L{x},{y - dice.uniform(.3, 1) * tall:.0f} L{x + 11},{y:.0f} " for x in range(-20, 1100, 22))
    return f'<path d="M-20,1920 L-20,{y} {blades} L1100,1920Z" fill="{colour}"/>'


def branch(y):
    bark = "".join(f'<path d="M{x},{y + 14 + k} q60,{-10 + k / 3} 130,2" fill="none" stroke="#3b2433" stroke-width="5" stroke-linecap="round" opacity=".7"/>'
                   for x, k in ((60, 4), (240, 26), (420, 8), (600, 24), (760, 12)))
    leaves = "".join(at(x, y + dy, 1, '<path d="M0,0 Q34,-46 92,-26 Q66,26 0,0Z" fill="#3f7a5c" ' + INK + '/>', turn)
                     for x, dy, turn in ((842, 14, -36), (900, 24, 12), (800, 50, 58), (930, 34, -20)))
    return (f'<path d="M-40,{y - 50} C200,{y - 26} 520,{y - 30} 930,{y + 26} C700,{y + 50} 300,{y + 92} -40,{y + 116}Z" fill="#6a4650" {INK}/>{bark}{leaves}')


def eye(x, y, rx, ry, closed, iris=None):
    if closed:
        lid = f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#d99a5b" {INK}/>' if iris else ""
        return f'{lid}<path d="M{x - rx * .95},{y + ry * .05} Q{x},{y + ry * .85} {x + rx * .95},{y + ry * .05}" fill="none" {INK}/>'
    if iris:
        return (f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{iris}" {INK}/><circle cx="{x}" cy="{y}" r="{rx * .56}" fill="#1d1536"/>'
                f'<circle cx="{x - rx * .22}" cy="{y - ry * .26}" r="{rx * .17}" fill="#fff"/>')
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#1d1536"/><circle cx="{x - rx * .3}" cy="{y - ry * .4}" r="{rx * .32}" fill="#fff"/>'


def owl(talk, blink):
    drop = 1 if talk != "half" else .42  # how far the beak opens
    feathers = "".join(f'<path d="M{x},{y} q14,20 28,0" fill="none" stroke="#c98f57" stroke-width="6" stroke-linecap="round"/>'
                       for y, xs in ((62, (-62, -14, 34)), (100, (-84, -38, 10, 56)), (138, (-62, -14, 34)), (176, (-38, 10))) for x in xs)
    beak = (at(0, -62, 1, f'<path d="M-25,0 Q0,16 25,0 Q22,{56 * drop} 0,{70 * drop} Q-22,{56 * drop} -25,0Z" fill="#7d2233" {INK}/>'
                              f'<path d="M-13,{52 * drop} Q0,{40 * drop} 13,{52 * drop} Q8,{66 * drop} 0,{68 * drop} Q-8,{66 * drop} -13,{52 * drop}Z" fill="#e77f86"/>')
            + f'<path d="M0,-98 L-28,-62 Q0,-40 28,-62Z" fill="#f6a43c" {INK}/>' if talk else f'<path d="M0,-98 L-28,-64 Q0,-14 28,-64Z" fill="#f6a43c" {INK}/>')
    return (f'<path d="M-128,-168 L-158,-292 L-52,-232Z M128,-168 L158,-292 L52,-232Z" fill="#a8622f" {INK}/>'
            f'<path d="M-152,-70 C-176,120 -112,236 0,236 C112,236 176,120 152,-70 C142,-200 82,-246 0,-246 C-82,-246 -142,-200 -152,-70Z" fill="url(#owl)" {INK}/>'
            f'<path d="M-92,18 C-112,130 -70,214 0,214 C70,214 112,130 92,18Z" fill="#f4dfb9"/>{feathers}'
            f'<path d="M-150,-30 C-214,50 -196,170 -116,204 C-100,110 -112,30 -150,-30Z" fill="#8e4f28" {INK}/><path d="M150,-30 C214,50 196,170 116,204 C100,110 112,30 150,-30Z" fill="#8e4f28" {INK}/>'
            f'<path d="M-122,14 Q0,64 122,14 L118,-22 Q0,26 -118,-22Z" fill="#cf4040" {INK}/><path d="M52,34 L98,142 L46,150 L28,46Z" fill="#cf4040" {INK}/>'
            f'<circle cx="-64" cy="-112" r="80" fill="#f0c98f"/><circle cx="64" cy="-112" r="80" fill="#f0c98f"/>'
            f'{eye(-64, -112, 54, 54, blink, "#ffd75e")}{eye(64, -112, 54, 54, blink, "#ffd75e")}{beak}'
            f'<g fill="#f6a43c" {INK}><ellipse cx="-46" cy="236" rx="34" ry="18"/><ellipse cx="46" cy="236" rx="34" ry="18"/></g>')


def lantern(x, y):
    return at(x, y, 1, f'<circle cy="62" r="210" fill="url(#lamp)"/><path d="M-34,0 Q0,-74 34,0" fill="none" {INK}/><rect x="-44" y="0" width="88" height="20" rx="8" fill="#3e3a5c" {INK}/>'
              f'<rect x="-36" y="20" width="72" height="92" rx="10" fill="#ffe08a" {INK}/><path d="M0,38 Q26,72 0,98 Q-26,72 0,38Z" fill="#ff9a3d"/>'
              f'<rect x="-46" y="110" width="92" height="20" rx="8" fill="#3e3a5c" {INK}/>')


def hedgehog(talk, blink, wave):
    spikes = " ".join(f"{'M' if i == 0 else 'L'}{math.cos(a) * r:.0f},{math.sin(a) * r * 1.05 + 4:.0f}" for i in range(52)
                      for a, r in [(math.pi * (.80 + 1.40 * i / 51), 236 if i % 2 else 184)])
    lines = "".join(f'<path d="M{math.cos(a) * 168:.0f},{math.sin(a) * 176:.0f} L{math.cos(a) * 198:.0f},{math.sin(a) * 207:.0f}" stroke="#8a6450" stroke-width="7" stroke-linecap="round"/>'
                    for a in [math.pi * (.92 + 1.16 * i / 15) for i in range(16)])
    low = 60 if talk != "half" else 26  # how far the mouth opens
    mouth = (at(0, 36, 1, f'<path d="M-36,0 Q0,-8 36,0 Q32,{low - 2} 0,{low} Q-32,{low - 2} -36,0Z" fill="#7d2233" {INK}/>'
                          f'<path d="M-20,{low * .7} Q0,{low * .37} 20,{low * .7} Q12,{low * .93} 0,{low * .93} Q-12,{low * .93} -20,{low * .7}Z" fill="#e77f86"/>')
             if talk else f'<path d="M-32,42 Q-14,60 0,44 Q14,60 32,42" fill="none" {INK}/>')
    left = f'<path d="M-112,104 Q-150,140 -128,178" fill="none" stroke="#1d1536" stroke-width="46" stroke-linecap="round"/><path d="M-112,104 Q-150,140 -128,178" fill="none" stroke="#f3d6a8" stroke-width="32" stroke-linecap="round"/>'
    hand, bend = {"": ((178, 128), "Q168,112 178,128"), "lift": ((252, 44), "Q196,112 252,44"), "wave": ((268, -70), "Q204,84 268,-70")}[wave]
    right = "".join(f'<path d="M110,100 {bend}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>' for c, w in (("#1d1536", 46), ("#f3d6a8", 32)))
    return (f'<g fill="#c98b5d" {INK}><ellipse cx="-58" cy="246" rx="50" ry="22"/><ellipse cx="58" cy="246" rx="50" ry="22"/></g>'
            f'<path d="{spikes} Q150,250 0,250 Q-150,250 -190,146Z" fill="url(#quills)" {INK}/>{lines}'
            f'<path d="M-138,60 C-140,190 -80,244 0,244 C80,244 140,190 138,60Z" fill="#e6bd87" {INK}/>'
            f'<path d="M0,-104 C40,-160 150,-120 146,-10 C144,70 80,118 0,118 C-80,118 -144,70 -146,-10 C-150,-120 -40,-160 0,-104Z" fill="#f9e2bb" {INK}/>'
            f'<g fill="#ff9f8a" opacity=".55"><ellipse cx="-92" cy="26" rx="28" ry="18"/><ellipse cx="92" cy="26" rx="28" ry="18"/></g>'
            f'{eye(-52, -26, 19, 26, blink)}{eye(52, -26, 19, 26, blink)}<ellipse cx="0" cy="10" rx="24" ry="18" fill="#1d1536"/><ellipse cx="-7" cy="4" rx="7" ry="4" fill="#fff"/>{mouth}'
            f'{left}{lantern(hand[0], hand[1] + 62)}{right}')


def mushrooms(x, y, size):
    one = (f'<path d="M-16,0 Q-10,-50 -14,-70 L14,-70 Q10,-50 16,0Z" fill="#f4dfb9" {INK}/><path d="M-62,-66 Q0,-150 62,-66 Q0,-46 -62,-66Z" fill="#c8443c" {INK}/>'
           '<g fill="#fff3d0"><circle cx="-22" cy="-88" r="9"/><circle cx="14" cy="-102" r="8"/><circle cx="34" cy="-78" r="6"/></g>')
    return at(x, y, size, one) + at(x + 74 * size, y + 10 * size, size * .62, one)


def leaves(corners):
    leaf = '<path d="M0,0 C90,-120 260,-120 380,-20 C250,60 110,80 0,0Z M20,0 Q200,-40 360,-20" fill="#0e1230" stroke="#080a1e" stroke-width="6"/>'
    return "".join(at(x, y, s, leaf, turn) for x, y, s, turn in corners)


def scene(name, talk=False, blink=False, wave=""):
    if name == "branch":
        return (layer(0, sky((770, 330, 150))) + layer(.12, hills(1080, "#262a5e", 5)) + layer(.22, pine(120, 1230, .8, "#232757") + pine(930, 1210, .95, "#232757") + pine(620, 1190, .6, "#232757"))
                + layer(.34, hills(1240, "#1f2450", 8) + pine(330, 1370, 1.05, "#1b2048") + pine(1010, 1390, 1.25, "#1b2048"))
                + layer(.52, branch(796) + at(392, 552, .92, owl(talk, blink))) + layer(.70, grass(1290, "#27493f", 2, 60) + mushrooms(200, 1400, 1))
                + layer(.78, at(700, 1150, .86, hedgehog(talk, blink, wave))) + layer(.88, grass(1430, "#1c3a35", 4, 90)) + layer(1, leaves(((-60, 1900, 1.3, -38), (1160, 1920, 1.2, 210)))))
    if name == "owl":
        return (layer(0, sky((880, 330, 200))) + layer(.14, hills(1330, "#262a5e", 7), 2) + layer(.28, pine(90, 1640, 1.5, "#20244f") + pine(1010, 1660, 1.7, "#20244f"), 3)
                + layer(.62, at(0, 380, 1, branch(1040)) + at(520, 926, 2.02, owl(talk, blink))) + layer(1, leaves(((-80, 1880, 1.7, -30), (1200, 1900, 1.5, 206)))))
    return (layer(0, sky((200, 260, 110))) + layer(.14, hills(1100, "#262a5e", 9), 2) + layer(.30, pine(60, 1420, 1.35, "#20244f") + pine(900, 1380, 1.2, "#20244f"), 3)
            + layer(.46, grass(1420, "#27493f", 6, 90) + mushrooms(130, 1560, 1.5)) + layer(.66, at(490, 1080, 1.62, hedgehog(talk, blink, wave)))
            + layer(.86, grass(1640, "#1c3a35", 8, 130)) + layer(1, leaves(((-90, 1900, 1.6, -34), (1190, 1890, 1.5, 212)))))


PAGE = """<!doctype html><style>body{{margin:0;background:#141a3c}}svg{{display:block;width:100vw;height:100vh}}</style>
<svg viewBox="0 0 1080 1920"><defs>
<linearGradient id="night" x2="0" y2="1"><stop stop-color="#12163a"/><stop offset=".55" stop-color="#2d2f6b"/><stop offset="1" stop-color="#4c4684"/></linearGradient>
<radialGradient id="halo"><stop stop-color="#fff3d0" stop-opacity=".42"/><stop offset="1" stop-color="#fff3d0" stop-opacity="0"/></radialGradient>
<radialGradient id="lamp"><stop stop-color="#ffc65c" stop-opacity=".60"/><stop offset=".45" stop-color="#ffb040" stop-opacity=".20"/><stop offset="1" stop-color="#ffb040" stop-opacity="0"/></radialGradient>
<linearGradient id="owl" x2="0" y2="1"><stop stop-color="#c97d3f"/><stop offset="1" stop-color="#9a5a2c"/></linearGradient>
<radialGradient id="quills" cy=".6" r=".7"><stop stop-color="#7b5443"/><stop offset="1" stop-color="#4a2f2b"/></radialGradient>
<filter id="hand" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse"><feTurbulence type="fractalNoise" baseFrequency=".018" numOctaves="2" seed="4"/><feDisplacementMap in="SourceGraphic" scale="9" xChannelSelector="R" yChannelSelector="G"/></filter>
<filter id="paper" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse"><feTurbulence type="fractalNoise" baseFrequency=".012 .05" numOctaves="4" seed="9"/><feColorMatrix values="0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 .5  .9 .5 0 0 -.35"/></filter>
{flat}</defs><g filter="url(#hand)">{art}</g>{paper}</svg>"""


def page(art, depth=False):
    flat = ""
    if depth:  # the same drawing, every layer painted in the grey of its distance
        steps = sorted({part.split('"')[0] for part in art.split('data-z="')[1:]})
        flat = "".join(f'<filter id="z{i}" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse"><feFlood flood-color="rgb({v},{v},{v})"/><feComposite in2="SourceAlpha" operator="in"/></filter>'
                       for i, v in ((i, round(float(z) * 255)) for i, z in enumerate(steps)))
        for i, z in enumerate(steps):
            art = art.replace(f'class="z" data-z="{z}"', f'filter="url(#z{i})"')
    paper = "" if depth else '<rect width="1080" height="1920" filter="url(#paper)" style="mix-blend-mode:soft-light" opacity=".8"/>'
    return PAGE.format(flat=flat, art=art, paper=paper)


def main():
    out = HERE / "pictures"
    out.mkdir(exist_ok=True)
    jobs = {name: page(scene(name)) for name in ("branch", "owl", "hedgehog")}
    jobs |= {f"{name}-talk": page(scene(name, talk=True)) for name in ("branch", "owl", "hedgehog")}
    jobs |= {f"{name}-half": page(scene(name, talk="half")) for name in ("branch", "owl", "hedgehog")}
    jobs |= {f"{name}-blink": page(scene(name, blink=True)) for name in ("branch", "owl", "hedgehog")}
    jobs |= {f"{name}-depth": page(scene(name), depth=True) for name in ("branch", "owl", "hedgehog")}
    for pose in ("lift", "wave"):
        jobs[f"hedgehog-{pose}"] = page(scene("hedgehog", wave=pose))
        jobs[f"hedgehog-{pose}-depth"] = page(scene("hedgehog", wave=pose), depth=True)
    chrome = Chrome((1296, 2304))
    with tempfile.TemporaryDirectory() as folder:
        for name, text in jobs.items():
            file = Path(folder, "a.html")
            file.write_text(text, encoding="utf-8")
            (out / f"{name}.png").write_bytes(chrome.open(file, "document.querySelector('svg')").shot("png"))
            print(out / f"{name}.png")
    chrome.close()


if __name__ == "__main__":
    main()
