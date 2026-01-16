/**
 * MPV Render Header
 */

#ifndef MPV_RENDER_H
#define MPV_RENDER_H

#include <mpv/client.h>
#include <mpv/render.h>
#include <cstdint>

class MPVRender {
public:
    MPVRender();
    ~MPVRender();
    
    // 初始化渲染上下文
    bool Initialize(mpv_handle* mpv, int width, int height);
    
    // 销毁渲染上下文
    void Destroy();
    
    // 执行渲染
    bool Render();
    
    // 调整大小
    void Resize(int width, int height);
    
    // 获取帧数据
    uint8_t* GetFrameData();
    
    // 状态查询
    bool IsReady() const;
    int GetWidth() const;
    int GetHeight() const;

private:
    mpv_render_context* renderContext;
    int width;
    int height;
    bool ready;
};

#endif // MPV_RENDER_H
