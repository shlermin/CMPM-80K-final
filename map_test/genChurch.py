# Church interior built from interior_tiles.png.
# Run: python3 generate_church.py
#  -> church_tileset.png  (sprites cut out, made transparent, scaled to the 64px grid)
#  -> church_map.lua      (Tiled-format Lua map, ONE tileset, firstgid = 1)
#  -> church_preview.png
import json, collections
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SRC = "/mnt/user-data/uploads/interior_tiles.png"
OUT = "/mnt/user-data/outputs/"
T = 64
BG = np.array([39, 27, 49.])

src = Image.open(SRC).convert("RGB")
boxes = json.load(open("/home/claude/ibox.json"))      # detected sprite boxes (index = sprite id)

def cut(box, keep_bg=False):
    """Crop a sprite and make the dark-purple sheet background transparent
    (only background connected to the crop edge, so dark interiors survive)."""
    im = src.crop(tuple(box)).convert("RGBA")
    if keep_bg: return im
    a = np.array(im).astype(float)
    bgmask = np.sqrt(((a[..., :3] - BG) ** 2).sum(axis=2)) < 38
    lab, n = ndi.label(bgmask)
    edge = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    edge.discard(0)
    out = np.isin(lab, list(edge))
    out = ndi.binary_dilation(out, iterations=1) & bgmask | out
    arr = np.array(im); arr[out, 3] = 0
    return Image.fromarray(arr, "RGBA")

def fit(im, tw, th):
    return im.convert("RGBa").resize((tw * T, th * T), Image.LANCZOS).convert("RGBA")

# ---------------- build the sprite pieces ----------------
pieces = {}                                    # name -> (tiles_w, tiles_h, image)

# stone floor: a 2x2 block cut from the flat part of the slab sprite
fl = src.crop((14, 14, 186, 170)).convert("RGBA")
pieces["floor"] = (2, 2, fit(fl, 2, 2))

w8 = cut(boxes[8])                              # plain wall pier
pieces["wall3"] = (1, 3, fit(w8, 1, 3))
pieces["wallfill"] = (1, 1, fit(src.crop((1255, 30, 1318, 92)).convert("RGBA"), 1, 1))

pieces["altar"] = (4, 3, fit(cut(boxes[3]), 4, 3))
pieces["win_a"] = (1, 2, fit(cut(boxes[4]), 1, 2))
pieces["win_b"] = (1, 2, fit(cut(boxes[5]), 1, 2))
pieces["win_c"] = (1, 2, fit(cut(boxes[7]), 1, 2))

# red runner: top cap, cross (2 rows), plain band, bottom cap
rb = fit(cut(boxes[2]), 2, 4)                   # 128 x 256
band = rb.crop((0, 46, 2 * T, 46 + 32)).convert("RGBa").resize((2 * T, T), Image.LANCZOS).convert("RGBA")
run = Image.new("RGBA", (2 * T, 5 * T))
run.paste(rb.crop((0, 0, 2 * T, T)), (0, 0))
run.paste(rb.crop((0, T, 2 * T, 3 * T)), (0, T))
run.paste(band, (0, 3 * T))
run.paste(rb.crop((0, 3 * T, 2 * T, 4 * T)), (0, 4 * T))
pieces["runner"] = (2, 5, run)

pieces["pew"]      = (3, 1, fit(cut(boxes[13]), 3, 1))
pieces["candel"]   = (1, 2, fit(cut(boxes[20]), 1, 2))
pieces["statue_a"] = (1, 2, fit(cut(boxes[21]), 1, 2))
pieces["statue_b"] = (1, 2, fit(cut(boxes[22]), 1, 2))
pieces["organ"]    = (3, 3, fit(cut(boxes[24]), 3, 3))
pieces["chest"]    = (1, 1, fit(cut(boxes[38]), 1, 1))
pieces["table"]    = (1, 1, fit(cut(boxes[36]), 1, 1))
pieces["flower_a"] = (1, 1, fit(cut(boxes[42]), 1, 1))
pieces["flower_b"] = (1, 1, fit(cut(boxes[43]), 1, 1))
pieces["door"]     = (4, 2, fit(cut(boxes[40]), 4, 2))

# ---------------- pack into a tileset image ----------------
COLS = 16
order = sorted(pieces, key=lambda k: -pieces[k][1])
place, cx, cy, rowh = {}, 0, 0, 0
for k in order:
    tw, th, _ = pieces[k]
    if cx + tw > COLS: cx, cy, rowh = 0, cy + rowh, 0
    place[k] = (cx, cy); cx += tw; rowh = max(rowh, th)
ROWS = cy + rowh
sheet = Image.new("RGBA", (COLS * T, ROWS * T), (0, 0, 0, 0))
for k, (x, y) in place.items(): sheet.paste(pieces[k][2], (x * T, y * T))
sheet.save(OUT + "church_tileset.png")

def tid(name, i=0, j=0):
    x, y = place[name]; return (y + j) * COLS + (x + i) + 1      # gid (firstgid = 1)

# ---------------- map ----------------
W, H = 30, 28
FLOOR_X0, FLOOR_X1, FLOOR_Y0, FLOOR_Y1 = 2, W - 3, 3, H - 3
bg, decor, col, inter = ([[0] * W for _ in range(H)] for _ in range(4))
def put(layer, name, x, y):
    tw, th, _ = pieces[name]
    for j in range(th):
        for i in range(tw): layer[y + j][x + i] = tid(name, i, j)

# floor + walls
for y in range(H):
    for x in range(W):
        inside = FLOOR_X0 <= x <= FLOOR_X1 and FLOOR_Y0 <= y <= FLOOR_Y1
        if inside:
            bg[y][x] = tid("floor", x % 2, y % 2)
        else:
            bg[y][x] = tid("floor", x % 2, y % 2)
            col[y][x] = tid("wallfill") if y >= 3 else tid("wall3", 0, y)

mid = W // 2                       # 15 -> centre line between cols 14 and 15
AX = mid - 2                       # altar cols 13..16
put(col, "altar", AX, 0)

# stained-glass windows on the back wall (Interactibles draws over the wall)
for n, x in enumerate((3, 5, 7, 9, 11)):
    for xx in (x, W - 1 - x):
        put(inter, ("win_a", "win_b", "win_c")[n % 3], xx, 0)

# runner down the aisle
RX, RY0, RY1 = mid - 1, FLOOR_Y0, FLOOR_Y1
cross_y = (RY0 + RY1) // 2
for y in range(RY0, RY1 + 1):
    j = 0 if y == RY0 else 4 if y == RY1 else 1 if y == cross_y else 2 if y == cross_y + 1 else 3
    for i in range(2): decor[y][RX + i] = tid("runner", i, j)

# altar dressing: candelabra beside it, statues further out
put(col, "candel", AX - 1, 3);  put(col, "candel", AX + 4, 3)
put(col, "statue_a", AX - 4, 3); put(col, "statue_b", AX + 7, 3)

# pews: two blocks each side of the aisle (solid)
for y in range(9, H - 5, 2):
    for x0 in (4, 8, 19, 23): put(col, "pew", x0, y)

# organ, donation chest, little table, flowers
put(col, "organ", 23, 3)
put(col, "chest", 4, 3); put(col, "table", 6, 3)
for x, y, f in ((2, 3, "flower_a"), (3, 3, "flower_b"), (2, FLOOR_Y1, "flower_b"),
                (W - 3, FLOOR_Y1, "flower_a"), (AX - 2, FLOOR_Y1, "flower_a"), (AX + 5, FLOOR_Y1, "flower_b"),
                (2, 14, "flower_a"), (W - 3, 14, "flower_b")):
    if not col[y][x]: decor[y][x] = tid(f)

# entrance door in the bottom wall (non-solid, 'gate' property, press E)
DX, DY = AX, H - 2
for j in range(2):
    for i in range(4): col[DY + j][DX + i] = 0
put(inter, "door", DX, DY)

# ---------------- write Lua ----------------
def layer(id_, name, g):
    rows = ",\n".join("        " + ", ".join(map(str, r)) for r in g)
    return f"""    {{
      type = "tilelayer",
      x = 0,
      y = 0,
      width = {W},
      height = {H},
      id = {id_},
      name = "{name}",
      class = "",
      visible = true,
      opacity = 1,
      offsetx = 0,
      offsety = 0,
      parallaxx = 1,
      parallaxy = 1,
      properties = {{}},
      encoding = "lua",
      data = {{
{rows}
      }}
    }}"""

door_ids = [tid("door", i, j) - 1 for j in range(2) for i in range(4)]       # local (0-based) ids
tiles_lua = ",\n".join(f"        {{ id = {d}, properties = {{ gate = true }} }}" for d in door_ids)
lua = f"""return {{
  version = "1.10",
  luaversion = "5.1",
  tiledversion = "1.12.2",
  class = "",
  orientation = "orthogonal",
  renderorder = "right-down",
  width = {W},
  height = {H},
  tilewidth = 64,
  tileheight = 64,
  nextlayerid = 5,
  nextobjectid = 1,
  properties = {{}},
  tilesets = {{
    {{
      name = "church_tileset",
      firstgid = 1,
      class = "",
      tilewidth = 64,
      tileheight = 64,
      spacing = 0,
      margin = 0,
      columns = {COLS},
      image = "church_tileset.png",
      imagewidth = {COLS * T},
      imageheight = {ROWS * T},
      objectalignment = "unspecified",
      tilerendersize = "tile",
      fillmode = "stretch",
      tileoffset = {{
        x = 0,
        y = 0
      }},
      grid = {{
        orientation = "orthogonal",
        width = 64,
        height = 64
      }},
      properties = {{}},
      wangsets = {{}},
      tilecount = {COLS * ROWS},
      tiles = {{
{tiles_lua}
      }}
    }}
  }},
  layers = {{
{layer(1, "Tile Layer 1", bg)},
{layer(2, "Collision", col)},
{layer(3, "Interactibles", inter)},
{layer(4, "Decor", decor)}
  }}
}}
"""
open(OUT + "church_map.lua", "w").write(lua)

# ---------------- preview ----------------
PT = 40
img = Image.new("RGBA", (W * PT, H * PT), (0, 0, 0, 255))
def tile(g):
    i = g - 1
    return sheet.crop(((i % COLS) * T, (i // COLS) * T, (i % COLS) * T + T, (i // COLS) * T + T)).resize((PT, PT), Image.LANCZOS)
for g in (bg, decor, col, inter):
    for y in range(H):
        for x in range(W):
            if g[y][x]: img.alpha_composite(tile(g[y][x]), (x * PT, y * PT))
img.convert("RGB").save(OUT + "church_preview.png")
print("tileset", sheet.size, "| spawn 1-indexed: x =", mid, "y =", FLOOR_Y1, "| door 1-indexed x", DX + 1, "-", DX + 4, "y", DY + 1, "-", DY + 2)