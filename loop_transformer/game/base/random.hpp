// Random numbers as Python's random.Random gives them for the same seed: the Mersenne Twister and what is made from it.
// Never draw twice in one expression: C++ does not say which side of a + it works out first. One draw, one statement.
#pragma once
#include "hash.hpp"
#include "num.hpp"

namespace game {
class Random {
    uint32_t mt[624]; int at = 624; double kept = 0.; bool has = false;
    void start(const std::vector<uint32_t>& key) {
        mt[0] = 19650218u; for (int i = 1; i < 624; i++) mt[i] = 1812433253u*(mt[i-1]^(mt[i-1]>>30))+uint32_t(i);
        int i = 1, j = 0; const int n = int(key.size());
        for (int k = std::max(624, n); k; k--) {
            mt[i] = (mt[i]^((mt[i-1]^(mt[i-1]>>30))*1664525u))+key[j]+uint32_t(j);
            if (++i >= 624) { mt[0] = mt[623]; i = 1; }
            if (++j >= n) j = 0;
        }
        for (int k = 623; k; k--) { mt[i] = (mt[i]^((mt[i-1]^(mt[i-1]>>30))*1566083941u))-uint32_t(i); if (++i >= 624) { mt[0] = mt[623]; i = 1; } }
        mt[0] = 0x80000000u; at = 624;
    }
    uint32_t next() {
        if (at >= 624) {
            for (int k = 0; k < 624; k++) { const uint32_t y = (mt[k]&0x80000000u)|(mt[(k+1)%624]&0x7fffffffu); mt[k] = mt[(k+397)%624]^(y>>1)^(y&1 ? 0x9908b0dfu : 0u); }
            at = 0;
        }
        uint32_t y = mt[at++]; y ^= y>>11; y ^= (y<<7)&0x9d2c5680u; y ^= (y<<15)&0xefc60000u; return y^(y>>18);
    }
    Random() = default;
public:
    static Random of(int64_t seed) {                                 // the sign does not count
        return of(seed < 0 ? 0-uint64_t(seed) : uint64_t(seed));
    }
    static Random of(int seed) { return of(int64_t(seed)); }
    static Random of(uint64_t s) {
        std::vector<uint32_t> k{uint32_t(s)}; if (s>>32) k.push_back(uint32_t(s>>32));
        Random r; r.start(k); return r;
    }
    static Random of(std::string_view text) {                        // the number whose bytes are the text and its SHA-512, the highest first
        const std::string b = std::string(text)+hash::sha512(text); std::vector<uint32_t> k; const int n = int(b.size());
        for (int i = 0; i < n; i += 4) { uint32_t w = 0; for (int j = 0; j < 4 && i+j < n; j++) w |= uint32_t(uint8_t(b[n-1-i-j]))<<(8*j); k.push_back(w); }
        while (k.size() > 1 && !k.back()) k.pop_back();
        Random r; r.start(k); return r;
    }
    double random() { const uint32_t a = next()>>5, b = next()>>6; return (a*67108864.+b)*(1./9007199254740992.); }
    uint64_t bits(int k) {
        if (k <= 0) return 0;
        if (k <= 32) return next()>>(32-k);
        const uint64_t low = next(); return low | uint64_t(next()>>(64-k))<<32;
    }
    uint64_t below(uint64_t n) { int k = 0; while (k < 64 && n>>k) k++; uint64_t r = bits(k); while (r >= n) r = bits(k); return r; }
    double uniform(double a, double b) { return a+(b-a)*random(); }
    double gauss(double mean, double spread) {
        double z = kept;
        if (has) has = false;
        else { const double angle = random()*TAU, far = std::sqrt(-2.*std::log(1.-random())); z = std::cos(angle)*far; kept = std::sin(angle)*far; has = true; }
        return mean+z*spread;
    }
    template<class T> const T& choice(const std::vector<T>& l) { return l[below(l.size())]; }
    template<class T> std::vector<T> sample(std::vector<T> pool, int k) {
        const int n = int(pool.size()); int room = 21; if (k > 5) room += int(std::pow(4., std::ceil(std::log(k*3.)/std::log(4.))));
        std::vector<T> out;
        if (n <= room) for (int i = 0; i < k; i++) { const size_t j = below(n-i); out.push_back(pool[j]); pool[j] = pool[n-i-1]; }
        else { std::vector<char> taken(n); for (int i = 0; i < k; i++) { size_t j = below(n); while (taken[j]) j = below(n); taken[j] = 1; out.push_back(pool[j]); } }
        return out;
    }
};
}
