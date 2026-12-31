"""Small bpy adapter inside a fresh standard Blender process."""
import json
import os
import socket
import subprocess
import sys
import bpy

from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_api import BLENDER, BLENDER_WRITES


def save_new(op, options):
    """Publish a finished single-file export only if its destination is free."""
    path = Path(options["filepath"]).absolute()
    export = op == "ops.export_scene.gltf"
    if export and options.get("export_format", "GLB") != "GLB":
        raise ValueError("standard host supports GLB exports only")
    if path.suffix.lower() != (".glb" if export else ".blend"):
        raise ValueError("wrong export extension")
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        staged = Path(folder) / path.name
        if export:
            result = bpy.ops.export_scene.gltf(filepath=str(staged), export_format="GLB")
        else:
            result = bpy.ops.wm.save_as_mainfile(filepath=str(staged), copy=True)
        if "FINISHED" not in result:
            raise RuntimeError(op+" failed")
        os.link(staged, path)
    return ["FINISHED"]


def material(m):
    nodes = []
    if m.node_tree:
        for node in m.node_tree.nodes:
            inputs = {}
            if node.type == "BSDF_PRINCIPLED":
                r = node.inputs["Roughness"]
                inputs["Roughness"] = dict(default_value=r.default_value, links=[True for _ in r.links])
            nodes.append(dict(type=node.type, inputs=inputs))
    return dict(name=m.name, use_nodes=m.use_nodes, node_tree=dict(nodes=nodes))


def describe(obj):
    if obj is None:
        return None
    data = {}
    if obj.type == "MESH":
        data["vertices"] = [dict(index=v.index, co=list(v.co)) for v in obj.data.vertices]
        data["polygons"] = [dict(index=p.index, vertices=list(p.vertices)) for p in obj.data.polygons]
    elif obj.type == "LIGHT":
        data["energy"] = obj.data.energy
    elif obj.type == "CAMERA":
        data["lens"] = obj.data.lens
    return dict(name=obj.name, type=obj.type, location=list(obj.location), dimensions=list(obj.dimensions),
                rotation_euler=list(obj.rotation_euler), scale=list(obj.scale), data=data)


def request(op, args):
    if op == "data.materials":
        return [material(m) for m in bpy.data.materials]
    if op in ("data.objects", "context.scene.objects"):
        objects = bpy.data.objects if op == "data.objects" else bpy.context.scene.objects
        return [describe(o) for o in objects]
    if op in ("context.object", "context.active_object"):
        return describe(bpy.context.object)
    if op == "context.scene.frame_current" and not args:
        return bpy.context.scene.frame_current
    if "bpy."+op in BLENDER_WRITES:
        target = bpy
        *attrs, key = op.split(".")
        for attr in attrs:
            target = getattr(target, attr)
        setattr(target, key, args[0])
        bpy.context.view_layer.update()
        return None
    allowed = BLENDER.get("bpy."+op)
    if allowed is None or set(args[0])-allowed:
        raise ValueError("unsupported bpy operation")
    if op in ("ops.wm.save_as_mainfile", "ops.export_scene.gltf"):
        return save_new(op, args[0])
    fn = bpy
    for attr in op.split("."):
        fn = getattr(fn, attr)
    result = fn(**args[0])
    if isinstance(result, bool):
        return result
    if "FINISHED" not in result:
        raise RuntimeError(op+" failed")
    return ["FINISHED"]


binary, *args = sys.argv[sys.argv.index("--")+1:]
# Only the inherited socket carries requests. stdout is ordinary application data.
MAX_FRAME = 8 * 1024 * 1024
host, peer = socket.socketpair()
with host, peer:
    env = dict(os.environ, PYBLOOD_BLENDER_FD=str(peer.fileno()))
    with subprocess.Popen([os.path.abspath(binary), "--", *args], env=env,
                          pass_fds=(peer.fileno(),), stdin=subprocess.DEVNULL) as child:
        peer.close()
        try:
            with host.makefile("rwb") as channel:
                while line := channel.readline(MAX_FRAME + 1):
                    if len(line) > MAX_FRAME or not line.endswith(b"\n"):
                        raise ValueError("invalid Blender request frame")
                    try:
                        op, data = line.decode("utf-8").split(" ", 1)
                        answer = json.dumps(request(op, json.loads(data)), allow_nan=False)
                    except Exception as exc:
                        answer = "!" + " ".join(str(exc).splitlines())
                    payload = answer.encode("utf-8")
                    if len(payload) >= MAX_FRAME:
                        payload = b"!Blender response exceeds 8 MiB"
                    channel.write(payload + b"\n")
                    channel.flush()
        except BaseException:
            child.kill()
            raise
        if child.wait():
            raise RuntimeError("native script exited with status %s" % child.returncode)
