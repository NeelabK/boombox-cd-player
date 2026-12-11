# Maximalist cozy desk backdrop (polaroid wall, red-accent shelf, pinboard). Same camera as the live player.
# Run: Blender -b -P build_room.py -- [preview|mid|final]
import bpy, math, random, os, sys
from mathutils import Vector
R = math.radians
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', 'img')
quality = (sys.argv[sys.argv.index('--')+1:] or ['preview'])[0]
W, H = {'final': (1920, 1440), 'mid': (960, 720)}.get(quality, (480, 360))
SAMPLES = int(os.environ.get('SAMPLES', {'final': 128, 'mid': 48}.get(quality, 16)))
PHOTO_DIR = os.environ.get('PHOTO_DIR', '')
PHOTO = os.environ.get('PHOTO', '')                      # optional polaroid photo for this person
WALL = tuple(float(v) for v in os.environ.get('WALL', '.72,.30,.42').split(','))   # wall colour r,g,b
OUT_NAME = os.environ.get('OUT_NAME', 'room_render.jpg')
random.seed(5)
DOF_F = float(os.environ.get('DOF_F', '0.35'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
DZ = -10.3; WY = 44

def mat(name, col, rough=.55, emit=0, metal=0, bump=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    return m
M = {}
def get(name, col, **k):
    if name not in M: M[name] = mat(name, col, **k)
    return M[name]
def box(loc, size, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object
    o.scale = size; o.data.materials.append(m); return o
def cyl(loc, r, h, m, v=24):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=v); o = bpy.context.active_object
    o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o
def sph(loc, r, m, sc=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=14); o = bpy.context.active_object
    o.scale = sc; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o

# ---- materials ----
white = get('white', (.8, .77, .72), rough=.4)
cream = get('cream', (.85, .78, .62), rough=.5)
red = get('red', (.55, .02, .02), rough=.25); darkred = get('darkred', (.25, .02, .03), rough=.4)
black = get('black', (.015, .013, .015), rough=.4); glass = get('glass', (.7, .8, .8), rough=.05)
# wall behind pinboard / pinboard felt with noise bump
pb = bpy.data.materials.new('pinboard'); pb.use_nodes = True; nt = pb.node_tree; bs = nt.nodes['Principled BSDF']
bs.inputs['Base Color'].default_value = (*WALL, 1); bs.inputs['Roughness'].default_value = .85
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 400; nz.inputs['Detail'].default_value = 6
bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .5

# photo variants
def photo(i):
    m = bpy.data.materials.new(f'ph{i}'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']; bs.inputs['Roughness'].default_value = .35
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Location'].default_value = (random.uniform(0, 40), random.uniform(0, 40), random.uniform(0, 40)); mp.inputs['Scale'].default_value = (1,) * 3
    g = nt.nodes.new('ShaderNodeTexNoise'); g.inputs['Scale'].default_value = 1.1; g.inputs['Detail'].default_value = 0; g.inputs['Roughness'].default_value = .5
    cr = nt.nodes.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
    bg = random.choice([(.65, .5, .35), (.4, .36, .5), (.7, .58, .45), (.5, .3, .25), (.3, .38, .45)])
    skin = random.choice([(.03, .02, .02), (.1, .07, .06), (.06, .05, .08)])
    e[0].position = .3; e[0].color = (*skin, 1); e[1].position = .65; e[1].color = (*bg, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], g.inputs['Vector'])
    nt.links.new(g.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], bs.inputs['Base Color'])
    return m
photos = [photo(i) for i in range(8)]
def photo_mat(path, name):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree
    img = n.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(path); bs = n.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value = .4; n.links.new(img.outputs['Color'], bs.inputs['Base Color'])
    uv = n.nodes.new('ShaderNodeTexCoord'); sp = n.nodes.new('ShaderNodeSeparateXYZ'); cb = n.nodes.new('ShaderNodeCombineXYZ')
    n.links.new(uv.outputs['Generated'], sp.inputs['Vector']); n.links.new(sp.outputs['X'], cb.inputs['X']); n.links.new(sp.outputs['Z'], cb.inputs['Y'])
    n.links.new(cb.outputs['Vector'], img.inputs['Vector']); img.extension = 'EXTEND'
    if 'Emission Color' in bs.inputs:
        n.links.new(img.outputs['Color'], bs.inputs['Emission Color']); bs.inputs['Emission Strength'].default_value = .15
    return m
import glob
_paths = sorted(glob.glob(os.path.join(PHOTO_DIR, '*.jpg')) + glob.glob(os.path.join(PHOTO_DIR, '*.png'))) if PHOTO_DIR else ([PHOTO] if PHOTO and os.path.exists(PHOTO) else [])
_paths = [p for p in _paths if os.path.getsize(p) > 1000]
_mats = [photo_mat(p, f'photo_{i}') for i, p in enumerate(_paths)]
_SKIP = set()
_cells = [(r, c) for r in range(3) for c in range(8) if (r, c) not in _SKIP]
if len(_mats) == 1: _cells = [(0, 0), (0, 3), (0, 7), (1, 0), (1, 7), (2, 0), (2, 7), (0, 5)]
US_CELLS = {rc: _mats[i % len(_mats)] for i, rc in enumerate(_cells)} if _mats else {}
def polaroid(x, z, w=7, h=8.3, y=WY - 1, tilt=0, ph=None):
    box((x, y, z), (w, .25, h), get('pwhite', (.82, .8, .76), rough=.5), (0, 0, tilt))
    o = box((x, y - .15, z + h * .08), (w * .84, .1, w * .82), ph or random.choice(photos), (0, 0, tilt))

# ---- room shell ----
box((0, WY + 3, 20), (400, 2, 160), white)
box((0, 10, DZ - 3), (400, 104, 6), get('desk', (.5, .45, .38), rough=.28))
box((0, -200, DZ - 9), (800, 800, 1), black)
# right white wall return
box((74, 20, 10), (2, 90, 120), cream)

SHELL = set(bpy.data.objects)
# ---- polaroid wall panel + grid ----
box((8, WY - .5, 6), (90, .6, 40), get('panel', (.85, .83, .78), rough=.5))
for r in range(4):
    for c in range(8):
        polaroid(-28 + c * 9.6 + random.uniform(-.3, .3), 15 - r * 10.2, ph=US_CELLS.get((r, c)))

# ---- shelf ----
SH = 24.5
box((0, WY - 2.5, SH - .6), (136, 5, 1.4), white)          # shelf board
box((67, WY - 2.5, 7), (1.6, 5, 38), white)                # right post
box((-48, WY - 2.5, 7), (1.6, 5, 38), white)               # left post of CD bay

# ---- pinboard (above shelf) ----
box((0, WY + 1.8, 48), (150, .6, 52), pb)
paper = [get(f'pap{i}', c, rough=.6) for i, c in enumerate([(.8, .76, .68), (.6, .12, .12), (.15, .12, .1), (.7, .6, .45), (.2, .2, .25)])]
for i in range(0):
    x = random.uniform(-72, 72); z = random.uniform(27, 56)
    t = random.uniform(-.2, .2); w = random.uniform(5, 9); h = w * random.uniform(1.0, 1.3)
    box((x, WY + 1.3, z), (w, .15, h), random.choice(paper), (0, 0, t))
    box((x, WY + 1.2, z + h * .06), (w * .8, .1, h * .72), random.choice(photos), (0, 0, t))


S = SH + .1
# ---- left CD bookcase (below shelf) ----
for z in (-10, 0, 11): box((-60, WY - 2.5, z), (20, 5, .8), white)
box((-70, WY - 2.5, 7), (1.2, 5, 36), white)
for bay_z in (-9, .5, 11.5):
    x = -69
    while x < -51:
        w = random.uniform(.7, 1.3); box((x, WY - 3, bay_z + 4), (w, 4, 8.5), get(f'cd{random.randint(0,7)}', random.choice([(.7, .6, .4), (.15, .15, .2), (.55, .1, .1), (.8, .8, .75), (.3, .4, .45), (.6, .5, .35), (.2, .1, .1), (.85, .7, .5)]), rough=.5)); x += w + .05
# framed portrait
box((-58, WY - 4, 3), (11, 1, 13), get('frm', (.75, .72, .66), rough=.4)); box((-58, WY - 4.6, 3), (9, .5, 11), random.choice(photos))

def stick_set(cx, cy, topz, n, L, m):
    for i in range(n):
        a = random.uniform(0, 6.28); lean = random.uniform(.05, .22)
        d = Vector((math.sin(lean) * math.cos(a), math.sin(lean) * math.sin(a), math.cos(lean)))
        bot = Vector((cx, cy, topz - 1.5)); c = bot + d * (L / 2)
        bpy.ops.mesh.primitive_cylinder_add(radius=.12, depth=L, location=c)
        o = bpy.context.active_object; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); o.data.materials.append(m)
# ---- desk items ----
# lamp on far left
cyl((-73, 38, 7), 1.2, 14, get('lampbase', (.7, .65, .5), rough=.4))
cyl((-73, 38, 18), 9, 15, get('shade', (.95, .85, .62), rough=.6, emit=1.1))
# reed diffuser
cyl((-49, 36, DZ + 4), 3, 8, black)
stick_set(-49, 36, DZ + 7.0, 11, 19, black)
cyl((-39, 38, DZ + 3), 1.7, 8, get('amber', (.7, .45, .1), rough=.1))
cyl((-36, 36, DZ + 3.5), 1.4, 7, get('amber', (.7, .45, .1), rough=.1)); cyl((-33, 38, DZ + 2.6), 1.2, 5.2, get('sun', (.95, .75, .15), rough=.4))
box((-58, 20, DZ + .5), (16, 11, 1), get('planner', (.25, .04, .05), rough=.4), (0, 0, R(-18))); cyl((-58, 20, DZ + 1.3), .9, 8, red).rotation_euler = (0, R(90), R(-30))
# right side: yellow mug, diffuser 2, glass vase, candle
cyl((46, 24, DZ + 3.5), 4.2, 7, get('ymug', (.7, .62, .2), rough=.25))
stick_set(52, 38, DZ + 5.0, 5, 20, get('stick', (.45, .22, .1), rough=.6))
cyl((52, 38, DZ + 3), 3, 6, get('vase2', (.25, .1, .2), rough=.3))
cyl((60, 28, DZ + 8), 5, 16, glass); cyl((60, 28, DZ + 10), 4.6, 13, get('water', (.8, .85, .85), rough=.05))
cyl((66, 12, DZ + 3.5), 4.2, 7, get('candlejar', (.04, .04, .06), rough=.15))
cyl((66, 12, DZ + 7.2), 3.7, .4, get('wax', (.95, .8, .5), rough=.3, emit=1.0))
sph((66, 12, DZ + 8.4), .7, get('flame', (1, .65, .2), emit=40), (.6, .6, 1.4))

# ---- tulips in a glass vase ----
vg = bpy.data.materials.new('vglass'); vg.use_nodes = True; _g = vg.node_tree.nodes['Principled BSDF']
_g.inputs['Base Color'].default_value = (.9, .96, .95, 1); _g.inputs['Roughness'].default_value = .03
_g.inputs['Transmission Weight'].default_value = 1.0; _g.inputs['IOR'].default_value = 1.45
TX, TY = 36, 30
bpy.ops.mesh.primitive_cone_add(radius1=2.9, radius2=3.5, depth=9, location=(TX, TY, DZ + 4.5), vertices=32); _v = bpy.context.active_object
_v.data.materials.append(vg); bpy.ops.object.shade_smooth()
stemm = get('tstem', (.12, .34, .08), rough=.5); leafm = get('tleaf', (.1, .3, .07), rough=.45)
tcols = [(.95, .3, .5), (.85, .06, .12), (.98, .78, .2), (.98, .62, .72), (.95, .93, .88), (.9, .25, .4), (.85, .06, .12)]
def tulip(i, a, lean, L, col):
    d = Vector((math.sin(lean) * math.cos(a), math.sin(lean) * math.sin(a), math.cos(lean)))
    base = Vector((TX + math.cos(a) * .6, TY + math.sin(a) * .6, DZ + 1.2)); top = base + d * L
    bpy.ops.mesh.primitive_cylinder_add(radius=.2, depth=L, location=base + d * (L / 2))
    o = bpy.context.active_object; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); o.data.materials.append(stemm)
    pm = get(f'tul{i}', col, rough=.35)
    q = d.to_track_quat('Z', 'Y')
    for k in range(6):
        ang = k * math.pi / 3 + .3
        radial = q @ Vector((math.cos(ang), math.sin(ang), 0))
        pc = top + radial * .75 + d * 1.1
        ax = (d * math.cos(.22) + radial * math.sin(.22) * -1).normalized() if k % 2 == 0 else (d * math.cos(.12) - radial * math.sin(.12)).normalized()
        sph(pc, 1.0, pm, (.85, .55, 2.0)); pet = bpy.context.active_object
        pet.rotation_euler = ax.to_track_quat('Z', 'Y').to_euler()
    for j in range(2):  # leaf
        la = a + math.pi * (.6 + j * .8)
        ld = Vector((math.cos(la) * .55, math.sin(la) * .55, 1)).normalized()
        sph(base + ld * 5 + Vector((0, 0, 1.5)), 1.0, leafm, (.5, .12, 5.2)); lf = bpy.context.active_object
        lf.rotation_euler = ld.to_track_quat('Z', 'Y').to_euler()
for i, (a, lean, L) in enumerate([(0.2, .1, 21), (1.2, .3, 19), (2.2, .22, 23), (3.3, .34, 17), (4.2, .2, 20), (5.2, .3, 22), (5.9, .12, 16), (0.8, .2, 24), (2.8, .26, 18)]):
    tulip(i, a, lean, L, tcols[i % len(tcols)])
# ---- fairy lights ----
fl = get('fairy', (1, .75, .4), emit=22)
for strand, (z0, amp, y) in enumerate([(52, 7, WY + 1.8), (31, 3, WY - 4.5)]):
    for i in range(46):
        t = i / 45; x = -72 + 144 * t
        sph((x, y - 1, z0 - amp * math.sin(t * math.pi * 3) ), .55, fl)
# ---- fit content into the camera's wall band ----
SC = 0.8; XS = 1.12
for o in list(bpy.data.objects):
    if o in SHELL: continue
    x, y, z = o.location
    o.location = (x * SC * XS, WY + (y - WY) * SC, DZ + (z - DZ) * SC)
    wide = o.scale.x > 60 and abs(o.rotation_euler.z) < .01
    o.scale = (o.scale.x * SC * (XS if wide else 1), o.scale.y * SC, o.scale.z * SC)
# ---- camera ----
cd = bpy.data.cameras.new('cam'); cd.lens = 28; cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.dof.use_dof = True; cd.dof.focus_distance = 66; cd.dof.aperture_fstop = DOF_F
cam = bpy.data.objects.new('cam', cd); bpy.context.collection.objects.link(cam); scene.camera = cam
cam.location = (0, -58, 27); target = Vector((0, 2, 7)); cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()

# ---- lights ----
def light(kind, loc, power, col, size=10, aim=None):
    d = bpy.data.lights.new('l', kind); d.energy = power; d.color = col
    if kind == 'AREA': d.size = size
    if kind == 'POINT': d.shadow_soft_size = size
    o = bpy.data.objects.new('l', d); bpy.context.collection.objects.link(o); o.location = loc
    if aim: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light('POINT', (-73, 36, 20), 9000, (1, .68, .38), 6)                # lamp glow
light('AREA', (-20, -20, 45), 14000, (1, .72, .45), 60, (0, 40, 14))   # warm room fill
light('POINT', (66, 10, DZ + 9), 900, (1, .6, .25), 1.5)               # candle
light('AREA', (50, -30, 20), 3500, (1, .8, .6), 40, (0, 20, 5))
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
bgn = world.node_tree.nodes['Background']; bgn.inputs['Color'].default_value = (.12, .07, .05, 1); bgn.inputs['Strength'].default_value = .6

# ---- render ----
scene.render.engine = 'CYCLES'; scene.cycles.samples = SAMPLES; scene.cycles.use_denoising = True; scene.cycles.device = 'GPU'
_p = bpy.context.preferences.addons['cycles'].preferences; _p.compute_device_type = 'METAL'; _p.get_devices()
for _d in _p.devices: _d.use = (_d.type != 'CPU')
scene.cycles.max_bounces = 5; scene.cycles.glossy_bounces = 3; scene.cycles.diffuse_bounces = 3
scene.render.resolution_x = W; scene.render.resolution_y = H; scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'Filmic'; scene.view_settings.look = 'Medium High Contrast'; scene.view_settings.exposure = -0.1
scene.use_nodes = True; nt = scene.node_tree; nt.nodes.clear()
rl = nt.nodes.new('CompositorNodeRLayers'); gl = nt.nodes.new('CompositorNodeGlare'); co = nt.nodes.new('CompositorNodeComposite')
gl.glare_type = 'FOG_GLOW'; gl.quality = 'HIGH'; gl.threshold = 0.9; gl.size = 8; gl.mix = -0.35
nt.links.new(rl.outputs['Image'], gl.inputs['Image']); nt.links.new(gl.outputs['Image'], co.inputs['Image'])
scene.render.image_settings.file_format = 'JPEG'; scene.render.image_settings.quality = 93
scene.render.filepath = os.path.join(OUT, OUT_NAME)
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'room.blend'))
print('ROOM DONE')
