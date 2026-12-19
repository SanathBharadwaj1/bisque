#define main bisque_replay_main
#include "mbo_replay_v05.cpp"
#undef main
int main(int argc, char** argv){
    std::ios_base::sync_with_stdio(false);
    std::cin.tie(nullptr);
    return bisque_replay_main(argc,argv);
}
