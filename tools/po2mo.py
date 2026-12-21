#!/usr/bin/env python3
"""Compile un fichier .po en .mo (format GNU gettext) sans dépendre de msgfmt. Usage : po2mo.py fr.po fr.mo"""
import ast
import struct
import sys


def parse_po(text: str) -> dict[str, str]:
    msgs: dict[str, str] = {}
    mid = mstr = None
    cur = None
    for raw in text.splitlines() + ["msgid \"\""]:
        line = raw.strip()
        if line.startswith("#"):
            continue
        if line.startswith("msgid "):
            if mid is not None and mstr is not None and (mstr or mid == ""):
                msgs[mid] = mstr
            mid, mstr, cur = ast.literal_eval(line[6:]), None, "id"
        elif line.startswith("msgstr "):
            mstr, cur = ast.literal_eval(line[7:]), "str"
        elif line.startswith('"'):
            val = ast.literal_eval(line)
            if cur == "id":
                mid += val
            elif cur == "str":
                mstr += val
    return msgs


def write_mo(msgs: dict[str, str], path: str) -> None:
    keys = sorted(msgs)
    ids = strs = b""
    offsets = []
    for k in keys:
        kb, vb = k.encode("utf-8"), msgs[k].encode("utf-8")
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"
        strs += vb + b"\0"
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    out = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    out += struct.pack(f"{2*n}i", *koffsets) + struct.pack(f"{2*n}i", *voffsets) + ids + strs
    with open(path, "wb") as fh:
        fh.write(out)


if __name__ == "__main__":
    write_mo(parse_po(open(sys.argv[1], encoding="utf-8").read()), sys.argv[2])
