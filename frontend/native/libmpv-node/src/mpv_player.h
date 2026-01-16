/**
 * MPV Player Header
 */

#ifndef MPV_PLAYER_H
#define MPV_PLAYER_H

#include <napi.h>
#include <mpv/client.h>
#include <string>
#include <map>

class MPVPlayer : public Napi::ObjectWrap<MPVPlayer> {
public:
    static Napi::Object Init(Napi::Env env, Napi::Object exports);
    MPVPlayer(const Napi::CallbackInfo& info);
    ~MPVPlayer();

private:
    // libmpv 核心
    mpv_handle* mpv;
    bool initialized;
    
    // 生命周期
    Napi::Value Initialize(const Napi::CallbackInfo& info);
    Napi::Value Destroy(const Napi::CallbackInfo& info);
    void Destroy();
    Napi::Value IsInitialized(const Napi::CallbackInfo& info);
    
    // 文件加载
    Napi::Value LoadFile(const Napi::CallbackInfo& info);
    
    // 播放控制
    Napi::Value Play(const Napi::CallbackInfo& info);
    Napi::Value Pause(const Napi::CallbackInfo& info);
    Napi::Value Stop(const Napi::CallbackInfo& info);
    Napi::Value Seek(const Napi::CallbackInfo& info);
    
    // 属性操作
    Napi::Value GetProperty(const Napi::CallbackInfo& info);
    Napi::Value SetProperty(const Napi::CallbackInfo& info);
    
    // 音量控制
    Napi::Value SetVolume(const Napi::CallbackInfo& info);
    Napi::Value SetMute(const Napi::CallbackInfo& info);
    
    // 事件处理
    Napi::Value WaitEvent(const Napi::CallbackInfo& info);
    Napi::Value GetState(const Napi::CallbackInfo& info);
};

#endif // MPV_PLAYER_H
