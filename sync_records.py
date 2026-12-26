#!/usr/bin/env python3
"""Sync the public Tencent Docs collection-result sheet into data.json for GitHub Pages."""
import base64
import datetime as dt
import json
import os
import re
import struct
import sys
import urllib.request
import zlib

URL = "https://docs.qq.com/dop-api/opendoc?tab=yont1v&id=DZmxqZXJ0bVNDYkhS&outformat=1&normal=1"
REFERER = "https://docs.qq.com/sheet/DZmxqZXJ0bVNDYkhS?tab=yont1v"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")


def read_varint(buf, i):
    val = 0
    shift = 0
    while True:
        b = buf[i]
        i += 1
        val |= (b & 0x7F) << shift
        if b < 128:
            return val, i
        shift += 7


def fields(buf):
    i = 0
    out = []
    n = len(buf)
    while i < n:
        key, i = read_varint(buf, i)
        fn, wt = key >> 3, key & 7
        if wt == 0:
            val, i = read_varint(buf, i)
            out.append((fn, wt, val))
        elif wt == 1:
            out.append((fn, wt, buf[i:i + 8]))
            i += 8
        elif wt == 2:
            ln, i = read_varint(buf, i)
            out.append((fn, wt, buf[i:i + ln]))
            i += ln
        elif wt == 5:
            out.append((fn, wt, buf[i:i + 4]))
            i += 4
        else:
            raise ValueError("unsupported wire type %s" % wt)
    if i != n:
        raise ValueError("protobuf truncated")
    return out


def one(fs, num, wt=None):
    for fn, w, val in fs:
        if fn == num and (wt is None or w == wt):
            return val
    return None


def find_msgs(buf, target, depth=0):
    if depth > 12:
        return
    try:
        fs = fields(buf)
    except Exception:
        return
    for fn, wt, val in fs:
        if wt != 2:
            continue
        if fn == target:
            yield val
        if len(val) > 1:
            yield from find_msgs(val, target, depth + 1)


def unwrap_string(raw):
    try:
        fs = fields(raw)
        for fn, wt, val in fs:
            if fn == 1 and wt == 2:
                return val.decode("utf-8").strip()
    except Exception:
        pass
    return raw.decode("utf-8", "replace").strip()


def excel_dt(value):
    base = dt.datetime(1899, 12, 30)
    sec = round(value * 86400)
    return base + dt.timedelta(seconds=sec)


def fmt_value(value):
    if isinstance(value, float):
        if abs(value - round(value)) < 1e-9 and value < 80000:
            return excel_dt(value).strftime("%Y-%m-%d")
        if value < 80000:
            return excel_dt(value).strftime("%Y-%m-%d %H:%M:%S")
        return str(round(value, 4))
    return str(value).strip()


def split_filters(text):
    # The multi-select checkbox column normally arrives as one string with
    # separators between selected options; keep original order and strip blanks.
    parts = re.split(r"[,，;；\n]+", str(text))
    return [p.strip() for p in parts if p.strip()]


def get_payload(input_file=None):
    if input_file:
        return open(input_file, encoding="utf-8").read()
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
        "Referer": REFERER,
        "Accept": "*/*",
    })
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8")


def parse_sheet(raw):
    data = json.loads(raw)
    cv = data["clientVars"]["collab_client_vars"]
    text0 = cv["initialAttributedText"]["text"][0]
    sheet = zlib.decompress(base64.b64decode(text0["related_sheet"]))

    msg19 = next(find_msgs(sheet, 19), None)
    if msg19 is None:
        raise ValueError("sheet data block not found")
    mfields = fields(msg19)
    pool_msg = one(mfields, 5, 2)
    if pool_msg is None:
        raise ValueError("cell pool not found")
    pool_fields = fields(pool_msg)

    strings = []
    numbers = []
    for fn, wt, val in pool_fields:
        if fn == 1 and wt == 2:
            strings.append(unwrap_string(val))
        elif fn == 3 and wt == 2:
            inner = fields(val)
            raw64 = next((v for f, w, v in inner if w == 1 and isinstance(v, bytes)), None)
            if raw64 is not None and len(raw64) == 8:
                numbers.append(struct.unpack("<d", raw64)[0])

    rows = {}
    for fn, wt, val in mfields:
        if fn != 6 or wt != 2:
            continue
        cf = fields(val)
        row_field = one(cf, 1, 0)
        if not row_field:
            continue
        col = one(cf, 2, 0) or 0
        style = one(cf, 3, 2)
        if style is None:
            continue
        sf = fields(style)
        ref_container = one(sf, 2, 2)
        if ref_container is None:
            continue
        ref = one(fields(ref_container), 1, 0)
        if ref is None:
            continue
        if ref >= 128:
            idx = ref - 129
            value = numbers[idx] if 0 <= idx < len(numbers) else ""
        else:
            value = strings[ref] if 0 <= ref < len(strings) else ""
        rows.setdefault(row_field, {})[col] = value

    records = []
    for row_idx in sorted(rows):
        cols = rows[row_idx]
        a = fmt_value(cols.get(0, ""))
        b = fmt_value(cols.get(1, ""))
        c = fmt_value(cols.get(2, ""))
        d = fmt_value(cols.get(3, ""))
        if not any([a, b, c, d]):
            continue
        date_m = re.search(r"\d{4}-\d{2}-\d{2}", c)
        date_str = date_m.group(0) if date_m else c
        records.append({
            "submitter": a,
            "submitted_at": b,
            "date": date_str,
            "filters": split_filters(d),
            "filters_text": d,
        })
    records.sort(key=lambda r: (r["date"], r["submitted_at"]), reverse=True)
    return {
        "source": "腾讯文档净水器滤芯更换记录收集表",
        "source_url": REFERER,
        "form_url": "https://docs.qq.com/form/page/DZnNJVHh2WHZhZHp1",
        "updated_at": dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0).isoformat(),
        "count": len(records),
        "records": records,
    }


def main():
    input_file = sys.argv[1] if len(sys.argv) > 1 else None
    result = parse_sheet(get_payload(input_file))
    old = None
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            old = None
    # Ignore the volatile timestamp when deciding whether data changed.
    old_cmp = old and {k: v for k, v in old.items() if k != "updated_at"}
    new_cmp = {k: v for k, v in result.items() if k != "updated_at"}
    changed = old_cmp != new_cmp
    if changed:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("CHANGED=" + ("1" if changed else "0"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
