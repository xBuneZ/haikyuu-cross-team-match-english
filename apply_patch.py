#!/usr/bin/env python3
"""Haikyu!! Cross Team Match! - English fan translation patcher.

Usage:  python apply_patch.py YOUR_DUMP [output_folder] [--id TITLEID]

YOUR_DUMP is a decrypted .3ds/.cci/.cxi/.cia made from your own copy of the game.
Only Python 3.8+ is needed. No game data is included with this patch."""
import argparse, concurrent.futures as cf, hashlib, json, lzma, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = '0004000000187C00'

def u32(b, o): return struct.unpack_from('<I', b, o)[0]
def u64(b, o): return struct.unpack_from('<Q', b, o)[0]
def align(n, a): return (n + a - 1) // a * a
def sha(b): return hashlib.sha256(b).hexdigest()

# ---- compression used by the game ----
def lz11(d, p=0):
    assert d[p] == 0x11, 'not LZ11'
    n = int.from_bytes(d[p+1:p+4], 'little'); p += 4
    if not n: n = int.from_bytes(d[p:p+4], 'little'); p += 4
    o = bytearray()
    while len(o) < n:
        c = d[p]; p += 1
        for b in range(7, -1, -1):
            if len(o) >= n: break
            if not c >> b & 1: o.append(d[p]); p += 1; continue
            t = d[p] >> 4
            if t == 0:
                l = ((d[p] & 15) << 4 | d[p+1] >> 4) + 0x11; q = (d[p+1] & 15) << 8 | d[p+2]; p += 3
            elif t == 1:
                l = ((d[p] & 15) << 12 | d[p+1] << 4 | d[p+2] >> 4) + 0x111; q = (d[p+2] & 15) << 8 | d[p+3]; p += 4
            else:
                l = t + 1; q = (d[p] & 15) << 8 | d[p+1]; p += 2
            q += 1; s = len(o) - q
            assert s >= 0, 'bad reference'
            if q >= l: o += o[s:s+l]
            else:
                for i in range(l): o.append(o[s+i])
    assert len(o) == n
    return bytes(o)
def dec(d): return lz11(d, 8) if d[:8] == b'ustcomp\0' else d
def comp(d):
    """Deterministic greedy LZ11 packer: output must stay byte-identical."""
    n=len(d); assert n<1<<24
    o=bytearray(b'ustcomp\0\x11'+n.to_bytes(3,'little')); tab={}; p=0
    while p<n:
        fi=len(o); o.append(0); fl=0
        for b in range(7,-1,-1):
            if p>=n: break
            best=0;bq=0;k=d[p:p+3]
            for s in reversed(tab.get(k,())[-32:] if len(k)==3 else ()):
                q=p-s
                if q>4096: break
                l=3;m=min(n-p,0x1000)
                while l<m and d[s+l]==d[p+l]: l+=1
                if l>best: best=l;bq=q
            if best>=3:
                fl|=1<<b;q=bq-1
                if best<=16: o+=bytes([(best-1)<<4|q>>8,q&255])
                elif best<=0x110: l=best-0x11;o+=bytes([l>>4,(l&15)<<4|q>>8,q&255])
                else: l=best-0x111;o+=bytes([0x10|l>>12,l>>4&255,(l&15)<<4|q>>8,q&255])
            else: best=1;o.append(d[p])
            for i in range(p,p+best): tab.setdefault(d[i:i+3],[]).append(i)
            p+=best
        o[fi]=fl
    return bytes(o)

def blz(d):
    """Backwards LZ used by .code"""
    a, extra = struct.unpack('<II', d[-8:])
    top, foot = a & 0xFFFFFF, a >> 24
    out = bytearray(d) + bytes(extra)
    src, stop, dst = len(d) - foot, len(d) - top, len(out)
    while src > stop:
        src -= 1; ctl = out[src]
        for bit in range(7, -1, -1):
            if src <= stop: break
            if ctl >> bit & 1:
                src -= 2; v = out[src] | out[src + 1] << 8
                disp = (v & 0xFFF) + 3
                for _ in range((v >> 12) + 3):
                    dst -= 1; out[dst] = out[dst + disp]
            else:
                src -= 1; dst -= 1; out[dst] = out[src]
    return bytes(out)

# ---- reading the dump ----
class Dump:
    def __init__(self, path):
        self.f = open(path, 'rb')
        b = self.base = self.find()
        h = self.rd(b, 0x200)
        if h[0x100:0x104] != b'NCCH': sys.exit('Main NCCH not found')
        tid = '%016X' % u64(h, 0x118)
        if tid != GAME: sys.exit('This is not Haikyu!! Cross Team Match! (title ID %s, expected %s)' % (tid, GAME))
        if not h[0x18F] & 4: sys.exit('This dump is still encrypted. Decrypt it first (GodMode9: "Decrypt file").')
        self.h, self.mu = h, 0x200 << h[0x18E]
        self.files = self.romfs(b + u32(h, 0x1B0) * self.mu)
    def rd(self, off, n):
        self.f.seek(off); b = self.f.read(n)
        if len(b) != n: sys.exit('The dump is truncated')
        return b
    def find(self):
        h = self.rd(0, 0x200)
        if h[0x100:0x104] == b'NCCH': return 0
        if h[0x100:0x104] == b'NCSD': return u32(h, 0x120) * 0x200
        if u32(h, 0) == 0x2020:
            off = align(0x2020, 64)
            for o in (0x08, 0x0C, 0x10): off += align(u32(h, o), 64)
            if self.rd(off + 0x100, 4) == b'NCCH': return off
            sys.exit('This CIA is encrypted. Decrypt it first (GodMode9: "Decrypt file").')
        sys.exit('Not a .3ds/.cci/.cxi/.cia file')
    def code(self):
        packed = self.rd(self.base + 0x200, 0x800)[0x0D] & 1
        e = self.base + u32(self.h, 0x1A0) * self.mu; t = self.rd(e, 0x200)
        for i in range(10):
            if t[i*16:i*16+8].rstrip(b'\0') == b'.code':
                d = self.rd(e + 0x200 + u32(t, i*16+8), u32(t, i*16+12))
                return blz(d) if packed else d
        sys.exit('.code not found')
    def romfs(self, base):
        h = self.rd(base, 0x60)
        if h[:4] != b'IVFC': sys.exit('Unreadable RomFS (still encrypted?)')
        l3 = base + align(0x60 + u32(h, 8), 1 << u32(h, 0x4C)); h = self.rd(l3, 0x28)
        dirs, files = self.rd(l3 + u32(h, 0x0C), u32(h, 0x10)), self.rd(l3 + u32(h, 0x1C), u32(h, 0x20))
        data, NONE, res, stack = l3 + u32(h, 0x24), 0xFFFFFFFF, {}, [(0, '')]
        while stack:
            d, path = stack.pop()
            while d != NONE:
                sib, child, first, n = u32(dirs, d+4), u32(dirs, d+8), u32(dirs, d+12), u32(dirs, d+20)
                p = path + dirs[d+24:d+24+n].decode('utf-16le') + '/' if n else path
                while first != NONE:
                    n = u32(files, first+28)
                    res[p + files[first+32:first+32+n].decode('utf-16le')] = (data + u64(files, first+8), u64(files, first+16))
                    first = u32(files, first+4)
                if child != NONE: stack.append((child, p))
                d = sib
        return res
    def read(self, name):
        if name not in self.files: sys.exit('File missing in the dump: ' + name)
        return self.rd(*self.files[name])

# ---- applying ----
def join(parts, src, lit, packed):
    """parts: [src_id, offset, length] copies from the dump, [-1, offset, length] patch bytes, [-2, k] repacked block"""
    o = bytearray()
    for p in parts:
        if p[0] == -2: o += packed[p[1]]
        else: o += (lit if p[0] == -1 else src[p[0]])[p[1]:p[1]+p[2]]
    return bytes(o)

def apply(patch, read, log=print):
    """Returns {path: bytes}. read(path) gives the original file."""
    n = u32(patch, 0); M = json.loads(patch[4:4+n]); lit = patch[4+n:]
    src = []
    for s in M['sources']:              # 'path' or [parent, offset, length] = unpacked piece of a previous one
        if isinstance(s, str):
            b = read(s)
            if sha(b) != M['original'][s]: sys.exit('Different game version or modified dump: ' + s)
            src.append(b)
        else: src.append(dec(src[s[0]][s[1]:s[1]+s[2]]))
    raw = [join(p, src, lit, None) for p in M['blocks']]
    log('Repacking %d blocks...' % len(raw))
    with cf.ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as ex:
        packed = list(ex.map(comp, raw, chunksize=8))
    out = {}
    for path, (parts, h) in M['files'].items():
        b = join(parts, src, lit, packed)
        if sha(b) != h: sys.exit('Check failed for %s. Nothing was written.' % path)
        out[path] = b
    return out

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('dump'); a.add_argument('output', nargs='?', default='output')
    a.add_argument('--id', default=GAME, help='title ID of the output folder (only if yours was installed with another one)')
    a = a.parse_args()
    if not re.fullmatch('[0-9A-Fa-f]{16}', a.id): sys.exit('A title ID has 16 hexadecimal digits')
    print('Reading the dump...'); d = Dump(a.dump)
    patch = lzma.decompress(open(os.path.join(HERE, 'patch.bin'), 'rb').read())
    out = apply(patch, lambda p: d.code() if p == 'code.bin' else d.read(p[6:]))
    root = os.path.join(a.output, 'luma', 'titles', a.id.upper())
    for p, b in out.items():
        q = os.path.join(root, *p.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, 'wb') as g: g.write(b)
    print('Done: %d files checked and written to %s' % (len(out), root))
    print('Copy the "luma" folder to the root of your SD card.')

if __name__ == '__main__': main()
