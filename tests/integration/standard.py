import base64
import contextlib
import copy
import hashlib
import itertools
import math
import os
import re
import shutil
import statistics
import tempfile
from collections import Counter
from functools import lru_cache

@lru_cache(maxsize=2)
def cached(x):
    calls.append(x)
    return x * x

calls = []
print(cached(4), cached(2), cached(4), cached(3), cached(2), calls)
counts = Counter("banana")
print(counts.most_common(2), counts["q"])
print(list(itertools.chain([1, 2], [3])), statistics.median([2, 4, 6, 3]))
print(round(math.degrees(math.pi)), round(2.5), round(3.5), next(x for x in [1, 3] if x > 1))
print(re.subn("fox", "cat", "fox fox"))
d = {"a": [3, 1, 2]}
other = copy.deepcopy(d)
other["a"].sort(reverse=True)
print(other, d, sorted(["aa", "a", "bb"], key=lambda x: len(x)))
raw = "abc".encode()
print(base64.b64decode(base64.b64encode(raw)).decode(), hashlib.sha256(raw).hexdigest())
with contextlib.suppress(KeyError):
    d.pop("missing")
with tempfile.TemporaryDirectory() as folder:
    p = os.path.join(folder, "a")
    q = os.path.join(folder, "b")
    with open(p, "w") as f:
        f.write("ok")
    shutil.copyfile(p, q)
    print(open(q).read())
print(os.path.exists(folder))
