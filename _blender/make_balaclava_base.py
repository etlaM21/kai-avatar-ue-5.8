# make_balaclava_base.py
# Run in Blender's Text Editor (Alt+P). Creates a clean balaclava base mesh
# from the exported MetaHuman face, keeping armature + skin weights.

import bpy
import bmesh

SRC_NAME = "SKM_MH_CloneCharacter_FaceMesh_LOD0"
KEEP_MAT = "MI_Face_Skin_Baked_LOD0_VT"   # the skin section of LOD0
NEW_NAME = "SKM_Balaclava"
OFFSET_M = 0.003      # push-out from skin, in metres (3 mm)
THICKNESS_M = 0.002   # fabric thickness, in metres (2 mm)

src = bpy.data.objects[SRC_NAME]

# 1. Duplicate object and mesh data (parent + Armature modifier come along)
bal = src.copy()
bal.data = src.data.copy()
bal.name = bal.data.name = NEW_NAME
for coll in src.users_collection:
    coll.objects.link(bal)

# 2. Remove all shape keys (otherwise modifiers can't be applied/exported cleanly)
bal.shape_key_clear()

# 3. Keep only faces of the skin material (drops teeth, eyes, lashes, etc.)
mesh = bal.data
keep_idx = mesh.materials.find(KEEP_MAT)
assert keep_idx >= 0, f"Material slot {KEEP_MAT} not found"

bm = bmesh.new()
bm.from_mesh(mesh)
drop = [f for f in bm.faces if f.material_index != keep_idx]
bmesh.ops.delete(bm, geom=drop, context='FACES')
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context='VERTS')

# 3b. Eyelashes and tongue can share the skin material, but they are separate
#     geometry islands. Keep only the largest connected island (the head).
bm.verts.index_update()
seen = set()
islands = []
for start in bm.verts:
    if start.index in seen:
        continue
    seen.add(start.index)
    stack, island = [start], []
    while stack:
        v = stack.pop()
        island.append(v)
        for e in v.link_edges:
            o = e.other_vert(v)
            if o.index not in seen:
                seen.add(o.index)
                stack.append(o)
    islands.append(island)

islands.sort(key=len, reverse=True)
print("Island sizes (verts):", [len(i) for i in islands[:10]],
      "..." if len(islands) > 10 else "")
drop_verts = [v for island in islands[1:] for v in island]
bmesh.ops.delete(bm, geom=drop_verts, context='VERTS')

bm.to_mesh(mesh)
bm.free()

# 4. One placeholder material instead of the 18 MetaHuman slots
mat = bpy.data.materials.get("M_Balaclava") or bpy.data.materials.new("M_Balaclava")
mesh.materials.clear()
mesh.materials.append(mat)
for p in mesh.polygons:
    p.material_index = 0

# 5. Remove vertex groups with no weights left (keeps the armature itself intact)
used = {g.group for v in mesh.vertices for g in v.groups if g.weight > 1e-6}
for name in [vg.name for vg in bal.vertex_groups if vg.index not in used]:
    bal.vertex_groups.remove(bal.vertex_groups[name])

# 6. Offset + thickness as live modifiers, placed BEFORE the Armature modifier
scale = bal.matrix_world.to_scale().x  # convert metres to the mesh's local units
disp = bal.modifiers.new("Offset", 'DISPLACE')
disp.direction = 'NORMAL'
disp.mid_level = 0.0
disp.strength = OFFSET_M / scale

sol = bal.modifiers.new("Thickness", 'SOLIDIFY')
sol.thickness = THICKNESS_M / scale
sol.offset = 1.0  # grow outward

with bpy.context.temp_override(object=bal, active_object=bal):
    bpy.ops.object.modifier_move_to_index(modifier="Offset", index=0)
    bpy.ops.object.modifier_move_to_index(modifier="Thickness", index=1)

print(f"{NEW_NAME}: {len(mesh.vertices)} verts, {len(bal.vertex_groups)} vertex groups")
