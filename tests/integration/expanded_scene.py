import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_plane_add(size=4, location=(1, 2, 3))
bpy.context.object.name = "Floor"
bpy.ops.transform.translate(value=(0, 0, 1))
bpy.ops.transform.resize(value=(2, 1, 1))
print("PLANE", bpy.context.active_object.name, bpy.context.object.location[2], bpy.context.object.dimensions[0])
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1, depth=4)
bpy.ops.object.shade_smooth()
print("CYLINDER", len(bpy.context.object.data.vertices), len(bpy.context.object.data.polygons))
bpy.context.object.location = (0, 1, 2)
bpy.context.object.keyframe_insert(data_path="location", frame=1)
bpy.context.object.location = (0, 1, 5)
bpy.context.object.keyframe_insert(data_path="location", frame=10)
bpy.context.scene.frame_current = 10
print("FRAME", bpy.context.scene.frame_current, bpy.context.object.location[2])
bpy.ops.object.camera_add(location=(0, 0, 9))
bpy.context.object.data.lens = 40
print("CAMERA", bpy.context.object.type, bpy.context.object.data.lens)
bpy.ops.object.light_add(type="POINT", location=(1, 3, 4))
bpy.context.object.data.energy = 250
print("LIGHT", bpy.context.object.type, bpy.context.object.data.energy)
print("COUNT", len(bpy.context.scene.objects))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
print("EMPTY", len(bpy.data.objects))
print("@pyblood ordinary output")
