import bpy
bpy.ops.wm.open_mainfile(filepath='boombox.blend')
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH'
sc.display.shading.light='STUDIO'; sc.display.shading.color_type='OBJECT'
for o in bpy.data.objects:
    o.color={'body':(.9,.9,.2,1)}.get(o.name,(.5,.5,.5,1))
    if o.name.startswith('cap.00') and o.name[-1] in '23': o.color=(1,.4,.7,1)
    elif o.name.startswith('cap'): o.color=(.3,.9,.3,1)
bpy.data.objects['hinge'].rotation_euler=(-1.8,0,0)
sc.render.filepath='/private/tmp/claude-502/s/322159056557/scratchpad/dbg.png'
bpy.ops.render.render(write_still=True)
