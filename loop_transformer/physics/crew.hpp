#pragma once
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include <unistd.h>
#if defined(__x86_64__)
#include <immintrin.h>
#endif
// A few threads that share lists of jobs. Which of them does a job is left to chance, so a job writes only to what is its own, and whoever called puts the
// results together in the order of the list: they are the same to the last bit for any number of threads. A job may hand out a list itself. No more than
// four threads, and no more than half of the computer. BLUE_THREADS=1 does without.
namespace phys {
class Crew {
 struct List {
  std::atomic<bool> taken{false},open{false};std::atomic<int> inside{0},next{0};void (*call)(void*,int)=nullptr;void* what=nullptr;int count=0,grain=1;
  void work(){for(;;){const int from=next.fetch_add(grain);if(from>=count)return;for(int i=from;i<count && i<from+grain;i++)call(what,i);}}
  // Someone else's list: only while it is open, and whoever closes it waits until all are out.
  bool help(){if(!open.load())return false;inside++;const bool some=open.load() && next.load()<count;if(some)work();inside--;return some;}
 };
 struct Ring {
  std::vector<std::thread> hands;std::mutex door;std::condition_variable bell;std::atomic<unsigned> round{0};std::atomic<bool> over{false};std::atomic<int> asleep{0};List lists[8];
  static void breathe(){
#if defined(__x86_64__)
   _mm_pause();
#elif defined(__aarch64__)
   __asm__ __volatile__("yield");
#else
   std::this_thread::yield();
#endif
  }
  bool help(){bool some=false;for(auto& l:lists)some=l.help() || some;return some;}
  void stay(){
   for(;;){
    const unsigned seen=round.load();if(over)return;
    if(help())continue;
    // The next list comes within a fraction of a millisecond, and waking up takes a tenth of one.
    for(const auto until=std::chrono::steady_clock::now()+std::chrono::microseconds(250);round.load()==seen && !over && std::chrono::steady_clock::now()<until;)for(int i=0;i<16 && round.load()==seen;i++)breathe();
    if(round.load()==seen){std::unique_lock<std::mutex> lock(door);asleep++;bell.wait(lock,[&]{return round.load()!=seen || over.load();});asleep--;}}}
 };
 std::unique_ptr<Ring> ring;std::mutex one;pid_t home=0;
 static int wanted(){if(const char* e=std::getenv("BLUE_THREADS"))return std::max(1,std::min(16,std::atoi(e)));return std::max(1,std::min(4,int(std::thread::hardware_concurrency())/2));}
 Ring* gather(){
  std::lock_guard<std::mutex> lock(one);
  // After a fork there are no threads in the child; what the parent had stays with the parent.
  if(ring && home!=getpid())(void)ring.release();
  if(!ring){ring.reset(new Ring);home=getpid();for(int i=1;i<wanted();i++)try{ring->hands.emplace_back([r=ring.get()]{r->stay();});}catch(...){break;}}
  return ring->hands.empty()?nullptr:ring.get();}
public:
 ~Crew(){if(!ring)return;if(home!=getpid()){(void)ring.release();return;}{std::lock_guard<std::mutex> lock(ring->door);ring->over=true;}ring->bell.notify_all();for(auto& t:ring->hands)t.join();}
 // job(i) for every i below n. `idle`: whoever calls is in the middle of nothing, so while others are still at his jobs he may take any job of theirs.
 template<class Job> void run(int n,int grain,Job&& job,bool idle=false){
  Ring* r=n>grain?gather():nullptr;List* mine=nullptr;
  if(r)for(auto& l:r->lists)if(!l.taken.exchange(true)){mine=&l;break;}
  if(!mine){for(int i=0;i<n;i++)job(i);return;}
  using Plain=std::remove_reference_t<Job>;auto& l=*mine;l.call=[](void* w,int i){(*static_cast<Plain*>(w))(i);};l.what=const_cast<void*>(static_cast<const void*>(&job));l.count=n;l.grain=grain;l.next=0;
  l.open=true;r->round++;if(r->asleep>0){{std::lock_guard<std::mutex> lock(r->door);}r->bell.notify_all();}
  l.work();l.open=false;while(l.inside>0)if(!idle || !r->help())Ring::breathe();
  l.taken=false;}
};
inline Crew& crew(){static Crew c;return c;}
}
