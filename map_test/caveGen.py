import random, sys
from collections import deque

W, H = 40, 40
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 7
random.seed(SEED)

FIRST = 235          # firstgid of the 64px tileset
COLS = 18
def gid(row, col): return FIRST + row * COLS + col

FLOOR      = gid(9, 11)             # 408 plain sand
ROCK_COL0  = 15                     # gray block lives in cols 15-17, rows 0-4
STALAG     = [gid(4, 10), gid(4, 11)]   # 317, 318 (now non-solid decor)
PEBBLES    = [gid(3, 4), gid(4, 4)]     # 293, 311 (decor)
ARCH       = [[gid(8, 8), gid(8, 9)], [gid(9, 8), gid(9, 9)]]    # cave mouth 2x2
FURNACE    = [[gid(10, 8), gid(10, 9)], [gid(11, 8), gid(11, 9)]]
CHEST      = gid(12, 0)
BARRELS    = [gid(11, 4), gid(11, 5)]
SPAWN      = 375

# ---------- cellular automata cave ----------
rock = [[random.random() < 0.46 for _ in range(W)] for _ in range(H)]
def R(g, x, y): return True if not (0 <= x < W and 0 <= y < H) else g[y][x]
for _ in range(5):
    new = [[False]*W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            n = sum(R(rock, x+i, y+j) for i in (-1,0,1) for j in (-1,0,1))
            new[y][x] = n >= 5
    rock = new
for x in range(W):
    for y in (0, 1, H-2, H-1): rock[y][x] = True
for y in range(H):
    for x in (0, 1, W-2, W-1): rock[y][x] = True

# keep largest open region
seen = [[False]*W for _ in range(H)]
best = []
for sy in range(H):
    for sx in range(W):
        if rock[sy][sx] or seen[sy][sx]: continue
        q, comp = deque([(sx, sy)]), []
        seen[sy][sx] = True
        while q:
            x, y = q.popleft(); comp.append((x, y))
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < H and not rock[ny][nx] and not seen[ny][nx]:
                    seen[ny][nx] = True; q.append((nx, ny))
        if len(comp) > len(best): best = comp
openset = set(best)
for y in range(H):
    for x in range(W):
        rock[y][x] = (x, y) not in openset
# fill 1-tile pillars/specks so autotiling stays clean
for y in range(1, H-1):
    for x in range(1, W-1):
        if rock[y][x] and not rock[y-1][x] and not rock[y+1][x]: rock[y][x] = False

def floor_at(x, y): return 0 <= x < W and 0 <= y < H and not rock[y][x]

# ---------- layers ----------
bg = [[FLOOR]*W for _ in range(H)]
col = [[0]*W for _ in range(H)]
inter = [[0]*W for _ in range(H)]
decor = [[0]*W for _ in range(H)]

depth = [[0]*W for _ in range(H)]
for y in range(H):
    for x in range(W):
        if rock[y][x]:
            depth[y][x] = 1 + (depth[y-1][x] if y > 0 and rock[y-1][x] else 0)

for y in range(H):
    for x in range(W):
        if not rock[y][x]: continue
        n, s = floor_at(x, y-1), floor_at(x, y+1)
        w, e = floor_at(x-1, y), floor_at(x+1, y)
        d = depth[y][x]
        if n or d == 1: r = 0
        elif s: r = 4
        elif d == 2: r = 1
        elif d == 3: r = 2
        else: r = 3
        c = 0 if w else (2 if e else 1)
        col[y][x] = gid(r, ROCK_COL0 + c)

used = set()
def free_block(x, y, w, h):
    return all(floor_at(x+i, y+j) and (x+i, y+j) not in used for i in range(w) for j in range(h))
def reserve(x, y, w, h, pad=1):
    for i in range(-pad, w+pad):
        for j in range(-pad, h+pad): used.add((x+i, y+j))
def clear_of_walls(x, y, m=2):
    return all(floor_at(x+i, y+j) for i in range(-m, m+1) for j in range(-m, m+1))

floors = sorted(openset)
# spawn: roomy floor tile closest to left-middle
cands = [p for p in floors if clear_of_walls(*p)]
sx, sy = min(cands, key=lambda p: (p[0]-8)**2 + (p[1]-H/2)**2)
inter[sy][sx] = SPAWN   # 375 = the 'hole' NPC tile, same as your original map
col[sy][sx] = SPAWN     # solid, like in your original Collision layer
reserve(sx, sy, 1, 1, 3)

# furnace / campfire a few tiles from spawn
fc = [p for p in cands if 4 <= abs(p[0]-sx)+abs(p[1]-sy) <= 8 and free_block(p[0], p[1], 2, 2)]
if fc:
    fx, fy = random.choice(fc)
    for j in range(2):
        for i in range(2): inter[fy+j][fx+i] = FURNACE[j][i]; col[fy+j][fx+i] = 0
    reserve(fx, fy, 2, 2)

# exit archways: against north walls, far from spawn
arch = [(x, y) for (x, y) in floors
        if free_block(x, y, 2, 2) and rock[y-1][x] and rock[y-1][x+1]]
arch.sort(key=lambda p: -((p[0]-sx)**2 + (p[1]-sy)**2))
placed = 0
for (x, y) in arch:
    if placed >= 2: break
    if (x, y) in used: continue
    if placed == 1 and abs(x - ax) + abs(y - ay) < 30: continue
    for j in range(2):
        for i in range(2): inter[y+j][x+i] = ARCH[j][i]
    reserve(x, y, 2, 2, 2); ax, ay = x, y; placed += 1

# chests & barrels in nooks (floor tile with 2+ rock neighbours)
nooks = [p for p in floors if p not in used and
         sum(not floor_at(p[0]+dx, p[1]+dy) for dx, dy in ((1,0),(-1,0),(0,1),(0,-1))) >= 2]
random.shuffle(nooks)
for (x, y) in nooks[:7]:
    if (x, y) in used: continue
    inter[y][x] = CHEST; reserve(x, y, 1, 1, 3)
for (x, y) in nooks[7:24]:
    if (x, y) in used: continue
    inter[y][x] = random.choice(BARRELS); reserve(x, y, 1, 1, 1)

# stalagmites and pebbles (both non-solid decor) in open areas
open_free = [p for p in floors if p not in used and clear_of_walls(*p, 1)]
random.shuffle(open_free)
for (x, y) in open_free[:30]:
    if (x, y) in used: continue
    decor[y][x] = random.choice(STALAG); reserve(x, y, 1, 1, 1)   # decor = non-solid
random.shuffle(floors)
n = 0
for (x, y) in floors:
    if (x, y) in used or inter[y][x] or col[y][x] or decor[y][x]: continue
    decor[y][x] = random.choice(PEBBLES); n += 1
    if n >= 40: break

# ---------- write Lua ----------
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

def tileset(name, first, tw, iw, ih, count):
    return f"""    {{
      name = "{name}",
      firstgid = {first},
      class = "",
      tilewidth = {tw},
      tileheight = {tw},
      spacing = 0,
      margin = 0,
      columns = 18,
      image = "tilemap_packed_resized.png",
      imagewidth = {iw},
      imageheight = {ih},
      objectalignment = "unspecified",
      tilerendersize = "tile",
      fillmode = "stretch",
      tileoffset = {{
        x = 0,
        y = 0
      }},
      grid = {{
        orientation = "orthogonal",
        width = {tw},
        height = {tw}
      }},
      properties = {{}},
      wangsets = {{}},
      tilecount = {count},
      tiles = {{}}
    }}"""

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
{tileset("desert", 1, 16, 288, 208, 234)},
{tileset("tilemap_packed_resized", 235, 64, 1152, 832, 234)}
  }},
  layers = {{
{layer(1, "Tile Layer 1", bg)},
{layer(2, "Collision", col)},
{layer(3, "Interactibles", inter)},
{layer(4, "Decor", decor)}
  }}
}}
"""
open("cave.lua", "w").write(lua)

# ---------- preview ----------
try:
    from PIL import Image
    sheet = Image.open("tilemap_packed_resized.png").convert("RGBA")
    T = 32
    img = Image.new("RGBA", (W*T, H*T))
    def tile(g):
        i = g - FIRST
        return sheet.crop(((i % COLS)*64, (i // COLS)*64, (i % COLS)*64+64, (i // COLS)*64+64)).resize((T, T), Image.NEAREST)
    for g in (bg, decor, col, inter):
        for y in range(H):
            for x in range(W):
                if g[y][x]: img.alpha_composite(tile(g[y][x]), (x*T, y*T))
    img.convert("RGB").save("/mnt/user-data/outputs/cave_preview.png")
except Exception as ex:
    print("preview skipped:", ex)
print("done, seed", SEED, "open tiles", len(openset))