import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=3, location=(1, 2, 3))
print("SCENE", bpy.context.object.name, bpy.context.object.dimensions[0])
bpy.ops.mesh.primitive_uv_sphere_add(radius=1)
print("OBJECTS", len(bpy.data.objects))
