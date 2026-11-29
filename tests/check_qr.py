"""The QR codes on the two-step login setup page (static/platform/qr.js): the right size for each length, the fixed
patterns and format bits where a scanner expects them, and the same modules as codes Apple's QR reader decoded. On a
Mac (swift present) every code is also drawn as a PNG and decoded with Apple's Vision framework, the way a phone's
camera reads it. Prints one PASS/FAIL line per check (tests/run.py). Needs node."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731

SAMPLE = "otpauth://totp/Reyoz:owner%40example.com?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP&issuer=Reyoz&digits=6&period=30"
LONG = ("otpauth://totp/Reyoz:a.very.long.name.for.someone%40example-company-domain.co.uk"
        "?secret=ABCDEFGHIJKLMNOPQRSTUVWXYZ234567&issuer=Reyoz&digits=6&period=30")
TEXTS = {"hi": 1, "otpauth://totp/Reyoz:a%40b.co": 3, SAMPLE: 7, LONG: 8, "Café ü ★ unicode": 2, "x" * 213: 10}
# sha256 of each matrix ("0"/"1" rows joined by newlines), from codes Apple's Vision decoded back to the same text
GOLDEN = {}       # filled in below from GOLDEN_JSON
GOLDEN_JSON = os.path.join(ROOT, "tests", "qr_golden.json")

with tempfile.TemporaryDirectory(prefix="va-qr-") as tmp:
    src = os.path.join(tmp, "texts.json")
    out = os.path.join(tmp, "matrices.json")
    json.dump(list(TEXTS) + ["x" * 214], open(src, "w"))
    script = ("require(process.argv[1]); const fs = require('fs'); const out = {};"
              "for (const t of JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))) out[t] = globalThis.ReyozQR.matrix(t);"
              "fs.writeFileSync(process.argv[3], JSON.stringify(out));")
    r = subprocess.run(["node", "-e", script, os.path.join(ROOT, "static", "platform", "qr.js"), src, out],
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0, "qr.js runs in node" + (": " + r.stderr[-200:] if r.returncode else ""))
    m = json.load(open(out)) if r.returncode == 0 else {}

    def flat(rows):
        return "\n".join("".join("1" if v else "0" for v in row) for row in rows)

    sizes = {t: (len(m[t]) - 17) // 4 for t in TEXTS if m.get(t)}
    ok(sizes == TEXTS, f"each text gets the smallest version that holds it ({sizes == TEXTS or sizes})")
    ok(m.get("x" * 214, 0) is None, "longer than version 10 holds (213 bytes): no code, the page shows the key alone")

    def finder_at(rows, x0, y0):
        for dy in range(7):
            for dx in range(7):
                d = max(abs(dx - 3), abs(dy - 3))
                if rows[y0 + dy][x0 + dx] != (d != 2):
                    return False
        return True

    def format_ok(rows):
        """The format bits next to the top-left finder: a valid BCH(15,5) word for error correction level M."""
        n = len(rows)
        coords = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(14 - i, 8) for i in range(9, 15)]
        bits = sum((1 << i) for i, (x, y) in enumerate(coords) if rows[y][x]) ^ 0x5412
        data, rem = bits >> 10, bits >> 10
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        second = [(n - 1 - i, 8) for i in range(8)] + [(8, n - 15 + i) for i in range(8, 15)]
        copy = sum((1 << i) for i, (x, y) in enumerate(second) if rows[y][x]) ^ 0x5412
        return bits == ((data << 10) | (rem & 0x3FF)) and data >> 3 == 0 and copy == bits

    shapes = all(finder_at(rows, 0, 0) and finder_at(rows, len(rows) - 7, 0) and finder_at(rows, 0, len(rows) - 7)
                 and all(rows[6][i] == (i % 2 == 0) for i in range(8, len(rows) - 8)) and rows[len(rows) - 8][8]
                 for t, rows in m.items() if rows)
    ok(shapes, "finder, timing and dark modules where scanners look for them")
    ok(all(format_ok(rows) for rows in m.values() if rows), "format bits: level M, a valid code word, both copies the same")

    golden = json.load(open(GOLDEN_JSON)) if os.path.exists(GOLDEN_JSON) else {}
    now = {t: hashlib.sha256(flat(m[t]).encode()).hexdigest() for t in TEXTS if m.get(t)}
    ok(golden and all(now.get(t) == h for t, h in golden.items()) and set(golden) == set(TEXTS),
       "the same codes as the ones Apple's QR reader decoded (tests/qr_golden.json)")

    swift = shutil.which("swift") if sys.platform == "darwin" else None
    if swift:                      # a Mac: decode them for real, like a phone's camera
        def png(rows, path, scale=6, quiet=4):
            n = len(rows)
            w = (n + 2 * quiet) * scale
            raw = bytearray()
            for py in range(w):
                raw.append(0)
                y = py // scale - quiet
                for px in range(w):
                    x = px // scale - quiet
                    raw.append(0 if (0 <= x < n and 0 <= y < n and rows[y][x]) else 255)

            def chunk(kind, data):
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
            with open(path, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, w, 8, 0, 0, 0, 0))
                        + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))

        files = {}
        for i, t in enumerate(TEXTS):
            files[f"qr{i}.png"] = t
            png(m[t], os.path.join(tmp, f"qr{i}.png"))
        decoder = os.path.join(tmp, "decode.swift")
        with open(decoder, "w") as f:
            f.write('import Foundation\nimport Vision\nimport CoreImage\n'
                    'for path in CommandLine.arguments.dropFirst() {\n'
                    '  guard let image = CIImage(contentsOf: URL(fileURLWithPath: path)) else { continue }\n'
                    '  let request = VNDetectBarcodesRequest()\n  request.symbologies = [.qr]\n'
                    '  try? VNImageRequestHandler(ciImage: image, options: [:]).perform([request])\n'
                    '  let payload = (request.results ?? []).first?.payloadStringValue ?? ""\n'
                    '  let data = try! JSONSerialization.data(withJSONObject: [(path as NSString).lastPathComponent, payload])\n'
                    '  print(String(data: data, encoding: .utf8)!)\n}\n')
        r = subprocess.run([swift, decoder] + [os.path.join(tmp, f) for f in files], capture_output=True, text=True, timeout=300)
        read = dict(json.loads(line) for line in r.stdout.splitlines() if line.startswith("["))
        right = [f for f, t in files.items() if read.get(f) == t]
        ok(len(right) == len(files), f"Apple's QR reader decodes every one back to its text ({len(right)}/{len(files)})")
        if len(right) == len(files) and golden != now:
            print("(tests/qr_golden.json is out of date; these codes decode correctly, so it could be refreshed with them)")
