# Repaints three icons of the 2021 player's People list (Admin, Star, Intern) as Prometheus icons.
# Who gets which icon is decided by the game server (services/game-server/scripts/2021/ServerSocialScript.lua):
#   Admin slot  -> orb.png              (Theodor)
#   Star slot   -> red Prometheus flame (Ownership Discord roles)
#   Intern slot -> white flame          (other staff roles)
# The icons live in UIBlox sprite sheets on disk; positions are from the v463 GetImageSetData.lua.
# It also copies Roblox's verified badge into the emoji font (add_verified_badge), for verified players' display names.
#
# Usage (needs Pillow and fontTools; edits files in place, so run it on a copy of the client folder):
#   python make-icons.py <client folder with Content\> [preview.png]
import os
import sys
from PIL import Image, ImageDraw
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.C_O_L_R_ import LayerRecord

HERE = os.path.dirname(os.path.abspath(__file__))
ATLAS = 'Content/LuaPackages/Packages/_Index/UIBlox/UIBlox/App/ImageSet/ImageAtlas'
# slot -> [(sheet, x, y, size)] for the 1x, 2x and 3x sheets
SPOTS = {
    'admin': [('img_set_1x_3', 0, 170, 16), ('img_set_2x_6', 462, 438, 32), ('img_set_3x_5', 768, 218, 48)],
    'videostar': [('img_set_1x_2', 448, 493, 16), ('img_set_2x_6', 462, 325, 32), ('img_set_3x_5', 915, 218, 48)],
    'intern': [('img_set_1x_2', 431, 493, 16), ('img_set_2x_9', 61, 0, 32), ('img_set_3x_5', 719, 218, 48)],
}

# Same flame and colours as the website (landing/prometheus-logo.svg, profile nameIcons.js), viewBox 0 0 100 120:
# outer flame bottom->top gradient, then a 0.7x copy anchored at (50,118) with its own gradient.
FLAME = 'M50 2C60 20 72 30 72 50C78 44 82 38 84 28C94 44 98 62 96 78C93 102 74 118 50 118C26 118 7 102 4 78C2 62 6 44 16 28C18 38 22 44 28 50C28 30 40 20 50 2Z'
RED = ('#772b26', '#fb4a4a', '#d4433f', '#fb4a4a')
WHITE = ('#8a8a8a', '#ffffff', '#d6d6d6', '#ffffff')


def flame_points():
    t = FLAME.replace('M', ' M ').replace('C', ' C ').replace('Z', ' Z ').split()
    pts, i = [], 0
    while i < len(t):
        if t[i] == 'M':
            pts.append((float(t[i + 1]), float(t[i + 2])))
            i += 3
        elif t[i] == 'C':
            p0 = pts[-1]
            p1, p2, p3 = [(float(t[i + 1 + k]), float(t[i + 2 + k])) for k in (0, 2, 4)]
            for s in range(1, 33):  # flatten the cubic curve
                u = s / 32
                pts.append(tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u ** 2 * c + u ** 3 * d
                                 for a, b, c, d in zip(p0, p1, p2, p3)))
            i += 7
        else:  # Z
            i += 1
    return pts


def hex_rgb(h):
    return tuple(int(h[k:k + 2], 16) for k in (1, 3, 5))


def shrink(img, n):
    # premultiplied resize, so transparent pixels don't darken the edges
    return img.convert('RGBa').resize((n, n), Image.LANCZOS).convert('RGBA')


def flame(n, colors, ss=8):
    w = n * ss
    # The flame's own bounds (x 4..96, y 2..118) fill the square's height, 10% wider than true and with firm edges,
    # so it looks as big as Roblox's square icons in the 16px People-list box.
    sy = w / 116
    sx = sy * 1.1
    ox = (w - 92 * sx) / 2 - 4 * sx
    outer = flame_points()
    inner = [(50 + .7 * (x - 50), 118 + .7 * (y - 118)) for x, y in outer]
    img = Image.new('RGBA', (w, w), (0, 0, 0, 0))
    for path, (bottom, top) in ((outer, colors[0:2]), (inner, colors[2:4])):
        poly = [(ox + x * sx, (y - 2) * sy) for x, y in path]
        y0, y1 = min(p[1] for p in poly), max(p[1] for p in poly)
        b, t = hex_rgb(bottom), hex_rgb(top)
        grad = Image.new('RGBA', (1, w))
        for y in range(w):
            f = min(max((y1 - y) / (y1 - y0), 0), 1)  # 0 at the bottom, 1 at the top
            grad.putpixel((0, y), tuple(round(b[k] + (t[k] - b[k]) * f) for k in range(3)) + (255,))
        mask = Image.new('L', (w, w), 0)
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        img.paste(grad.resize((w, w)), (0, 0), mask)
    out = shrink(img, n)
    out.putalpha(out.getchannel('A').point(lambda a: min(255, round(a * 1.6))))
    return out


def add_verified_badge(client):
    # The engine draws characters its fonts lack from TwemojiMozilla.ttf but never reads RobloxEmoji.ttf, so copy that
    # font's U+E000 (blue badge, white tick) into Twemoji, twice, each sized and centred on the capitals where it shows:
    #   U+E000  People list and its menu (the website ends verified players' display names with it), 1.35x Roblox's size
    #   U+E001  names above heads (the game server swaps it in), Roblox's size
    # mid: the capitals' middle in Twemoji units above the badge's baseline, measured in game for each.
    fonts = os.path.join(client, 'Content/Fonts')
    src, dst = TTFont(os.path.join(fonts, 'RobloxEmoji.ttf')), TTFont(os.path.join(fonts, 'TwemojiMozilla.ttf'))
    if 0xE000 in dst.getBestCmap():
        return
    s = dst['head'].unitsPerEm / src['head'].unitsPerEm
    base = src.getBestCmap()[0xE000]
    badge = src['glyf'][src['COLR'].ColorLayers[base][0].name]  # the blue badge (the tick is the layer on top)
    badge.recalcBounds(src['glyf'])
    palette = dst['CPAL'].palettes[0]
    for code, glyphs, k, mid in ((0xE000, 'rbxVerified', 1.35, 176), (0xE001, 'rbxVerifiedHead', 1.0, 147)):
        # k times bigger with the same gap before it, its middle moved to mid
        m = (s * k, 0, 0, s * k, badge.xMin * s * (1 - k), mid - (badge.yMin + badge.yMax) / 2 * s * k)
        advance = round(src['hmtx'][base][0] * m[0] + m[4])
        layers = []
        for i, layer in enumerate([None] + src['COLR'].ColorLayers[base]):  # the plain glyph, then its colour layers
            name = glyphs + (f'.layer{i}' if layer else '')
            pen = TTGlyphPen(None)
            src.getGlyphSet()[layer.name if layer else base].draw(TransformPen(pen, m))
            dst['glyf'][name] = glyph = pen.glyph()
            glyph.recalcBounds(dst['glyf'])
            dst['hmtx'][name] = (advance, glyph.xMin if glyph.numberOfContours else 0)
            if layer:
                color = src['CPAL'].palettes[0][layer.colorID]
                if color not in palette:
                    palette.append(color)
                layers.append(LayerRecord(name, palette.index(color)))
        dst['COLR'].ColorLayers[glyphs] = layers
        for table in dst['cmap'].tables:
            if table.format in (4, 12):
                table.cmap[code] = glyphs
    dst['CPAL'].numPaletteEntries = len(palette)
    dst.save(os.path.join(fonts, 'TwemojiMozilla.ttf'))


def main(client, preview=None):
    add_verified_badge(client)
    orb = Image.open(os.path.join(HERE, 'orb.png')).convert('RGBA')
    draw = {'admin': lambda n: shrink(orb, n), 'videostar': lambda n: flame(n, RED), 'intern': lambda n: flame(n, WHITE)}
    sheets = {}
    for slot, spots in SPOTS.items():
        for sheet, x, y, n in spots:
            if sheet not in sheets:
                sheets[sheet] = Image.open(os.path.join(client, ATLAS, sheet + '.png')).convert('RGBA')
            assert x + n <= sheets[sheet].width and y + n <= sheets[sheet].height, (sheet, x, y, n)
            sheets[sheet].paste((0, 0, 0, 0), (x, y, x + n, y + n))
            sheets[sheet].alpha_composite(draw[slot](n), (x, y))
    for sheet, img in sheets.items():
        img.save(os.path.join(client, ATLAS, sheet + '.png'))
    if preview:  # the nine icons enlarged 2x on the player list's dark background
        out = Image.new('RGBA', (9 * 104, 104), (46, 46, 46, 255))
        i = 0
        for spots in SPOTS.values():
            for sheet, x, y, n in spots:
                icon = sheets[sheet].crop((x, y, x + n, y + n)).resize((n * 2, n * 2), Image.NEAREST)
                out.alpha_composite(icon, (i * 104 + 4, 4))
                i += 1
        out.save(preview)
    print('repainted', ', '.join(sorted(sheets)))


if __name__ == '__main__':
    main(*sys.argv[1:3])
