/**
 * MPV Player - libmpv 播放器封装
 * 
 * 核心功能：
 * 1. 视频加载和播放控制
 * 2. 属性观察和事件通知
 * 3. 渲染上下文管理
 */

#include "mpv_player.h"
#include <iostream>
#include <cstring>

// ============================================================================
//                              构造/析构
// ============================================================================

MPVPlayer::MPVPlayer(const Napi::CallbackInfo& info) 
    : Napi::ObjectWrap<MPVPlayer>(info), mpv(nullptr), initialized(false) {
    
    Napi::Env env = info.Env();
    
    // 创建 mpv 实例
    mpv = mpv_create();
    if (!mpv) {
        Napi::Error::New(env, "Failed to create mpv instance").ThrowAsJavaScriptException();
        return;
    }
    
    // 默认配置
    mpv_set_option_string(mpv, "vo", "libmpv");
    mpv_set_option_string(mpv, "hwdec", "auto");
    mpv_set_option_string(mpv, "keep-open", "yes");
    mpv_set_option_string(mpv, "idle", "yes");
    
    // 禁用终端输出
    mpv_set_option_string(mpv, "terminal", "no");
    mpv_set_option_string(mpv, "msg-level", "all=no");
}

MPVPlayer::~MPVPlayer() {
    Destroy();
}

// ============================================================================
//                              生命周期
// ============================================================================

Napi::Value MPVPlayer::Initialize(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv) {
        return Napi::Boolean::New(env, false);
    }
    
    if (initialized) {
        return Napi::Boolean::New(env, true);
    }
    
    // 初始化 mpv
    int error = mpv_initialize(mpv);
    if (error < 0) {
        std::string msg = "mpv_initialize failed: ";
        msg += mpv_error_string(error);
        Napi::Error::New(env, msg).ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    initialized = true;
    
    // 观察常用属性
    mpv_observe_property(mpv, 1, "time-pos", MPV_FORMAT_DOUBLE);
    mpv_observe_property(mpv, 2, "duration", MPV_FORMAT_DOUBLE);
    mpv_observe_property(mpv, 3, "pause", MPV_FORMAT_FLAG);
    mpv_observe_property(mpv, 4, "volume", MPV_FORMAT_DOUBLE);
    mpv_observe_property(mpv, 5, "mute", MPV_FORMAT_FLAG);
    mpv_observe_property(mpv, 6, "eof-reached", MPV_FORMAT_FLAG);
    
    return Napi::Boolean::New(env, true);
}

Napi::Value MPVPlayer::Destroy(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    Destroy();
    return env.Undefined();
}

void MPVPlayer::Destroy() {
    if (mpv) {
        mpv_terminate_destroy(mpv);
        mpv = nullptr;
    }
    initialized = false;
}

Napi::Value MPVPlayer::IsInitialized(const Napi::CallbackInfo& info) {
    return Napi::Boolean::New(info.Env(), initialized);
}

// ============================================================================
//                              文件加载
// ============================================================================

Napi::Value MPVPlayer::LoadFile(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        Napi::Error::New(env, "MPV not initialized").ThrowAsJavaScriptException();
        return env.Undefined();
    }
    
    if (info.Length() < 1 || !info[0].IsString()) {
        Napi::TypeError::New(env, "String expected").ThrowAsJavaScriptException();
        return env.Undefined();
    }
    
    std::string filePath = info[0].As<Napi::String>().Utf8Value();
    
    const char* args[] = {"loadfile", filePath.c_str(), NULL};
    int error = mpv_command(mpv, args);
    
    if (error < 0) {
        std::string msg = "loadfile failed: ";
        msg += mpv_error_string(error);
        Napi::Error::New(env, msg).ThrowAsJavaScriptException();
    }
    
    return Napi::Boolean::New(env, error >= 0);
}

// ============================================================================
//                              播放控制
// ============================================================================

Napi::Value MPVPlayer::Play(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    int pause = 0;
    int error = mpv_set_property(mpv, "pause", MPV_FORMAT_FLAG, &pause);
    
    return Napi::Boolean::New(env, error >= 0);
}

Napi::Value MPVPlayer::Pause(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    int pause = 1;
    int error = mpv_set_property(mpv, "pause", MPV_FORMAT_FLAG, &pause);
    
    return Napi::Boolean::New(env, error >= 0);
}

Napi::Value MPVPlayer::Stop(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    const char* args[] = {"stop", NULL};
    int error = mpv_command(mpv, args);
    
    return Napi::Boolean::New(env, error >= 0);
}

Napi::Value MPVPlayer::Seek(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    if (info.Length() < 1 || !info[0].IsNumber()) {
        Napi::TypeError::New(env, "Number expected").ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    double seconds = info[0].As<Napi::Number>().DoubleValue();
    
    // 模式: absolute（默认）或 relative
    std::string mode = "absolute";
    if (info.Length() >= 2 && info[1].IsString()) {
        mode = info[1].As<Napi::String>().Utf8Value();
    }
    
    char timeStr[64];
    snprintf(timeStr, sizeof(timeStr), "%f", seconds);
    
    const char* args[] = {"seek", timeStr, mode.c_str(), NULL};
    int error = mpv_command(mpv, args);
    
    return Napi::Boolean::New(env, error >= 0);
}

// ============================================================================
//                              属性操作
// ============================================================================

Napi::Value MPVPlayer::GetProperty(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return env.Null();
    }
    
    if (info.Length() < 1 || !info[0].IsString()) {
        Napi::TypeError::New(env, "String expected").ThrowAsJavaScriptException();
        return env.Null();
    }
    
    std::string name = info[0].As<Napi::String>().Utf8Value();
    
    // 尝试获取不同类型的属性
    double doubleVal;
    if (mpv_get_property(mpv, name.c_str(), MPV_FORMAT_DOUBLE, &doubleVal) >= 0) {
        return Napi::Number::New(env, doubleVal);
    }
    
    int64_t intVal;
    if (mpv_get_property(mpv, name.c_str(), MPV_FORMAT_INT64, &intVal) >= 0) {
        return Napi::Number::New(env, (double)intVal);
    }
    
    int flagVal;
    if (mpv_get_property(mpv, name.c_str(), MPV_FORMAT_FLAG, &flagVal) >= 0) {
        return Napi::Boolean::New(env, flagVal != 0);
    }
    
    char* strVal;
    if (mpv_get_property(mpv, name.c_str(), MPV_FORMAT_STRING, &strVal) >= 0) {
        Napi::String result = Napi::String::New(env, strVal);
        mpv_free(strVal);
        return result;
    }
    
    return env.Null();
}

Napi::Value MPVPlayer::SetProperty(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    if (info.Length() < 2 || !info[0].IsString()) {
        Napi::TypeError::New(env, "String and value expected").ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    std::string name = info[0].As<Napi::String>().Utf8Value();
    int error;
    
    if (info[1].IsNumber()) {
        double val = info[1].As<Napi::Number>().DoubleValue();
        error = mpv_set_property(mpv, name.c_str(), MPV_FORMAT_DOUBLE, &val);
    } else if (info[1].IsBoolean()) {
        int val = info[1].As<Napi::Boolean>().Value() ? 1 : 0;
        error = mpv_set_property(mpv, name.c_str(), MPV_FORMAT_FLAG, &val);
    } else if (info[1].IsString()) {
        std::string val = info[1].As<Napi::String>().Utf8Value();
        error = mpv_set_property_string(mpv, name.c_str(), val.c_str());
    } else {
        Napi::TypeError::New(env, "Unsupported value type").ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    return Napi::Boolean::New(env, error >= 0);
}

// ============================================================================
//                              音量控制
// ============================================================================

Napi::Value MPVPlayer::SetVolume(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    if (info.Length() < 1 || !info[0].IsNumber()) {
        Napi::TypeError::New(env, "Number expected (0-100)").ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    double volume = info[0].As<Napi::Number>().DoubleValue();
    int error = mpv_set_property(mpv, "volume", MPV_FORMAT_DOUBLE, &volume);
    
    return Napi::Boolean::New(env, error >= 0);
}

Napi::Value MPVPlayer::SetMute(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return Napi::Boolean::New(env, false);
    }
    
    if (info.Length() < 1 || !info[0].IsBoolean()) {
        Napi::TypeError::New(env, "Boolean expected").ThrowAsJavaScriptException();
        return Napi::Boolean::New(env, false);
    }
    
    int muted = info[0].As<Napi::Boolean>().Value() ? 1 : 0;
    int error = mpv_set_property(mpv, "mute", MPV_FORMAT_FLAG, &muted);
    
    return Napi::Boolean::New(env, error >= 0);
}

// ============================================================================
//                              事件处理
// ============================================================================

Napi::Value MPVPlayer::WaitEvent(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        return env.Null();
    }
    
    double timeout = 0;
    if (info.Length() >= 1 && info[0].IsNumber()) {
        timeout = info[0].As<Napi::Number>().DoubleValue();
    }
    
    mpv_event* event = mpv_wait_event(mpv, timeout);
    
    if (event->event_id == MPV_EVENT_NONE) {
        return env.Null();
    }
    
    Napi::Object result = Napi::Object::New(env);
    result.Set("event_id", Napi::Number::New(env, event->event_id));
    result.Set("event_name", Napi::String::New(env, mpv_event_name(event->event_id)));
    result.Set("error", Napi::Number::New(env, event->error));
    result.Set("reply_userdata", Napi::Number::New(env, (double)event->reply_userdata));
    
    // 处理属性变化事件
    if (event->event_id == MPV_EVENT_PROPERTY_CHANGE) {
        mpv_event_property* prop = (mpv_event_property*)event->data;
        
        Napi::Object propObj = Napi::Object::New(env);
        propObj.Set("name", Napi::String::New(env, prop->name));
        
        switch (prop->format) {
            case MPV_FORMAT_DOUBLE:
                propObj.Set("data", Napi::Number::New(env, *(double*)prop->data));
                break;
            case MPV_FORMAT_FLAG:
                propObj.Set("data", Napi::Boolean::New(env, *(int*)prop->data != 0));
                break;
            case MPV_FORMAT_STRING:
                propObj.Set("data", Napi::String::New(env, *(char**)prop->data));
                break;
            default:
                propObj.Set("data", env.Null());
                break;
        }
        
        result.Set("property", propObj);
    }
    
    return result;
}

Napi::Value MPVPlayer::GetState(const Napi::CallbackInfo& info) {
    Napi::Env env = info.Env();
    
    if (!mpv || !initialized) {
        Napi::Object state = Napi::Object::New(env);
        state.Set("ready", Napi::Boolean::New(env, false));
        return state;
    }
    
    Napi::Object state = Napi::Object::New(env);
    state.Set("ready", Napi::Boolean::New(env, true));
    
    // 获取各个属性
    double timePos = 0;
    if (mpv_get_property(mpv, "time-pos", MPV_FORMAT_DOUBLE, &timePos) >= 0) {
        state.Set("currentTime", Napi::Number::New(env, timePos));
    } else {
        state.Set("currentTime", Napi::Number::New(env, 0));
    }
    
    double duration = 0;
    if (mpv_get_property(mpv, "duration", MPV_FORMAT_DOUBLE, &duration) >= 0) {
        state.Set("duration", Napi::Number::New(env, duration));
    } else {
        state.Set("duration", Napi::Number::New(env, 0));
    }
    
    int paused = 1;
    mpv_get_property(mpv, "pause", MPV_FORMAT_FLAG, &paused);
    state.Set("isPlaying", Napi::Boolean::New(env, paused == 0));
    
    double volume = 100;
    mpv_get_property(mpv, "volume", MPV_FORMAT_DOUBLE, &volume);
    state.Set("volume", Napi::Number::New(env, volume));
    
    int muted = 0;
    mpv_get_property(mpv, "mute", MPV_FORMAT_FLAG, &muted);
    state.Set("muted", Napi::Boolean::New(env, muted != 0));
    
    return state;
}

// ============================================================================
//                              静态方法
// ============================================================================

Napi::Object MPVPlayer::Init(Napi::Env env, Napi::Object exports) {
    Napi::Function func = DefineClass(env, "MPVPlayer", {
        InstanceMethod("initialize", &MPVPlayer::Initialize),
        InstanceMethod("destroy", &MPVPlayer::Destroy),
        InstanceMethod("isInitialized", &MPVPlayer::IsInitialized),
        InstanceMethod("loadFile", &MPVPlayer::LoadFile),
        InstanceMethod("play", &MPVPlayer::Play),
        InstanceMethod("pause", &MPVPlayer::Pause),
        InstanceMethod("stop", &MPVPlayer::Stop),
        InstanceMethod("seek", &MPVPlayer::Seek),
        InstanceMethod("getProperty", &MPVPlayer::GetProperty),
        InstanceMethod("setProperty", &MPVPlayer::SetProperty),
        InstanceMethod("setVolume", &MPVPlayer::SetVolume),
        InstanceMethod("setMute", &MPVPlayer::SetMute),
        InstanceMethod("waitEvent", &MPVPlayer::WaitEvent),
        InstanceMethod("getState", &MPVPlayer::GetState),
    });
    
    Napi::FunctionReference* constructor = new Napi::FunctionReference();
    *constructor = Napi::Persistent(func);
    env.SetInstanceData(constructor);
    
    exports.Set("MPVPlayer", func);
    return exports;
}
