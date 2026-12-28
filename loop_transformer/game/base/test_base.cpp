// Answers of base/ for test_game_base.py: one question per line on stdin, one answer per line on stdout.
#include "random.hpp"
#include <iostream>
#include <sstream>
namespace game {
int answers() {
    std::string line; std::ios::sync_with_stdio(false);
    while (std::getline(std::cin, line)) {
        std::istringstream in(line); std::string what, word; in >> what; std::vector<double> v; std::string out;
        auto numbers = [&] { while (in >> word) v.push_back(std::strtod(word.c_str(), nullptr)); };
        auto text = [&] { std::string t; in >> word; if (word != "-") for (size_t i = 0; i+1 < word.size(); i += 2) t += char(std::stoi(word.substr(i, 2), nullptr, 16)); return t; };
        if (what == "repr") { numbers(); out = repr(v[0]); }
        else if (what == "round") { numbers(); out = repr(round(v[0], int(v[1]))); }
        else if (what == "whole") { numbers(); out = repr(round(v[0])); }
        else if (what == "sum") { numbers(); out = repr(sum(v)); }
        else if (what == "hypot") { numbers(); out = repr(v.size() == 2 ? hypot(v[0], v[1]) : hypot(v[0], v[1], v[2])); }
        else if (what == "mod") { numbers(); out = repr(mod(v[0], v[1]))+" "+repr(floordiv(v[0], v[1])); }
        else if (what == "interp") { numbers(); const int n = int(v.size()-1)/2; out = repr(interp(v[0], &v[1], &v[1+n], n)); }
        else if (what == "hash") { const std::string t = text(); out = hash::hex(hash::sha1(t))+" "+hash::hex(hash::sha256(t))+" "+hash::hex(hash::sha512(t))+" "+hash::hex(hash::blake2b(t, 8))+" "+hash::hex(hash::blake2b(t, 64)); }
        else {                                              // seed <number> or text <hex>
            Random r = Random::of(int64_t(0)); if (what == "seed") { long long s; in >> s; r = Random::of(int64_t(s)); } else r = Random::of(std::string_view(text()));
            std::vector<int> few, many; for (int i = 0; i < 12; i++) few.push_back(i); for (int i = 0; i < 400; i++) many.push_back(i);
            for (int i = 0; i < 700; i++) r.random();
            out = repr(r.random()); out += " "+repr(r.gauss(0, 1)); out += " "+repr(r.uniform(-3, 7)); out += " "+repr(r.gauss(2, .3)); out += " "+repr(r.gauss(0, 1)); out += " "+std::to_string(r.choice(many));
            for (int k : {5, 32, 40, 64}) out += " "+std::to_string(r.bits(k));
            for (int i : r.sample(few, 7)) out += " "+std::to_string(i);
            for (int i : r.sample(many, 9)) out += " "+std::to_string(i);
        }
        std::cout << out << '\n';
    }
    return 0;
}
}
int main() { return game::answers(); }
