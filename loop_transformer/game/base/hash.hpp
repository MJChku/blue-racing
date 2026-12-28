// The hashes by which the game names things: SHA-256 (keys, saves), SHA-1 (looks), SHA-512 (seeds from a text), BLAKE2b (sizes of parts).
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <string>
#include <string_view>

namespace game::hash {
using Bytes = std::string;
inline std::string hex(std::string_view b) { std::string s; for (unsigned char c : b) { s += "0123456789abcdef"[c>>4]; s += "0123456789abcdef"[c&15]; } return s; }
template<class T> T left(T x, int n) { return T(x<<n | x>>(sizeof(T)*8-n)); }
template<class T> T right(T x, int n) { return T(x>>n | x<<(sizeof(T)*8-n)); }
template<class T> T big(const char* s) { const auto* p = reinterpret_cast<const unsigned char*>(s); T v = 0; for (size_t i = 0; i < sizeof(T); i++) v = T(v<<8 | p[i]); return v; }
template<class T> void put(Bytes& out, T v) { for (int i = int(sizeof(T))-1; i >= 0; i--) out += char(v>>(8*i)); }
inline Bytes padded(std::string_view m, size_t block, size_t length) {
    Bytes b(m); b += char(0x80); while (b.size()%block != block-length) b += '\0';
    b.append(length-8, '\0'); put(b, uint64_t(m.size())*8); return b;
}
inline Bytes sha1(std::string_view m) {
    uint32_t h[5] = {0x67452301,0xEFCDAB89,0x98BADCFE,0x10325476,0xC3D2E1F0}; const Bytes b = padded(m, 64, 8);
    for (size_t o = 0; o < b.size(); o += 64) {
        uint32_t w[80]; for (int i = 0; i < 16; i++) w[i] = big<uint32_t>(&b[o+4*i]);
        for (int i = 16; i < 80; i++) w[i] = left(w[i-3]^w[i-8]^w[i-14]^w[i-16], 1);
        uint32_t p = h[0], q = h[1], r = h[2], s = h[3], e = h[4];
        for (int i = 0; i < 80; i++) {
            const uint32_t f = i < 20 ? (q&r)|(~q&s) : i < 40 || i >= 60 ? q^r^s : (q&r)|(q&s)|(r&s), k = i < 20 ? 0x5A827999 : i < 40 ? 0x6ED9EBA1 : i < 60 ? 0x8F1BBCDC : 0xCA62C1D6;
            const uint32_t t = left(p, 5)+f+e+k+w[i]; e = s; s = r; r = left(q, 30); q = p; p = t;
        }
        h[0] += p; h[1] += q; h[2] += r; h[3] += s; h[4] += e;
    }
    Bytes out; for (uint32_t x : h) put(out, x); return out;
}
// The first bits of the cube roots of the first primes; SHA-256 uses the upper half of the first 64.
inline constexpr uint64_t K512[80] = {
0x428a2f98d728ae22,0x7137449123ef65cd,0xb5c0fbcfec4d3b2f,0xe9b5dba58189dbbc,0x3956c25bf348b538,0x59f111f1b605d019,0x923f82a4af194f9b,0xab1c5ed5da6d8118,
0xd807aa98a3030242,0x12835b0145706fbe,0x243185be4ee4b28c,0x550c7dc3d5ffb4e2,0x72be5d74f27b896f,0x80deb1fe3b1696b1,0x9bdc06a725c71235,0xc19bf174cf692694,
0xe49b69c19ef14ad2,0xefbe4786384f25e3,0x0fc19dc68b8cd5b5,0x240ca1cc77ac9c65,0x2de92c6f592b0275,0x4a7484aa6ea6e483,0x5cb0a9dcbd41fbd4,0x76f988da831153b5,
0x983e5152ee66dfab,0xa831c66d2db43210,0xb00327c898fb213f,0xbf597fc7beef0ee4,0xc6e00bf33da88fc2,0xd5a79147930aa725,0x06ca6351e003826f,0x142929670a0e6e70,
0x27b70a8546d22ffc,0x2e1b21385c26c926,0x4d2c6dfc5ac42aed,0x53380d139d95b3df,0x650a73548baf63de,0x766a0abb3c77b2a8,0x81c2c92e47edaee6,0x92722c851482353b,
0xa2bfe8a14cf10364,0xa81a664bbc423001,0xc24b8b70d0f89791,0xc76c51a30654be30,0xd192e819d6ef5218,0xd69906245565a910,0xf40e35855771202a,0x106aa07032bbd1b8,
0x19a4c116b8d2d0c8,0x1e376c085141ab53,0x2748774cdf8eeb99,0x34b0bcb5e19b48a8,0x391c0cb3c5c95a63,0x4ed8aa4ae3418acb,0x5b9cca4f7763e373,0x682e6ff3d6b2b8a3,
0x748f82ee5defb2fc,0x78a5636f43172f60,0x84c87814a1f0ab72,0x8cc702081a6439ec,0x90befffa23631e28,0xa4506cebde82bde9,0xbef9a3f7b2c67915,0xc67178f2e372532b,
0xca273eceea26619c,0xd186b8c721c0c207,0xeada7dd6cde0eb1e,0xf57d4f7fee6ed178,0x06f067aa72176fba,0x0a637dc5a2c898a6,0x113f9804bef90dae,0x1b710b35131c471b,
0x28db77f523047d84,0x32caab7b40c72493,0x3c9ebe0a15c9bebc,0x431d67c49c100d4c,0x4cc5d4becb3e42b6,0x597f299cfc657e2a,0x5fcb6fab3ad6faec,0x6c44198c4a475817};
struct Turns { int a, b, c, d, e, f, g, h, i, j, k, l; };               // by how many bits the words turn (g..l: the message; i, l: shift)
template<class T, int Rounds> Bytes sha2(std::string_view m, const uint64_t (&start)[8], const Turns& t) {
    constexpr size_t block = 16*sizeof(T); constexpr int down = 64-8*int(sizeof(T));
    T h[8]; for (int i = 0; i < 8; i++) h[i] = T(start[i]);
    const Bytes b = padded(m, block, 2*sizeof(T));
    for (size_t o = 0; o < b.size(); o += block) {
        T w[Rounds]; for (int i = 0; i < 16; i++) w[i] = big<T>(&b[o+sizeof(T)*i]);
        for (int i = 16; i < Rounds; i++) {
            const T x = w[i-15], y = w[i-2];
            w[i] = T(w[i-16]+(right(x, t.g)^right(x, t.h)^(x>>t.i))+w[i-7]+(right(y, t.j)^right(y, t.k)^(y>>t.l)));
        }
        T v[8]; std::memcpy(v, h, sizeof v);
        for (int i = 0; i < Rounds; i++) {
            const T e = v[4], a = v[0];
            const T one = T(v[7]+(right(e, t.d)^right(e, t.e)^right(e, t.f))+((e&v[5])^(~e&v[6]))+T(K512[i]>>down)+w[i]);
            const T two = T((right(a, t.a)^right(a, t.b)^right(a, t.c))+((a&v[1])^(a&v[2])^(v[1]&v[2])));
            for (int j = 7; j > 0; j--) v[j] = v[j-1];
            v[4] = T(v[4]+one); v[0] = T(one+two);
        }
        for (int i = 0; i < 8; i++) h[i] = T(h[i]+v[i]);
    }
    Bytes out; for (T x : h) put(out, x); return out;
}
inline constexpr uint64_t IV512[8] = {0x6a09e667f3bcc908,0xbb67ae8584caa73b,0x3c6ef372fe94f82b,0xa54ff53a5f1d36f1,0x510e527fade682d1,0x9b05688c2b3e6c1f,0x1f83d9abfb41bd6b,0x5be0cd19137e2179};
inline constexpr uint64_t IV256[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
inline Bytes sha256(std::string_view m) { return sha2<uint32_t, 64>(m, IV256, {2,13,22, 6,11,25, 7,18,3, 17,19,10}); }
inline Bytes sha512(std::string_view m) { return sha2<uint64_t, 80>(m, IV512, {28,34,39, 14,18,41, 1,8,7, 19,61,6}); }
inline Bytes blake2b(std::string_view m, int size) {             // without a key
    static const unsigned char order[10][16] = {{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},{14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3},{11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4},{7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8},{9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13},
        {2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9},{12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11},{13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10},{6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5},{10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0}};
    uint64_t h[8]; std::memcpy(h, IV512, sizeof h); h[0] ^= 0x01010000u^unsigned(size);
    size_t done = 0;
    do {
        const size_t n = std::min<size_t>(128, m.size()-done); unsigned char part[128] = {}; if (n) std::memcpy(part, m.data()+done, n);
        done += n; uint64_t w[16], v[16];
        for (int i = 0; i < 16; i++) { w[i] = 0; for (int j = 7; j >= 0; j--) w[i] = w[i]<<8 | part[8*i+j]; }
        for (int i = 0; i < 8; i++) { v[i] = h[i]; v[i+8] = IV512[i]; }
        v[12] ^= done; if (done == m.size()) v[14] = ~v[14];
        auto mix = [&](int a, int b, int c, int d, uint64_t x, uint64_t y) { v[a] += v[b]+x; v[d] = right(v[d]^v[a], 32); v[c] += v[d]; v[b] = right(v[b]^v[c], 24); v[a] += v[b]+y; v[d] = right(v[d]^v[a], 16); v[c] += v[d]; v[b] = right(v[b]^v[c], 63); };
        for (int r = 0; r < 12; r++) {
            const unsigned char* s = order[r%10];
            mix(0,4,8,12,w[s[0]],w[s[1]]); mix(1,5,9,13,w[s[2]],w[s[3]]); mix(2,6,10,14,w[s[4]],w[s[5]]); mix(3,7,11,15,w[s[6]],w[s[7]]);
            mix(0,5,10,15,w[s[8]],w[s[9]]); mix(1,6,11,12,w[s[10]],w[s[11]]); mix(2,7,8,13,w[s[12]],w[s[13]]); mix(3,4,9,14,w[s[14]],w[s[15]]);
        }
        for (int i = 0; i < 8; i++) h[i] ^= v[i]^v[i+8];
    } while (done < m.size());
    Bytes out; for (int i = 0; i < size; i++) out += char(h[i/8]>>(8*(i%8)));
    return out;
}
}
