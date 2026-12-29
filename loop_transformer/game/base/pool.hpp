// A few threads for work that nobody has to wait for: trying a car, planning a lap.
#pragma once
#include <condition_variable>
#include <deque>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace game {
class Pool {
    std::mutex m; std::condition_variable news; std::deque<std::function<void()>> jobs; std::vector<std::thread> threads; bool over = false;
    void work() {
        for (;;) {
            std::function<void()> job;
            { std::unique_lock<std::mutex> lock(m); news.wait(lock, [&] { return over || !jobs.empty(); }); if (jobs.empty()) return; job = std::move(jobs.front()); jobs.pop_front(); }
            job();
        }
    }
public:
    explicit Pool(int n) { for (int i = 0; i < n; i++) threads.emplace_back([this] { work(); }); }
    ~Pool() { { std::lock_guard<std::mutex> lock(m); over = true; jobs.clear(); } news.notify_all(); for (auto& t : threads) t.join(); }
    void add(std::function<void()> job) { { std::lock_guard<std::mutex> lock(m); jobs.push_back(std::move(job)); } news.notify_one(); }
};
}
