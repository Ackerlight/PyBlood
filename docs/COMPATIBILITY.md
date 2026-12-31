# Python compatibility in v0.1.0

Choose the narrowest path that handles your input. A build confirms syntax
and types. Compare actual outputs, error paths and effects on your own data
before replacing a script. None of the execution paths isolates untrusted code.

| Python feature | Command interpreter | Typed compiler | AST migration compiler |
|---|---|---|---|
| Integer and Boolean expressions, branches, loops | Subset with step limit | Static types | Dynamic values |
| Named game commands | Queued | Direct host methods in generated modules | No generic game host |
| Strings and formatting | Basic | Basic | UTF-8, selected f-strings and percent formatting |
| Functions, recursion | No | Statically resolved | Positional, defaults and selected keyword forms |
| Lists and dictionaries | No | Homogeneous, restricted operations | Mixed values, aliases, slices and comprehensions |
| Classes | No | Simple, statically resolved | Single inheritance, overrides, properties, super, class and static methods |
| Dataclasses | No | No | Selected fields, factories, post-init and asdict |
| Local imports | No | Selected sibling modules | Static resolution with import restrictions |
| Exceptions and files | No | No general support | Selected handlers, context managers, whole-file reads and writes |
| Third-party compatibility | No | No general packages | Specific operations only, listed below |
| Python needed for translation | No | No | Yes, for parsing |
| Python needed by the executable | No | No | Only for the optional standard Blender adapter |

The CLI interpreter and compiler are different programs behind the same
command. Use `./build-native` for automatic fallback. A typed rejection
can be followed by a successful AST migration. Use `./migrate` to select
that path directly. The compatibility fixtures under [tests](../tests/)
exercise real inputs for each path.

## Migration modules

| Area | Exercised behavior | Important exclusions |
|---|---|---|
| Built-ins and math | Numeric operations, sorting by key, sum, range, trigonometry, logs, statistics | Arbitrary-precision integers and exact Python rounding |
| Collections and helpers | Counter, chain, copy, caching, exception suppression, temporary directories, Base64 and SHA-256 | General iterators, arbitrary decorators, custom copy protocols |
| Files and data | JSON, paths, selected os helpers, text and binary files, struct pack and unpack | Streaming, exact exception classes, integers beyond signed 64 bits |
| Patterns | PCRE2 search, match, fullmatch, findall, substitutions and numeric groups | Complete Python regex syntax and replacement semantics |
| SQLite | Connections, positional bindings, materialized cursors, commit and rollback | BLOBs, row factories and full isolation semantics |
| Threading | Named compute jobs with consecutive start and join groups | Shared mutable state, locks, events, background services and FFI in threaded units |
| NumPy | Rectangular arrays, casting, indexing, broadcasting and selected reductions | Buffer ABI, views, exact dtype promotion and general axis handling |
| OpenCV | [19 call names](../migration/vision.py) including resize, color conversion, thresholding, filters and morphology | Image codecs, video, optical flow, GPU, LAB and general overloads |
| Standard Blender | Optional Python host for [selected operations](../migration/blender_api.py) including meshes, cameras, lighting, transforms, keyframes, GLB and FBX import, and new-file export | Arbitrary scripts and full object graph interaction |

Some limits affect correct-looking programs. Array and byte values are
boxed. Binary reads have a 64 MiB limit. Iteration may snapshot collections.
Generator expressions are eager. Worker threads copy the heap and publish
appended scalar results at join. The optional Blender adapter starts a fresh
background process for each script. API coverage is limited to the operations
listed above.

## Checking a project

Run `./migrate PATH --build -o OUTPUT` with a new output folder outside
the project. Inspect report.json for rejected sources and the first
blocker per file. A callable function in a bundle may come from a file
that failed whole-file translation. Keep these counts separate.
