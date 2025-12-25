# 《末世之恐怖风暴》世界观数据查看器

这是一个用于可视化展示小说世界观数据的HTML页面，基于Bootstrap 5构建，具有现代化的UI设计和丰富的交互功能。

## 功能特性

### 🎨 现代化UI设计
- 渐变背景和毛玻璃效果
- 响应式卡片式布局
- Bootstrap 5 组件库
- 中文界面，完全本地化

### 📊 数据可视化
- **统计概览**：显示章节数、类型、处理状态等关键指标
- **章节线索**：手风琴式展开的章节详细内容
- **世界观体系**：时代、地理、社会、力量体系的完整展示
- **实体卡片**：地点、势力、物品的精美卡片展示
- **视觉指南**：配色方案、关键词、设计灵感的可视化展示

### 🔍 交互功能
- **智能搜索**：支持全文搜索，高亮匹配内容
- **选项卡导航**：清晰的分类导航系统
- **展开/折叠**：支持内容的分层展示
- **响应式设计**：完美适配桌面和移动设备

## 使用方法

### 方法一：直接打开HTML文件
1. 在浏览器中直接打开 `worldbuilding_viewer.html`
2. 页面会自动尝试加载 `my_novel_project/phase1_analysis/worldbuilding.json`
3. 如果加载失败，会使用内置的示例数据

### 方法二：作为Web服务器运行
```bash
# 在项目根目录下启动简单的HTTP服务器
python -m http.server 8000
# 或者使用Node.js
npx http-server

# 然后在浏览器中访问 http://localhost:8000/worldbuilding_viewer.html
```

## 数据结构说明

### 主要数据字段
- `chapter_count`: 总章节数
- `detected_novel_type`: 检测到的小说类型
- `chapter_clues`: 各章节的线索数据
- `worldbuilding_data`: 完整世界观数据
  - `meta`: 元信息
  - `era`: 时代设定
  - `geography`: 地理设定
  - `society`: 社会设定
  - `power_system`: 力量体系
  - `factions`: 势力列表
  - `locations`: 地点列表
  - `artifacts`: 物品列表
  - `visual_guidelines`: 视觉设计指南

### 章节线索包含
- 提及地点 (`locations_mentioned`)
- 时间线索 (`temporal_clues`)
- 力量提及 (`power_mentions`)
- 社会线索 (`social_clues`)
- 物品提及 (`artifact_mentions`)
- 势力提及 (`faction_mentions`)
- 规则提及 (`rule_mentions`)
- 视觉描述 (`visual_descriptions`)
- 置信度评分 (`confidence`)

## 自定义开发

### 修改数据源
如果需要使用不同的JSON数据文件，请修改HTML中的fetch路径：

```javascript
const response = await fetch('./path/to/your/data.json');
```

### 添加新功能
页面使用模块化JavaScript编写，可以轻松扩展：

- 在 `generate*` 函数中添加新的数据处理逻辑
- 使用Bootstrap组件添加新的UI元素
- 在搜索功能中添加更多过滤条件

### 样式定制
所有样式都使用CSS变量定义，可以轻松修改配色方案：

```css
:root {
    --primary-gradient: linear-gradient(45deg, #667eea, #764ba2);
    --card-bg: rgba(255, 255, 255, 0.95);
}
```

## 技术栈

- **HTML5**: 语义化结构
- **CSS3**: 现代样式特性
- **JavaScript (ES6+)**: 异步数据加载和DOM操作
- **Bootstrap 5**: UI组件库
- **Font Awesome/Bootstrap Icons**: 图标库

## 浏览器兼容性

- Chrome 80+
- Firefox 75+
- Safari 13+
- Edge 80+

## 许可证

本项目仅用于学习和展示目的。
