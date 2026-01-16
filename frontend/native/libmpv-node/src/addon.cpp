/**
 * libmpv-node N-API Addon 入口
 */

#include <napi.h>
#include "mpv_player.h"

Napi::Object Init(Napi::Env env, Napi::Object exports) {
    MPVPlayer::Init(env, exports);
    return exports;
}

NODE_API_MODULE(libmpv_node, Init)
