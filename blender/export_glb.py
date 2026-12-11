import bpy, os, base64, json
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,'..')
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE,'boombox.blend'))
bpy.data.objects['hinge'].rotation_euler=(0,0,0)
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.objects:
    if o.type in ('MESH','EMPTY') and o.name!='Plane' and not o.is_shadow_catcher:
        o.select_set(True)
glb=os.path.join(OUT,'js','boombox.glb')
bpy.ops.export_scene.gltf(filepath=glb,export_format='GLB',use_selection=True,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_cameras=False,export_lights=False)
b=base64.b64encode(open(glb,'rb').read()).decode()
open(os.path.join(OUT,'js','model.js'),'w').write('window.BOOMBOX_GLB="'+b+'";')
print('EXPORTED',len(b))
names=[o.name for o in bpy.data.objects if o.type in('MESH','EMPTY')]
print('NAMES',names)
