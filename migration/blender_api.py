"""The Blender adapter's explicit call and property surface."""

PLACEMENT = {"location", "rotation", "scale"}
BLENDER = {
    "bpy.ops.wm.read_factory_settings": {"use_empty"},
    "bpy.ops.wm.save_as_mainfile": {"filepath"},
    "bpy.ops.import_scene.gltf": {"filepath"},
    "bpy.ops.import_scene.fbx": {"filepath"},
    "bpy.ops.export_scene.gltf": {"filepath", "export_format"},
    "bpy.ops.object.camera_add": PLACEMENT,
    "bpy.ops.object.light_add": PLACEMENT | {"type"},
    "bpy.ops.object.empty_add": PLACEMENT,
    "bpy.ops.object.select_all": {"action"},
    "bpy.ops.object.delete": set(),
    "bpy.ops.object.duplicate": set(),
    "bpy.ops.object.shade_smooth": set(),
    "bpy.ops.object.shade_flat": set(),
    "bpy.ops.transform.translate": {"value"},
    "bpy.ops.transform.resize": {"value"},
    "bpy.context.object.keyframe_insert": {"data_path", "frame"},
    "bpy.context.object.keyframe_delete": {"data_path", "frame"},
}
for primitive, options in {
    "cube": "size",
    "plane": "size",
    "grid": "size x_subdivisions y_subdivisions",
    "uv_sphere": "segments ring_count radius",
    "ico_sphere": "subdivisions radius",
    "cylinder": "vertices radius depth end_fill_type",
    "cone": "vertices radius1 radius2 depth end_fill_type",
    "torus": "major_segments minor_segments major_radius minor_radius",
}.items():
    BLENDER[f"bpy.ops.mesh.primitive_{primitive}_add"] = PLACEMENT | set(options.split())

BLENDER_READS = {
    "bpy.data.materials", "bpy.data.objects", "bpy.context.object",
    "bpy.context.active_object", "bpy.context.scene.objects", "bpy.context.scene.frame_current",
}
BLENDER_WRITES = {
    "bpy.context.scene.frame_current", "bpy.context.scene.render.resolution_x",
    "bpy.context.scene.render.resolution_y", "bpy.context.scene.render.resolution_percentage",
    "bpy.context.scene.render.film_transparent", "bpy.context.object.data.energy",
    "bpy.context.object.data.lens",
}
BLENDER_WRITES.update("bpy.context.object."+k for k in ("location", "rotation_euler", "scale", "name"))
