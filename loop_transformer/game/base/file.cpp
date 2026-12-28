#include "file.hpp"
#include <atomic>
#include <cstdio>
#include <stdexcept>
#include <fcntl.h>
#include <unistd.h>

namespace game {
std::optional<std::string> read(const fs::path& p) {
    std::FILE* f = std::fopen(p.c_str(), "rb"); if (!f) return {};
    std::string s; char b[65536]; size_t n; while ((n = std::fread(b, 1, sizeof b, f)) > 0) s.append(b, n);
    const bool bad = std::ferror(f); std::fclose(f); if (bad) return {};
    return s;
}
std::string must_read(const fs::path& p) { if (auto s = read(p)) return std::move(*s); throw std::runtime_error("Cannot read "+p.filename().string()); }
void replace(const fs::path& p, std::string_view s, bool safe) {
    static std::atomic<unsigned> count{0};
    const fs::path fresh = p.string()+"."+std::to_string(::getpid())+"-"+std::to_string(count++);
    std::error_code e; if (p.has_parent_path()) fs::create_directories(p.parent_path(), e);
    const int f = ::open(fresh.c_str(), O_WRONLY|O_CREAT|O_EXCL, 0600); bool good = f >= 0;
    for (size_t o = 0; good && o < s.size();) { const ssize_t n = ::write(f, s.data()+o, s.size()-o); if (n <= 0) good = false; else o += size_t(n); }
    if (good && safe) good = ::fsync(f) == 0;
    if (f >= 0 && ::close(f)) good = false;
    if (good) { fs::rename(fresh, p, e); good = !e; }
    if (!good) { fs::remove(fresh, e); throw std::runtime_error("Cannot write "+p.filename().string()); }
}
Folders& folders() { static Folders f; return f; }
}
