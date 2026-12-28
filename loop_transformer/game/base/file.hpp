// Files: read whole, or replaced whole, so that nobody ever sees half of one.
#pragma once
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>

namespace game {
namespace fs = std::filesystem;
std::optional<std::string> read(const fs::path&);
std::string must_read(const fs::path&);                              // throws std::runtime_error with the name of the file
void replace(const fs::path&, std::string_view, bool safe = false);  // safe: on the disk before the old one goes; throws std::runtime_error
struct Folders { fs::path game, data; };                             // where the game's own files are, and where it may write
Folders& folders();
}
