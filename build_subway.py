#!/usr/bin/env python3
"""
Procedural late-1980s underground subway carriage (19 m long).
Blender 5.3 (bpy). Saves /srv/blender/subway/subway_carriage.blend
Axis: Y = length (-9.5..9.5), X = width (interior +/-1.36), Z up (floor 0, ceiling 2.35).
Camera: 35mm, Z=1.60, travels +Y along the center aisle over 240 frames @ 24fps.
"""
import bpy, bmesh, math, random, os
from mathutils import Vector

random.seed(1987)
OUT_DIR = "/srv/blender/subway"
PREVIEW_DIR = "/srv/blender/subway_preview"
BLEND_PATH = os.path.join(OUT_DIR, "subway_carriage.blend")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

L = 19.0; HALF_L = L / 2.0
HW = 1.36; H = 2.35; WT = 0.06
DOOR_Y = [-5.8, 0.0, 5.8]
DOOR_FRAME_HALF = 0.735
BENCH_Y = [(-9.20, -6.62), (-4.98, -0.82), (0.82, 4.98), (6.62, 9.20)]
SIDE_WINDOW_Y = [-8.0, -3.9, -1.9, 1.9, 3.9, 8.0]
POLE_Y = [-6.60, -5.00, -0.79, 0.79, 5.00, 6.60]

# ---------------------------------------------------------------- mesh helpers
def link(obj):
    scene.collection.objects.link(obj)
    return obj

def add_mesh_obj(name, verts, faces, mat=None, smooth=False, recalc=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    if recalc:
        bm = bmesh.new(); bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh); bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    if mat:
        mesh.materials.append(mat)
    return link(bpy.data.objects.new(name, mesh))

def add_box(name, center, size, mat=None, bevel=0.0, seg=2, smooth=False):
    cx, cy, cz = center; sx, sy, sz = size
    x0, x1 = cx - sx/2, cx + sx/2
    y0, y1 = cy - sy/2, cy + sy/2
    z0, z1 = cz - sz/2, cz + sz/2
    verts = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
             (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    obj = add_mesh_obj(name, verts, faces, mat, smooth=False)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width = bevel; m.segments = seg
        m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40)
        for p in obj.data.polygons:
            p.use_smooth = True
        wn = obj.modifiers.new("WeightedNormals", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    return obj

def add_cylinder(name, p0, p1, radius, mat=None, segs=24, caps=True):
    p0 = Vector(p0); p1 = Vector(p1)
    axis = p1 - p0; length = axis.length
    if length < 1e-7:
        return None
    z = axis.normalized()
    up = Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((1, 0, 0))
    x = z.cross(up).normalized(); y = z.cross(x).normalized()
    verts = []
    for base in (p0, p1):
        for i in range(segs):
            a = 2 * math.pi * i / segs
            verts.append(tuple(base + x * (math.cos(a) * radius) + y * (math.sin(a) * radius)))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((i, j, segs + j, segs + i))
    if caps:
        faces.append(tuple(reversed(range(segs))))
        faces.append(tuple(range(segs, 2 * segs)))
    obj = add_mesh_obj(name, verts, faces, mat, smooth=False)
    for p in obj.data.polygons:
        if len(p.vertices) == 4:
            p.use_smooth = True
    return obj

def rounded_rect_pts(w, h, r, n=7):
    r = max(0.002, min(r, w/2 - 1e-4, h/2 - 1e-4))
    pts = []
    corners = [(w/2 - r, h/2 - r, 0), (-w/2 + r, h/2 - r, 90),
               (-w/2 + r, -h/2 + r, 180), (w/2 - r, -h/2 + r, 270)]
    for cx, cy, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def make_point_fn(origin, u_axis, v_axis, n_axis):
    O = Vector(origin); U = Vector(u_axis); V = Vector(v_axis); N = Vector(n_axis)
    def fn(u, v, w=0.0):
        return O + U * u + V * v + N * w
    return fn

def add_surface_poly(name, pts_uv, origin, u_axis, v_axis, n_axis, w, mat):
    P = make_point_fn(origin, u_axis, v_axis, n_axis)
    N = Vector(n_axis)
    # ensure face normal along inward normal
    a = Vector(pts_uv[0]); b = Vector(pts_uv[1]); c = Vector(pts_uv[2])
    # compute normal in world from first corner
    p0 = P(a.x, a.y, w); p1 = P(b.x, b.y, w); p2 = P(c.x, c.y, w)
    nrm = (p1 - p0).cross(p2 - p0)
    pts = list(pts_uv)
    if nrm.dot(N) < 0:
        pts = list(reversed(pts))
    verts = [tuple(P(u, v, w)) for u, v in pts]
    return add_mesh_obj(name, verts, [tuple(range(len(verts)))], mat, smooth=False, recalc=False)

def add_window(name, origin, u_axis, v_axis, n_axis, w_win, h_win, r_corner,
               glass_mat, rubber_mat, ring_w=0.042, protrude=0.024, embed=0.012,
               glass_offset=0.005):
    P = make_point_fn(origin, u_axis, v_axis, n_axis)
    outer = rounded_rect_pts(w_win, h_win, r_corner)
    inner = rounded_rect_pts(w_win - 2*ring_w, h_win - 2*ring_w, max(r_corner - ring_w, 0.012))
    M = len(outer)
    w_front = protrude; w_back = -embed
    verts = []
    for u, v in outer: verts.append(tuple(P(u, v, w_front)))   # 0..M-1
    for u, v in inner: verts.append(tuple(P(u, v, w_front)))   # M..2M-1
    for u, v in outer: verts.append(tuple(P(u, v, w_back)))    # 2M..3M-1
    for u, v in inner: verts.append(tuple(P(u, v, w_back)))    # 3M..4M-1
    faces = []
    for i in range(M):
        j = (i + 1) % M
        a, b = i, j
        c, d = M + j, M + i
        faces.append((a, b, c, d))                              # front ring
        a, b = 2*M + i, 2*M + j
        c, d = 3*M + j, 3*M + i
        faces.append((a, d, c, b))                              # back ring
        faces.append((i, 2*M + i, 2*M + j, j))                  # outer wall
        faces.append((M + i, M + j, 3*M + j, 3*M + i))          # inner wall
    ring = add_mesh_obj(name + "_gasket", verts, faces, rubber_mat, smooth=False, recalc=True)
    # glass pane slightly larger than the gasket opening so no gap shows
    g_w = w_win - 2*ring_w + 2*0.008
    g_h = h_win - 2*ring_w + 2*0.008
    g_r = max(r_corner - ring_w + 0.004, 0.010)
    gp = rounded_rect_pts(g_w, g_h, g_r)
    glass = add_surface_poly(name + "_glass", gp, origin, u_axis, v_axis, n_axis,
                             glass_offset, glass_mat)
    return ring, glass

# ---------------------------------------------------------------- shader helpers
def make_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    return m, nt, bsdf

def si(node, name, val):
    if name in node.inputs:
        node.inputs[name].default_value = val
    else:
        print("WARN missing input:", name)

def nout(node, names):
    for nm in names:
        if nm in node.outputs:
            return node.outputs[nm]
    return node.outputs[0]

def add_noise(nt, scale, detail=4.0, roughness=0.55, distortion=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    si(n, "Scale", scale); si(n, "Detail", detail)
    si(n, "Roughness", roughness); si(n, "Distortion", distortion)
    return n

def add_ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    # stops: list of (pos, (r,g,b))
    els = cr.elements
    els[0].position = stops[0][0]; els[0].color = (*stops[0][1], 1.0)
    els[1].position = stops[-1][0]; els[1].color = (*stops[-1][1], 1.0)
    for pos, col in stops[1:-1]:
        e = els.new(pos); e.color = (*col, 1.0)
    return r

def add_maprange(nt, fmin, fmax, tmin, tmax):
    mr = nt.nodes.new("ShaderNodeMapRange")
    si(mr, "From Min", fmin); si(mr, "From Max", fmax)
    si(mr, "To Min", tmin); si(mr, "To Max", tmax)
    return mr

# ---------------------------------------------------------------- materials
def mat_enamel(name, c1, c2, rlo, rhi, bump=0.025, coat=0.25, coat_r=0.12):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 1.7, 5.0, 0.55)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = add_ramp(nt, [(0.30, c1), (0.72, c2)])
    nt.links.new(nout(n1, ["Fac", "Factor"]), ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    # roughness variation
    n2 = add_noise(nt, 9.0, 3.0, 0.5)
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.70, rlo, rhi)
    nt.links.new(nout(n2, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    # subtle enamel orange-peel bump
    n3 = add_noise(nt, 42.0, 2.0, 0.5)
    nt.links.new(tc.outputs["Object"], n3.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump")
    si(bmp, "Strength", bump); si(bmp, "Distance", 0.0025)
    nt.links.new(nout(n3, ["Fac", "Factor"]), bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    si(bsdf, "Metallic", 0.0)
    si(bsdf, "Coat Weight", coat); si(bsdf, "Coat Roughness", coat_r)
    si(bsdf, "Specular IOR Level", 0.5)
    return m

def mat_vinyl(name):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 3.2, 7.0, 0.62, 0.25)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = add_ramp(nt, [(0.28, (0.030, 0.011, 0.005)),
                         (0.55, (0.070, 0.028, 0.012)),
                         (0.78, (0.120, 0.052, 0.022))])
    nt.links.new(nout(n1, ["Fac", "Factor"]), ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    n2 = add_noise(nt, 26.0, 3.0, 0.55)
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.70, 0.28, 0.52)
    nt.links.new(nout(n2, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    # vinyl grain
    n3 = add_noise(nt, 95.0, 3.0, 0.65)
    nt.links.new(tc.outputs["Object"], n3.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump")
    si(bmp, "Strength", 0.16); si(bmp, "Distance", 0.0018)
    nt.links.new(nout(n3, ["Fac", "Factor"]), bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    si(bsdf, "Metallic", 0.0)
    si(bsdf, "Sheen Weight", 0.28); si(bsdf, "Sheen Roughness", 0.38)
    si(bsdf, "Coat Weight", 0.12); si(bsdf, "Coat Roughness", 0.24)
    si(bsdf, "Specular IOR Level", 0.5)
    return m

def mat_steel(name, base1=(0.56, 0.57, 0.59), base2=(0.78, 0.79, 0.81),
              rlo=0.16, rhi=0.31, bump=0.012):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 2.5, 4.0, 0.5)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = add_ramp(nt, [(0.30, base1), (0.72, base2)])
    nt.links.new(nout(n1, ["Fac", "Factor"]), ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    n2 = add_noise(nt, 13.0, 3.0, 0.55)
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.70, rlo, rhi)
    nt.links.new(nout(n2, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    n3 = add_noise(nt, 65.0, 2.0, 0.5)
    nt.links.new(tc.outputs["Object"], n3.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump")
    si(bmp, "Strength", bump); si(bmp, "Distance", 0.001)
    nt.links.new(nout(n3, ["Fac", "Factor"]), bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    si(bsdf, "Metallic", 1.0)
    si(bsdf, "Anisotropic", 0.25)
    return m

def mat_rubber(name):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 12.0, 4.0, 0.6)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = add_ramp(nt, [(0.32, (0.009, 0.009, 0.010)), (0.72, (0.026, 0.024, 0.022))])
    nt.links.new(nout(n1, ["Fac", "Factor"]), ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    n2 = add_noise(nt, 55.0, 3.0, 0.6)
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.70, 0.68, 0.86)
    nt.links.new(nout(n2, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    bmp = nt.nodes.new("ShaderNodeBump")
    si(bmp, "Strength", 0.12); si(bmp, "Distance", 0.0015)
    nt.links.new(nout(n2, ["Fac", "Factor"]), bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    si(bsdf, "Metallic", 0.0); si(bsdf, "Specular IOR Level", 0.35)
    return m

def mat_glass(name):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 6.0, 3.0, 0.55)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.72, 0.025, 0.085)
    nt.links.new(nout(n1, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    si(bsdf, "Base Color", (0.0045, 0.0060, 0.0080, 1.0))
    si(bsdf, "Metallic", 0.0)
    si(bsdf, "IOR", 1.52)
    si(bsdf, "Coat Weight", 0.85); si(bsdf, "Coat Roughness", 0.015)
    si(bsdf, "Specular IOR Level", 0.6)
    return m

def mat_floor(name):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 1.6, 5.0, 0.55, 0.15)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    base = add_ramp(nt, [(0.28, (0.055, 0.059, 0.052)),
                         (0.55, (0.108, 0.112, 0.096)),
                         (0.78, (0.175, 0.168, 0.136))])
    nt.links.new(nout(n1, ["Fac", "Factor"]), base.inputs["Fac"])
    # speckled vinyl chips
    n2 = add_noise(nt, 85.0, 2.0, 0.5)
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    speck = add_ramp(nt, [(0.61, (0.0, 0.0, 0.0)), (0.69, (1.0, 1.0, 1.0))])
    nt.links.new(nout(n2, ["Fac", "Factor"]), speck.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color2"].default_value = (0.42, 0.38, 0.29, 1.0)
    nt.links.new(speck.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(base.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    n3 = add_noise(nt, 5.0, 4.0, 0.55)
    nt.links.new(tc.outputs["Object"], n3.inputs["Vector"])
    mr = add_maprange(nt, 0.32, 0.70, 0.36, 0.58)
    nt.links.new(nout(n3, ["Fac", "Factor"]), mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    n4 = add_noise(nt, 130.0, 2.0, 0.5)
    nt.links.new(tc.outputs["Object"], n4.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump")
    si(bmp, "Strength", 0.06); si(bmp, "Distance", 0.0012)
    nt.links.new(nout(n4, ["Fac", "Factor"]), bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    si(bsdf, "Metallic", 0.0); si(bsdf, "Specular IOR Level", 0.5)
    return m

def mat_fluorescent(name, strength, warm=(1.0, 0.78, 0.48), hot=(0.92, 0.65, 0.35)):
    m, nt, bsdf = make_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = add_noise(nt, 4.0, 4.0, 0.55)
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    basec = add_ramp(nt, [(0.3, (0.72, 0.64, 0.46)), (0.7, (0.90, 0.84, 0.66))])
    nt.links.new(nout(n1, ["Fac", "Factor"]), basec.inputs["Fac"])
    nt.links.new(basec.outputs["Color"], bsdf.inputs["Base Color"])
    emit = add_ramp(nt, [(0.25, hot), (0.72, warm)])
    nt.links.new(nout(n1, ["Fac", "Factor"]), emit.inputs["Fac"])
    nt.links.new(emit.outputs["Color"], bsdf.inputs["Emission Color"])
    si(bsdf, "Emission Strength", strength)
    si(bsdf, "Roughness", 0.42); si(bsdf, "Metallic", 0.0)
    return m

def mat_simple(name, base, metallic=0.0, roughness=0.5):
    m, nt, bsdf = make_mat(name)
    si(bsdf, "Base Color", (*base, 1.0))
    si(bsdf, "Metallic", metallic)
    si(bsdf, "Roughness", roughness)
    return m

# -- material instances
M_WALL = mat_enamel("IvoryEnamel_Wall", (0.60, 0.52, 0.36), (0.82, 0.73, 0.54),
                    0.22, 0.42, bump=0.022, coat=0.28)
M_DOOR = mat_enamel("IvoryEnamel_Door", (0.55, 0.48, 0.33), (0.78, 0.69, 0.50),
                    0.26, 0.46, bump=0.028, coat=0.22)
M_CEIL = mat_enamel("AgedIvory_Ceiling", (0.58, 0.52, 0.38), (0.80, 0.72, 0.54),
                    0.36, 0.56, bump=0.045, coat=0.08)
M_VINYL = mat_vinyl("DarkBrownVinyl")
M_STEEL = mat_steel("StainlessSteel")
M_BRUSHED = mat_steel("BrushedAluminium", (0.52, 0.53, 0.55), (0.70, 0.71, 0.72),
                      0.28, 0.42, bump=0.02)
M_RUBBER = mat_rubber("BlackRubber")
M_GLASS = mat_glass("TunnelWindowGlass")
M_FLOOR = mat_floor("SpeckledVinylFloor")
M_SEAM = mat_simple("PanelSeamDark", (0.012, 0.010, 0.009), 0.0, 0.62)
M_DARKMETAL = mat_simple("DarkPaintedMetal", (0.045, 0.045, 0.043), 0.55, 0.48)
M_STRAP = mat_simple("DarkBrownStrapVinyl", (0.024, 0.013, 0.008), 0.0, 0.34)
M_NAVY = mat_simple("CarPlateNavy", (0.010, 0.018, 0.035), 0.3, 0.35)
M_BLACK = mat_simple("DeepBlack", (0.004, 0.004, 0.004), 0.0, 0.7)

# ---------------------------------------------------------------- room shell
add_box("Floor_Slab", (0, 0, -0.042), (2*(HW+WT), L + 2*WT, 0.06), M_BLACK)
add_box("Floor_Lino", (0, 0, -0.006), (2*HW, L, 0.012), M_FLOOR)
add_box("Ceiling_Slab", (0, 0, H + WT/2), (2*(HW+WT), L + 2*WT, WT), M_CEIL)
for s in (1, -1):
    add_box(f"SideWall_{s}", (s*(HW + WT/2), 0, H/2),
            (WT, L + 2*WT, H), M_WALL)
for sy in (1, -1):
    add_box(f"EndWall_{sy}", (0, sy*(HALF_L + WT/2), H/2),
            (2*(HW+WT), WT, H), M_WALL)

# wall panel seams + trim rails
for s in (1, -1):
    for i in range(1, 20):
        y = -HALF_L + i * (L / 20.0)
        add_box(f"WallSeam_{s}_{i}", (s*(HW - 0.002), y, 1.225),
                (0.004, 0.006, 2.21), M_SEAM)
    add_box(f"Baseboard_{s}", (s*(HW - 0.006), 0, 0.06),
            (0.012, L - 0.02, 0.12), M_BRUSHED)
    add_box(f"WallTrim_{s}", (s*(HW - 0.009), 0, 0.80),
            (0.018, L - 0.04, 0.04), M_BRUSHED)
    add_box(f"WallUpperTrim_{s}", (s*(HW - 0.007), 0, 2.02),
            (0.014, L - 0.04, 0.022), M_BRUSHED)

# floor tile seams
for i in range(1, 20):
    y = -HALF_L + i * (L / 20.0)
    add_box(f"FloorSeamY_{i}", (0, y, 0.0012),
            (2*HW - 0.02, 0.004, 0.0024), M_SEAM)
for j, x in enumerate((-0.68, 0.0, 0.68)):
    add_box(f"FloorSeamX_{j}", (x, 0, 0.0012),
            (0.004, L - 0.04, 0.0024), M_SEAM)

# ---------------------------------------------------------------- side windows
for s in (1, -1):
    for yc in SIDE_WINDOW_Y:
        add_window(f"SideWindow_{s}_{yc}", (s*HW, yc, 1.52),
                   (0, 1, 0), (0, 0, 1), (-s, 0, 0),
                   w_win=1.35, h_win=0.76, r_corner=0.19,
                   glass_mat=M_GLASS, rubber_mat=M_RUBBER,
                   ring_w=0.044, protrude=0.024, embed=0.012, glass_offset=0.004)
        add_box(f"WindowSill_{s}_{yc}", (s*(HW - 0.006), yc, 1.113),
                (0.014, 1.48, 0.022), M_BRUSHED, bevel=0.003)

# ---------------------------------------------------------------- side doors
def build_side_door(s, yc):
    # heavy rubber door frame
    for k in (-1, 1):
        add_box(f"DoorFrameV_{s}_{yc}_{k}", (s*(HW - 0.022), yc + k*0.735, 0.985),
                (0.035, 0.045, 1.98), M_RUBBER)
    add_box(f"DoorFrameH_{s}_{yc}", (s*(HW - 0.022), yc, 1.975),
            (0.035, 1.515, 0.052), M_RUBBER)
    # threshold
    add_box(f"DoorThreshold_{s}_{yc}", (s*(HW - 0.10), yc, 0.004),
            (0.20, 1.42, 0.008), M_BRUSHED, bevel=0.002)
    # two sliding leaves
    for k in (-1, 1):
        ly = yc + k * 0.356
        add_box(f"DoorLeaf_{s}_{yc}_{k}", (s*(HW - 0.008), ly, 0.975),
                (0.032, 0.70, 1.93), M_DOOR, bevel=0.006, seg=2)
        add_box(f"DoorKick_{s}_{yc}_{k}", (s*(HW - 0.028), ly, 0.16),
                (0.008, 0.63, 0.24), M_STEEL, bevel=0.003)
        add_window(f"DoorWindow_{s}_{yc}_{k}", (s*(HW - 0.024), ly, 1.50),
                   (0, 1, 0), (0, 0, 1), (-s, 0, 0),
                   w_win=0.38, h_win=0.56, r_corner=0.095,
                   glass_mat=M_GLASS, rubber_mat=M_RUBBER,
                   ring_w=0.020, protrude=0.014, embed=0.008, glass_offset=0.003)
    # centre rubber meeting seal
    add_box(f"DoorCentreSeal_{s}_{yc}", (s*(HW - 0.029), yc, 0.98),
            (0.012, 0.032, 1.90), M_RUBBER)

for s in (1, -1):
    for yc in DOOR_Y:
        build_side_door(s, yc)

# ---------------------------------------------------------------- end walls + doors
def build_end_wall(sy):
    for x in (-1.10, -0.72, 0.72, 1.10):
        add_box(f"EndSeam_{sy}_{x}", (x, sy*(HALF_L - 0.002), 1.225),
                (0.006, 0.004, 2.21), M_SEAM)
    add_box(f"EndBase_{sy}", (0, sy*(HALF_L - 0.006), 0.06),
            (2*HW - 0.02, 0.012, 0.12), M_BRUSHED)
    add_box(f"EndTrim_{sy}", (0, sy*(HALF_L - 0.009), 0.80),
            (2*HW - 0.04, 0.018, 0.04), M_BRUSHED)
    add_box(f"EndUpperTrim_{sy}", (0, sy*(HALF_L - 0.007), 2.02),
            (2*HW - 0.04, 0.014, 0.022), M_BRUSHED)
    # door leaf
    add_box(f"EndDoorLeaf_{sy}", (0, sy*(HALF_L - 0.008), 0.975),
            (0.95, 0.032, 1.93), M_DOOR, bevel=0.006, seg=2)
    add_box(f"EndDoorKick_{sy}", (0, sy*(HALF_L - 0.028), 0.16),
            (0.86, 0.008, 0.24), M_STEEL, bevel=0.003)
    # rubber frame
    for k in (-1, 1):
        add_box(f"EndFrameV_{sy}_{k}", (k*0.515, sy*(HALF_L - 0.022), 0.985),
                (0.045, 0.035, 1.98), M_RUBBER)
    add_box(f"EndFrameH_{sy}", (0, sy*(HALF_L - 0.022), 1.975),
            (1.075, 0.035, 0.052), M_RUBBER)
    # door window
    add_window(f"EndDoorWindow_{sy}", (0, sy*(HALF_L - 0.024), 1.50),
               (1, 0, 0), (0, 0, 1), (0, -sy, 0),
               w_win=0.38, h_win=0.52, r_corner=0.09,
               glass_mat=M_GLASS, rubber_mat=M_RUBBER,
               ring_w=0.020, protrude=0.014, embed=0.008, glass_offset=0.003)
    # grab handle
    hx = 0.33
    add_cylinder(f"EndHandle_{sy}", (hx, sy*(HALF_L - 0.079), 0.93),
                 (hx, sy*(HALF_L - 0.079), 1.23), 0.013, M_STEEL, segs=18)
    for z in (0.965, 1.195):
        add_cylinder(f"EndHandlePost_{sy}_{z}",
                     (hx, sy*(HALF_L - 0.024), z),
                     (hx, sy*(HALF_L - 0.079), z), 0.009, M_STEEL, segs=14)
    # car number plate + digits
    add_box(f"NumberPlate_{sy}", (0, sy*(HALF_L - 0.008), 2.16),
            (0.46, 0.012, 0.115), M_NAVY, bevel=0.005, seg=2)
    cu = bpy.data.curves.new(f"CarNumberText_{sy}", type='FONT')
    cu.body = "4172"
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.size = 0.080; cu.extrude = 0.0015
    tol = bpy.data.objects.new(f"CarNumber_{sy}", cu)
    link(tol)
    tol.location = (0, sy*(HALF_L - 0.0155), 2.158)
    tol.rotation_euler = (sy * math.pi / 2.0, 0, 0)
    cu.materials.append(M_STEEL)

for sy in (1, -1):
    build_end_wall(sy)

# ---------------------------------------------------------------- seating
for (y0, y1) in BENCH_Y:  # placeholder no-op to keep structure clear
    pass

for s in (1, -1):
    for bi, (y0, y1) in enumerate(BENCH_Y):
        length = y1 - y0
        # bench plinth / base frame
        add_box(f"BenchBase_{s}_{bi}", (s*(HW - 0.22), (y0+y1)/2, 0.2375),
                (0.40, length - 0.02, 0.315), M_DARKMETAL, bevel=0.008)
        n = max(1, int(round(length / 0.47)))
        sw = length / n
        for i in range(n):
            cy = y0 + (i + 0.5) * sw
            cw = sw - 0.012
            # seat cushion
            add_box(f"SeatCushion_{s}_{bi}_{i}", (s*(HW - 0.25), cy, 0.445),
                    (0.46, cw, 0.10), M_VINYL, bevel=0.028, seg=3)
            # backrest cushion
            add_box(f"SeatBack_{s}_{bi}_{i}", (s*(HW - 0.048), cy, 0.76),
                    (0.092, cw, 0.54), M_VINYL, bevel=0.025, seg=3)
        # stainless grab rail along the top of the seat back
        rx = s * (HW - 0.055)
        add_cylinder(f"SeatRail_{s}_{bi}", (rx, y0 + 0.04, 1.065),
                     (rx, y1 - 0.04, 1.065), 0.016, M_STEEL, segs=20)
        for k, t in enumerate((0.10, 0.5, 0.90)):
            by = y0 + t * (y1 - y0)
            add_cylinder(f"SeatRailBracket_{s}_{bi}_{k}",
                         (s*HW, by, 1.065), (rx, by, 1.065), 0.008, M_STEEL, segs=12)

# vertical stanchion poles
for s in (1, -1):
    for y in POLE_Y:
        px = s * 0.86
        add_cylinder(f"Pole_{s}_{y}", (px, y, 0.0), (px, y, H), 0.019, M_STEEL, segs=20)
        add_cylinder(f"PoleFlangeFloor_{s}_{y}", (px, y, 0.0), (px, y, 0.012),
                     0.036, M_STEEL, segs=20)
        add_cylinder(f"PoleFlangeCeil_{s}_{y}", (px, y, H - 0.012), (px, y, H),
                     0.036, M_STEEL, segs=20)

# ---------------------------------------------------------------- overhead rails + straps
def add_torus_xz(name, center, R, r, mat, major_seg=20, minor_seg=8):
    cx, cy, cz = center
    verts = []
    for i in range(major_seg):
        u = 2 * math.pi * i / major_seg
        cu, su = math.cos(u), math.sin(u)
        for j in range(minor_seg):
            v = 2 * math.pi * j / minor_seg
            cv, sv = math.cos(v), math.sin(v)
            x = cx + (R + r * cv) * cu
            y = cy + r * sv
            z = cz + (R + r * cv) * su
            verts.append((x, y, z))
    faces = []
    for i in range(major_seg):
        i2 = (i + 1) % major_seg
        for j in range(minor_seg):
            j2 = (j + 1) % minor_seg
            faces.append((i*minor_seg + j, i2*minor_seg + j,
                          i2*minor_seg + j2, i*minor_seg + j2))
    obj = add_mesh_obj(name, verts, faces, mat, smooth=True, recalc=True)
    return obj

STRAP_Y = [-8.25, -6.75, -5.25, -3.75, -2.25, -0.60, 0.75, 2.25, 3.75, 5.25, 6.75, 8.25]
for s in (1, -1):
    rail_x = s * 0.72
    add_cylinder(f"OverheadRail_{s}", (rail_x, -HALF_L + 0.25, 1.985),
                 (rail_x, HALF_L - 0.25, 1.985), 0.015, M_STEEL, segs=20)
    for i in range(13):
        y = -9.0 + i * 1.5
        add_cylinder(f"RailSupport_{s}_{i}", (rail_x, y, 1.985),
                     (rail_x, y, H), 0.009, M_STEEL, segs=12)
        add_cylinder(f"RailFlange_{s}_{i}", (rail_x, y, H - 0.008),
                     (rail_x, y, H), 0.026, M_STEEL, segs=16)
        add_cylinder(f"RailClamp_{s}_{i}", (rail_x, y - 0.022, 1.985),
                     (rail_x, y + 0.022, 1.985), 0.019, M_STEEL, segs=16)
    for sidx, y in enumerate(STRAP_Y):
        length = 0.125 + random.uniform(-0.012, 0.012)
        top = 1.985; bot = top - length
        add_box(f"StrapBand_{s}_{sidx}", (rail_x, y, (top + bot) / 2),
                (0.006, 0.026, length), M_STRAP)
        loop_cz = bot - 0.045
        add_torus_xz(f"StrapLoop_{s}_{sidx}", (rail_x, y, loop_cz),
                     0.052, 0.0075, M_STRAP)
        # small clamp sleeve where strap wraps rail
        add_cylinder(f"StrapClamp_{s}_{sidx}", (rail_x, y - 0.017, 1.985),
                     (rail_x, y + 0.017, 1.985), 0.020, M_STRAP, segs=16)

# ---------------------------------------------------------------- ceiling seams + vents
for j, x in enumerate((-0.95, -0.30, 0.30, 0.95)):
    add_box(f"CeilSeamLong_{j}", (x, 0, H - 0.0015),
            (0.005, L - 0.1, 0.003), M_SEAM)
for i in range(1, 20):
    y = -HALF_L + i * (L / 20.0)
    add_box(f"CeilSeamCross_{i}", (0, y, H - 0.0015),
            (2*HW - 0.04, 0.005, 0.003), M_SEAM)

for s in (1, -1):
    for vi, y in enumerate((-6.4, -2.1, 2.1, 6.4)):
        vx = s * 0.62
        add_box(f"VentFrame_{s}_{vi}", (vx, y, H - 0.006),
                (0.36, 0.26, 0.012), M_DARKMETAL, bevel=0.004)
        for k in range(5):
            yy = y - 0.10 + k * 0.05
            add_box(f"VentSlat_{s}_{vi}_{k}", (vx, yy, H - 0.016),
                    (0.31, 0.018, 0.010), M_DARKMETAL, bevel=0.002)

# ---------------------------------------------------------------- ceiling fluorescent fixtures
FIXTURE_Y = [-8.4 + i * 1.4 for i in range(13)]
FLICKER_REF = None
for i, yc in enumerate(FIXTURE_Y):
    r = random.random()
    var = random.uniform(-0.14, 0.14)
    strength = 2.9 * (1.0 + var)
    warm = (1.0, 0.76 + 0.03 * r, 0.42 + 0.05 * r)
    hot = (0.88, 0.58 + 0.03 * r, 0.26 + 0.05 * r)
    fmat = mat_fluorescent(f"AgedFluorescent_{i}", strength, warm=warm, hot=hot)
    add_box(f"FixtureHousing_{i}", (0, yc, H - 0.036),
            (0.38, 1.26, 0.072), M_DARKMETAL, bevel=0.012, seg=2)
    add_box(f"FixtureDiffuser_{i}", (0, yc, H - 0.078),
            (0.29, 1.14, 0.016), fmat, bevel=0.004, seg=2)
    # matching area light (downward facing is default -Z)
    ld = bpy.data.lights.new(f"FluoroLight_{i}", type='AREA')
    ld.shape = 'RECTANGLE'
    ld.size = 0.27; ld.size_y = 1.08
    energy = 20.0 * (1.0 + var * 0.7)
    ld.energy = energy
    ld.color = (1.0, 0.80 + 0.04 * r, 0.55 + 0.04 * r)
    lo = bpy.data.objects.new(f"FluoroLight_{i}", ld)
    link(lo)
    lo.location = (0, yc, H - 0.10)
    if i == 3:
        bsdf_f = fmat.node_tree.nodes.get("Principled BSDF")
        FLICKER_REF = (bsdf_f, strength, ld, energy)

# subtle aged-ballast flicker on fixture index 3 (around Y=-4.2)
if FLICKER_REF:
    bsdf_f, base_strength, ld, base_energy = FLICKER_REF
    esock = bsdf_f.inputs["Emission Strength"]
    for f in range(1, 241):
        factor = 1.0 + 0.025 * math.sin(f * 0.9) + 0.015 * math.sin(f * 2.3 + 1.1)
        if 57 <= f <= 79:
            fl = 0.30 + 0.65 * (0.5 + 0.5 * math.sin(f * 2.7 + 0.4))
            if f % 4 == 0:
                fl = 0.22
            factor *= fl
        esock.default_value = base_strength * factor
        esock.keyframe_insert("default_value", frame=f)
        ld.energy = base_energy * factor
        ld.keyframe_insert("energy", frame=f)

# ---------------------------------------------------------------- world
world = bpy.data.worlds.new("TunnelWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.0035, 0.0045, 0.0065, 1.0)
    bg.inputs["Strength"].default_value = 0.25
scene.world = world

# ---------------------------------------------------------------- camera (35mm, handheld dolly)
cam_data = bpy.data.cameras.new("Camera_35mm")
cam_data.lens = 35.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = 'HORIZONTAL'
cam_data.clip_start = 0.05
cam_data.clip_end = 120.0
try:
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 6.0
    cam_data.dof.aperture_fstop = 5.6
except Exception as e:
    print("DOF setup skipped:", e)
cam = bpy.data.objects.new("Camera", cam_data)
link(cam)
scene.camera = cam
cam.rotation_mode = 'XYZ'

Y_START, Y_END = -8.20, 5.80
FPS = 24
N_FRAMES = 240
for f in range(1, N_FRAMES + 1):
    tau = (f - 1) / float(FPS)          # seconds, 0..~9.96
    t = (f - 1) / float(N_FRAMES - 1)   # normalized
    base_y = Y_START + (Y_END - Y_START) * t
    # subtle handheld sway + walking bob
    sx = 0.012 * math.sin(2*math.pi*0.28*tau + 0.7) \
       + 0.007 * math.sin(2*math.pi*0.71*tau + 2.0) \
       + 0.003 * math.sin(2*math.pi*1.60*tau + 0.3)
    sz = 0.009 * math.sin(2*math.pi*0.33*tau + 1.2) \
       + 0.005 * math.sin(2*math.pi*0.92*tau + 0.4) \
       + 0.004 * math.sin(2*math.pi*1.85*tau + 2.2)
    sy = 0.012 * math.sin(2*math.pi*0.40*tau + 0.9)
    pitch = 0.0016 * math.sin(2*math.pi*0.42*tau + 0.5) \
          + 0.0009 * math.sin(2*math.pi*1.10*tau + 1.7)
    roll = 0.0022 * math.sin(2*math.pi*0.36*tau + 2.4) \
         + 0.0012 * math.sin(2*math.pi*0.95*tau + 0.2)
    yaw = 0.0028 * math.sin(2*math.pi*0.29*tau + 1.1) \
        + 0.0015 * math.sin(2*math.pi*0.68*tau + 2.8)
    cam.location = (sx, base_y + sy, 1.60 + sz)
    cam.rotation_euler = (math.radians(88.0) + pitch, roll, yaw)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)

# ---------------------------------------------------------------- render settings
scene.frame_start = 1
scene.frame_end = N_FRAMES
scene.frame_set(1)
scene.render.fps = FPS
scene.render.fps_base = 1.0
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.pixel_aspect_x = 1.0
scene.render.pixel_aspect_y = 1.0
scene.render.film_transparent = False
scene.render.use_motion_blur = False
try:
    scene.render.use_persistent_data = True
except Exception:
    pass

scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'
prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'CUDA')
scene.cycles.device = 'GPU'
scene.cycles.samples = 20
try:
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.adaptive_min_samples = 8
except Exception:
    pass
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception as e:
    print("denoiser set:", e)
try:
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
except Exception:
    pass
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.cycles.transmission_bounces = 2
scene.cycles.volume_bounces = 0
scene.cycles.transparent_max_bounces = 4
scene.cycles.caustics_reflective = False
scene.cycles.caustics_refractive = False
try:
    scene.cycles.sample_clamp_indirect = 4.0
except Exception:
    pass
try:
    scene.cycles.use_light_tree = True
except Exception:
    pass

scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    try:
        scene.view_settings.look = 'Medium High Contrast'
    except Exception:
        pass
scene.view_settings.exposure = 0.25
scene.view_settings.gamma = 1.0
scene.display_settings.display_device = 'sRGB'

# output preset: H.264 MP4 (overridden to PNG via CLI for frame rendering)
scene.render.filepath = os.path.join(PREVIEW_DIR, "subway_preview_960x540.mp4")
scene.render.image_settings.media_type = 'VIDEO'
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
try:
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
except Exception:
    pass
try:
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
except Exception:
    pass
try:
    scene.render.ffmpeg.gopsize = 24
except Exception:
    pass
scene.render.ffmpeg.audio_codec = 'NONE'

# embed source script for reproducibility
try:
    if os.path.exists(__file__):
        with open(__file__, "r") as fh:
            src = fh.read()
        txt = bpy.data.texts.new("build_subway.py")
        txt.write(src)
except Exception as e:
    print("embed script skipped:", e)

bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
print("SAVED:", BLEND_PATH)
print("OBJECTS:", len(bpy.data.objects), "MATERIALS:", len(bpy.data.materials),
      "FRAMES:", N_FRAMES, "RES:", scene.render.resolution_x, scene.render.resolution_y)
