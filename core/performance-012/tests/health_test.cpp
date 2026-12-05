#include "../runtime/health.h"
#include <cassert>
#include <iostream>
#include <string>
int main(int argc,char** argv){
    using namespace spyder_health;
    if(argc==2)return notify(argv[1],"WATCHDOG=1")?0:1;
    assert(poll_ms(0)==15000 && poll_ms(1)==30000 && poll_ms(2)==5000 && poll_ms(-1)==15000);
    assert(heartbeat_ms("20000000",nullptr,123)==5000);
    assert(heartbeat_ms("3000000","123",123)==1000);
    assert(heartbeat_ms("3000000","124",123)==0);
    for(auto s:{"0","-1","1x"," 3000000","18446744073709551616","1999999",""})assert(heartbeat_ms(s,nullptr,123)==0);
    assert(heartbeat_ms(nullptr,nullptr,123)==0);
    assert(heartbeat_ms("18446744073709551615",nullptr,123)==5000);
    assert(!notify(nullptr,"WATCHDOG=1"));assert(!notify("relative","WATCHDOG=1"));
    assert(!notify("/nonexistent/spyder-watchdog.sock","WATCHDOG=1"));
    assert(!notify(std::string(200,'x').c_str(),"WATCHDOG=1"));
    std::cout<<"health policy assertions passed\n";
}
