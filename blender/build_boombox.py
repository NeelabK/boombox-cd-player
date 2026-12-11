# Builds the boombox, renders closed/open PNGs and writes hotspot coords.
# Run: Blender -b -P build_boombox.py -- [quality]   (quality: preview|final)
import bpy, bmesh, math, json, sys, os
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

R = math.radians
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'img')
quality = (sys.argv[sys.argv.index('--')+1:] or ['preview'])[0]
W, H = (1180, 1660) if quality == 'final' else (354, 498)
SAMPLES = 48 if quality == 'final' else 12

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------
def mat(name, color, metal=0.0, rough=0.5, brushed=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if brushed:
        tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (0.6, 55, 55)
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6; nz.inputs['Detail'].default_value = 6
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.12
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def grille_mat():
    m = bpy.data.materials.new('grille'); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); vo = nt.nodes.new('ShaderNodeTexVoronoi')
    vo.inputs['Scale'].default_value = 3.6; vo.feature = 'F1'
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.20; cr.color_ramp.elements[0].color = (0.03, 0.03, 0.035, 1)
    cr.color_ramp.elements[1].position = 0.30; cr.color_ramp.elements[1].color = (0.80, 0.80, 0.82, 1)
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    nt.links.new(vo.outputs['Distance'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(vo.outputs['Distance'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Metallic'].default_value = 0.3; b.inputs['Roughness'].default_value = 0.55
    return m

M = dict(
    silver=mat('silver', (0.62, 0.62, 0.65), 0.85, 0.40, True),
    plate=mat('plate', (0.70, 0.70, 0.73), 0.8, 0.36, True),
    pink=mat('pink', (0.88, 0.58, 0.70), 0.0, 0.38),
    dark=mat('dark', (0.045, 0.045, 0.05), 0.4, 0.45),
    tray=mat('tray', (0.16, 0.16, 0.18), 0.7, 0.5, True),
    lcd=mat('lcd', (0.66, 0.70, 0.62), 0.0, 0.18),
    key=mat('key', (0.60, 0.60, 0.63), 0.5, 0.35, True),
    knob=mat('knob', (0.78, 0.78, 0.80), 0.95, 0.25, True),
    red=mat('red', (0.85, 0.05, 0.05), 0.0, 0.3),
    glyph=mat('glyph', (0.12, 0.12, 0.13), 0.0, 0.5),
    lidin=mat('lidin', (0.42, 0.42, 0.44), 0.8, 0.45, True),
    ground=mat('ground', (0.86, 0.84, 0.84), 0, 0.9),
    grille=grille_mat(),
)

def assign(o, m):
    o.data.materials.clear(); o.data.materials.append(M[m] if isinstance(m, str) else m)
def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
def smooth_angle(o, deg=38):
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.ops.object.shade_smooth_by_angle(angle=R(deg))
def flatten_cuts(o):
    me = o.data
    PN = (_dz/_L, -_dy/_L); PD = PN[0]*SLOPE_TOP[0] + PN[1]*SLOPE_TOP[1]
    def on_plane(vs):
        return (all(abs(v.y-FRONTY) < 1e-3 for v in vs) or all(abs(v.z-TOPZ) < 1e-3 for v in vs) or all(abs(v.z-ZB) < 1e-3 for v in vs)
                or all(abs(PN[0]*v.y + PN[1]*v.z - PD) < 2e-3 for v in vs) or all(abs(abs(v.x)-SCOOPX) < 1e-3 for v in vs))
    for p in me.polygons:
        vs = [me.vertices[i].co for i in p.vertices]
        if on_plane(vs): p.use_smooth = False
    me.update()
def bevel(o, w=0.12, seg=3):
    b = o.modifiers.new('bev', 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'
def apply_scale(o):
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
def boolean(o, other, op='DIFFERENCE'):
    m = o.modifiers.new('b', 'BOOLEAN'); m.operation = op; m.object = other; m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)

def sphere(scale=1.0, name='sph'):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=1)
    o = bpy.context.active_object; o.name = name
    o.scale = (18*scale, 15*scale, 13*scale); apply_scale(o); smooth(o); return o
def box(x0, x1, y0, y1, z0, z1, name='box'):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object; o.name = name
    o.scale = (x1-x0, y1-y0, z1-z0); o.location = ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2); apply_scale(o)
    bpy.ops.object.transform_apply(location=True); return o
def cyl(r, h, loc, rx=1.0, ry=1.0, name='cyl', verts=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    o = bpy.context.active_object; o.name = name; o.scale = (rx, ry, 1); apply_scale(o); smooth_cyl(o); return o
def smooth_cyl(o): pass
def prism(pts, name='prism', x0=-40, x1=40):
    bm = bmesh.new()
    vs = [bm.verts.new((x0, y, z)) for y, z in pts]; f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(x1-x0, 0, 0), verts=[v for v in ex['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o
def poly(pts, z, name='g', parent=None, h=0.06, m='glyph'):
    bm = bmesh.new(); vs = [bm.verts.new((x, y, 0)) for x, y in pts]; f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in ex['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = (0, 0, z); o.parent = parent; assign(o, m); return o

# ---------- body ----------
TOPZ = 6.5; FRONTY = -10.8; ZB = -9.5
SLOPE_TOP = (-4.2, TOPZ); SLOPE_BOT = (FRONTY, -1.2)
_dy = SLOPE_TOP[0]-SLOPE_BOT[0]; _dz = SLOPE_TOP[1]-SLOPE_BOT[1]; _L = math.hypot(_dy, _dz)
SN = (_dz/_L, -_dy/_L)            # (y,z) normal pointing into the body... sign fixed below
SN = (-SN[0], -SN[1]) if SN[0]*(-1) + SN[1]*1 < 0 else SN
def make_keep(i):
    return prism([(40, ZB+i), (40, TOPZ-i), (-40, TOPZ-i), (-40, ZB+i)], 'keep%s' % i)
keep = make_keep(0); keep_in = make_keep(0.04)
SCOOPX = 7.2
scoop = prism([(SLOPE_TOP[0], 40), SLOPE_TOP, SLOPE_BOT, (FRONTY, SLOPE_BOT[1]), (FRONTY, -40), (-40, -40), (-40, 40)], 'scoop', -SCOOPX, SCOOPX)
def cut_to_keep(o, inset=False):
    boolean(o, keep_in if inset else keep, 'INTERSECT'); return o

body = cut_to_keep(sphere(1.0, 'body')); boolean(body, scoop); assign(body, 'silver')
# tray
tray_cut = cyl(8.4, 4.6, (0, 4.5, 6.7), name='traycut'); assign(tray_cut, 'tray')
boolean(body, tray_cut)
bpy.data.objects.remove(tray_cut, do_unlink=True)

def slab(x0, x1, mname, scale):
    outs = []
    for sgn in (1, -1):
        s = cut_to_keep(sphere(scale, 'cap'), True)
        a, b = sorted((sgn*x0, sgn*x1))
        bx = box(a, b, -40, 40, -40, 40); boolean(s, bx, 'INTERSECT'); bpy.data.objects.remove(bx, do_unlink=True)
        assign(s, mname); outs.append(s)
    return outs
slab(9.2, 40, 'grille', 1.010)
slab(7.3, 9.2, 'pink', 1.03)
for o in list(bpy.data.objects):
    if o.name.startswith('cap'): smooth_angle(o); flatten_cuts(o)
bpy.data.objects.remove(keep, do_unlink=True); bpy.data.objects.remove(keep_in, do_unlink=True); bpy.data.objects.remove(scoop, do_unlink=True)
smooth_angle(body); flatten_cuts(body)

# tray rim + spindle
bpy.ops.mesh.primitive_torus_add(major_radius=8.5, minor_radius=0.28, major_segments=128, minor_segments=16, location=(0, 4.5, TOPZ))
rim = bpy.context.active_object; assign(rim, 'plate'); smooth(rim)
spin = cyl(0.55, 1.0, (0, 4.5, 4.9), name='spindle', verts=48); assign(spin, 'dark')
hub = cyl(1.6, 0.25, (0, 4.5, 4.5), name='hubplate', verts=64); assign(hub, 'dark')

# feet
for fx in (-6, 6):
    f = cyl(1.6, 0.9, (fx, -3, ZB - 0.35), name='foot'); assign(f, 'dark')
ground_z = ZB - 0.8

# ---------- control panel on the slope ----------
cx, cy = (SLOPE_TOP[0]+SLOPE_BOT[0])/2, (SLOPE_TOP[1]+SLOPE_BOT[1])/2
alpha = math.atan2(SLOPE_TOP[1]-SLOPE_BOT[1], SLOPE_TOP[0]-SLOPE_BOT[0])  # slope angle
alpha = math.atan2(SLOPE_TOP[1]-SLOPE_BOT[1], abs(SLOPE_TOP[0]-SLOPE_BOT[0]))
panel = bpy.data.objects.new('panel', None); bpy.context.collection.objects.link(panel)
panel.location = (0, cx, cy); panel.rotation_euler = (alpha, 0, 0)
# panel space: x right, y up-slope, z out of surface (sink slightly into the body)
def pbox(x, y, z, sx, sy, sz, m, name, bev=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.active_object; o.name = name
    o.scale = (sx, sy, sz); apply_scale(o); o.parent = panel; o.location = (x, y, z); assign(o, m)
    if bev: bevel(o, bev, 3)
    smooth(o); return o
pbox(0, 0.4, 0.0, 13.8, 9.4, 0.5, 'plate', 'plate', 0.18)
lcd = pbox(-1.9, 2.6, 0.32, 5.6, 1.9, 0.2, 'lcd', 'lcd', 0.05)
pbox(-1.9, 2.6, 0.2, 6.0, 2.3, 0.12, 'dark', 'lcdframe', 0.04)
# knob
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.55, depth=0.9); k = bpy.context.active_object; k.name = 'knob'
k.parent = panel; k.location = (3.3, 2.6, 0.55); assign(k, 'knob'); bevel(k, 0.1, 3); smooth(k)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.15, depth=0.2); k2 = bpy.context.active_object
k2.parent = panel; k2.location = (3.3, 2.6, 1.05); assign(k2, 'plate'); smooth(k2)
poly([(5.2, 3.4), (6.2, 3.4), (5.7, 2.4)], 0.3, 'tri', panel)
# oval buttons
oval_pos = {}
for i, (xx, yy) in enumerate([(-5.7, 3.4), (-5.7, 2.2), (-5.7, 1.0), (5.7, 1.6)]):
    pass
ovals = [(-5.6, 3.5), (-5.6, 2.3), (-5.6, 1.1), (5.9, 3.0), (5.9, 1.8), (5.9, 0.6)]
for i, (xx, yy) in enumerate(ovals):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=32, ring_count=16); o = bpy.context.active_object; o.name = f'oval{i}'
    o.scale = (0.85, 0.46, 0.22); apply_scale(o); o.parent = panel; o.location = (xx, yy, 0.42); assign(o, 'key'); smooth(o)
# keys row
KEYS = ['rew', 'play', 'stop', 'ff', 'pause', 'rec']
keypos = {}
for i, kn in enumerate(KEYS):
    x = -5.1 + i * 2.05; y = -2.6
    kb = pbox(x, y, 0.55, 1.9, 1.5, 0.55, 'key', 'key_'+kn, 0.1)
    keypos[kn] = (x, y)
    s = 0.34
    if kn == 'rew':
        poly([(x+0.05, y), (x+0.55, y+s), (x+0.55, y-s)], 0.84, f'glyph_{kn}', panel); poly([(x-0.5, y), (x, y+s), (x, y-s)], 0.84, f'glyph_{kn}', panel)
    elif kn == 'ff':
        poly([(x-0.05, y), (x-0.55, y+s), (x-0.55, y-s)], 0.84, f'glyph_{kn}', panel); poly([(x+0.5, y), (x, y+s), (x, y-s)], 0.84, f'glyph_{kn}', panel)
    elif kn == 'play': poly([(x-0.3, y+0.4), (x+0.4, y), (x-0.3, y-0.4)], 0.84, f'glyph_{kn}', panel)
    elif kn == 'stop': poly([(x-0.32, y+0.32), (x+0.32, y+0.32), (x+0.32, y-0.32), (x-0.32, y-0.32)], 0.84, f'glyph_{kn}', panel)
    elif kn == 'pause':
        poly([(x-0.38, y+0.38), (x-0.1, y+0.38), (x-0.1, y-0.38), (x-0.38, y-0.38)], 0.84, f'glyph_{kn}', panel)
        poly([(x+0.1, y+0.38), (x+0.38, y+0.38), (x+0.38, y-0.38), (x+0.1, y-0.38)], 0.84, f'glyph_{kn}', panel)
    elif kn == 'rec':
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.3, depth=0.1); r = bpy.context.active_object; r.name = f'glyph_{kn}_dot'
        r.parent = panel; r.location = (x, y, 0.86); assign(r, 'red')

# cassette door on the vertical front (y=-10)
def fbox(x, z, sx, sz, m, name, y=FRONTY, sy=0.35, bev=0.1):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.active_object; o.name = name
    o.scale = (sx, sy, sz); apply_scale(o); o.location = (x, y, z); assign(o, m)
    if bev: bevel(o, bev, 3)
    smooth(o); return o
fbox(0, -4.1, 11.0, 5.8, 'plate', 'door', y=FRONTY-0.15, sy=0.5, bev=0.18)
fbox(0, -3.9, 5.6, 1.5, 'dark', 'cwin', y=FRONTY-0.45, sy=0.2, bev=0.05)
for rx_ in (-1.7, 1.7):
    c = cyl(0.55, 0.15, (rx_, FRONTY-0.58, -3.9), name='reel', verts=24); c.rotation_euler = (R(90), 0, 0); assign(c, 'key')
fbox(0, -6.2, 3.0, 0.5, 'dark', 'grip', y=FRONTY-0.45, sy=0.15, bev=0.05)

# ---------- lid ----------
HINGE = (0, 14.4, TOPZ + 0.45)
hinge = bpy.data.objects.new('hinge', None); bpy.context.collection.objects.link(hinge); hinge.location = HINGE
def lpart(o, loc, m):
    o.parent = hinge; o.location = loc; assign(o, m); return o
lid = cyl(1, 0.7, (0, 0, 0), rx=12.6, ry=9.6, name='lid', verts=128); lpart(lid, (0, -10.0, 0.35), 'silver'); bevel(lid, 0.25, 4)
lid_in = cyl(1, 0.2, (0, 0, 0), rx=11.6, ry=8.7, name='lidin', verts=128); lpart(lid_in, (0, -10.0, -0.02), 'lidin')
holder = cyl(2.3, 0.45, (0, 0, 0), rx=1.0, ry=0.8, name='holder', verts=64); lpart(holder, (0, -5.3, -0.2), 'dark')
hbtn = cyl(0.45, 0.2, (0, 0, 0), name='hbtn', verts=24); lpart(hbtn, (0, -5.3, -0.5), 'tray')
latch = pbox(0, 0, 0, 3.6, 1.1, 0.5, 'silver', 'latch', 0.15); latch.parent = hinge; latch.location = (0, -10.0 - 9.6 - 0.15, 0.2)
for hx in (-8.4, 8.4):
    hb = pbox(0, 0, 0, 1.5, 1.6, 1.2, 'plate', 'hingeblock', 0.12); hb.parent = hinge; hb.location = (hx, -0.2, -0.3)
    hb2 = pbox(0, 0, 0, 1.0, 1.3, 2.0, 'plate', 'hingearm', 0.1); hb2.parent = hinge; hb2.location = (hx, -0.3, -1.5)

# ---------- carry handle (arch behind the lid) ----------
_pts = []
for i in range(0, 49):
    t = math.pi * i / 48
    _pts.append((-7.0 * math.cos(t), 13.0, 1.5 + 11.0 * math.sin(t)))
_cu = bpy.data.curves.new('handlecurve', 'CURVE'); _cu.dimensions = '3D'
_sp = _cu.splines.new('POLY'); _sp.points.add(len(_pts) - 1)
for _p, (_x, _y, _z) in zip(_sp.points, _pts): _p.co = (_x, _y, _z, 1)
_cu.bevel_depth = 0.8; _cu.bevel_resolution = 8; _cu.use_fill_caps = True
hobj = bpy.data.objects.new('handle', _cu); bpy.context.collection.objects.link(hobj)
bpy.context.view_layer.objects.active = hobj
for _x in bpy.context.selected_objects: _x.select_set(False)
hobj.select_set(True); bpy.ops.object.convert(target='MESH'); assign(hobj, 'plate'); smooth(hobj)

# ---------- ground, lights, camera ----------
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, ground_z))
ground = bpy.context.active_object; assign(ground, 'ground'); ground.is_shadow_catcher = True

def sun(name, rot, energy, angle):
    d = bpy.data.lights.new(name, 'SUN'); d.energy = energy; d.angle = angle
    o = bpy.data.objects.new(name, d); bpy.context.collection.objects.link(o); o.rotation_euler = rot
sun('key', (R(52), R(8), R(28)), 1.3, R(9))
sun('fill', (R(70), 0, R(-55)), 0.5, R(25))
sun('rim', (R(-40), 0, R(160)), 0.7, R(10))
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.82, 0.82, 0.85, 1); bg.inputs['Strength'].default_value = 0.55

cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 58; cam_d.sensor_fit = 'HORIZONTAL'
cam = bpy.data.objects.new('cam', cam_d); bpy.context.collection.objects.link(cam); scene.camera = cam
cam.location = (0, -58, 27)
target = Vector((0, 2, 6)); cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()

scene.render.engine = 'CYCLES'; scene.cycles.samples = SAMPLES; scene.cycles.use_denoising = True
scene.cycles.device = 'CPU'
scene.render.resolution_x = W; scene.render.resolution_y = H; scene.render.resolution_percentage = 100
scene.render.film_transparent = (quality == 'final')
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Standard'

# ---------- hotspot coords ----------
def pix(v):
    c = world_to_camera_view(scene, cam, v)
    return [round(c.x * 590, 1), round((1 - c.y) * 830, 1)]
def rect_of(points):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    return dict(x=round(min(xs), 1), y=round(min(ys), 1), w=round(max(xs)-min(xs), 1), h=round(max(ys)-min(ys), 1))
def panel_pts(x, y, hw, hh, z=0.9):
    bpy.context.view_layer.update()
    return [pix(panel.matrix_world @ Vector((x+sx*hw, y+sy*hh, z))) for sx in (-1, 1) for sy in (-1, 1)]

info = {}
def collect(state):
    bpy.context.view_layer.update()
    d = {}
    d['lcd'] = rect_of(panel_pts(-1.9, 2.6, 2.7, 0.9, 0.5))
    for kn, (x, y) in keypos.items(): d['key_'+kn] = rect_of(panel_pts(x, y, 0.95, 0.75, 0.9))
    for i, (x, y) in enumerate(ovals): d[f'oval{i}'] = rect_of(panel_pts(x, y, 0.85, 0.46, 0.6))
    d['knob'] = rect_of(panel_pts(3.3, 2.6, 1.55, 1.55, 1.0))
    lw = lambda o, v: o.matrix_world @ Vector(v)
    d['latch'] = rect_of([pix(lw(latch, (sx*1.8, sy*0.55, 0.3))) for sx in (-1, 1) for sy in (-1, 1)])
    pts = []
    for a in range(0, 360, 10):
        t = R(a); pts.append(pix(lw(lid, (math.cos(t)*12.6, math.sin(t)*9.6, 0.5))))
    d['lid'] = rect_of(pts)
    # disc ellipse on the platter (radius 7.9 at z=5.9) -> centre + radii
    dp = [pix(Vector((math.cos(R(a))*7.7, 4.5 + math.sin(R(a))*7.7, 4.8))) for a in range(0, 360, 5)]
    r = rect_of(dp); d['disc'] = dict(cx=round(r['x']+r['w']/2, 1), cy=round(r['y']+r['h']/2, 1), rx=round(r['w']/2, 1), ry=round(r['h']/2, 1))
    d['spindle'] = pix(Vector((0, 4.5, 5.5)))
    info[state] = d

os.makedirs(OUT, exist_ok=True)
for state, ang in (('closed', 0), ('open', -104)):
    hinge.rotation_euler = (R(ang), 0, 0); bpy.context.view_layer.update()
    collect(state)
    scene.render.filepath = os.path.join(OUT, f'b_{state}.png')
    if quality != 'export': bpy.ops.render.render(write_still=True)
if quality != 'export': json.dump(info, open(os.path.join(OUT, 'hotspots.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'boombox.blend'))
print('DONE')
