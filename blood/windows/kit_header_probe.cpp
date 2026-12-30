// Independent header consumer; handle lives until process termination.
#include "component.h"
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>

template<class F> F symbol(HMODULE module,const char* name) {
  auto proc=GetProcAddress(module,name);
  F f{};
  static_assert(sizeof(f)==sizeof(proc),"Windows pointer ABI mismatch");
  std::memcpy(&f,&proc,sizeof(f));
  return f;
}
int main(int argc,char** argv) {
  if(argc!=2)return 2;
  const auto path=std::filesystem::canonical(argv[1]);
  HMODULE module=LoadLibraryExW(path.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
  if(!module)return 3;
  auto enter=symbol<decltype(&blood_thread_enter)>(module,"blood_thread_enter");
  auto leave=symbol<decltype(&blood_thread_leave)>(module,"blood_thread_leave");
  auto trap=symbol<decltype(&blood_last_trap_code)>(module,"blood_last_trap_code");
  auto mask=symbol<decltype(&buildforge_pt_load_mask_v1)>(module,"buildforge_pt_load_mask_v1");
  if(!enter||!leave||!trap||!mask||enter()!=0)return 4;
  struct Scope {decltype(leave) f; ~Scope(){f();}} guard{leave};
  struct Row{std::uint64_t extent,start,va,fs,ms,align;std::int32_t want;};
  const Row table[]={{512,0,0,1,1,1,0},{512,0,0,1,1,4096,1},{512,0,0,1,1,16384,3},
    {0,1,0,0,0,1,-1},{UINT64_MAX,UINT64_MAX,UINT64_MAX,0,1,1,0},
    {UINT64_MAX,UINT64_MAX,UINT64_MAX,0,2,1,-1},{512,0,1,2,2,4096,-1}};
  for(const auto& r:table){
    const auto value=mask(r.extent,r.start,r.va,r.fs,r.ms,r.align);
    if(trap()!=0||value!=r.want)return 5;
  }
  std::puts("Header consumer: 7 checked ELF calls");
  return 0;
}
