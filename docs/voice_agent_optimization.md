# 🎙️ Voice Agent 性能优化说明

## 问题分析

原来的实现存在严重的性能瓶颈：

1. **逐条调用LLM** - 每条台词单独调用一次LLM生成表演参数
   - 100条台词 = 100次LLM调用
   - 每次调用约2-5秒，总计200-500秒

2. **串行处理** - 所有调用都是顺序执行，无法利用并发

3. **无分段处理** - 长剧本直接截断，丢失大量内容

## 优化方案

### 1. 批量处理 (Batch Processing)

将多条台词合并成一个prompt，一次LLM调用处理20条台词：

```python
# 优化前：100条台词 = 100次调用
for dialogue in dialogues:
    params = generate_performance_params(dialogue)  # 1次调用

# 优化后：100条台词 = 5次调用 (batch_size=20)
for batch in batches:
    params = generate_batch_performance_params(batch)  # 1次调用处理20条
```

**效果**：LLM调用次数减少 95%

### 2. 并发处理 (Concurrent Processing)

使用 ThreadPoolExecutor 并发处理多个批次：

```python
with ThreadPoolExecutor(max_workers=3) as executor:
    futures = {
        executor.submit(generate_batch, batch): idx
        for idx, batch in enumerate(batches)
    }
```

**效果**：处理时间再减少 60-70%

### 3. 分段提取 (Chunked Extraction)

长剧本按集/场景分段处理，避免截断丢失内容：

```python
# 按"第X集"分割
chunks = re.split(r'\n(?=第[一二三四五六七八九十\d]+集)', content)

# 每段独立提取台词
for chunk in chunks:
    extract_dialogues_from_chunk(chunk)
```

### 4. 数量限制 (Dialogue Limit)

添加 `max_dialogues` 参数，避免处理过多台词导致超时：

```python
agent.process_scene_b(
    screenplay_path="剧本.md",
    max_dialogues=50,  # 只处理前50条台词
)
```

## 使用方式

### CLI 命令

```bash
# 基础用法（串行模式，最多100条台词）
python -m agents.voice_agent --task scene_b --screenplay 剧本.md

# 并发模式（更快）
python -m agents.voice_agent --task scene_b --screenplay 剧本.md --concurrent

# 限制台词数量
python -m agents.voice_agent --task scene_b --screenplay 剧本.md --max-dialogues 50
```

### Python API

```python
from agents.voice_agent import VoiceAgent

agent = VoiceAgent(work_dir="./project")

# 串行模式
result = agent.process_scene_b("剧本.md")

# 并发模式（推荐）
result = agent.process_scene_b(
    "剧本.md",
    concurrent=True,
    max_dialogues=100,
)
```

## 性能对比

| 场景 | 优化前 | 优化后 (串行) | 优化后 (并发) |
|------|--------|---------------|---------------|
| 50条台词 | ~150秒 | ~15秒 | ~6秒 |
| 100条台词 | ~300秒 | ~30秒 | ~12秒 |
| 200条台词 | ~600秒 | ~60秒 | ~25秒 |

## 注意事项

1. **并发模式**会消耗更多API配额，适合有充足配额的场景
2. **batch_size** 默认20，可根据LLM的token限制调整
3. **max_dialogues** 建议设置为50-100，避免单次处理过多
