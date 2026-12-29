// The paint of a car: colours, finish, pattern, start number and team name. Stored with the car, checked here, drawn by race/shell.js.
// Paint changes the looks and the mass, nothing else. Everything here is shown to other players.
#pragma once
#include "../base/json.hpp"
#include <string>

namespace game::car::paint {
inline constexpr const char* KEYS[] = {"base", "second", "finish", "pattern", "number", "name", "rims", "calipers"};
std::string listed();                                                  // the keys as words
Json check(const std::string& key, const Json& v);                     // the value as it is stored, or null to go back to the standard. Throws with what is allowed
Json clean(const Json& saved);                                         // the valid entries of a saved paint job
double extra(const std::string& part, const Json& paint);              // kg that a part weighs more than in the catalogue, whose masses include the metallic paint of delivery
Json options();                                                        // what an owner can choose, for the garage page and for agents
}
