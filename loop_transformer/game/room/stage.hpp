// What the pages read while the race goes on. The thread of the room writes a finished picture after every tick; readers never hold the race up.
#pragma once
#include "room.hpp"
#include <map>

namespace game {
struct Scene {                                                         // one moment of a race, written once and then used for every page
    Room& room; std::string head; std::map<const Car*, std::string> seen; const Car* host = nullptr;
    explicit Scene(Room&);
    std::string page(Car&) const;                                      // without the last brace
};
struct Stage {
    void show(Room&, double skipped, bool on);                         // a new picture for every car whose page is there. on: the race runs
    std::string read(const std::string& id, bool agent, double now);   // the newest one as JSON. An agent gets its messages again, a page each event once. Empty: nobody by that name
    std::vector<std::string> mail(const std::string& id);              // the events that no page has read yet
    void enter(const std::string& id);
    void leave(const std::string& id);
    void clear(const std::string& id);                                 // of a race that is over
    void inform(const std::string& id, std::string fields);            // what changes seldom: messages, the journal, the picture of the camera
    std::string look(const std::string& name);                         // the appearance with this name, or nothing
    uint64_t next(uint64_t seen);                                      // wait for the first picture after `seen`, but not longer than two ticks: a race that stands still has no news
    uint64_t newest() { std::lock_guard<std::mutex> l(m); return edition; }
    // Go on to the moment `now`, a picture after every tick; more than four ticks behind are skipped. Returns how long was skipped, s. A tick that throws ends it.
    void run(Room&, double now, double& skipped);
private:
    struct Page { std::string frame, info; double until = 0.; std::vector<std::string> events; };
    std::mutex m; std::condition_variable shown; uint64_t edition = 0; std::map<std::string, Page> pages; std::vector<std::pair<std::string, std::string>> looks; double at = 0., lag = 0.; bool on = false;
};
}
