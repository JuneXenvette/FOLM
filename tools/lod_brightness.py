"""lod_brightness - compare generated terrain LOD with the game's own, by average brightness.

  lod_brightness.py GAME_BSA GENERATED_DIFFUSE_DIR WORLD
  e.g. lod_brightness.py "Data/Fallout - Textures2.bsa" "mods/Generated LOD/textures/landscape/lod/wastelandnv/diffuse" wastelandnv

Reads DXT1/3/5 and 32-bit DDS without any image library (BSA extraction built in). Prints generated/game
brightness per LOD level. Found (2026-11-27) that xLODGen's FNV terrain bake came out ~35% darker than the game's
LOD (Mojave 0.66), which shows as dark distant terrain; tools/dxt1_brighten.c corrects it without re-compressing.
Part of FOLM, GPL-3.0."""
import os, struct, sys, zlib


def bsa_files(path):
    """{lowercase path: (offset, size, compressed)} for a v104 BSA."""
    out = {}
    with open(path, "rb") as f:
        magic, ver, off, flags, nfolders, nfiles, dlen, flen, ff = struct.unpack("<4sIIIIIIII", f.read(36))
        f.seek(off)
        folders = [struct.unpack("<QII", f.read(16)) for _ in range(nfolders)]
        recs = []
        for _h, count, _o in folders:
            n = f.read(1)[0]; name = f.read(n).rstrip(b"\0").decode("cp1252")
            for _ in range(count):
                _fh, size, foff = struct.unpack("<QII", f.read(16))
                recs.append((name, size, foff))
        names = f.read(flen).split(b"\0")
    comp_default = bool(flags & 0x4)
    for (d, size, foff), fn in zip(recs, names):
        c = comp_default ^ bool(size & 0x40000000)
        out[(d + "\\" + fn.decode("cp1252")).replace("\\", "/").lower()] = (foff, size & 0x3FFFFFFF, c, flags)
    return out


def bsa_read(path, entry):
    foff, size, comp, flags = entry
    with open(path, "rb") as f:
        f.seek(foff); data = f.read(size)
    if flags & 0x100:                       # embedded file names
        n = data[0]; data = data[1 + n:]
    if comp:
        data = zlib.decompress(data[4:])
    return data


def c565(v):
    return ((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31


def avg_luma(dds):
    """Average luminance (0-255) of a DXT1/DXT3/DXT5 or 32-bit DDS, top mip only."""
    h, w = struct.unpack_from("<II", dds, 12)
    fourcc = dds[84:88]
    p = 128
    lum = lambda r, g, b: 0.2126 * r + 0.7152 * g + 0.0722 * b
    if fourcc in (b"DXT1", b"DXT3", b"DXT5"):
        bs = 8 if fourcc == b"DXT1" else 16
        nb = max(1, (w + 3) // 4) * max(1, (h + 3) // 4)
        tot = 0.0
        for k in range(nb):
            o = p + k * bs + (0 if bs == 8 else 8)
            a, b, idx = struct.unpack_from("<HHI", dds, o)
            ca, cb = c565(a), c565(b)
            if fourcc != b"DXT1" or a > b:
                pal = [ca, cb, tuple((2 * x + y) / 3 for x, y in zip(ca, cb)), tuple((x + 2 * y) / 3 for x, y in zip(ca, cb))]
            else:
                pal = [ca, cb, tuple((x + y) / 2 for x, y in zip(ca, cb)), (0, 0, 0)]
            pl = [lum(*c) for c in pal]
            tot += sum(pl[(idx >> (2 * i)) & 3] for i in range(16)) / 16
        return tot / nb
    bpp = struct.unpack_from("<I", dds, 88)[0]
    if bpp == 32:
        n = w * h; tot = 0.0
        for k in range(0, n * 4, 4 * 7):     # sample every 7th pixel
            b, g, r = dds[p + k], dds[p + k + 1], dds[p + k + 2]
            tot += lum(r, g, b)
        return tot / len(range(0, n * 4, 4 * 7))
    return None


def main(bsa, gen_dir, world):
    files = bsa_files(bsa)
    van = {k.split("/")[-1]: v for k, v in files.items() if k.startswith(f"textures/landscape/lod/{world}/diffuse/")}
    rows = []
    for fn in sorted(os.listdir(gen_dir)):
        if fn.lower() in van:
            g = avg_luma(open(os.path.join(gen_dir, fn), "rb").read())
            v = avg_luma(bsa_read(bsa, van[fn.lower()]))
            if g is not None and v:
                rows.append((fn, g, v))
    print(f"{len(rows)} matching textures (game has {len(van)}, generated folder has {len(os.listdir(gen_dir))})")
    if rows:
        import statistics
        ratio = [g / v for _, g, v in rows]
        print(f"generated / game brightness: median {statistics.median(ratio):.2f}, "
              f"min {min(ratio):.2f}, max {max(ratio):.2f}")
        for lvl in ("level4", "level8", "level16", "level32"):
            r = [g / v for fn, g, v in rows if f".{lvl}." in fn.lower()]
            if r:
                print(f"  {lvl:8} {len(r):4} textures, median ratio {statistics.median(r):.2f}, "
                      f"generated avg {statistics.mean([g for fn, g, v in rows if f'.{lvl}.' in fn.lower()]):.0f}, "
                      f"game avg {statistics.mean([v for fn, g, v in rows if f'.{lvl}.' in fn.lower()]):.0f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
