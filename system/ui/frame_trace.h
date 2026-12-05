#pragma once
#include <chrono>
#include <cstdint>
#include <mutex>
#include <vector>

// Explicit diagnostic only. One bounded timestamp per frame; no render-thread I/O.
class FrameTrace {
public:
    static constexpr std::size_t limit = 24000;
    FrameTrace() { samples.reserve(limit); }
    void start() {
        std::lock_guard<std::mutex> lock(mutex);
        samples.clear(); overflow = false; enabled = true;
        startTime = std::chrono::steady_clock::now();
    }
    void record() {
        std::lock_guard<std::mutex> lock(mutex);
        if (!enabled) return;
        if (samples.size() == limit) { overflow = true; return; }
        const auto now = std::chrono::steady_clock::now();
        samples.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(now - startTime).count());
    }
    struct Result { std::vector<std::int64_t> timestamps; bool overflow; std::int64_t durationNs; };
    Result stop() {
        std::lock_guard<std::mutex> lock(mutex);
        enabled = false;
        return {samples, overflow, std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - startTime).count()};
    }
private:
    std::mutex mutex;
    bool enabled = false, overflow = false;
    std::chrono::steady_clock::time_point startTime;
    std::vector<std::int64_t> samples;
};
