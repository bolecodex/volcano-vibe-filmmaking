# 小说分析 API 调用指南

本文档详细说明小说分析 API 的调用流程和交互方式。

## 目录

- [API 概述](#api-概述)
- [API 列表](#api-列表)
- [调用流程](#调用流程)
- [接口详情](#接口详情)
  - [提交分析任务](#1-提交分析任务)
  - [获取任务状态](#2-获取任务状态)
  - [获取分析结果](#3-获取分析结果)
  - [SSE 实时进度流](#4-sse-实时进度流)
- [检查点管理 API](#检查点管理-api)
- [完整调用示例](#完整调用示例)
- [错误处理](#错误处理)

---

## API 概述

小说分析 API 提供完整的小说内容分析能力，包括：

- **故事梗概分析**：标题、类型、概要、核心冲突
- **美术风格分析**：基础画风、风格关键词、详细提示词
- **实体提取**：角色列表 + 场景列表（含绘画提示词）
- **分镜生成**：基于分析结果自动生成分镜脚本

### 基础路径

```
/api/novel-analyzer
```

---

## API 列表

| # | 方法 | 路径 | 说明 |
|---|------|------|------|
| 1 | POST | `/api/novel-analyzer/run` | 提交分析任务 |
| 2 | GET | `/api/novel-analyzer/{task_id}/status` | 获取任务状态 |
| 3 | GET | `/api/novel-analyzer/{task_id}/result` | 获取分析结果 |
| 4 | GET | `/api/tasks/{task_id}/stream` | SSE 实时进度流 |
| 5 | GET | `/api/novel-analyzer/checkpoints/list` | 列出执行记录 |
| 6 | GET | `/api/novel-analyzer/checkpoints/{execution_id}` | 获取执行记录详情 |
| 7 | POST | `/api/novel-analyzer/checkpoints/resume` | 恢复中断执行 |
| 8 | DELETE | `/api/novel-analyzer/checkpoints/{execution_id}` | 删除执行记录 |
| 9 | POST | `/api/novel-analyzer/checkpoints/cleanup` | 清理旧记录 |

---

## 调用流程

### 标准调用流程图

```
┌─────────────────┐
│   客户端/前端    │
└────────┬────────┘
         │
         │ 1. POST /api/novel-analyzer/run
         │    (提交分析任务)
         ▼
┌─────────────────┐
│     服务端      │ ──► 返回 task_id
└────────┬────────┘
         │
         │ 2. GET /api/tasks/{task_id}/stream
         │    (订阅 SSE 实时进度)
         ▼
┌─────────────────┐
│   SSE 事件流    │ ──► 实时推送进度、日志、流式输出
└────────┬────────┘
         │
         │ 3. 收到 completed 事件
         ▼
┌─────────────────┐
│ GET /{task_id}/ │
│     result      │ ──► 返回完整分析结果
└─────────────────┘
```

### 分步说明

1. **提交任务**：调用 `POST /run` 提交小说内容或文件路径，获得 `task_id`
2. **订阅进度**：使用 `task_id` 订阅 SSE 流，实时获取分析进度
3. **等待完成**：监听 SSE 流中的 `completed` 事件
4. **获取结果**：任务完成后调用 `GET /{task_id}/result` 获取完整结果

---

## 接口详情

### 1. 提交分析任务

**POST** `/api/novel-analyzer/run`

提交小说分析任务，支持直接传入文本内容或文件路径。

#### 请求体

```json
{
  "content": "小说文本内容（与 file_path 二选一）",
  "file_path": "小说文件路径（与 content 二选一）",
  "enable_storyboard": true,
  "output_dir": "输出目录（可选）"
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `content` | string | 二选一 | 小说文本内容 |
| `file_path` | string | 二选一 | 小说文件路径 |
| `enable_storyboard` | boolean | 否 | 是否生成分镜（默认 true） |
| `output_dir` | string | 否 | 输出目录 |

#### 响应

```json
{
  "success": true,
  "message": "分析任务已创建，请订阅 /api/tasks/{task_id}/stream 获取实时进度",
  "task_id": "abc123-def456-..."
}
```

#### cURL 示例

```bash
# 使用文件路径
curl -X POST http://localhost:8000/api/novel-analyzer/run \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "/path/to/novel.txt",
    "enable_storyboard": true
  }'

# 使用文本内容
curl -X POST http://localhost:8000/api/novel-analyzer/run \
  -H "Content-Type: application/json" \
  -d '{
    "content": "第一章 少年天才...",
    "enable_storyboard": true
  }'
```

---

### 2. 获取任务状态

**GET** `/api/novel-analyzer/{task_id}/status`

获取分析任务的当前状态。

#### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |

#### 响应

```json
{
  "success": true,
  "task_id": "abc123-def456-...",
  "status": "running",
  "progress": 45,
  "current_step": "Phase 2: 实体提取",
  "error": null,
  "created_at": "2025-01-01T10:00:00Z",
  "started_at": "2025-01-01T10:00:01Z",
  "completed_at": null
}
```

#### 状态值说明

| 状态 | 说明 |
|------|------|
| `pending` | 等待开始 |
| `running` | 正在运行 |
| `completed` | 已完成 |
| `failed` | 失败 |
| `cancelled` | 已取消 |

#### cURL 示例

```bash
curl http://localhost:8000/api/novel-analyzer/{task_id}/status
```

---

### 3. 获取分析结果

**GET** `/api/novel-analyzer/{task_id}/result`

获取完整的分析结果。**注意：只有任务状态为 `completed` 时才能获取结果。**

#### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |

#### 响应

```json
{
  "success": true,
  "message": "获取分析结果成功",
  "data": {
    "success": true,
    "source_file": "/path/to/novel.txt",
    "content_length": 12345,
    
    "synopsis": {
      "title": "斗破苍穹",
      "genre": "玄幻",
      "summary": "讲述了天才少年萧炎...",
      "core_conflict": "家族荣耀与个人成长的冲突"
    },
    
    "highlights": [
      {
        "type": "plot_twist",
        "description": "萧炎与纳兰嫣然的三年之约",
        "chapter": "第一章",
        "importance": "high"
      }
    ],
    
    "art_style": {
      "base_style": "日系动漫",
      "style_keywords": ["玄幻", "热血", "少年", "修炼"],
      "detailed_prompt": "东方玄幻风格，华丽的斗气特效...",
      "mood": "热血激昂",
      "genre": "玄幻动作"
    },
    
    "entities": {
      "characters": [
        {
          "name": "萧炎",
          "gender": "男",
          "age": "15岁",
          "role": "主角",
          "description": "少年，黑发黑眸，面容坚毅...",
          "prompt": "a 15-year-old boy with black hair..."
        }
      ],
      "scenes": [
        {
          "name": "萧家大殿",
          "type": "室内",
          "description": "宏伟的家族大殿...",
          "prompt": "a magnificent ancient Chinese hall..."
        }
      ],
      "character_count": 5,
      "scene_count": 3
    },
    
    "storyboard": {
      "shots": [
        {
          "shot_id": 1,
          "shot_type": "establishing",
          "description": "萧家全景",
          "dialogue": "",
          "prompt": "wide shot of an ancient Chinese mansion..."
        }
      ]
    },
    
    "formatted_output": "# 小说分析报告\n\n## 故事梗概\n...",
    
    "saved_files": {
      "result_json": "output/novel_analysis/result.json",
      "characters_json": "output/novel_analysis/characters.json",
      "scenes_json": "output/novel_analysis/scenes.json"
    },
    
    "errors": []
  }
}
```

#### 返回数据字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `synopsis` | object | 故事梗概 |
| `synopsis.title` | string | 小说标题 |
| `synopsis.genre` | string | 小说类型 |
| `synopsis.summary` | string | 故事概要 |
| `synopsis.core_conflict` | string | 核心冲突 |
| `highlights` | array | 故事亮点列表 |
| `art_style` | object | 美术风格 |
| `art_style.base_style` | string | 基础画风 |
| `art_style.style_keywords` | array | 风格关键词 |
| `art_style.detailed_prompt` | string | 详细风格提示词 |
| `entities` | object | 实体数据 |
| `entities.characters` | array | 角色列表（含绘画提示词） |
| `entities.scenes` | array | 场景列表（含绘画提示词） |
| `storyboard` | object | 分镜数据（如果启用） |
| `formatted_output` | string | Markdown 格式报告 |
| `saved_files` | object | 保存的文件路径 |
| `errors` | array | 执行过程中的错误 |

#### cURL 示例

```bash
curl http://localhost:8000/api/novel-analyzer/{task_id}/result
```

---

### 4. SSE 实时进度流

**GET** `/api/tasks/{task_id}/stream`

订阅 Server-Sent Events (SSE) 流，实时获取任务进度、日志和流式输出。

#### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |

#### SSE 事件类型

| 事件类型 | 说明 | 数据格式 |
|----------|------|----------|
| `progress` | 进度更新 | `{"phase": "phase1", "message": "...", "progress": 25}` |
| `log` | 日志消息 | `{"message": "..."}` |
| `token` | 流式输出 | `{"content": "..."}` |
| `completed` | 任务完成 | `{"status": "completed"}` |
| `error` | 任务失败 | `{"error": "..."}` |

#### JavaScript 示例

```javascript
const eventSource = new EventSource('/api/tasks/{task_id}/stream');

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('收到消息:', data);
};

eventSource.addEventListener('progress', (event) => {
  const data = JSON.parse(event.data);
  console.log(`进度: ${data.progress}% - ${data.message}`);
  updateProgressBar(data.progress);
});

eventSource.addEventListener('log', (event) => {
  const data = JSON.parse(event.data);
  appendLog(data.message);
});

eventSource.addEventListener('completed', (event) => {
  console.log('任务完成！');
  eventSource.close();
  fetchResult(taskId);
});

eventSource.addEventListener('error', (event) => {
  const data = JSON.parse(event.data);
  console.error('任务失败:', data.error);
  eventSource.close();
});

eventSource.onerror = (error) => {
  console.error('SSE 连接错误:', error);
  eventSource.close();
};
```

#### cURL 示例

```bash
curl -N http://localhost:8000/api/tasks/{task_id}/stream
```

---

## 检查点管理 API

检查点功能支持任务的中断恢复，当分析任务意外中断时，可以从上次中断的位置继续执行。

### 5. 列出执行记录

**GET** `/api/novel-analyzer/checkpoints/list`

#### 查询参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `include_completed` | boolean | false | 是否包含已完成的记录 |
| `checkpoint_dir` | string | - | 检查点目录（可选） |

#### 响应

```json
{
  "success": true,
  "message": "获取执行记录成功",
  "data": [
    {
      "execution_id": "abc123...",
      "source_file": "/path/to/novel.txt",
      "current_phase": "phase2",
      "completed_phases": ["phase1"],
      "is_completed": false,
      "created_at": "2025-01-01T10:00:00Z",
      "updated_at": "2025-01-01T10:05:00Z"
    }
  ],
  "total": 1
}
```

---

### 6. 获取执行记录详情

**GET** `/api/novel-analyzer/checkpoints/{execution_id}`

#### 路径参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `execution_id` | string | 执行 ID |

#### 响应

```json
{
  "success": true,
  "message": "获取执行记录详情成功",
  "data": {
    "execution_id": "abc123...",
    "source_file": "/path/to/novel.txt",
    "content_hash": "sha256...",
    "current_phase": "phase2",
    "completed_phases": ["phase1"],
    "phase_results": {
      "phase1_highlight": {...},
      "phase1_style": {...}
    },
    "is_completed": false,
    "error": null,
    "created_at": "2025-01-01T10:00:00Z",
    "updated_at": "2025-01-01T10:05:00Z"
  }
}
```

---

### 7. 恢复中断执行

**POST** `/api/novel-analyzer/checkpoints/resume`

从指定的检查点恢复执行，跳过已完成的阶段。

#### 请求体

```json
{
  "execution_id": "abc123...",
  "content": "小说内容（如果源文件不可用）"
}
```

#### 响应

```json
{
  "success": true,
  "message": "恢复任务已创建，从阶段 phase2 继续执行",
  "task_id": "new-task-id..."
}
```

---

### 8. 删除执行记录

**DELETE** `/api/novel-analyzer/checkpoints/{execution_id}`

#### 响应

```json
{
  "success": true,
  "message": "执行记录已删除: abc123..."
}
```

---

### 9. 清理旧记录

**POST** `/api/novel-analyzer/checkpoints/cleanup`

清理指定天数前已完成的执行记录。

#### 请求体

```json
{
  "older_than_days": 7
}
```

#### 响应

```json
{
  "success": true,
  "message": "已清理 5 条执行记录",
  "cleaned_count": 5
}
```

---

## 完整调用示例

### Python 示例

```python
import requests
import json
import sseclient

BASE_URL = "http://localhost:8000"

def analyze_novel(file_path: str):
    """完整的小说分析流程"""
    
    # 1. 提交分析任务
    response = requests.post(
        f"{BASE_URL}/api/novel-analyzer/run",
        json={
            "file_path": file_path,
            "enable_storyboard": True
        }
    )
    result = response.json()
    
    if not result["success"]:
        print(f"提交任务失败: {result.get('detail')}")
        return None
    
    task_id = result["task_id"]
    print(f"任务已创建: {task_id}")
    
    # 2. 订阅 SSE 进度流
    response = requests.get(
        f"{BASE_URL}/api/tasks/{task_id}/stream",
        stream=True
    )
    client = sseclient.SSEClient(response)
    
    for event in client.events():
        data = json.loads(event.data)
        
        if event.event == "progress":
            print(f"进度: {data['progress']}% - {data['message']}")
        elif event.event == "log":
            print(f"日志: {data['message']}")
        elif event.event == "completed":
            print("任务完成！")
            break
        elif event.event == "error":
            print(f"任务失败: {data['error']}")
            return None
    
    # 3. 获取分析结果
    response = requests.get(f"{BASE_URL}/api/novel-analyzer/{task_id}/result")
    result = response.json()
    
    if result["success"]:
        return result["data"]
    else:
        print(f"获取结果失败: {result.get('detail')}")
        return None


# 使用示例
if __name__ == "__main__":
    result = analyze_novel("/path/to/novel.txt")
    
    if result:
        print("\n=== 分析结果 ===")
        print(f"标题: {result['synopsis']['title']}")
        print(f"类型: {result['synopsis']['genre']}")
        print(f"角色数: {result['entities']['character_count']}")
        print(f"场景数: {result['entities']['scene_count']}")
```

### TypeScript/前端示例

```typescript
interface AnalysisResult {
  success: boolean;
  synopsis: {
    title: string;
    genre: string;
    summary: string;
    core_conflict: string;
  };
  art_style: {
    base_style: string;
    style_keywords: string[];
    detailed_prompt: string;
  };
  entities: {
    characters: any[];
    scenes: any[];
    character_count: number;
    scene_count: number;
  };
  storyboard?: any;
  formatted_output: string;
}

async function analyzeNovel(content: string): Promise<AnalysisResult | null> {
  const BASE_URL = 'http://localhost:8000';
  
  // 1. 提交任务
  const submitResponse = await fetch(`${BASE_URL}/api/novel-analyzer/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      content,
      enable_storyboard: true
    })
  });
  
  const submitResult = await submitResponse.json();
  if (!submitResult.success) {
    throw new Error(submitResult.detail);
  }
  
  const taskId = submitResult.task_id;
  
  // 2. 订阅 SSE 进度
  return new Promise((resolve, reject) => {
    const eventSource = new EventSource(`${BASE_URL}/api/tasks/${taskId}/stream`);
    
    eventSource.addEventListener('progress', (event) => {
      const data = JSON.parse(event.data);
      console.log(`进度: ${data.progress}% - ${data.message}`);
      // 更新 UI 进度条
    });
    
    eventSource.addEventListener('completed', async () => {
      eventSource.close();
      
      // 3. 获取结果
      const resultResponse = await fetch(
        `${BASE_URL}/api/novel-analyzer/${taskId}/result`
      );
      const result = await resultResponse.json();
      
      if (result.success) {
        resolve(result.data);
      } else {
        reject(new Error(result.detail));
      }
    });
    
    eventSource.addEventListener('error', (event) => {
      eventSource.close();
      const data = JSON.parse(event.data);
      reject(new Error(data.error));
    });
  });
}
```

---

## 错误处理

### HTTP 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 404 | 任务不存在 |
| 500 | 服务器内部错误 |

### 常见错误响应

#### 任务不存在

```json
{
  "detail": "任务不存在: abc123..."
}
```

#### 任务未完成

```json
{
  "detail": "任务正在运行中，当前进度: 45%，步骤: Phase 2: 实体提取"
}
```

#### 任务失败

```json
{
  "detail": "任务失败: LLM 调用超时"
}
```

#### 参数错误

```json
{
  "detail": "请提供 content 或 file_path"
}
```

### 错误处理建议

1. **提交任务前**：验证文件路径是否存在，内容是否为空
2. **SSE 连接**：处理网络断开重连逻辑
3. **获取结果前**：先检查任务状态是否为 `completed`
4. **超时处理**：设置合理的超时时间，大型小说分析可能需要数分钟

---

## 分析阶段说明

| 阶段 | 说明 | 预计进度 |
|------|------|----------|
| Phase 1 | 并行分析（梗概 + 风格） | 0% - 30% |
| Phase 2 | 实体提取（角色 + 场景） | 30% - 60% |
| Phase 3 | 结果聚合 | 60% - 70% |
| Phase 4 | 分镜生成（可选） | 70% - 95% |
| Save | 保存结果 | 95% - 100% |

---

## 更新日志

- **2025-01-01**: 初始版本，包含完整的 API 文档

