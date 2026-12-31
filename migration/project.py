"""Project inventory and conversion. Never run a scanned source file."""
import argparse
import ast
import collections
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from compiler import Compiler, Blocked, MODULES, RUNTIME, NEEDS, quote

SKIP = {".venv", "venv", "__pycache__", "node_modules", "site-packages", ".git"}


def markdown(text):
    # Escape punctuation and collapse line breaks in headings and table cells.
    return "".join(c if c.isalnum() or c in " .-/" else f"&#{ord(c)};"
                   for c in " ".join(text.splitlines()))


def inventory(root):
    root = root.resolve()
    tool = shutil.which("rg")
    if tool:
        result = subprocess.run([os.path.abspath(tool), "--no-config", "--no-follow", "--files", "--null", "--glob", "*.py", "--", "."],
                                cwd=root, stdout=subprocess.PIPE)
        if result.returncode not in (0, 1):
            raise RuntimeError("rg failed to enumerate project")
        entries = [Path(os.fsdecode(x)) for x in result.stdout.split(b"\0") if x]
    else:
        entries = [p.relative_to(root) for p in root.rglob("*.py")]
    return sorted(p for p in entries if not p.is_absolute() and not any(part.startswith(".") or part in SKIP for part in p.parts)
                  and (root / p).is_file() and (root / p).resolve() == root / p)


def imports(tree, path, root):
    result = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            names = ["." * n.level + (n.module or a.name) for a in n.names]
        else:
            continue
        for mod in set(names):
            first = mod.lstrip(".").split(".")[0]
            if mod in MODULES:
                status = "native subset"
            elif mod.startswith(".") or any((d / (first+".py")).exists() or (d/first).is_dir()
                                             for d in [path.parent,root]):
                status = "local candidate"
            else:
                status = "needs binding"
            result.append({"name":mod,"line":n.lineno,"status":status})
    return sorted(result,key=lambda x:(x["line"],x["name"]))


def standalone_function(tree, fn, rel):
    if fn.args.kwarg or fn.args.vararg:
        raise Blocked(fn,"keyword-only data cannot enter the positional JSON interface")
    # Keep helpers called by a candidate, even when defined afterwards.
    defs = {n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    names = {fn.name}
    pending = [fn]
    while pending:
        for x in ast.walk(pending.pop()):
            if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load) and x.id in defs and x.id not in names:
                names.add(x.id)
                pending.append(defs[x.id])
    selected = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    # Do not pull in arbitrary dependencies or execute a module initializer.
    aliases = {}
    for n in tree.body:
        if isinstance(n,ast.Import):
            for a in n.names:
                if a.name in MODULES: aliases[a.asname or a.name] = a.name
        if isinstance(n,ast.ImportFrom) and n.module in MODULES:
            for a in n.names: aliases[a.asname or a.name] = n.module+"."+a.name
    comp = Compiler(".")
    comp.order = [dict(path=rel,tag="u0",aliases=aliases,globals=set())]
    for n in selected:
        comp.register_fn(n,"u0."+n.name,"u0")
    for key in comp.functions:
        comp.function(key)
    return selected, aliases


def bundle(selected):
    # Shared native runtime, unique function labels and one JSON-array call ABI.
    comp = Compiler(".")
    entries = []
    for i,(rel,fn,defs,aliases) in enumerate(selected):
        tag = f"u{i}"
        comp.order.append(dict(path=rel,tag=tag,aliases=aliases,globals=set()))
        for n in defs:
            comp.register_fn(n,tag+"."+n.name,tag)
        label = comp.functions[tag+"."+fn.name][0]
        entries.append((str(rel)+"::"+fn.name,label,len(fn.args.posonlyargs)+len(fn.args.args)))
    for key in comp.functions:
        comp.function(key)
    comp.open(f"priv fn dispatch(mut m: Machine, name: str, args: Vec<V>) -> V {NEEDS} fails {{ Fault }}")
    for key,label,n in entries:
        comp.open("if name == "+quote(key))
        comp.emit(f'if args.len() != {n} {{ fail error("TypeError","expected {n} arguments") }}')
        comp.emit(f"return {label}(mut m,args)?")
        comp.close()
    comp.emit('fail error("NameError",name)')
    comp.close()
    comp.open(f"priv fn run(mut m: Machine, name: str, text: str) -> str {NEEDS} fails {{ Fault }}")
    comp.emit('let data = m.builtin("json.loads",[string(text)])?')
    comp.emit('if data.k != "list" { fail error("TypeError","expected JSON array") }')
    comp.emit('let args = m.iterate(data)?')
    comp.emit('let value = dispatch(mut m,name,args)?')
    comp.emit('m.json(value,0)?')
    comp.close()
    comp.open(f"pub fn main() -> u8 {NEEDS} fails {{ std.sys.IoError }}")
    comp.emit('''let argv = std.os.args()
    if argv.len() != 2 { std.sys.Stdio.write_err_bytes("usage: functions FILE.py::name '[args]'\\n")?; return 2 }
    let m = Machine {}
    m.rng.state = std.perf.now_ns()
    let result = run(mut m,argv[0],argv[1]) catch {
        Fault { kind, message } => { std.sys.Stdio.write_err_bytes("$kind: $message\\n")?; return 1 },
    }
    std.sys.Stdio.write_out("$result\\n")?
    0''')
    comp.close()
    return comp.finish()


def verify(source, tmp, binary=None):
    (tmp/"main.blood").write_text(source)
    from package import configure
    configure(tmp)
    args = ["blood","build","translated.main","-o",str(binary)] if binary else ["blood","check"]
    p = subprocess.run(args,cwd=tmp,capture_output=True,text=True)
    return "" if not p.returncode else (p.stderr+p.stdout).strip()[:1500] or "Blood failed"


def migrate(root,out,check,build):
    root,out = root.resolve(),out.resolve()
    if root==out or root in out.parents:
        raise ValueError("choose a separate output directory outside the scanned project")
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"choose an empty output directory: {out}")
    files,selected = [],[]
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        (tmp/"package.blood").write_text('Package { name: "translated", version: "0.1.0", entry: "translated.main" }\n')
        for rel in inventory(root):
            path = root/rel
            row = {"path":str(rel), "imports":[], "functions":[], "status":"blocked"}
            files.append(row)
            try:
                tree = ast.parse(path.read_text(), str(rel))
            except (UnicodeError,SyntaxError,OSError) as exc:
                row["reason"] = str(exc)
                continue
            row["imports"] = imports(tree,path,root)
            row["main_guard"] = any(isinstance(n,ast.If) and "__name__" in ast.unparse(n.test) for n in tree.body)
            if not any(not Compiler.doc(n) and not isinstance(n,ast.Pass) for n in tree.body):
                row["status"] = "empty"
                continue
            try:
                code = Compiler(root).compile(path,tree)
            except (Blocked,RecursionError) as exc:
                row["reason"] = str(exc)
            else:
                dest = out/"source"/rel.with_suffix(".blood")
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text(code)
                row["status"] = "emitted"
                if check:
                    target = out/"bin"/rel.with_suffix("") if build else None
                    if target: target.parent.mkdir(parents=True,exist_ok=True)
                    reason = verify(code,tmp,target)
                    row["status"] = "rejected" if reason else ("built" if build else "checked")
                    if reason: row["reason"] = reason
            for fn in tree.body:
                if not isinstance(fn,ast.FunctionDef): continue
                rec = {"name":fn.name,"line":fn.lineno,"status":"blocked"}
                row["functions"].append(rec)
                try:
                    defs,aliases = standalone_function(tree,fn,rel)
                except (Blocked,RecursionError) as exc:
                    rec["reason"] = str(exc)
                else:
                    rec["status"] = "emitted"
                    selected.append((rel,fn,defs,aliases))
        status = "none"
        if selected:
            code = bundle(selected)
            (out/"functions.blood").write_text(code)
            status = "emitted"
            if check:
                reason = verify(code,tmp,out/"functions" if build else None)
                status = "rejected" if reason else ("built" if build else "checked")
                if reason: (out/"bundle-error.txt").write_text(reason)
    counts = dict(collections.Counter(x["status"] for x in files))
    deps = collections.Counter(imp["name"] for f in files for imp in f["imports"] if imp["status"]=="needs binding")
    summary = dict(project=root.name,files=len(files),statuses=counts,functions=sum(len(x["functions"]) for x in files),
                   recovered=len(selected),bundle=status,dependencies=dict(deps.most_common()))
    (out/"report.json").write_text(json.dumps({"summary":summary,"files":files},indent=2)+"\n")
    lines = [f"# {markdown(root.name)} migration", "", f"Scanned {len(files)} files. File counts by stage are {counts}.",
             f"Emitted {len(selected)} independent top-level functions. Bundle status is {status}.",
             "No source files were executed. A build does not prove behavioral equivalence.", "",
             "## Dependencies needing bindings", "", ", ".join(f"{k} ({v})" for k,v in deps.most_common()), "",
             "## File results", "", "| File | Status | Functions emitted | First blocker |","|---|---|---:|---|"]
    for f in files:
        reason = f.get("reason","").split("\n")[0]
        n = sum(x["status"]=="emitted" for x in f["functions"])
        lines.append(f"| {markdown(f['path'])} | {f['status']} | {n} | {markdown(reason)} |")
    (out/"report.md").write_text("\n".join(lines)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="dependencies"}),flush=True)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Emit standalone Blood source or migrate a Python project.")
    ap.add_argument("source",type=Path)
    ap.add_argument("-o","--out",type=Path)
    ap.add_argument("--check",action="store_true",help="type-check generated project files")
    ap.add_argument("--build",action="store_true",help="compile generated project files")
    ns = ap.parse_args()
    src = ns.source.resolve()
    if src.is_dir():
        if not ns.out: ap.error("directory migration requires --out")
        result = migrate(src,ns.out,ns.check or ns.build,ns.build)
        return int(result["bundle"]=="rejected" or result["statuses"].get("rejected",0)>0)
    if ns.check or ns.build: ap.error("for a single executable use ./build-native")
    try:
        text = Compiler(src.parent).compile(src,ast.parse(src.read_text(),str(src)))
    except (Blocked, SyntaxError, UnicodeError, RecursionError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if ns.out:
        with ns.out.open("x") as f: f.write(text)
    else: sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
