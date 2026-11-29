/* QR codes drawn in the browser, for two-step login setup: the authenticator app scans the otpauth:// link, so nobody
   types the key, and the key never leaves the page. Byte mode, error correction level M, versions 1 to 10 (up to 213
   bytes: an otpauth link with a long email address fits). Written after Project Nayuki's QR Code generator (MIT): the
   same steps, cut down to what this needs. tests/check_qr.py checks its output against stored matrices that Apple's
   QR reader decoded, and decodes fresh ones where it can.

   ReyozQR.matrix(text) -> rows of booleans (true = dark), or null when the text is too long
   ReyozQR.svg(text, px) -> an <svg> element (black on white, with the 4-module quiet zone), or null */
(function (root) {
  "use strict";
  var ECC = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26];   // error correction codewords per block, level M, versions 1-10
  var BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5];          // error correction blocks, level M, versions 1-10
  var MAX_VERSION = 10, QUIET = 4;

  function bit(x, i) { return ((x >>> i) & 1) !== 0; }

  function rawModules(ver) {             // modules left for data and error correction once the patterns are drawn
    var n = (16 * ver + 128) * ver + 64;
    if (ver >= 2) {
      var align = Math.floor(ver / 7) + 2;
      n -= (25 * align - 10) * align - 55;
      if (ver >= 7) n -= 36;
    }
    return n;
  }
  function dataCodewords(ver) { return Math.floor(rawModules(ver) / 8) - ECC[ver - 1] * BLOCKS[ver - 1]; }

  // ---------- Reed-Solomon over GF(256), polynomial 0x11D ----------
  function rsMul(x, y) {
    var z = 0;
    for (var i = 7; i >= 0; i--) {
      z = (z << 1) ^ ((z >>> 7) * 0x11D);
      z ^= ((y >>> i) & 1) * x;
    }
    return z;
  }
  function rsDivisor(degree) {
    var r = [], rootVal = 1, i, j;
    for (i = 0; i < degree - 1; i++) r.push(0);
    r.push(1);
    for (i = 0; i < degree; i++) {
      for (j = 0; j < r.length; j++) {
        r[j] = rsMul(r[j], rootVal);
        if (j + 1 < r.length) r[j] ^= r[j + 1];
      }
      rootVal = rsMul(rootVal, 0x02);
    }
    return r;
  }
  function rsRemainder(data, divisor) {
    var r = divisor.map(function () { return 0; });
    data.forEach(function (b) {
      var factor = b ^ r.shift();
      r.push(0);
      divisor.forEach(function (coef, i) { r[i] ^= rsMul(coef, factor); });
    });
    return r;
  }

  // ---------- the data: byte mode, its length, the bytes, a terminator and padding ----------
  function dataBytes(data, ver) {
    var bits = [], cap = dataCodewords(ver) * 8, out = [], i, j, pad;
    function put(v, n) { for (var k = n - 1; k >= 0; k--) bits.push((v >>> k) & 1); }
    put(4, 4);                                      // 0100: byte mode
    put(data.length, ver < 10 ? 8 : 16);
    data.forEach(function (b) { put(b, 8); });
    put(0, Math.min(4, cap - bits.length));
    put(0, (8 - bits.length % 8) % 8);
    for (pad = 0xEC; bits.length < cap; pad ^= 0xEC ^ 0x11) put(pad, 8);
    for (i = 0; i < bits.length; i += 8) {
      var b = 0;
      for (j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      out.push(b);
    }
    return out;
  }

  // split into blocks, add each block's error correction, then interleave them
  function withErrorCorrection(data, ver) {
    var nBlocks = BLOCKS[ver - 1], eccLen = ECC[ver - 1], raw = Math.floor(rawModules(ver) / 8);
    var nShort = nBlocks - raw % nBlocks, shortLen = Math.floor(raw / nBlocks);
    var div = rsDivisor(eccLen), blocks = [], k = 0, i, j;
    for (i = 0; i < nBlocks; i++) {
      var dat = data.slice(k, k + shortLen - eccLen + (i < nShort ? 0 : 1));
      k += dat.length;
      var ecc = rsRemainder(dat, div);
      if (i < nShort) dat.push(0);
      blocks.push(dat.concat(ecc));
    }
    var out = [];
    for (i = 0; i < blocks[0].length; i++) {
      for (j = 0; j < blocks.length; j++) {
        if (i !== shortLen - eccLen || j >= nShort) out.push(blocks[j][i]);   // short blocks' placeholder byte: skipped
      }
    }
    return out;
  }

  function alignmentPositions(ver) {
    if (ver === 1) return [];
    var n = Math.floor(ver / 7) + 2, size = ver * 4 + 17;
    var step = Math.ceil((ver * 4 + 4) / (n * 2 - 2)) * 2, out = [6];
    for (var p = size - 7; out.length < n; p -= step) out.splice(1, 0, p);
    return out;
  }

  function maskHit(m, x, y) {
    switch (m) {
      case 0: return (x + y) % 2 === 0;
      case 1: return y % 2 === 0;
      case 2: return x % 3 === 0;
      case 3: return (x + y) % 3 === 0;
      case 4: return (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0;
      case 5: return x * y % 2 + x * y % 3 === 0;
      case 6: return (x * y % 2 + x * y % 3) % 2 === 0;
      default: return ((x + y) % 2 + x * y % 3) % 2 === 0;
    }
  }

  function matrix(text) {
    var data = Array.prototype.slice.call(new TextEncoder().encode(String(text))), ver;
    for (ver = 1; ver <= MAX_VERSION; ver++) {
      if (4 + (ver < 10 ? 8 : 16) + data.length * 8 <= dataCodewords(ver) * 8) break;
    }
    if (ver > MAX_VERSION) return null;
    var size = ver * 4 + 17, mod = [], fn = [], i, j, x, y;
    for (i = 0; i < size; i++) {
      mod.push([]); fn.push([]);
      for (j = 0; j < size; j++) { mod[i].push(false); fn[i].push(false); }
    }
    function set(px, py, dark) { mod[py][px] = dark; fn[py][px] = true; }

    function finder(cx, cy) {
      for (var dy = -4; dy <= 4; dy++) {
        for (var dx = -4; dx <= 4; dx++) {
          var d = Math.max(Math.abs(dx), Math.abs(dy)), xx = cx + dx, yy = cy + dy;
          if (xx >= 0 && xx < size && yy >= 0 && yy < size) set(xx, yy, d !== 2 && d !== 4);
        }
      }
    }
    function alignment(cx, cy) {
      for (var dy = -2; dy <= 2; dy++) {
        for (var dx = -2; dx <= 2; dx++) set(cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }
    }
    function formatBits(m) {
      var info = (0 << 3) | m, rem = info, k;       // level M is 00
      for (k = 0; k < 10; k++) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
      var bits = ((info << 10) | rem) ^ 0x5412;
      for (k = 0; k <= 5; k++) set(8, k, bit(bits, k));
      set(8, 7, bit(bits, 6));
      set(8, 8, bit(bits, 7));
      set(7, 8, bit(bits, 8));
      for (k = 9; k < 15; k++) set(14 - k, 8, bit(bits, k));
      for (k = 0; k < 8; k++) set(size - 1 - k, 8, bit(bits, k));
      for (k = 8; k < 15; k++) set(8, size - 15 + k, bit(bits, k));
      set(8, size - 8, true);                       // the module that is always dark
    }
    function versionBits() {
      if (ver < 7) return;
      var rem = ver, k;
      for (k = 0; k < 12; k++) rem = (rem << 1) ^ ((rem >>> 11) * 0x1F25);
      var bits = (ver << 12) | rem;
      for (k = 0; k < 18; k++) {
        var a = size - 11 + k % 3, b = Math.floor(k / 3);
        set(a, b, bit(bits, k)); set(b, a, bit(bits, k));
      }
    }

    // the fixed patterns: timing, finders, alignment, format and version areas
    for (i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
    finder(3, 3); finder(size - 4, 3); finder(3, size - 4);
    var pos = alignmentPositions(ver), n = pos.length;
    for (i = 0; i < n; i++) {
      for (j = 0; j < n; j++) {
        if (!(i === 0 && j === 0 || i === 0 && j === n - 1 || i === n - 1 && j === 0)) alignment(pos[i], pos[j]);
      }
    }
    formatBits(0);                                  // reserves the format areas; redrawn with the chosen mask
    versionBits();

    // the codewords, in the zigzag: two columns at a time from the bottom right, up then down, skipping column 6
    var cw = withErrorCorrection(dataBytes(data, ver), ver), at = 0;
    for (var right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (var vert = 0; vert < size; vert++) {
        for (j = 0; j < 2; j++) {
          x = right - j;
          y = ((right + 1) & 2) === 0 ? size - 1 - vert : vert;
          if (!fn[y][x] && at < cw.length * 8) {
            mod[y][x] = bit(cw[at >>> 3], 7 - (at & 7));
            at++;
          }
        }
      }
    }

    function applyMask(m) {
      for (y = 0; y < size; y++) for (x = 0; x < size; x++) if (!fn[y][x] && maskHit(m, x, y)) mod[y][x] = !mod[y][x];
    }
    function penalty() {
      var p = 0, dark = 0, run, k, line, a, b;
      for (a = 0; a < size; a++) {
        for (k = 0; k < 2; k++) {                   // rows, then columns
          line = [];
          for (b = 0; b < size; b++) line.push(k === 0 ? mod[a][b] : mod[b][a]);
          run = 1;
          for (b = 1; b < size; b++) {              // runs of 5 or more of one colour
            if (line[b] === line[b - 1]) { run++; if (run === 5) p += 3; else if (run > 5) p += 1; } else run = 1;
          }
          for (b = 0; b + 11 <= size; b++) {        // finder-like 1:1:3:1:1 with 4 light modules on one side
            var s = "";
            for (var c = 0; c < 11; c++) s += line[b + c] ? "1" : "0";
            if (s === "10111010000" || s === "00001011101") p += 40;
          }
        }
      }
      for (y = 0; y < size - 1; y++) {              // 2x2 blocks of one colour
        for (x = 0; x < size - 1; x++) {
          var v = mod[y][x];
          if (v === mod[y][x + 1] && v === mod[y + 1][x] && v === mod[y + 1][x + 1]) p += 3;
        }
      }
      for (y = 0; y < size; y++) for (x = 0; x < size; x++) if (mod[y][x]) dark++;
      return p + Math.floor(Math.abs(dark * 20 - size * size * 10) / (size * size)) * 10;   // far from half dark
    }

    var best = 0, bestScore = Infinity, m;
    for (m = 0; m < 8; m++) {
      applyMask(m); formatBits(m);
      var score = penalty();
      if (score < bestScore) { best = m; bestScore = score; }
      applyMask(m);                                 // undo (the mask is its own inverse)
    }
    applyMask(best); formatBits(best);
    return mod;
  }

  function svg(text, px) {
    var m = matrix(text);
    if (!m || typeof document === "undefined") return null;
    var n = m.length + QUIET * 2, ns = "http://www.w3.org/2000/svg", d = "", x, y;
    for (y = 0; y < m.length; y++) for (x = 0; x < m.length; x++) if (m[y][x]) d += "M" + (x + QUIET) + " " + (y + QUIET) + "h1v1h-1z";
    var el = document.createElementNS(ns, "svg"), bg = document.createElementNS(ns, "rect"), dots = document.createElementNS(ns, "path");
    el.setAttribute("viewBox", "0 0 " + n + " " + n);
    el.setAttribute("width", String(px || 200));
    el.setAttribute("height", String(px || 200));
    el.setAttribute("shape-rendering", "crispEdges");
    el.setAttribute("role", "img");
    bg.setAttribute("width", String(n)); bg.setAttribute("height", String(n)); bg.setAttribute("fill", "#fff");
    dots.setAttribute("d", d); dots.setAttribute("fill", "#000");
    el.appendChild(bg); el.appendChild(dots);
    return el;
  }

  root.ReyozQR = { matrix: matrix, svg: svg };
})(typeof window !== "undefined" ? window : globalThis);
