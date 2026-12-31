from __future__ import annotations
import json, sys, os, time, random
from pathlib import Path

def normalize(raw: str | None) -> list[int]:
    try:
        values = json.loads(raw)
        if len(values) < 2:
            raise ValueError("short input")
        return [int(x) ** 2 for x in values if int(x) > 0]
    except (ValueError, TypeError):
        return []

def main():
    begin = time.perf_counter()
    root = Path(sys.argv[1])
    p = root / "sample.json"
    data = {"name": "demo", "enabled": True, "items": [1, -2, "3", 5], "none": None}
    p.write_text(json.dumps(data), encoding="utf-8")
    with open(p, "r", encoding="utf-8") as src:
        obj = json.load(src)
    scores = normalize(json.dumps(obj["items"]))
    pairs = [(i, x) for i, x in enumerate(scores)]
    lookup = {str(k): v for k, v in pairs if v > 1}
    print(p.name, p.suffix, os.path.exists(p), scores[::-1], lookup)
    a, b = pairs[1]
    print(a, b, "héllo"[1:4], normalize("[]"), normalize("bad"))
    try:
        print(scores[100])
    except IndexError:
        print("bad index")
    with open(os.path.join(str(root), "result.json"), "w") as out:
        json.dump(lookup, out)
    random.seed(5)
    print(random.randint(1, 1), 0 <= random.random() < 1, time.perf_counter() >= begin)

if __name__ == "__main__":
    main()
