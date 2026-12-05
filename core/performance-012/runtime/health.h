#pragma once
#include <cstdlib>
#include <cstring>
#include <cstddef>
#include <cerrno>
#include <limits>
#ifdef __linux__
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#endif
namespace spyder_health {
inline int poll_ms(int mode) { return mode==2?5000:mode==1?30000:15000; }
inline unsigned long long decimal(const char* s) {
    if(!s||!*s) return 0;
    unsigned long long n=0;
    for(;*s;++s){if(*s<'0'||*s>'9')return 0; unsigned d=*s-'0'; if(n>(std::numeric_limits<unsigned long long>::max()-d)/10)return 0; n=n*10+d;} return n;
}
inline int heartbeat_ms(const char* usec,const char* pid,unsigned long long self) {
    const auto n=decimal(usec); if(n<2000000ULL || (pid&&decimal(pid)!=self))return 0;
    auto ms=n/3000; return static_cast<int>(ms>5000?5000:ms);
}
inline bool notify(const char* path,const char* message) {
#ifdef __linux__
    if(!path||!message||(*path!='/'&&*path!='@'))return false;
    sockaddr_un addr{}; addr.sun_family=AF_UNIX; size_t n=std::strlen(path);
    if(n<2||n>=sizeof(addr.sun_path))return false;
    std::memcpy(addr.sun_path,path,n+1); if(*path=='@')addr.sun_path[0]=0;
    int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0); if(fd<0)return false;
    auto count=std::strlen(message); auto sent=sendto(fd,message,count,MSG_NOSIGNAL,reinterpret_cast<sockaddr*>(&addr),offsetof(sockaddr_un,sun_path)+n+(*path=='/'?1:0));
    close(fd);return sent>=0&&static_cast<size_t>(sent)==count;
#else
    (void)path;(void)message;return false;
#endif
}
}
