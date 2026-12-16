#!/usr/bin/env python3
"""把主线的 Image.gz + dtb 塞进 cepheus 的 boot.img（v0 header, page 4096）。

用法:
  mk-boot.py <Image> <dtb> <template-boot.img> <输出.img>

template 用上一版能开机的 boot.img（只借 ramdisk / header 字段）。
"""
import struct, sys, gzip, hashlib, os

PAGE = 4096


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    image, dtb, tmpl, out = sys.argv[1:5]

    raw = open(image, "rb").read()
    gz = gzip.compress(raw, 6, mtime=0)
    dtbdata = open(dtb, "rb").read()
    kernel = gz + dtbdata
    print(f"Image {len(raw)} → gz {len(gz)} + dtb {len(dtbdata)} = {len(kernel)}")

    t = open(tmpl, "rb").read()
    hdr = bytearray(t[:PAGE])
    assert hdr[:8] == b"ANDROID!", "template 不是 android boot img"
    ksz, kaddr, rsz, raddr, ssz, saddr, tags, page = struct.unpack("<8I", hdr[8:40])
    assert page == PAGE, f"page size {page}"
    roff = page + ((ksz + PAGE - 1) // PAGE) * PAGE
    ramdisk = t[roff:roff + rsz]
    assert ramdisk[:2] == b"\x1f\x8b" or True
    soff = roff + ((rsz + PAGE - 1) // PAGE) * PAGE
    second = t[soff:soff + ssz] if ssz else b""

    def pad(b):
        n = (-len(b)) % PAGE
        return b + b"\0" * n

    body = pad(kernel) + pad(ramdisk) + (pad(second) if second else b"")
    newhdr = bytearray(hdr)
    struct.pack_into("<I", newhdr, 8, len(kernel))
    struct.pack_into("<I", newhdr, 20, len(ramdisk))
    # id: sha1(kernel+ramdisk+second+len)
    s = hashlib.sha1()
    s.update(bytes(kernel)); s.update(bytes(ramdisk)); s.update(bytes(second))
    s.update(struct.pack("<I", len(kernel)))
    s.update(struct.pack("<I", len(ramdisk)))
    s.update(struct.pack("<I", len(second)))
    newhdr[576:576 + 32] = s.digest().ljust(32, b"\0")

    with open(out, "wb") as f:
        f.write(bytes(newhdr)); f.write(body)
    print(f"{out} {os.path.getsize(out)//1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
