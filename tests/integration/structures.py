import struct
buf = struct.pack(">Hifd?3s", 513, -1234, -1.25, 3.5, True, b"ab")
print(buf.hex(), struct.calcsize("@BIH"))
print(struct.unpack(">Hifd?", buf[:19]))
print(struct.unpack_from(">i", buf, 2))
print(list(struct.iter_unpack("<h", struct.pack("<4h", -1, 2, 3, -4))))
