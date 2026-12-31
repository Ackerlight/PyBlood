"""Build-time adapter from CPython's AST to standalone Blood source.

Only parses Python. No source module is imported, evaluated or executed.
"""
import ast
import json
import math
import re
import vision
from pathlib import Path

RUNTIME = Path(__file__).with_name("runtime.blood").read_text()
RUNTIME += "\n" + Path(__file__).with_name("arrays.blood").read_text()
RUNTIME += "\n" + Path(__file__).with_name("struct.blood").read_text()
RUNTIME += "\n" + Path(__file__).with_name("standard.blood").read_text()
NEEDS = "needs { std.sys.Fs, std.sys.Env, std.sys.Clock, std.sys.Stdio }"
MODULES = set("sys os os.path json time math pathlib random typing __future__".split())
OPS = {ast.BitOr:"|", ast.Add:"+", ast.Sub:"-", ast.Mult:"*", ast.Div:"/", ast.Mod:"%", ast.Pow:"**",
       ast.FloorDiv:"//", ast.Eq:"==", ast.NotEq:"!=", ast.Is:"is", ast.IsNot:"is not",
       ast.Lt:"<", ast.LtE:"<=", ast.Gt:">", ast.GtE:">=", ast.In:"in", ast.NotIn:"not in"}
# Accepted positional arities. Unknown API calls fail during migration.
CALLS = {}
for arity, names in [
    ("0", "dict os.getcwd time.time time.monotonic time.perf_counter random.random"),
    ("01", "list tuple str sys.exit os.listdir"),
    ("1", "repr bool len abs int float os.path.exists os.path.isfile os.path.isdir os.makedirs os.path.dirname os.path.basename os.path.abspath time.sleep json.dumps json.loads json.load random.seed random.choice math.sin math.cos math.exp math.sqrt math.floor math.ceil any all"),
    ("2", "zip json.dump math.hypot random.randint random.uniform"),
    ("12", "sum os.getenv enumerate random.randrange open"), ("123", "range"),
    ("*", "print pathlib.Path"), ("+", "os.path.join min max")]:
    for name in names.split():
        CALLS[name] = arity
METHODS = {"0": "pop keys items values strip lower upper splitlines read close exists is_file is_dir read_text resolve mkdir clear",
           "1": "append extend startswith endswith join write write_text joinpath update count find",
           "01": "split", "12": "get setdefault find", "2": "replace"}
METHODS = {n: k for k, names in METHODS.items() for n in names.split()}
MODULES.update("numpy numpy.linalg re struct sqlite3 bpy threading".split())
MODULES.add("cv2")
CALLS.update(vision.CALLS)
CALLS["numpy.ascontiguousarray"] = "12"
DTYPES = "float32 float64 int32 int64 uint8".split()
FLAGS = dict(I=2, IGNORECASE=2, M=8, MULTILINE=8, S=16, DOTALL=16, X=64, VERBOSE=64)
CONSTANTS = {"numpy."+k for k in DTYPES} | {"re."+k for k in FLAGS} | {"numpy.pi"}
for arity, names in {
    "1":"sqlite3.connect struct.calcsize numpy.sum numpy.mean numpy.linalg.norm numpy.sin numpy.cos numpy.sqrt numpy.abs numpy.min numpy.max",
    "12":"re.compile numpy.array numpy.asarray numpy.zeros numpy.ones",
    "2":"struct.unpack struct.iter_unpack numpy.maximum numpy.minimum",
    "23":"struct.unpack_from re.search re.match re.fullmatch re.findall",
    "3":"numpy.clip", "345":"re.sub re.subn", "+":"struct.pack",
}.items():
    CALLS.update(dict.fromkeys(names.split(),arity))
CALLS.update({"numpy."+k:"1" for k in DTYPES})
for arity,names in {"0":"groups cursor commit rollback fetchall fetchone tolist hex sum mean min max",
    "1":"match search findall fullmatch astype index", "01":"group","12":"execute",
    "2":"executemany rsplit","23":"sub"}.items():
    METHODS.update(dict.fromkeys(names.split(),arity))
from blender_api import BLENDER, BLENDER_READS, BLENDER_WRITES
MODULES.update("statistics base64 copy hashlib shutil tempfile collections itertools contextlib functools".split())
STANDARD = {}
for arity,names in {
    "0":"tempfile.gettempdir",
    "01":"hashlib.sha256 collections.Counter",
    "1":"reversed copy.copy copy.deepcopy math.radians math.degrees math.atan math.acos math.asin math.tan math.tanh math.fabs math.isfinite math.log10 math.log2 statistics.mean statistics.fmean statistics.median itertools.chain.from_iterable base64.b64encode base64.b64decode",
    "12":"next round math.log",
    "2":"math.atan2 math.pow shutil.copyfile",
    "*":"itertools.chain",
}.items():
    STANDARD.update(dict.fromkeys(names.split(),arity))
CALLS.update(STANDARD)
METHODS.update(dict(insert="2",pop="012",rstrip="0",lstrip="0",copy="0",encode="01",decode="01",digest="0",hexdigest="0",most_common="01"))
ERRORS = set("BaseException Exception StopIteration ValueError TypeError ZeroDivisionError IndexError KeyError LookupError AttributeError RuntimeError AssertionError OSError FileNotFoundError SystemExit JSONDecodeError NameError".split())


class Blocked(Exception):
    def __init__(self, node, reason):
        self.line = getattr(node, "lineno", 0)
        self.reason = reason
        super().__init__(f"line {self.line}: {reason}")


def quote(text):
    if any(ord(c) < 32 and c not in "\n\t\r" for c in text):
        raise Blocked(None, "control character in text literal")
    return json.dumps(text, ensure_ascii=False).replace("$", "$$")


def dotted(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        left = dotted(n.value)
        return left + "." + n.attr if left else ""
    return ""


def targets(n):
    if isinstance(n, ast.Name):
        return {n.id}
    if isinstance(n, (ast.Tuple, ast.List)):
        return set().union(*(targets(x) for x in n.elts))
    return set()


def bindings(nodes):
    result = set()
    for node in nodes:
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                result.add(n.id)
            if isinstance(n, ast.ExceptHandler) and n.name:
                result.add(n.name)
    return result


MODULES.add("dataclasses")


class Compiler:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.units = {}
        self.functions = {}
        self.caches = {}
        self.classes = {}
        self.methods = {}
        self.parents = {}
        self.kinds = {}
        self.class_fields = {}
        self.records = {}
        self.current_method = None
        self.order = []
        self.out = []
        self.indent = 0
        self.serial = 0
        self.context = None
        self.pending = set()
        self.imports = set()
        self.loop = 0
        self.caught = []
        self.sub = {}

    def fresh(self):
        self.serial += 1
        return f"t{self.serial}"

    def emit(self, text):
        self.out.append("    " * self.indent + text)

    def temp(self, code):
        name = self.fresh()
        self.emit(f"let {name} = {code}")
        return name

    def open(self, code):
        self.emit(code + " {")
        self.indent += 1

    def close(self, suffix=""):
        self.indent -= 1
        self.emit("}" + suffix)

    def register(self, path, tree):
        path = path.resolve()
        if path in self.pending:
            raise Blocked(None, f"circular local import {path.name}")
        if path in self.units:
            return self.units[path]["tag"]
        if len(self.units) >= 64:
            raise Blocked(None, "too many imported modules")
        self.pending.add(path)
        tag = f"u{len(self.units)}"
        u = {"tag":tag, "path":path, "tree":tree, "aliases":{}, "globals":set()}
        self.units[path] = u
        for i,n in enumerate(tree.body):
            if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Lambda):
                fn = ast.FunctionDef(name=n.targets[0].id, args=n.value.args,
                                     body=[ast.copy_location(ast.Return(value=n.value.body),n)],
                                     decorator_list=[], returns=None, type_comment=None, type_params=[])
                tree.body[i] = ast.copy_location(fn,n)
        for n in tree.body:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                self.register_import(n, u)
            elif isinstance(n, ast.FunctionDef):
                self.register_fn(n, tag+"."+n.name, tag)
            elif isinstance(n, ast.ClassDef):
                self.register_class(n,u)
            else:
                u["globals"].update(bindings([n]))
        self.pending.remove(path)
        self.order.append(u)
        return tag

    def register_class(self, n, u):
        tag = u["tag"]
        key = tag+"."+n.name
        if len(n.bases)>1 or n.keywords or key in self.classes:
            raise Blocked(n,"multiple inheritance, metaclass or class redefinition")
        def qualified(node):
            name,sep,rest = dotted(node).partition(".")
            return u["aliases"].get(name,name)+sep+rest
        parent = None
        if n.bases and dotted(n.bases[0])!="object":
            parent = qualified(n.bases[0])
            if parent not in self.classes:
                parent = tag+"."+parent
            if parent not in self.classes:
                raise Blocked(n,"unknown base class "+dotted(n.bases[0]))
        self.parents[key] = parent
        # The table maps each visible method to its defining implementation.
        self.classes[key] = dict(self.classes.get(parent,{}))
        fields = self.class_fields[key] = {}
        if n.decorator_list:
            dec = n.decorator_list[0]
            if isinstance(dec,ast.Call) and not dec.args and not dec.keywords:
                dec = dec.func
            if len(n.decorator_list)!=1 or qualified(dec)!="dataclasses.dataclass" or parent:
                raise Blocked(n,"unsupported class decorator or inherited dataclass")
            self.records[key] = {}
        for item in n.body:
            if isinstance(item,ast.Pass) or self.doc(item):
                continue
            if isinstance(item,(ast.Assign,ast.AnnAssign)):
                names = item.targets if isinstance(item,ast.Assign) else [item.target]
                if len(names)!=1 or not isinstance(names[0],ast.Name):
                    raise Blocked(item,"class assignment target")
                name,value = names[0].id,item.value
                if key in self.records and isinstance(item,ast.AnnAssign):
                    factory = None
                    if isinstance(value,ast.Call) and qualified(value.func)=="dataclasses.field":
                        if value.args or len(value.keywords)!=1 or value.keywords[0].arg!="default_factory":
                            raise Blocked(item,"dataclass field options")
                        factory = dotted(value.keywords[0].value)
                        if factory not in ("list","dict","tuple"):
                            raise Blocked(item,"dataclass factory")
                        value = None
                    if value is not None and not isinstance(value,(ast.Constant,ast.Tuple,ast.UnaryOp)):
                        raise Blocked(item,"dataclass default")
                    self.records[key][name] = (value,factory)
                if value is not None:
                    fields[name] = value
                continue
            if not isinstance(item,ast.FunctionDef) or len(item.decorator_list)>1:
                raise Blocked(item,"unsupported class body")
            name = item.name
            kind = dotted(item.decorator_list[0]) if item.decorator_list else "instance"
            if kind==name+".setter" and self.kinds.get(key+"."+name)=="property":
                name += ".setter"
                kind = "setter"
            elif kind not in ("instance","staticmethod","classmethod","property"):
                raise Blocked(item,"unsupported method decorator")
            if name=="__init__" and kind!="instance":
                raise Blocked(item,"decorated constructor")
            impl = key+"."+name
            self.kinds[impl] = kind
            self.register_fn(item,impl,tag)
            self.classes[key][name] = impl
        for name,impl in self.classes[key].items():
            if self.kinds[impl] not in ("property","setter"):
                self.methods.setdefault(name,[]).append(key)

    def register_fn(self, n, key, tag):
        if len(n.decorator_list)==1 and key not in self.kinds:
            dec=n.decorator_list[0]
            source=next((u for u in [*self.order,*self.units.values()] if u["tag"]==tag),None)
            alias=source["aliases"] if source else {}
            target=dotted(dec.func if isinstance(dec,ast.Call) else dec)
            head,sep,tail=target.partition(".")
            fn=alias.get(head,head)+sep+tail
            if fn in ("functools.cache","functools.lru_cache"):
                limit=-1 if fn=="functools.cache" else 128
                if isinstance(dec,ast.Call):
                    vals=dec.args+[kw.value for kw in dec.keywords]
                    if fn=="functools.cache" or len(vals)>1 or any(kw.arg!="maxsize" for kw in dec.keywords):
                        raise Blocked(n,"cache arguments")
                    if vals:
                        if not isinstance(vals[0],ast.Constant) or not isinstance(vals[0].value,(int,type(None))):
                            raise Blocked(n,"cache size")
                        limit=-1 if vals[0].value is None else vals[0].value
                self.caches[key]=limit
        if (n.decorator_list and key not in self.kinds and key not in self.caches) or n.args.kwonlyargs:
            raise Blocked(n, "decorator or variable function signature")
        if key in self.functions:
            raise Blocked(n, "redefined function " + n.name)
        self.functions[key] = (f"fn_{len(self.functions)}", n, tag)

    @staticmethod
    def doc(n):
        return isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)

    def register_import(self, n, u):
        for a in n.names:
            if a.name == "*":
                raise Blocked(n, "wildcard import")
            direct = isinstance(n, ast.Import)
            mod = a.name if direct else (n.module or a.name)
            self.imports.add(mod)
            name = a.asname or (a.name.split(".")[0] if direct else a.name)
            if mod in MODULES and not getattr(n, "level", 0):
                full = mod if direct else mod+"."+a.name
                if mod in {"typing","__future__"}:
                    continue
                if not direct and full not in CALLS and full not in CONSTANTS and full not in vision.CONSTANTS and full not in {"contextlib.suppress","contextlib.nullcontext","functools.lru_cache","functools.cache","tempfile.TemporaryDirectory","os.path","math.pi","math.e","math.tau","sys.argv","json.JSONDecodeError","dataclasses.dataclass","dataclasses.field","dataclasses.asdict"}:
                    raise Blocked(n, "unsupported import " + full)
                if direct and not a.asname:
                    full = mod.split(".")[0]
            else:
                folder = u["path"].parent
                for _ in range(max(0, getattr(n, "level", 0)-1)):
                    folder = folder.parent
                local = (folder / Path(*mod.split("."))).with_suffix(".py").resolve()
                if self.root not in local.parents or not local.is_file():
                    raise Blocked(n, "unsupported dependency " + mod)
                try:
                    full = self.register(local, ast.parse(local.read_text(), str(local)))
                except (SyntaxError, UnicodeError, OSError, Blocked) as exc:
                    raise Blocked(n, f"dependency {mod}: {exc}") from exc
                if not direct and n.module:
                    full += "." + a.name
                    if full not in self.functions and full not in self.classes and a.name not in self.units[local]["globals"]:
                        raise Blocked(n, "missing local export " + a.name)
            u["aliases"][name] = full

    def resolve(self, name):
        left, _, tail = name.partition(".")
        if left in self.context["aliases"]:
            return self.context["aliases"][left] + ("."+tail if tail else "")
        key = self.context["tag"]+"."+name
        if key in self.classes or key in self.functions or left in self.context["globals"]:
            return key
        return name

    def ancestry(self,key):
        while key:
            yield key
            key = self.parents[key]

    def emit_class(self,n):
        key = self.context["tag"]+"."+n.name
        cls = self.temp(f'm.make("object.class.{key}",[])')
        self.emit(f'm.globals.insert({quote(key)},{cls}.clone())')
        self.emit(f'm.put({cls},string("__name__"),string({quote(n.name)}))?')
        previous = self.sub.copy()
        for name,expr in self.class_fields[key].items():
            value = self.expr(expr)
            self.emit(f'm.put({cls},string({quote(name)}),{value})?')
            self.sub[name] = value
        self.sub = previous

    def properties(self,name):
        for key,methods in self.classes.items():
            impl = methods.get(name)
            if self.kinds.get(impl)=="property":
                yield key,impl

    def attribute(self,node,obj):
        name = node.attr
        if self.classes:
            # Properties take precedence over instance fields. Missing ordinary
            # attributes walk the class objects at runtime, preserving rebinding.
            return self.temp(f'class_get(mut m,{obj},{quote(name)})?')
        if name in ("shape","ndim","size","name","suffix","parent"):
            return self.temp(f"m.method({obj},{quote(name)},[])?")
        return self.temp(f"m.get({obj},string({quote(name)}))?")

    def emit_class_lookup(self):
        self.open(f"priv fn class_get(mut m: Machine, obj: V, name: str) -> V {NEEDS} fails {{ Fault }}")
        self.emit("let key = string(name)")
        for cls,methods in self.classes.items():
            self.open(f'if obj.k=="object.{cls}" || obj.k=="object.class.{cls}"')
            for name,impl in methods.items():
                if self.kinds[impl]!="property": continue
                self.open(f'if obj.k=="object.{cls}" && name=={quote(name)}')
                value = self.invoke(self.functions[impl][1],impl,["obj"])
                self.emit(f"return {value}")
                self.close()
            self.emit('if m.find(obj,key)<m.heap[obj.id].keys.len() { return m.get(obj,key)? }')
            for ancestor in self.ancestry(cls):
                ref = self.temp(f'm.lookup({quote(ancestor)})?')
                self.emit(f'if m.find({ref},key)<m.heap[{ref}.id].keys.len() {{ return m.get({ref},key)? }}')
            self.emit('fail error("AttributeError",name)')
            self.close()
        self.emit('if name=="shape" || name=="ndim" || name=="size" || name=="name" || name=="suffix" || name=="parent" { return m.method(obj,name,[])? }')
        self.emit("m.get(obj,key)?")
        self.close()

    def emit_record_copy(self):
        self.open("priv fn record_copy(mut m: Machine, obj: V, depth: u64) -> V fails { Fault }")
        self.emit('if depth>64 { fail error("RecursionError","nested dataclass") }')
        for cls,fields in self.records.items():
            self.open(f'if obj.k=="object.{cls}"')
            self.emit('let result = m.make("dict",[])')
            for name in fields:
                value = self.temp(f"m.get(obj,string({quote(name)}))?")
                copied = self.temp(f"record_copy(mut m,{value},depth+1)?")
                self.emit(f"m.put(result,string({quote(name)}),{copied})?")
            self.emit("return result")
            self.close()
        self.emit('''if depth==0 { fail error("TypeError","asdict requires a dataclass") }
    if obj.k=="list" || obj.k=="tuple" || obj.k=="dict" {
        let bag = m.heap[obj.id].clone()
        let result = m.make(obj.k,[])
        for i in 0..bag.items.len() {
            let value = record_copy(mut m,bag.items[i],depth+1)?
            if obj.k=="dict" { m.put(result,bag.keys[i],value)? }
            else { m.heap[result.id].items.push(value) }
        }
        return result
    }
    if obj.k.starts_with("object.") { fail error("TypeError","unsupported nested object") }
    obj.clone()''')
        self.close()

    def store_member(self,node,obj,key,value):
        props = list(self.properties(node.attr)) if isinstance(node,ast.Attribute) else []
        for i,(cls,getter) in enumerate(props):
            self.open(("if" if not i else "else if")+f' {obj}.k=="object.{cls}"')
            if getter+".setter" in self.functions:
                self.invoke(node,getter+".setter",[obj,value])
            else:
                self.emit('fail error("AttributeError","read-only property")')
            self.close()
        if props: self.open("else")
        self.emit(f"m.put({obj},{key},{value})?")
        if props: self.close()

    def read(self, n):
        key = dotted(n)
        if key in self.sub:
            return self.temp(self.sub[key]+".clone()")
        if key in self.locals:
            return self.temp(f"local(vars,{quote(key)})?")
        if key in ("__name__", "__file__"):
            text = ("__main__" if self.context["tag"]=="u0" else self.context["path"].stem) if key=="__name__" else self.context["path"].name
            return self.temp(f"string({quote(text)})")
        full = self.resolve(key)
        if full in self.classes:
            return self.temp(f"m.lookup({quote(full)})?")
        if full in BLENDER_READS:
            return self.temp(f'm.request({quote(full)},[])?')
        if full in vision.CONSTANTS:
            return self.temp(f"integer({vision.CONSTANTS[full]})")
        if full in CONSTANTS:
            field = full.split(".")[-1]
            if field == "pi": return self.temp("real(std.f64.PI)")
            if field in FLAGS: return self.temp(f"integer({FLAGS[field]})")
            return self.temp(f"string({quote(field)})")
        if full in ("math.pi","math.tau","math.e"):
            return self.temp("real(std.f64."+full.split(".")[1].upper()+")")
        if full=="sys.argv" or any(full == u["tag"]+"."+full.split(".")[-1] and full.split(".")[-1] in u["globals"] for u in self.order):
            return self.temp(f"m.lookup({quote(full)})?")
        if isinstance(n, ast.Attribute):
            if self.current_method and isinstance(n.value,ast.Call) and dotted(n.value.func)=="super":
                cls = ".".join(self.current_method.split(".")[:2])
                parent = self.parents[cls]
                impl = self.classes.get(parent,{}).get(n.attr)
                fn = self.functions[self.current_method][1]
                params = fn.args.posonlyargs+fn.args.args
                if not params or n.value.args or n.value.keywords or self.kinds[self.current_method]=="staticmethod" or not parent:
                    raise Blocked(n,"unsupported super attribute")
                if self.kinds.get(impl)=="property":
                    ref = self.temp(f"local(vars,{quote(params[0].arg)})?")
                    return self.invoke(n,impl,[ref])
                return self.attribute(n,self.temp(f"m.lookup({quote(parent)})?"))
            obj = self.expr(n.value)
            return self.attribute(n,obj)
        raise Blocked(n,"unresolved name " + key)

    def put(self, n, v, comp=False):
        full = self.resolve(dotted(n))
        if full in BLENDER_WRITES:
            self.emit(f'let _ = m.request({quote(full)},[{v}.clone()])?')
            return
        if isinstance(n,ast.Name):
            if comp:
                self.sub[n.id] = v
            else:
                key = n.id if self.infn else self.context["tag"]+"."+n.id
                dest = "vars" if self.infn else "m.globals"
                self.emit(f"{dest}.insert({quote(key)}, {v}.clone())")
        elif isinstance(n,(ast.Tuple,ast.List)):
            xs = self.temp(f"m.unpack({v},{len(n.elts)})?")
            for i,t in enumerate(n.elts):
                self.put(t, f"{xs}[{i}]", comp)
        elif isinstance(n,(ast.Attribute, ast.Subscript)):
            obj = self.expr(n.value)
            key = f"string({quote(n.attr)})" if isinstance(n,ast.Attribute) else self.expr(n.slice)
            self.store_member(n,obj,key,v)
        else:
            raise Blocked(n, "assignment target " + type(n).__name__)

    def op(self, node, op):
        if type(op) not in OPS:
            raise Blocked(node, type(op).__name__)
        return quote(OPS[type(op)])

    def vector(self, names):
        return "[" + ",".join(x+".clone()" for x in names) + "]"

    def comprehension(self, n):
        isdict = isinstance(n, ast.DictComp)
        isset = isinstance(n,ast.SetComp)
        result = self.temp('m.make("dict",[])' if isdict or isset else 'm.make("list",[])')
        saved = self.sub.copy()
        depth = self.indent
        for gen in n.generators:
            if gen.is_async:
                raise Blocked(n,"async comprehension")
            seq = self.expr(gen.iter)
            var = self.fresh()
            self.open(f"for {var} in m.iterate({seq})?")
            self.put(gen.target, var, True)
            for cond in gen.ifs:
                self.open(f"if m.truth({self.expr(cond)})")
        if isset:
            item = self.expr(n.elt)
            self.emit(f"m.put({result},{item},V {{}})?")
        elif isdict:
            key = self.expr(n.key)
            val = self.expr(n.value)
            self.emit(f"m.put({result},{key},{val})?")
        else:
            item = self.expr(n.elt)
            self.emit(f"m.heap[{result}.id].items.push({item}.clone())")
        while self.indent > depth:
            self.close()
        self.sub = saved
        return result

    def expr(self, n):
        if n is None:
            return self.temp("V {}")
        if isinstance(n, ast.Constant):
            v = n.value
            if v is None: return self.temp("V {}")
            if isinstance(v,bool): return self.temp("flag("+str(v).lower()+")")
            if isinstance(v,int) and abs(v)<2**63: return self.temp(f"integer({v})")
            if isinstance(v,float) and math.isfinite(v): return self.temp(f"real({v!r})")
            if isinstance(v,bytes):
                return self.temp('m.make("bytes",['+",".join(f"integer({x})" for x in v)+'])')
            if isinstance(v,str): return self.temp(f"string({quote(v)})")
            raise Blocked(n,"literal " + type(v).__name__)
        if isinstance(n,(ast.Name,ast.Attribute)):
            return self.read(n)
        if isinstance(n,(ast.List, ast.Tuple)):
            if len(n.elts)>6:
                out = self.temp('m.make("list",[])')
                for e in n.elts:
                    self.open("if true")
                    v = self.expr(e)
                    self.emit(f"m.heap[{out}.id].items.push({v}.clone())")
                    self.close()
                if isinstance(n,ast.Tuple): self.emit(f'{out}.k = "tuple"')
                return out
            items = self.vector([self.expr(e) for e in n.elts])
            return self.temp(f'm.make("{type(n).__name__.lower()}",{items})')
        if isinstance(n,ast.Dict):
            d = self.temp('m.make("dict",[])')
            for k,v in zip(n.keys,n.values):
                self.open("if true")
                if k is None: raise Blocked(n, "dictionary expansion")
                a,b = self.expr(k),self.expr(v)
                self.emit(f"m.put({d},{a},{b})?")
                self.close()
            return d
        if isinstance(n,ast.Set):
            d = self.temp('m.make("dict",[])')
            for e in n.elts:
                self.emit(f"m.put({d},{self.expr(e)},V {{}})?")
            return d
        if isinstance(n,(ast.ListComp,ast.DictComp,ast.GeneratorExp,ast.SetComp)):
            return self.comprehension(n)
        if isinstance(n,ast.Subscript):
            obj = self.expr(n.value)
            if isinstance(n.slice,ast.Slice):
                sl = n.slice
                lo,hi,step = self.expr(sl.lower),self.expr(sl.upper),self.expr(sl.step)
                return self.temp(f"m.slice({obj},{lo},{hi},{step})?")
            return self.temp(f"m.get({obj},{self.expr(n.slice)})?")
        if isinstance(n,ast.BinOp):
            a,b = self.expr(n.left),self.expr(n.right)
            return self.temp(f"m.binary({a},{self.op(n,n.op)},{b})?")
        if isinstance(n,ast.Compare):
            left = self.expr(n.left)
            out = self.temp("flag(true)")
            for op,node in zip(n.ops,n.comparators):
                self.open(f"if m.truth({out})")
                right = self.expr(node)
                self.emit(f"{out} = m.binary({left},{self.op(n,op)},{right})?")
                if len(n.ops)>1: self.emit(f"{left} = {right}.clone()")
                self.close()
            return out
        if isinstance(n,ast.BoolOp):
            v = self.temp(self.expr(n.values[0])+".clone()")
            for other in n.values[1:]:
                prefix = "!" if isinstance(n.op,ast.Or) else ""
                self.open(f"if {prefix}m.truth({v})")
                self.emit(f"{v} = {self.expr(other)}.clone()")
                self.close()
            return v
        if isinstance(n,ast.UnaryOp):
            a = self.expr(n.operand)
            if isinstance(n.op,ast.Not): return self.temp(f"flag(!m.truth({a}))")
            if isinstance(n.op,ast.USub): return self.temp(f'm.binary(integer(0),"-",{a})?')
            if isinstance(n.op,ast.UAdd): return a
        if isinstance(n,ast.IfExp):
            out = self.temp("V {}")
            self.open(f"if m.truth({self.expr(n.test)})")
            self.emit(f"{out} = {self.expr(n.body)}.clone()")
            self.close()
            self.open("else")
            self.emit(f"{out} = {self.expr(n.orelse)}.clone()")
            self.close()
            return out
        if isinstance(n,ast.JoinedStr):
            s = self.temp('""')
            for item in n.values:
                if isinstance(item, ast.FormattedValue):
                    if item.format_spec and item.conversion==-1:
                        fmt = ast.literal_eval(item.format_spec.values[0]) if len(item.format_spec.values)==1 and isinstance(item.format_spec.values[0],ast.Constant) else ""
                        if len(fmt)==3 and fmt[0]=="." and fmt[1].isdigit() and fmt[2]=="f":
                            self.emit(f"{s}.push(fixed_decimal({self.expr(item.value)},{fmt[1]})?)")
                            continue
                    if item.format_spec or item.conversion not in (-1,114,115): raise Blocked(n,"f-string format specifier")
                    self.emit(f"{s}.push(m.show({self.expr(item.value)},{str(item.conversion==114).lower()},0)?)")
                else: self.emit(f"{s}.push({quote(item.value)})")
            return self.temp(f"string({s})")
        if isinstance(n,ast.Call): return self.call(n)
        raise Blocked(n,"expression " + type(n).__name__)

    def invoke(self, node, key, args, keywords=()):
        label, fn, _ = self.functions[key]
        params = [a.arg for a in fn.args.posonlyargs+fn.args.args]
        count = len(params)
        if len(args) > count and not fn.args.vararg:
            raise Blocked(node, "argument count for "+key)
        rest = args[count:]
        bound = dict(zip(params,args))
        extras = self.temp('m.make("dict",[])') if fn.args.kwarg else None
        for kw in keywords:
            if kw.arg is None and extras:
                mapping=self.expr(kw.value)
                item=self.fresh()
                self.emit(f'if {mapping}.k!="dict" {{ fail error("TypeError","expected keyword mapping") }}')
                self.open(f"for {item} in m.iterate({mapping})?")
                conflict=" || ".join(f"{item}.s=={quote(p)}" for p in params) or "false"
                self.emit(f'if {item}.k!="str" || {conflict} || m.find({extras},{item}) < m.heap[{extras}.id].keys.len() {{ fail error("TypeError","conflicting keyword") }}')
                value=self.temp(f"m.get({mapping},{item})?")
                self.emit(f"m.put({extras},{item},{value})?")
                self.close()
                continue
            if kw.arg is None or kw.arg in bound: raise Blocked(node,"keyword expansion or duplicate")
            val = self.expr(kw.value)
            if kw.arg in params: bound[kw.arg] = val
            elif extras: self.emit(f"m.put({extras},string({quote(kw.arg)}),{val})?")
            else: raise Blocked(node,"unexpected keyword "+kw.arg)
        for i,p in enumerate(params):
            if p in bound: continue
            idx = i - count + len(fn.args.defaults)
            if idx<0: raise Blocked(node,"missing argument "+p)
            default = fn.args.defaults[idx]
            if not isinstance(default,ast.Constant) and not (isinstance(default,ast.UnaryOp) and isinstance(default.operand,ast.Constant)): raise Blocked(node,"nonliteral default")
            bound[p] = self.expr(default)
        args = [bound[p] for p in params]
        if fn.args.vararg: args.append(self.temp('m.make("tuple",'+self.vector(rest)+')'))
        if extras: args.append(extras)
        return self.temp(f"{label}(mut m,{self.vector(args)})?")

    def construct(self,n,key,args):
        obj = self.temp(f'm.make("object.{key}",[])')
        methods = self.classes[key]
        if "__init__" in methods:
            self.invoke(n,methods["__init__"],[obj]+args,n.keywords)
        elif key in self.records:
            fields = self.records[key]
            if len(args)>len(fields): raise Blocked(n,"dataclass arity")
            values = dict(zip(fields,args))
            for kw in n.keywords:
                if kw.arg not in fields or kw.arg in values:
                    raise Blocked(n,"dataclass keyword")
                values[kw.arg] = self.expr(kw.value)
            for name,(default,factory) in fields.items():
                if name in values:
                    value = values[name]
                elif factory:
                    value = self.temp(f'm.make({quote(factory)},[])')
                elif default is not None:
                    cls = self.temp(f"m.lookup({quote(key)})?")
                    value = self.temp(f"m.get({cls},string({quote(name)}))?")
                else:
                    raise Blocked(n,"missing field "+name)
                self.emit(f"m.put({obj},string({quote(name)}),{value})?")
            if "__post_init__" in methods:
                self.invoke(n,methods["__post_init__"],[obj])
        elif args or n.keywords:
            raise Blocked(n,"initializer arguments")
        return obj

    def method_call(self,n,receiver,args):
        name = n.func.attr
        result = self.temp("V {}")
        for i,key in enumerate(self.methods[name]):
            impl = self.classes[key][name]
            kind = self.kinds[impl]
            condition = f'{receiver}.k == "object.{key}"'
            if kind in ("classmethod","staticmethod"):
                condition += f' || {receiver}.k == "object.class.{key}"'
            self.open(("if" if not i else "else if")+" "+condition)
            prefix = [receiver]
            if kind=="classmethod":
                prefix = [self.temp(f"m.lookup({quote(key)})?")]
            elif kind=="staticmethod":
                prefix = []
            value = self.invoke(n,impl,prefix+args,n.keywords)
            self.emit(f"{result} = {value}.clone()")
            self.close()
        if not n.keywords and str(len(args)) in METHODS.get(name,""):
            self.emit(f'else {{ {result} = m.method({receiver},{quote(name)},{self.vector(args)})? }}')
        else:
            self.emit('else { fail error("AttributeError",'+quote(name)+') }')
        return result

    def ordering(self,n,inplace):
        kw = {k.arg:k.value for k in n.keywords}
        if set(kw)-{"key","reverse"} or len(n.args)!=int(not inplace):
            raise Blocked(n,"sort arguments")
        seq = self.expr(n.func.value if inplace else n.args[0])
        reverse = self.expr(kw.get("reverse"))
        keys = self.fresh()
        self.emit(f"let {keys}: Vec<V> = []")
        item = self.fresh()
        self.open(f"for {item} in m.iterate({seq})?")
        key = kw.get("key")
        val = item
        if isinstance(key,ast.Lambda) and len(key.args.args)==1:
            saved = self.sub.copy()
            self.sub[key.args.args[0].arg] = item
            val = self.expr(key.body)
            self.sub = saved
        elif key and not (isinstance(key,ast.Constant) and key.value is None):
            name = self.resolve(dotted(key))
            if name in self.functions: val = self.invoke(n,name,[item])
            elif name in ("int","str","float","abs","len"):
                val = self.temp(f'm.builtin({quote(name)},[{item}.clone()])?')
            else: raise Blocked(n,"unsupported sort key")
        self.emit(f"{keys}.push({val}.clone())")
        self.close()
        descending = self.temp(f"m.truth({reverse})")
        return self.temp(f"m.ordered({seq},{keys},{descending},{str(inplace).lower()})?")

    def call(self,n):
        full = self.resolve(dotted(n.func))
        if self.current_method:
            fn = self.functions[self.current_method][1]
            params = fn.args.posonlyargs+fn.args.args
            owner = self.current_method.split(".")
            cls = ".".join(owner[:2])
            if params and self.kinds[self.current_method]=="classmethod" and dotted(n.func)==params[0].arg:
                ref = self.temp(f"local(vars,{quote(params[0].arg)})?")
                args = [self.expr(x) for x in n.args]
                result = self.temp("V {}")
                for i,key in enumerate(k for k in self.classes if cls in self.ancestry(k)):
                    self.open(("if" if not i else "else if")+f' {ref}.k=="object.class.{key}"')
                    value = self.construct(n,key,args)
                    self.emit(f"{result} = {value}.clone()")
                    self.close()
                return result
            if isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Call) and dotted(n.func.value.func)=="super":
                parent = self.parents[cls]
                if n.func.value.args or n.func.value.keywords or not params or self.kinds[self.current_method]=="staticmethod":
                    raise Blocked(n,"unsupported super invocation")
                impl = self.classes.get(parent,{}).get(n.func.attr)
                if not impl:
                    if n.func.attr=="__init__" and not n.args and not n.keywords and parent not in self.records:
                        return self.temp("V {}")
                    raise Blocked(n,"missing base implementation")
                if self.kinds[impl]=="classmethod" and self.kinds[self.current_method]!="classmethod":
                    raise Blocked(n,"class method through instance super")
                prefix = [] if self.kinds[impl]=="staticmethod" else [self.temp(f"local(vars,{quote(params[0].arg)})?")]
                return self.invoke(n,impl,prefix+[self.expr(a) for a in n.args],n.keywords)
        if isinstance(n.func,ast.Attribute):
            cls = self.resolve(dotted(n.func.value))
            impl = self.classes.get(cls,{}).get(n.func.attr)
            if impl:
                prefix = [self.temp(f"m.lookup({quote(cls)})?")] if self.kinds[impl]=="classmethod" else []
                return self.invoke(n,impl,prefix+[self.expr(a) for a in n.args],n.keywords)
        if full=="sorted" or (isinstance(n.func,ast.Attribute) and n.func.attr=="sort" and "sort" not in self.methods):
            return self.ordering(n,full!="sorted")
        if full=="next" and (not n.args or not isinstance(n.args[0],ast.GeneratorExp)):
            raise Blocked(n,"next requires generator expression")
        if full=="numpy.ascontiguousarray":
            full="numpy.asarray"
        if full in BLENDER:
            if n.args or any(k.arg not in BLENDER[full] for k in n.keywords):
                raise Blocked(n,"unsupported Blender operation arguments")
            opts = self.temp('m.make("dict",[])')
            for k in n.keywords:
                self.emit(f"m.put({opts},string({quote(k.arg)}),{self.expr(k.value)})?")
            return self.temp(f'm.request({quote(full)},[{opts}.clone()])?')
        if full=="dataclasses.asdict":
            if len(n.args)!=1 or n.keywords or not self.records:
                raise Blocked(n,"asdict needs one locally defined dataclass")
            return self.temp(f"record_copy(mut m,{self.expr(n.args[0])},0)?")
        if full=="issubclass" and len(n.args)==2 and not n.keywords:
            cls = self.resolve(dotted(n.args[0]))
            base = self.resolve(dotted(n.args[1]))
            if cls not in self.classes or base not in self.classes:
                raise Blocked(n,"issubclass needs known classes")
            return self.temp("flag("+str(base in self.ancestry(cls)).lower()+")")
        if full == "isinstance" and len(n.args)==2:
            v = self.expr(n.args[0])
            types = n.args[1].elts if isinstance(n.args[1],ast.Tuple) else [n.args[1]]
            names = []
            for t in types:
                key = self.resolve(dotted(t))
                if key in self.classes:
                    names.extend("object."+child for child in self.classes if key in self.ancestry(child))
                elif key in ("int","float","str","list","tuple","dict","bool"):
                    names.append(key)
                else:
                    raise Blocked(n,"unsupported isinstance")
            if not names:
                raise Blocked(n,"unsupported isinstance")
            if "int" in names: names.append("bool")
            return self.temp("flag("+" || ".join(f"{v}.k == {quote(k)}" for k in names)+")")
        if full=="dict" and not n.args:
            d = self.temp('m.make("dict",[])')
            for kw in n.keywords:
                if not kw.arg: raise Blocked(n,"dictionary expansion")
                self.emit(f"m.put({d},string({quote(kw.arg)}),{self.expr(kw.value)})?")
            return d
        receiver = None
        if isinstance(n.func,ast.Attribute) and full not in CALLS and full not in self.functions and full not in self.classes:
            receiver = self.expr(n.func.value)
        args = [self.expr(x) for x in n.args]
        if full in self.classes:
            return self.construct(n,full,args)
        if receiver and n.func.attr in self.methods:
            return self.method_call(n,receiver,args)
        if receiver and n.func.attr=="mean" and not args and len(n.keywords)==1 and n.keywords[0].arg=="axis":
            axis = self.expr(n.keywords[0].value)
            return self.temp(f"m.channel_mean({receiver},{axis})?")
        if full in vision.CALLS and n.keywords:
            spec = {
                "cv2.resize": (["src","dsize","dst","fx","fy","interpolation"], [None,0,0,1]),
                "cv2.GaussianBlur": (["src","ksize","sigmaX","dst","sigmaY","borderType"], [None,0,4]),
                "numpy.histogram": (["a","bins","range"], [10]),
            }
            if full not in spec: raise Blocked(n,"unsupported vision keywords")
            fields,defaults = spec[full]
            bound = dict(zip(fields,args))
            if len(args)>len(fields): raise Blocked(n,"too many vision arguments")
            for kw in n.keywords:
                if kw.arg not in fields or kw.arg in bound: raise Blocked(n,"vision keyword")
                bound[kw.arg]=self.expr(kw.value)
            optional = dict(zip(fields[-len(defaults):],defaults)) if full!="numpy.histogram" else {"bins":10}
            for key in fields:
                if key not in bound:
                    if key not in optional: raise Blocked(n,"missing "+key)
                    bound[key]=self.expr(ast.Constant(value=optional[key]))
            return self.temp(f"m.vision({quote(full)},{self.vector([bound[k] for k in fields])})?")
        if receiver and n.func.attr == "update" and n.keywords and not args:
            kwdict = self.temp('m.make("dict",[])')
            for kw in n.keywords:
                if not kw.arg: raise Blocked(n,"dictionary expansion")
                self.emit(f"m.put({kwdict},string({quote(kw.arg)}),{self.expr(kw.value)})?")
            return self.temp(f'm.method({receiver},"update",[{kwdict}.clone()])?')
        if full in self.functions:
            return self.invoke(n,full,args,n.keywords)
        if full in ("json.dumps","json.dump") and n.keywords:
            options = {"indent":None,"ensure_ascii":True}
            for kw in n.keywords:
                if kw.arg not in options: raise Blocked(n,"unsupported JSON option")
                options[kw.arg] = kw.value
            if len(args) != (1 if full=="json.dumps" else 2): raise Blocked(n,"json argument count")
            indent = self.expr(options["indent"])
            ascii_only = self.expr(options["ensure_ascii"]) if options["ensure_ascii"] is not True else "flag(true)"
            text = self.temp(f"m.json_options({args[0]},{indent},{ascii_only})?")
            if full=="json.dump":
                self.emit(f'let _ = m.method({args[1]},"write",[{text}.clone()])?')
                return self.temp("V {}")
            return text
        for kw in n.keywords:
            if kw.arg=="dtype" and full in ("numpy.array","numpy.asarray","numpy.zeros","numpy.ones") and len(args)==1:
                args.append(self.expr(kw.value))
                continue
            if kw.arg=="flags" and full.startswith("re.") and len(args)==(1 if full=="re.compile" else 3 if full in ("re.sub","re.subn") else 2):
                if full in ("re.sub","re.subn"): args.append(self.temp("integer(0)"))
                args.append(self.expr(kw.value))
                continue
            if kw.arg == "encoding" and isinstance(kw.value,ast.Constant) and kw.value.value in ("utf8","utf-8") and (full=="open" or getattr(n.func,"attr",None) in ("read_text","write_text")):
                continue
            if kw.arg in ("parents","exist_ok") and isinstance(kw.value,ast.Constant) and kw.value.value is True and (full=="os.makedirs" or getattr(n.func,"attr",None)=="mkdir"):
                continue
            raise Blocked(n, "unsupported keyword " + str(kw.arg))
        if receiver is not None:
            method = n.func.attr
            if method not in METHODS or str(len(args)) not in METHODS[method]:
                raise Blocked(n,"unsupported method "+method)
            return self.temp(f"m.method({receiver},{quote(method)},{self.vector(args)})?")
        if full not in CALLS:
            raise Blocked(n,"unsupported call "+(full or type(n.func).__name__))
        arity = CALLS[full]
        if arity!="*" and not (arity=="+" and args) and str(len(args)) not in arity:
            raise Blocked(n, "argument count for " + full)
        if full in STANDARD:
            return self.temp(f"m.standard({quote(full)},{self.vector(args)})?")
        if full in vision.CALLS:
            return self.temp(f"m.vision({quote(full)},{self.vector(args)})?")
        if full.startswith(("re.","sqlite3.")):
            return self.temp(f"m.request({quote(full)},{self.vector(args)})?")
        return self.temp(f"m.builtin({quote(full)},{self.vector(args)})?")

    def thread_group(self,nodes):
        # Only lower structured, independent jobs with an explicit join barrier.
        workers = {}
        for stmt in nodes:
            if not (isinstance(stmt,ast.Assign) and isinstance(stmt.value,ast.Call)
                    and self.resolve(dotted(stmt.value.func))=="threading.Thread"):
                break
            call = stmt.value
            kw = {k.arg:k.value for k in call.keywords}
            if call.args or set(kw)-{"target","args"} or len(stmt.targets)!=1 or not isinstance(stmt.targets[0],ast.Name):
                raise Blocked(stmt,"thread constructor")
            key = self.resolve(dotted(kw["target"])) if "target" in kw else ""
            args = kw.get("args",ast.Tuple(elts=[]))
            if key not in self.functions or not isinstance(args,ast.Tuple):
                raise Blocked(stmt,"thread needs a named target and tuple args")
            label,fn,_ = self.functions[key]
            if fn.args.vararg or fn.args.kwarg or len(args.elts)!=len(fn.args.args)+len(fn.args.posonlyargs):
                raise Blocked(stmt,"thread target arity")
            for x in ast.walk(fn):
                if isinstance(x,ast.Call):
                    name = self.resolve(dotted(x.func))
                    if name not in {"range","len","int","float","sum","abs","max","min","enumerate"} and not name.startswith("math.") and getattr(x.func,"attr","")!="append":
                        raise Blocked(x,"worker requires independent computation")
                if isinstance(x,(ast.Subscript,ast.Attribute)) and isinstance(x.ctx,ast.Store):
                    raise Blocked(x,"workers support append-only outputs")
            name = stmt.targets[0].id
            if name in workers: raise Blocked(stmt,"reused thread")
            workers[name] = (label,self.temp('m.make("tuple",'+self.vector([self.expr(x) for x in args.elts])+')'))
        count = len(workers)
        if not count: return 0
        if len(nodes)<3*count: raise Blocked(nodes[0],"thread group needs start and join")
        order = []
        for method in ("start","join"):
            names = []
            for stmt in nodes[count*(1+len(order)):count*(2+len(order))]:
                if not (isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call) and not stmt.value.args and not stmt.value.keywords
                        and isinstance(stmt.value.func,ast.Attribute) and stmt.value.func.attr==method):
                    raise Blocked(stmt,"expected thread "+method)
                names.append(dotted(stmt.value.func.value))
            if set(names)!=set(workers): raise Blocked(stmt,"unbalanced thread group")
            order.append(names)
        ids = {}
        snapshot = self.temp("m.clone()")
        self.open("scope")
        for key in order[0]:
            label,params=workers[key]
            task=self.fresh()
            ids[key]=task
            self.open(f"let {task} = fork")
            self.open("provide { std.sys.Fs.Empty, std.sys.Env.Empty, std.sys.Clock.Fixed, std.sys.Stdio.Null }")
            self.emit(f"let worker = {snapshot}.clone()")
            self.emit(f"let inputs = worker.heap[{params}.id].items.clone()")
            self.emit(f'let _ = {label}(mut worker,inputs) catch {{ Fault {{ kind,message }} => {{ worker.problem = "$kind: $message"; V {{}} }}, }}')
            self.emit("worker")
            self.close()
            self.close()
        results = [self.temp(f"std.tasks.Task.join_ok(move {ids[key]})") for key in order[1]]
        for result in results:
            self.emit(f"m.merge_worker({snapshot},{result})?")
        self.close()
        return count*3

    def statements(self,nodes):
        skip = 0
        for index,n in enumerate(nodes):
            if skip:
                skip -= 1
                continue
            if isinstance(n,ast.Assign) and isinstance(n.value,ast.Call) and self.resolve(dotted(n.value.func))=="threading.Thread":
                skip = self.thread_group(nodes[index:])-1
                continue
            if isinstance(n,(ast.Import,ast.ImportFrom)):
                mods = [a.name for a in n.names] if isinstance(n,ast.Import) else [n.module]
                if any(mod not in MODULES for mod in mods) or getattr(n,"level",0):
                    raise Blocked(n,"unsupported local import")
                self.register_import(n,self.context)
                continue
            if self.doc(n) or isinstance(n,ast.Pass): continue
            self.emit(f"// Python line {n.lineno}")
            if isinstance(n,ast.ClassDef) and not self.infn:
                self.emit_class(n)
            elif isinstance(n,ast.Expr):
                self.expr(n.value)
            elif isinstance(n, (ast.Assign,ast.AnnAssign)):
                if n.value is None: continue
                val = self.expr(n.value)
                for target in (n.targets if isinstance(n,ast.Assign) else [n.target]):
                    self.put(target,val)
            elif isinstance(n,ast.AugAssign):
                t = n.target
                if isinstance(t,(ast.Attribute,ast.Subscript)):
                    obj = self.expr(t.value)
                    key = self.expr(t.slice) if isinstance(t,ast.Subscript) else f"string({quote(t.attr)})"
                    a = self.attribute(t,obj) if isinstance(t,ast.Attribute) else self.temp(f"m.get({obj},{key})?")
                else:
                    a = self.expr(t)
                b = self.expr(n.value)
                val = self.temp(f"m.binary({a},{self.op(n,n.op)},{b})?")
                if isinstance(t,ast.Name): self.put(t,val)
                else: self.store_member(t,obj,key,val)
            elif isinstance(n,ast.If):
                self.open(f"if m.truth({self.expr(n.test)})")
                self.statements(n.body)
                self.close()
                if n.orelse:
                    self.open("else")
                    self.statements(n.orelse)
                    self.close()
            elif isinstance(n,(ast.For,ast.While)):
                if n.orelse: raise Blocked(n,"loop else")
                if isinstance(n,ast.For):
                    v = self.fresh()
                    self.open(f"for {v} in m.iterate({self.expr(n.iter)})?")
                    self.put(n.target,v)
                else:
                    self.open("while true")
                    self.emit(f"if !m.truth({self.expr(n.test)}) {{ break }}")
                self.loop+=1
                self.statements(n.body)
                self.loop-=1
                self.close()
            elif isinstance(n,(ast.Break,ast.Continue)) and self.loop:
                self.emit(type(n).__name__.lower())
            elif isinstance(n,ast.Return) and self.infn:
                self.emit(f"return {self.expr(n.value)}.clone()")
            elif isinstance(n,ast.Assert):
                self.open(f"if !m.truth({self.expr(n.test)})")
                msg = f"m.show({self.expr(n.msg)},false,0)?" if n.msg else '""'
                self.emit(f'fail error("AssertionError",{msg})')
                self.close()
            elif isinstance(n, ast.Raise):
                if n.exc is None and self.caught:
                    self.emit("fail error(kind,message)")
                    continue
                call = isinstance(n.exc,ast.Call)
                kind = dotted(n.exc.func if call else n.exc).split(".")[-1]
                if kind not in ERRORS or (call and len(n.exc.args)>1): raise Blocked(n,"raise "+kind)
                msg = f"m.show({self.expr(n.exc.args[0])},false,0)?" if call and n.exc.args else '""'
                self.emit(f"fail error({quote(kind)},{msg})")
            elif isinstance(n,ast.Try):
                if n.finalbody: raise Blocked(n,"try/finally")
                success = self.temp("false")
                self.open("try")
                self.statements(n.body)
                self.emit(success+" = true")
                self.close()
                self.open("catch")
                self.open("Fault { kind, message } =>")
                for i,h in enumerate(n.handlers):
                    kinds = h.type.elts if isinstance(h.type,ast.Tuple) else [h.type]
                    names = [dotted(k).split(".")[-1] if k else "BaseException" for k in kinds]
                    if any(k not in ERRORS for k in names): raise Blocked(h,"exception class")
                    self.open(("if " if not i else "else if ")+" || ".join(f"handles(kind,{quote(k)})" for k in names))
                    if h.name:
                        self.put(ast.Name(id=h.name),self.temp('V { k: "exception", s: message.clone() }'))
                    self.caught.append(True)
                    self.statements(h.body)
                    self.caught.pop()
                    self.close()
                self.emit("else { fail error(kind,message) }")
                self.close(",")
                self.close()
                if n.orelse:
                    self.open("if "+success)
                    self.statements(n.orelse)
                    self.close()
            elif isinstance(n,ast.Delete):
                for t in n.targets:
                    if not isinstance(t,ast.Subscript) or isinstance(t.slice,ast.Slice):
                        raise Blocked(n,"del target")
                    obj = self.expr(t.value)
                    key = self.expr(t.slice)
                    self.emit(f'let _ = m.method({obj},"pop",[{key}.clone()])?')
            elif isinstance(n,ast.With) and len(n.items)==1 and isinstance(n.items[0].context_expr,ast.Call) and self.resolve(dotted(n.items[0].context_expr.func)).startswith(("contextlib.","tempfile.")):
                item=n.items[0]
                call=item.context_expr
                name=self.resolve(dotted(call.func))
                if call.keywords: raise Blocked(n,"context keywords")
                if name=="contextlib.suppress" and call.args and not item.optional_vars:
                    names=[dotted(k) for k in call.args]
                    if any(k not in ERRORS for k in names): raise Blocked(n,"suppressed exception")
                    self.open("try")
                    self.statements(n.body)
                    self.close()
                    self.open("catch")
                    self.open("Fault { kind, message } =>")
                    test=" || ".join(f"handles(kind,{quote(k)})" for k in names)
                    self.emit(f"if !({test}) {{ fail error(kind,message) }}")
                    self.close(",")
                    self.close()
                else:
                    self.open("if true")
                    if name=="tempfile.TemporaryDirectory" and not call.args:
                        value=self.temp('m.request("tempfile.TemporaryDirectory",[])?')
                        self.emit(f'defer {{ let _ = (try std.sys.Fs.remove_tree({value}.s)).ok() }}')
                    elif name=="contextlib.nullcontext" and len(call.args)<=1:
                        value=self.expr(call.args[0] if call.args else None)
                    else: raise Blocked(n,"unsupported context")
                    if item.optional_vars: self.put(item.optional_vars,value)
                    self.statements(n.body)
                    self.close()
            elif isinstance(n, ast.With):
                files = []
                for item in n.items:
                    if not isinstance(item.context_expr,ast.Call) or dotted(item.context_expr.func)!="open":
                        raise Blocked(n,"context manager")
                    v = self.expr(item.context_expr)
                    if item.optional_vars: self.put(item.optional_vars,v)
                    files.append(v)
                self.statements(n.body)
                for v in reversed(files): self.emit(f'let _ = m.method({v},"close",[])?')
            else:
                raise Blocked(n,"statement "+type(n).__name__)

    def function(self,key):
        label, fn, tag = self.functions[key]
        self.current_method = key if key in self.kinds else None
        self.context = next(u for u in self.order if u["tag"]==tag)
        params = fn.args.posonlyargs+fn.args.args
        if fn.args.vararg: params.append(fn.args.vararg)
        if fn.args.kwarg: params.append(fn.args.kwarg)
        self.context = dict(self.context,aliases=self.context["aliases"].copy())
        self.infn = True
        self.locals = bindings(fn.body) | {a.arg for a in params} | {x.name for x in ast.walk(fn) if isinstance(x,ast.ExceptHandler) and x.name}
        if key in self.caches:
            self.open(f"priv fn {label}(mut m: Machine, args: Vec<V>) -> V {NEEDS} fails {{ Fault }}")
            self.emit(f'let cache=m.cache("{label}")')
            self.emit('let token=m.cache_key(args)?')
            self.emit('if m.cached(cache,token) is .Some(value) { return value }')
            self.emit(f"let value={label}_uncached(mut m,args)?")
            self.emit(f"m.remember(cache,token,value,{self.caches[key]})")
            self.emit("value")
            self.close()
            label+="_uncached"
        self.open(f"priv fn {label}(mut m: Machine, args: Vec<V>) -> V {NEEDS} fails {{ Fault }}")
        self.emit("let vars: Map<str,V> = Map.new()")
        for i,a in enumerate(params):
            if a.annotation and self.resolve(dotted(a.annotation))=="numpy.ndarray":
                self.emit(f'let input{i} = if args[{i}].k=="list" {{ m.tensor(args[{i}],"")? }} else {{ args[{i}].clone() }}')
                self.emit(f"vars.insert({quote(a.arg)},input{i})")
            else:
                self.emit(f"vars.insert({quote(a.arg)},args[{i}].clone())")
        self.statements(fn.body)
        self.emit("V {}")
        self.close()
        self.infn = False
        self.current_method = None
        self.locals = set()

    def compile(self,path,tree):
        self.register(path,tree)
        self.locals = set()
        self.infn = False
        for key in self.functions: self.function(key)
        if self.classes: self.emit_class_lookup()
        if self.records: self.emit_record_copy()
        # Bound the number of simultaneous temporaries in large data scripts.
        chunks = []
        for u in self.order:
            self.context = u
            group = []
            size = 0
            for n in u["tree"].body:
                if isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef)): continue
                weight = sum(1 for _ in ast.walk(n))
                if group and size+weight > 160 and "threading" not in self.imports:
                    chunks.append((u,group))
                    group,size = [],0
                group.append(n)
                size += weight
            if group: chunks.append((u,group))
        for i,(u,group) in enumerate(chunks):
            self.context = u
            self.open(f"priv fn part_{i}(mut m: Machine) {NEEDS} fails {{ Fault }}")
            self.statements(group)
            self.close()
        self.open(f"priv fn entry(mut m: Machine) {NEEDS} fails {{ Fault }}")
        self.emit('let argv: Vec<V> = [string('+quote(path.name)+')]')
        self.emit('for s in std.os.args() { argv.push(string(s)) }')
        self.emit('let arguments = m.make("list",argv)')
        self.emit('m.globals.insert("sys.argv",arguments)')
        for i in range(len(chunks)): self.emit(f"part_{i}(mut m)?")
        self.close()
        self.open(f"pub fn main() -> u8 {NEEDS} fails {{ std.sys.IoError }}")
        self.emit("let m = Machine {}")
        self.emit("m.rng.state = std.perf.now_ns()")
        self.emit('''entry(mut m) catch {
        Fault { kind, message } => {
            if kind == "SystemExit" { return ((std.num.parse_u64(message) ?? 1) % 256).to_u8() }
            std.sys.Stdio.write_err_bytes("$kind: $message\\n")?
            return 1
        },
    }''')
        self.emit("0")
        self.close()
        return self.finish()

    def finish(self):
        body = "\n".join(self.out)+"\n"
        # Inspect generated syntax without matching text inside user literals.
        literal = re.compile(r'"(?:[^"\\]|\\.)*"')
        syntax = literal.sub('""', body)
        runtime = RUNTIME
        if "m.vision(" in syntax or "m.channel_mean(" in syntax:
            runtime += "\n"+Path(__file__).with_name("vision.blood").read_text()
        tasks = " = fork {" in syntax
        native = "m.request(" in syntax
        if tasks and native:
            raise Blocked(None,"native bindings in threaded unit")
        if tasks or native:
            module = "workers.blood" if tasks else "bindings.blood"
            runtime += "\n"+Path(__file__).with_name(module).read_text()
            capability = "std.tasks.Tasks" if tasks else "Native"
            provider = "std.tasks.PoolTasks" if tasks else "Native"
            functions, main = body.rsplit("\npub fn main()",1)
            # Keep quoted segments unchanged when adding capabilities.
            parts = re.split("(" + literal.pattern + ")", functions)
            for i in range(0,len(parts),2):
                parts[i] = parts[i].replace(NEEDS, NEEDS[:-1]+", "+capability+" }")
                if native:
                    parts[i] = parts[i].replace("m.method(","m.bound_method(")
            main = main.replace("IoError } {","IoError } {\n    provide { "+provider+" } {",1)
            body = "".join(parts)+"\npub fn main()"+main+"}\n"
        return runtime+"\n"+body
