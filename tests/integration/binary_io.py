import json
import struct
import sys
with open(sys.argv[1], "wb") as stream:
    stream.write(struct.pack("<I", 5))
    stream.write(b"[1,2]")
with open(sys.argv[1], "rb") as stream:
    raw = stream.read()
print(struct.unpack("<I", raw[:4])[0], json.loads(raw[4:]))
