#include "../system/ui/frame_trace.h"
#include <cassert>
#include <thread>
int main() {
    FrameTrace t;
    t.record();
    t.start();
    std::thread producer([&] { for (int i = 0; i < 100; ++i) t.record(); });
    producer.join();
    auto r = t.stop();
    assert(r.timestamps.size() == 100 && !r.overflow && r.durationNs >= r.timestamps.back());
    for (std::size_t i = 1; i < r.timestamps.size(); ++i) assert(r.timestamps[i] >= r.timestamps[i-1]);
    t.record();
    assert(t.stop().timestamps.size() == 100);
    t.start();
    for (std::size_t i = 0; i <= FrameTrace::limit; ++i) t.record();
    r = t.stop();
    assert(r.overflow && r.timestamps.size() == FrameTrace::limit);
}
