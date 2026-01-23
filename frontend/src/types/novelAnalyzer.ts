/**
 * 小说分析器类型定义
 */

// ========== 通用类型 ==========

/**
 * 多尺寸缩略图
 */
export interface Thumbnails {
  blur?: string | null;    // 8x8 base64 模糊占位图
  small?: string | null;   // 100px 小缩略图
  medium?: string | null;  // 300px 中缩略图
  large?: string | null;   // 600px 大缩略图
}

// ========== 请求类型 ==========

/**
 * 分析请求
 */
export interface NovelAnalyzeRequest {
  content?: string;
  file_path?: string;
  enable_storyboard?: boolean;
  output_dir?: string;
}

// ========== 响应类型 ==========

/**
 * 分析响应
 */
export interface NovelAnalyzeResponse {
  success: boolean;
  message: string;
  task_id?: string;
}

/**
 * 分析结果响应
 */
export interface NovelAnalysisResultResponse {
  success: boolean;
  message: string;
  data?: NovelAnalysisResult;
}

/**
 * 分析状态响应
 */
export interface NovelAnalysisStatusResponse {
  success: boolean;
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  current_step: string;
  error?: string;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

// ========== 数据类型 ==========

/**
 * 分析结果
 */
export interface NovelAnalysisResult {
  success: boolean;
  source_file?: string;
  content_length: number;
  synopsis?: SynopsisResult;
  highlights?: HighlightItem[];
  art_style?: ArtStyleResult;
  entities?: EntityResult;
  storyboard?: StoryboardData;
  formatted_output?: string;
  saved_files?: SavedFiles;
  errors?: string[];
  // 任务标识（UUID 格式，用于导入和后续操作）
  task_id?: string;
  task_output_dir?: string;
}

/**
 * 故事梗概
 */
export interface SynopsisResult {
  title: string;
  genre: string;
  summary: string;
  core_conflict: string;
  themes: string[];
}

/**
 * 故事亮点
 */
export interface HighlightItem {
  index: number;
  title: string;
  description: string;
  highlight_type: string;
}

/**
 * 美术风格
 */
export interface ArtStyleResult {
  base_style: string;
  style_keywords: string[];
  detailed_prompt: string;
  mood: string;
  genre: string;
}

/**
 * 实体结果
 */
export interface EntityResult {
  characters: CharacterEntity[];
  scenes: SceneEntity[];
  character_count: number;
  scene_count: number;
}

/**
 * 角色实体
 */
export interface CharacterEntity {
  elementCtx: {
    name: string;
    gender: string;
    ageGroup: string;
    prompt: string;
    [key: string]: any;
  };
  [key: string]: any;
}

/**
 * 场景实体
 */
export interface SceneEntity {
  elementCtx: {
    name: string;
    style: string;
    prompt: string;
    [key: string]: any;
  };
  [key: string]: any;
}

/**
 * 分镜数据（支持新旧两种格式）
 */
export interface StoryboardData {
  // 新格式：场景列表（每个场景包含多个镜头）
  scenes?: StoryboardScene[];
  meta?: StoryboardMeta;
  // 旧格式：扁平镜头列表
  shots?: ShotItem[];
  total_shots?: number;
  [key: string]: any;
}

/**
 * 分镜元信息
 */
export interface StoryboardMeta {
  generated_at?: string;
  source?: string;
  art_style?: string;
  total_scenes?: number;
  total_shots?: number;
}

/**
 * 分镜场景
 */
export interface StoryboardScene {
  sceneId: number;
  sceneName: string;
  location?: string;
  timeOfDay?: string;
  description?: string;
  atmosphere?: string;
  shots: StoryboardShot[];
}

/**
 * 镜头信息（新格式）
 */
export interface StoryboardShot {
  shotNumber: number;
  shotType?: string;
  camera?: {
    angle?: string;
    movement?: string;
  };
  characters?: string[];
  composition?: string;
  dialogues?: StoryboardDialogue[];
  prompts?: {
    image?: string;
    video?: string;
  };
}

/**
 * 对白信息
 */
export interface StoryboardDialogue {
  type?: 'narration' | 'dialogue' | 'inner' | 'off_screen';
  speaker?: string;
  text: string;
}

/**
 * 单个镜头（旧格式）
 */
export interface ShotItem {
  shot_id: number | string;
  scene: string;
  description: string;
  characters?: string[];
  dialogue?: string;
  action?: string;
  camera?: string;
  [key: string]: any;
}

/**
 * 保存的文件
 */
export interface SavedFiles {
  characters?: string;
  scenes?: string;
  analysis?: string;
  full_result?: string;
  report?: string;
}

// ========== 进度事件类型 ==========

/**
 * 进度事件
 */
export interface AnalysisProgressEvent {
  task_id: string;
  phase: string;
  message: string;
  progress: number;
}

/**
 * 日志事件
 */
export interface AnalysisLogEvent {
  task_id: string;
  message: string;
  level: 'info' | 'debug' | 'warning' | 'error' | 'stream';
  timestamp: string;
}

// ========== 阶段状态 ==========

export type PhaseStatus = 'pending' | 'running' | 'completed';

export interface PhasesState {
  phase1: PhaseStatus;
  phase2: PhaseStatus;
  phase3: PhaseStatus;
  phase4: PhaseStatus;
}

// ========== 分析结果导入类型 ==========

/**
 * 导入分析结果请求
 */
export interface ImportAnalysisRequest {
  analysis_id: string;
}

/**
 * 导入分析结果响应
 */
export interface ImportAnalysisResponse {
  success: boolean;
  message: string;
  data?: {
    analysis_id: string;
    imported_at: string;
  };
  error?: string;
}

// ========== 主体管理类型 ==========

/**
 * 主体图片信息
 */
export interface EntityImage {
  id: number;
  path: string;
  url: string;
  thumbnail_url?: string;
  is_current: boolean;
  created_at: string;
}

/**
 * 角色主体详情（包含图片）
 */
export interface CharacterWithImages extends CharacterEntity {
  id: number;
  analysis_id: string;
  images: EntityImage[];
}

/**
 * 场景主体详情（包含图片）
 */
export interface SceneWithImages extends SceneEntity {
  id: number;
  analysis_id: string;
  image_url?: string;     // 场景主图 URL
  thumbnail_url?: string; // 场景缩略图 URL
  images: EntityImage[];
  angle_images?: SceneAngleImage[];  // 多角度图片
}

/**
 * 场景角度图片
 */
export interface SceneAngleImage {
  angle: 'wide' | 'main' | 'left_view' | 'right_view' | 'top_view' | 'depth_focus' | 'close_up' | string;
  url: string | null;
  path: string | null;
  status?: 'pending' | 'generating' | 'completed' | 'failed';  // 添加 status 字段
}

/**
 * 获取场景多角度图片响应
 */
export interface SceneAngleImagesResponse {
  success: boolean;
  message: string;
  scene_id: number;
  scene_name: string;
  images: SceneAngleImage[];
}

/**
 * 获取主体列表响应
 */
export interface EntitiesListResponse {
  success: boolean;
  message: string;
  data: {
    analysis_id: string;
    characters: CharacterWithImages[];
    scenes: SceneWithImages[];
  };
}

/**
 * 更新角色信息请求
 */
export interface CharacterInfoUpdateRequest {
  name?: string;
  prompt?: string;
}

/**
 * 更新角色信息响应
 */
export interface CharacterInfoUpdateResponse {
  success: boolean;
  message: string;
  data?: {
    id: number;
    name: string;
    prompt: string;
    gender: string;
    age_group: string;
    image_status: string;
    front_image_path: string | null;
    front_image_url: string | null;
  };
}

/**
 * 上传角色图片响应
 */
export interface CharacterImageUploadResponse {
  success: boolean;
  message: string;
  character_id?: number;
  character_name?: string;
  image_url?: string | null;
  image_path?: string | null;
  error?: string;
}

/**
 * 创建角色请求
 */
export interface CharacterCreateRequest {
  name: string;
  gender?: string;
  age_group?: string;
  character_type?: string;
  prompt?: string;
  tone?: string;
  style?: string;
}

/**
 * 创建角色响应
 */
export interface CharacterCreateResponse {
  success: boolean;
  message: string;
  character_id?: number;
  character?: {
    id: number;
    name: string;
    prompt?: string;
    gender?: string;
    age_group?: string;
    character_type?: string;
    tone?: string;
    style?: string;
    image_status: string;
    front_image_path?: string | null;
    front_image_url?: string | null;
    elementCtx?: {
      name: string;
      gender?: string;
      ageGroup?: string;
      characterType?: string;
      prompt?: string;
      tone?: string;
      style?: string;
    };
  };
  error?: string;
}

/**
 * 删除角色响应
 */
export interface CharacterDeleteResponse {
  success: boolean;
  message: string;
  deleted_character?: {
    id: number;
    name: string;
    gender?: string;
    age_group?: string;
  };
  error?: string;
}

// ========== 分镜头列表类型 ==========

/**
 * 分镜头对白
 */
export interface StoryboardShotDialogue {
  type: 'narration' | 'dialogue' | 'inner' | 'off_screen';
  speaker: string;
  text: string;
}

/**
 * 分镜头详情
 */
export interface StoryboardShotDetail {
  id: number;
  shot_number: number;
  shot_type: string;
  camera_angle: string;
  camera_movement: string;
  composition: string;
  image_prompt: string;
  video_prompt: string;
  image_status: 'none' | 'pending' | 'generating' | 'downloading' | 'completed' | 'failed';  // none: 从未生成, pending: 队列等待中, downloading: 下载中
  image_url: string | null;
  image_path: string | null;
  video_status: 'none' | 'pending' | 'generating' | 'downloading' | 'completed' | 'failed';  // none: 从未生成, pending: 队列等待中, downloading: 下载中
  video_url: string | null;
  video_path: string | null;
  characters: string[];
  dialogues: StoryboardShotDialogue[];
  // 扩展数据（包含单个分镜的模型配置等）
  extra_data?: {
    image_model?: string;  // 图片模型 ID
    video_model?: string;  // 视频模型 ID
    [key: string]: any;
  };
}

/**
 * 分镜头场景
 */
export interface StoryboardSceneDetail {
  id: number;
  scene_id: number;
  scene_name: string;
  location: string;
  time_of_day: string;
  description: string;
  atmosphere: string;
  shots: StoryboardShotDetail[];
}

/**
 * 获取分镜头列表响应
 */
export interface StoryboardListResponse {
  success: boolean;
  message: string | null;
  data: {
    scenes: StoryboardSceneDetail[];
  };
}

// ========== 分镜关联元素参考图类型 ==========

/**
 * 关联角色参考图信息
 */
export interface ReferenceCharacterItem {
  id: number;
  name: string;
  is_main_focus: boolean;
  has_image: boolean;
  image_path: string | null;  // 本地图片路径（优先使用）
  image_url: string | null;   // 远程图片 URL（用于前端预览）
  description: string | null; // 角色描述（无图时使用）
}

/**
 * 关联场景参考图信息
 */
export interface ReferenceSceneItem {
  id: number;
  scene_name: string;
  matched_angle_id: number | null;
  matched_angle_name: string | null;
  has_image: boolean;
  image_path: string | null;  // 本地图片路径（优先使用）
  image_url: string | null;   // 远程图片 URL（用于前端预览）
}

/**
 * 关联道具参考图信息
 */
export interface ReferencePropItem {
  id: number;
  name: string;
  is_main_focus: boolean;
  has_image: boolean;
  image_path: string | null;  // 本地图片路径（优先使用）
  image_url: string | null;   // 远程图片 URL（用于前端预览）
  description: string | null; // 道具描述（无图时使用）
}

/**
 * 分镜关联元素参考图数据
 */
export interface ShotReferencesData {
  characters: ReferenceCharacterItem[];
  scenes: ReferenceSceneItem[];
  props: ReferencePropItem[];
}

/**
 * 获取分镜关联元素参考图响应
 */
export interface ShotReferencesResponse {
  success: boolean;
  message: string;
  shot_id: number;
  references: ShotReferencesData | null;
}

// ========== 图片生成会话类型 ==========

/**
 * 图片生成会话信息
 */
export interface ImageGenSessionInfo {
  session_id: string;
  analysis_id: string;
  scene_id: number;
  shot_id: number;
  scene_name: string | null;
  characters: string[];
  has_image: boolean;
  conversation_count: number;
  generation_count: number;
  created_at: string | null;
  updated_at: string | null;
}

/**
 * 启动会话请求
 */
export interface ImageGenStartSessionRequest {
  analysis_id: string;
  scene_id: number;
  shot_id: number;
}

/**
 * 启动会话响应
 */
export interface ImageGenSessionResponse {
  success: boolean;
  message: string;
  session_id: string;
  analysis_id: string;
  scene_id: number;
  shot_id: number;
  scene_name: string | null;
  characters: string[];
  has_image: boolean;
}

/**
 * 对话请求
 */
export interface ImageGenChatRequest {
  session_id: string;
  message: string;
}

/**
 * 对话响应
 */
export interface ImageGenChatResponse {
  success: boolean;
  message: string;
  response: string;
  session_id: string;
  generated_image?: string | null;
  image_path?: string | null;
  mode?: 'text_to_image' | 'image_to_image' | 'chat' | null;
  error?: string | null;
}

/**
 * 对话消息
 */
export interface ImageGenConversationMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
  timestamp: string;
  image_url?: string | null;  // 生成的图片URL（如果有）
  image_path?: string | null; // 图片本地路径（如果有）
}

/**
 * 对话历史响应
 */
export interface ImageGenConversationHistoryResponse {
  success: boolean;
  message: string;
  session_id: string;
  total: number;
  messages: ImageGenConversationMessage[];
}

// ========== 镜头图片历史类型 ==========

/**
 * 镜头图片版本
 */
export interface ShotImageVersion {
  id: number;
  shot_id: number;
  version: number;
  is_current: boolean;
  image_url: string | null;
  image_path: string | null;
  image_thumbnail: string | null;
  generation_type: 'text2img' | 'img2img' | 'manual' | string;
  generation_params: Record<string, any> | null;
  reference_characters: string[] | null;
  prompt_used: string | null;
  status: 'pending' | 'generating' | 'completed' | 'error';
  error_message: string | null;
  file_size: number | null;
  image_width: number | null;
  image_height: number | null;
  created_by: string | null;
  created_at: string;
  note: string | null;
}

/**
 * 镜头图片历史响应
 */
export interface ShotImageHistoryResponse {
  success: boolean;
  message: string | null;
  shot_id: number;
  total_versions: number;
  current_version: number | null;
  history: ShotImageVersion[];
}

/**
 * 版本详情响应
 */
export interface ShotImageVersionDetailResponse {
  success: boolean;
  message: string | null;
  data: ShotImageVersion & {
    shot_id: number;
    scene_id: number;
  };
}

/**
 * 版本操作响应
 */
export interface VersionOperationResponse {
  success: boolean;
  message: string;
}

// ========== 批量分镜头图片生成类型 ==========

/**
 * 批量生成分镜头图片请求
 */

export type SceneBatchType = 'main_pending' | 'main_all' | 'angle_pending' | 'angle_all';

export interface BatchSceneImageGenerateRequest {
  scene_ids?: number[];
  batch_type?: SceneBatchType;
  model?: string;
  size?: string;
  aspect_ratio?: string;
  concurrency?: number;
}

export interface BatchSceneImageTaskResponse {
  success: boolean;
  message: string;
  task_id?: string;      // 兼容旧格式
  batch_id?: string;     // 新格式
  total: number;
  total_count?: number;  // 新格式
  task_ids?: string[];   // 批次中的任务 ID 列表
  analysis_id?: string;
}

export interface BatchShotImageGenerateRequest {
  shot_ids?: number[];           // 指定要生成的镜头ID列表
  scene_ids?: number[];          // 指定场景ID，生成该场景所有镜头
  pending_only?: boolean;        // 是否只处理 pending 状态的镜头（默认 true）
  size?: '2K' | '4K';            // 图像分辨率
  aspect_ratio?: '16:9' | '9:16' | '1:1' | '4:3' | '3:4';  // 宽高比
  use_character_reference?: boolean;  // 是否使用角色图片参考
  model?: string;                // 绘图模型
  concurrency?: number;          // 并发数 (1-10)
}

/**
 * 单个镜头批量生成结果
 */
export interface BatchShotImageResult {
  shot_id: number;
  scene_id?: number;
  shot_number?: number;
  success: boolean;
  image_url?: string;
  image_path?: string;
  generation_type?: string;
  reference_characters?: string[];
  error?: string;
}

/**
 * 批量生成分镜头图片响应（同步模式，已废弃）
 */
export interface BatchShotImageGenerateResponse {
  success: boolean;
  message: string;
  total: number;
  success_count: number;
  failed_count: number;
  skipped_count: number;
  results: BatchShotImageResult[];
}

/**
 * 批量生成分镜头图片任务响应（异步任务模式）
 */
export interface BatchShotImageTaskResponse {
  success: boolean;
  message: string;
  task_id?: string;      // 兼容旧格式
  batch_id?: string;     // 新格式
  total: number;
  total_count?: number;  // 新格式
  task_ids?: string[];   // 批次中的任务 ID 列表
  analysis_id?: string;
}

// ========== 批量角色图片生成类型 ==========

/**
 * 批量生成角色图片请求
 */
export interface BatchCharacterImageGenerateRequest {
  character_ids?: number[];      // 指定要生成的角色ID列表
  pending_only?: boolean;        // 是否只处理 pending 状态的角色（默认 true）
  size?: '2K' | '4K';            // 图像分辨率
  model?: string;                // 绘图模型
  concurrency?: number;          // 并发数（1-10，默认 3）
}

/**
 * 单个角色批量生成结果
 */
export interface BatchCharacterImageResult {
  character_id: number;
  character_name?: string;
  success: boolean;
  image_url?: string;
  image_path?: string;
  error?: string;
}

/**
 * 批量生成角色图片任务响应（异步任务模式）
 */
export interface BatchCharacterImageTaskResponse {
  success: boolean;
  message: string;
  task_id?: string;      // 兼容旧格式
  batch_id?: string;     // 新格式
  total: number;
  total_count?: number;  // 新格式
  task_ids?: string[];   // 批次中的任务 ID 列表
  analysis_id?: string;
}

// ========== 批量道具图片生成类型 ==========

/**
 * 道具图片生成请求
 */
export interface PropImageGenerateRequest {
  prompt?: string;
  size?: '2K' | '4K';
  aspect_ratio?: '1:1' | '4:3' | '3:4' | '16:9';
  model?: string;
  view_type?: 'front' | 'side' | 'detail';
  sync?: boolean;
}

/**
 * 批量生成道具图片请求
 */
export interface BatchPropImageGenerateRequest {
  prop_ids?: number[];           // 指定要生成的道具ID列表
  pending_only?: boolean;        // 是否只处理 pending 状态的道具（默认 true）
  size?: '2K' | '4K';            // 图像分辨率
  aspect_ratio?: '1:1' | '4:3' | '3:4' | '16:9';  // 宽高比
  model?: string;                // 绘图模型
  concurrency?: number;          // 并发数（1-10，默认 3）
}

/**
 * 单个道具批量生成结果
 */
export interface BatchPropImageResult {
  prop_id: number;
  prop_name?: string;
  success: boolean;
  image_url?: string;
  image_path?: string;
  error?: string;
}

/**
 * 批量生成道具图片任务响应（异步任务模式）
 */
export interface BatchPropImageTaskResponse {
  success: boolean;
  message: string;
  task_id?: string;      // 兼容旧格式
  batch_id?: string;     // 新格式
  total: number;
  total_count?: number;  // 新格式
  task_ids?: string[];   // 批次中的任务 ID 列表
  analysis_id?: string;
}

// ========== 素材任务查询类型 ==========

/**
 * 素材任务状态响应
 */
export interface AssetTaskStatusResponse {
  success: boolean;
  task_id: string;
  status: 'pending' | 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  task_type: string;
  entity_type?: string;
  entity_id?: number;
  progress?: number;
  error_message?: string;
  output_result?: Record<string, any>;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

/**
 * 批次进度响应
 */
export interface BatchProgressResponse {
  success: boolean;
  batch_id: string;
  name: string;
  status: 'pending' | 'running' | 'completed' | 'partial' | 'failed' | 'cancelled';
  progress: {
    total: number;
    pending: number;
    running: number;
    completed: number;
    failed: number;
    cancelled: number;
    percentage: number;
  };
  created_at?: string;
  started_at?: string;
}

/**
 * Worker 状态响应
 */
export interface AssetWorkerStatusResponse {
  success: boolean;
  queue_length: number;
  running_count: number;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
  today: {
    submitted: number;
    completed: number;
    failed: number;
  };
}

// ========== 公共资源库类型 ==========

/**
 * 公共资源库统计响应
 */
export interface PublicLibraryStatsResponse {
  success: boolean;
  characters: number;
  props: number;
  scenes: number;
  styles: number;
  builtin_characters: number;
  builtin_props: number;
  builtin_scenes: number;
  builtin_styles: number;
}

/**
 * 公共角色列表项
 */
export interface PublicCharacterItem {
  id: number;
  name: string;
  gender?: string;
  age?: string;
  category?: string;
  personality?: string;
  appearance?: string;
  prompt?: string;
  preview_image_path?: string;
  tags: string[];
  is_builtin: boolean;
  usage_count: number;
  created_at?: string;
}

/**
 * 公共角色列表响应
 */
export interface PublicCharacterListResponse {
  success: boolean;
  message: string;
  total: number;
  page: number;
  page_size: number;
  characters: PublicCharacterItem[];
}

/**
 * 公共道具列表项
 */
export interface PublicPropItem {
  id: number;
  name: string;
  category?: string;
  description?: string;
  significance?: string;
  prompt?: string;
  preview_image_path?: string;
  tags: string[];
  is_builtin: boolean;
  usage_count: number;
  created_at?: string;
}

/**
 * 公共道具列表响应
 */
export interface PublicPropListResponse {
  success: boolean;
  message: string;
  total: number;
  page: number;
  page_size: number;
  props: PublicPropItem[];
}

/**
 * 公共场景列表项
 */
export interface PublicSceneItem {
  id: number;
  name: string;
  category?: string;
  location?: string;
  time_of_day?: string;
  weather?: string;
  atmosphere?: string;
  description?: string;
  prompt?: string;
  preview_image_path?: string;
  tags: string[];
  is_builtin: boolean;
  usage_count: number;
  created_at?: string;
}

/**
 * 公共场景列表响应
 */
export interface PublicSceneListResponse {
  success: boolean;
  message: string;
  total: number;
  page: number;
  page_size: number;
  scenes: PublicSceneItem[];
}

/**
 * 公共风格模板列表项
 */
export interface PublicStyleItem {
  id: number;
  name: string;
  category?: string;
  description?: string;
  style_prompt?: string;
  preview_image_path?: string;
  tags: string[];
  is_builtin: boolean;
  usage_count: number;
  created_at?: string;
}

/**
 * 公共风格模板列表响应
 */
export interface PublicStyleListResponse {
  success: boolean;
  message: string;
  total: number;
  page: number;
  page_size: number;
  styles: PublicStyleItem[];
}

/**
 * 公共资源详情响应
 */
export interface PublicResourceDetailResponse {
  success: boolean;
  message: string;
  data?: Record<string, any>;
}

/**
 * 热门资源响应
 */
export interface PopularResourcesResponse {
  success: boolean;
  message: string;
  resource_type: string;
  total: number;
  items: Array<{
    id: number;
    name: string;
    category?: string;
    preview_image_path?: string;
    usage_count: number;
    is_builtin: boolean;
  }>;
}

// ========== 角色库类型（兼容旧接口） ==========

/**
 * 项目简要信息
 * @deprecated 使用公共资源库
 */
export interface CharacterLibraryProjectInfo {
  id: number;
  uuid?: string;  // 项目UUID，用于识别当前项目
  name: string;
  source_file?: string;
  character_count?: number;
  created_at?: string;
}

/**
 * 角色库列表项
 * @deprecated 使用 PublicCharacterItem
 */
export interface CharacterLibraryItem {
  id: number;
  name: string;
  gender?: string;
  age_group?: string;
  character_type?: string;
  prompt?: string;
  image_url?: string;
  image_path?: string;
  image_status?: string;
  project: CharacterLibraryProjectInfo;
}

/**
 * 角色库列表响应
 * @deprecated 使用 PublicCharacterListResponse
 */
export interface CharacterLibraryListResponse {
  success: boolean;
  message: string;
  total: number;
  page: number;
  page_size: number;
  characters: CharacterLibraryItem[];
}

/**
 * 角色库统计响应
 * @deprecated 使用 PublicLibraryStatsResponse
 */
export interface CharacterLibraryStatsResponse {
  success: boolean;
  total_characters: number;
  total_projects: number;
  with_image_count: number;
  gender_distribution: Record<string, number>;
  type_distribution: Record<string, number>;
}

/**
 * 有角色的项目列表响应
 * @deprecated 公共资源库不再按项目分组
 */
export interface CharacterLibraryProjectsResponse {
  success: boolean;
  projects: CharacterLibraryProjectInfo[];
}

// ========== 角色批量导入类型 ==========

/**
 * 批量导入角色请求
 */
export interface BatchImportCharactersRequest {
  analysis_uuid: string;    // 目标项目UUID（推荐使用）
  character_ids: number[];  // 要导入的角色ID列表
}

/**
 * 导入的角色信息
 */
export interface ImportedCharacterInfo {
  id: number;
  name: string;
  source_id: number;
  source_project_name?: string;
}

/**
 * 批量导入角色响应
 */
export interface BatchImportCharactersResponse {
  success: boolean;
  message: string;
  imported_count: number;
  imported_characters: ImportedCharacterInfo[];
}

// ========== 分镜头增删改类型 ==========

/**
 * 对白输入
 */
export interface ShotDialogueInput {
  type?: 'narration' | 'dialogue' | 'inner' | 'off_screen';
  speaker?: string;
  text: string;
}

/**
 * 更新分镜头请求
 */
export interface ShotUpdateRequest {
  shot_type?: string;
  camera_angle?: string;
  camera_movement?: string;
  composition?: string;
  image_prompt?: string;
  video_prompt?: string;
  characters?: string[];
  dialogues?: ShotDialogueInput[];
  // 模型配置（保存到分镜的 extra_data）
  image_model?: string;
  video_model?: string;
}

/**
 * 更新分镜头响应
 */
export interface ShotUpdateResponse {
  success: boolean;
  message: string;
  shot?: {
    id: number;
    shot_number: number;
    shot_type: string;
    camera_angle: string;
    camera_movement: string;
    composition: string;
    image_prompt: string;
    video_prompt: string;
    image_status: string;
    characters: string[];
    dialogues: { type: string; speaker: string; text: string }[];
  };
}

/**
 * 创建分镜头请求
 */
export interface ShotCreateRequest {
  shot_number?: number;
  shot_type?: string;
  camera_angle?: string;
  camera_movement?: string;
  composition: string;
  image_prompt?: string;
  video_prompt?: string;
  characters?: string[];
  dialogues?: ShotDialogueInput[];
}

/**
 * 创建分镜头响应
 */
export interface ShotCreateResponse {
  success: boolean;
  message: string;
  shot?: {
    id: number;
    shot_number: number;
    shot_type: string;
    camera_angle: string;
    camera_movement: string;
    composition: string;
    image_prompt: string;
    video_prompt: string;
    image_status: string;
    video_status: string;
    characters: string[];
    dialogues: { type: string; speaker: string; text: string }[];
  };
  shot_id?: number;
}

/**
 * 删除分镜头响应
 */
export interface ShotDeleteResponse {
  success: boolean;
  message: string;
  deleted_shot_id?: number;
  deleted_shot_number?: number;
}

/**
 * 生成分镜头图片请求
 */
export interface ShotImageGenerateRequest {
  prompt?: string;
  size?: '2K' | '4K';
  aspect_ratio?: '16:9' | '9:16' | '1:1' | '4:3' | '3:4';
  use_character_reference?: boolean;
  model?: string;
  camera_angle?: string;
  sync?: boolean;
}

/**
 * 生成分镜头图片响应
 */
export interface ShotImageGenerateResponse {
  success: boolean;
  message: string;
  shot_id?: number;
  scene_id?: number;
  shot_number?: number;
  image_url?: string;
  image_path?: string;
  reference_characters?: string[];
  generation_type?: 'txt2img' | 'img2img';
  version?: number;
  error?: string;
}

// ========== LLM 设置类型 ==========

/**
 * LLM 设置响应
 */
export interface LLMSettingsResponse {
  success: boolean;
  base_url: string;
  api_key: string;
  current_model: string;
  available_models: string[];
}

/**
 * LLM 设置更新请求
 */
export interface LLMSettingsUpdateRequest {
  base_url?: string;
  api_key?: string;
  current_model?: string;
}

/**
 * LLM 设置更新响应
 */
export interface LLMSettingsUpdateResponse {
  success: boolean;
  message: string;
  base_url: string;
  api_key: string;
  current_model: string;
  available_models: string[];
}

/**
 * 模型测试请求
 */
export interface ModelTestRequest {
  model?: string;
  base_url?: string;
  api_key?: string;
}

/**
 * 模型测试响应
 */
export interface ModelTestResponse {
  success: boolean;
  message: string;
  model: string;
  response?: string;
}

// ========== 图像生成模型类型 ==========

/**
 * 图像生成模型信息
 */
export interface ImageModelInfo {
  id: string;
  name: string;
  name_en: string;
  description: string;
  description_en: string;
  provider: string;
  is_default: boolean;
  supports: string[];
  max_resolution: string;
  speed: 'fast' | 'medium' | 'slow';
}

/**
 * 图像模型列表响应
 */
export interface ImageModelsListResponse {
  success: boolean;
  message: string;
  total: number;
  default_model: string;
  models: ImageModelInfo[];
}

/**
 * 角色图片生成请求
 */
export interface CharacterImageGenerateRequest {
  prompt?: string;
  size?: '2K' | '4K';
  aspect_ratio?: '1:1' | '3:4' | '4:3' | '16:9' | '9:16';
  model?: string;
  view_type?: 'front' | 'side' | 'back' | 'full_body';
  style_prompt?: string;
  sync?: boolean;
}

/**
 * 场景图片生成请求
 */
export interface SceneImageGenerateRequest {
  prompt?: string;
  size?: '2K' | '4K';
  aspect_ratio?: '16:9' | '9:16' | '1:1' | '4:3' | '3:4';
  model?: string;
  time_of_day?: 'day' | 'night' | 'sunset' | 'dawn' | '';
  weather?: 'sunny' | 'rainy' | 'cloudy' | 'snowy' | '';
  sync?: boolean;
}

// ========== 角色图片历史类型 ==========

/**
 * 角色图片版本（Asset 格式）
 */
export interface CharacterImageVersion {
  id: string;
  asset_type: string;
  asset_subtype: string;
  asset_category: string;
  owner_type: string;
  owner_id: number;
  analysis_id: string | null;
  file_path: string | null;
  file_url: string | null;
  file_format: string | null;
  file_size: number | null;
  thumbnail_path: string | null;
  width: number | null;
  height: number | null;
  aspect_ratio: string | null;
  generation_mode: string | null;
  model_id: string | null;
  prompt_cn: string | null;
  prompt_en: string | null;
  status: 'pending' | 'generating' | 'completed' | 'failed';
  version: number;
  is_current: boolean;
  parent_id: string | null;
  created_at: string | null;
  updated_at: string | null;
}

/**
 * 角色图片历史响应
 */
export interface CharacterImageHistoryResponse {
  success: boolean;
  message: string;
  character_id: number;
  character_name: string;
  current_version: number | null;
  total_versions: number;
  history: CharacterImageVersion[];
}

/**
 * 设置版本为当前的响应
 */
export interface SetCurrentVersionResponse {
  success: boolean;
  message: string;
  asset_id?: string;
  version?: number;
  image_url?: string;
  image_path?: string;
}

/**
 * 删除版本响应
 */
export interface DeleteVersionResponse {
  success: boolean;
  message: string;
}

// ========== 通用实体图片历史类型 ==========

/**
 * 实体图片历史项（来自新的 /api/assets/images/{type}/{id}/history 接口）
 */
export interface EntityImageHistoryItem {
  asset_id: string;
  view_type: string | null;
  status: 'pending' | 'generating' | 'completed' | 'failed';
  is_current: boolean;
  file_path: string | null;
  file_url: string | null;
  prompt_used: string | null;
  model_id: string | null;
  generation_mode: string | null;
  created_at: string | null;
  updated_at: string | null;
}

/**
 * 实体图片历史响应（通用格式）
 */
export interface EntityImageHistoryResponse {
  success: boolean;
  entity_type: 'character' | 'scene' | 'shot' | 'prop';
  entity_id: number;
  entity_name: string | null;
  total: number;
  current_count: number;
  completed_count: number;
  images: EntityImageHistoryItem[];
}

/**
 * 设置当前版本请求
 */
export interface SetCurrentAssetRequest {
  asset_id: string;
}

/**
 * 设置当前版本响应（新接口）
 */
export interface SetCurrentAssetResponse {
  success: boolean;
  message: string;
  asset_id: string;
  entity_type: string;
  entity_id: number;
  view_type: string | null;
}

// ========== 角色素材类型 ==========

/**
 * 素材信息
 */
export interface AssetInfo {
  id: string;
  asset_type: string;
  asset_subtype: string;
  asset_category: string;
  owner_type: string;
  owner_id: number;
  project_id?: string;
  analysis_id?: string;
  file_path?: string;
  file_url?: string;
  file_format?: string;
  file_size?: number;
  thumbnail_path?: string;
  width?: number;
  height?: number;
  aspect_ratio?: string;
  duration_ms?: number;
  generation_mode?: string;
  model_id?: string;
  prompt_cn?: string;
  prompt_en?: string;
  version: number;
  is_current: boolean;
  status: string;
  error_message?: string;
  tags: string[];
  created_at?: string;
  updated_at?: string;
}

/**
 * 角色素材视图
 */
export interface CharacterAssetView {
  character_id: number;
  character_name: string;
  own_assets: Record<string, AssetInfo[]>;  // 按类别分组的直属素材
  appearances: AssetInfo[];  // 出镜素材
  statistics: Record<string, number>;
}

/**
 * 角色素材响应
 */
export interface CharacterAssetsResponse {
  success: boolean;
  message: string;
  data?: CharacterAssetView;
}

/**
 * 素材列表响应
 */
export interface AssetListResponse {
  success: boolean;
  message: string;
  total: number;
  assets: AssetInfo[];
}

// ========== 角色创建助手类型 ==========

/**
 * 创建角色创建会话响应
 */
export interface CharacterCreatorSessionResponse {
  success: boolean;
  message: string;
  session_id: string;
}

/**
 * 角色创建对话请求
 */
export interface CharacterCreatorChatRequest {
  session_id: string;
  message: string;
}

/**
 * 角色创建对话响应（非流式）
 */
export interface CharacterCreatorChatResponse {
  success: boolean;
  message: string;
  response: string;
  session_id: string;
}

/**
 * 活跃会话信息
 */
export interface CharacterCreatorSessionInfo {
  session_id: string;
  created_at: string;
}

/**
 * 会话列表响应
 */
export interface CharacterCreatorSessionsListResponse {
  success: boolean;
  total: number;
  sessions: CharacterCreatorSessionInfo[];
}

// ========== 小说项目助手 ==========

/**
 * Token 使用信息
 */
export interface TokenUsageInfo {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  message_count: number;
}

// ========== 结构化流式事件 ==========

/**
 * 结构化流式事件 - 文本内容
 */
export interface StreamEventText {
  type: 'text';
  content: string;
}

/**
 * 结构化流式事件 - 工具调用
 */
export interface StreamEventToolCall {
  type: 'tool_call';
  id: string;
  name: string;
  args: Record<string, unknown>;
}

/**
 * 结构化流式事件 - 工具结果
 */
export interface StreamEventToolResult {
  type: 'tool_result';
  id: string;
  name: string;
  success: boolean;
  result: string;
}

/**
 * 结构化流式事件 - 错误
 */
export interface StreamEventError {
  type: 'error';
  message: string;
}

/**
 * 结构化流式事件 - Token 使用信息
 */
export interface StreamEventUsage {
  type: 'usage';
  data: TokenUsageInfo;
}

/**
 * 结构化流式事件 - 完成
 */
export interface StreamEventDone {
  type: 'done';
}

/**
 * 结构化流式事件联合类型
 */
export type StructuredStreamEvent =
  | StreamEventText
  | StreamEventToolCall
  | StreamEventToolResult
  | StreamEventError
  | StreamEventUsage
  | StreamEventDone;

/**
 * 创建小说项目会话请求
 */
export interface NovelProjectSessionRequest {
  analysis_id: string;
}

/**
 * 小说项目会话响应
 */
export interface NovelProjectSessionResponse {
  success: boolean;
  message: string;
  session_id: string;
  analysis_id: string;
  project_title?: string;
}

/**
 * 小说项目对话请求
 */
export interface NovelProjectChatRequest {
  session_id: string;
  message: string;
}

/**
 * 小说项目对话响应（非流式）
 */
export interface NovelProjectChatResponse {
  success: boolean;
  message: string;
  response: string;
  session_id: string;
}

/**
 * 小说项目会话信息
 */
export interface NovelProjectSessionInfo {
  session_id: string;
  analysis_id: string;
  project_title?: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message?: string;
  is_active: boolean;
}

/**
 * 小说项目会话列表响应
 */
export interface NovelProjectSessionsListResponse {
  success: boolean;
  total: number;
  sessions: NovelProjectSessionInfo[];
}

/**
 * 聊天消息
 */
export interface NovelProjectChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

/**
 * 小说项目会话历史响应
 */
export interface NovelProjectSessionHistoryResponse {
  success: boolean;
  session_id: string;
  analysis_id: string;
  project_title?: string;
  created_at: string;
  updated_at: string;
  messages: NovelProjectChatMessage[];
}

/**
 * 小说项目会话详情响应
 */
export interface NovelProjectSessionDetailResponse {
  success: boolean;
  session_id: string;
  analysis_id: string;
  project_title?: string;
  created_at: string;
  project_info?: {
    id: number;
    analysis_id: string;
    source_file?: string;
    title?: string;
    author?: string;
    genre?: string;
    import_status?: string;
    created_at?: string;
    updated_at?: string;
  };
}

// ========== 项目管理类型 ==========

/**
 * 项目列表项
 */
export interface ProjectItem {
  project_id: string;
  name: string;
  description?: string;
  source_type: string;
  source_file?: string;
  status: string;
  cover_image_url?: string;
  cover_image_path?: string;
  created_at?: string;
  updated_at?: string;
  // 统计信息
  character_count: number;
  scene_count: number;
  shot_count: number;
  // 元数据
  genre?: string;
  synopsis?: string;
}

/**
 * 项目列表响应
 */
export interface ProjectListResponse {
  success: boolean;
  message: string;
  total: number;
  data: ProjectItem[];
}

/**
 * 创建项目请求
 */
export interface CreateProjectRequest {
  name?: string;  // 可选，不填则后端自动生成
  description?: string;
  source_type?: string;
  source_file?: string;
  source_content?: string;
  skip_analysis?: boolean;  // 是否跳过自动分析，直接创建项目
}

/**
 * 创建项目响应
 */
export interface CreateProjectResponse {
  success: boolean;
  message: string;
  project_id?: string;
  db_id?: number;
  skip_analysis?: boolean;  // 是否跳过了自动分析
}

/**
 * 删除项目响应
 */
export interface DeleteProjectResponse {
  success: boolean;
  message: string;
}

// ========== 项目资源列表类型（新接口） ==========

/**
 * 项目详情响应
 */
export interface ProjectDetailResponse {
  success: boolean;
  message: string;
  data?: ProjectDetail;
}

/**
 * 项目详情
 */
export interface ProjectDetail {
  id?: number;
  uuid?: string;
  project_id?: string;
  name: string;
  description?: string;
  status: string;
  source_type?: string;
  source_file?: string;
  source_content?: string;  // 原文内容
  screenplay?: string;  // 剧本内容
  cover_image_url?: string;
  cover_image_path?: string;
  created_at: string;
  updated_at: string;
  // 统计信息（新版 API 直接返回）
  character_count?: number;
  prop_count?: number;
  scene_count?: number;
  shot_count?: number;
  // 元数据
  meta?: {
    genre?: string;
    themes?: string[];
    synopsis?: string;
    setting?: string;
    mood?: string;
    tone?: string;
    era?: string;
    world_setting?: string;
    target_audience?: string;
    source_info?: string;
    default_aspect_ratio?: string;
  };
  // 风格锚点（API 返回 style_anchor）
  style_anchor?: ProjectStyleData;
  // 统计（兼容旧版）
  stats?: {
    character_count: number;
    prop_count: number;
    scene_count: number;
    shot_count: number;
  };
}

/**
 * 风格数据
 */
export interface ProjectStyleData {
  id?: number;
  template_id?: number;
  template_name?: string;
  template_preview_image?: string;  // 关联模板的预览图
  base_style?: string;
  art_style?: string;
  style_prompt?: string;
  negative_prompt?: string;
  lighting_style?: string;
  color_palette?: string[];
  character_style_keywords?: string;
  background_style_keywords?: string;
  reference_images?: string[];
  sample_image?: string;
}

/**
 * 项目角色列表响应
 */
export interface ProjectCharacterListResponse {
  success: boolean;
  message: string;
  total: number;
  data: ProjectCharacterItem[];
}

/**
 * 项目角色项
 */
export interface ProjectCharacterItem {
  id: number;
  name: string;
  gender?: string;
  age?: string;
  role_type?: string;
  personality?: string;
  appearance?: string;
  background?: string;
  abilities?: string;
  aliases?: string[];
  voice_id?: string;
  current_image_id?: string;
  image_url?: string;
  image_path?: string;
  image_status?: 'none' | 'pending' | 'generating' | 'downloading' | 'completed' | 'failed';
  thumbnails?: Thumbnails | null;  // 多尺寸缩略图
  created_at?: string;
}

/**
 * 项目道具列表响应
 */
export interface ProjectPropListResponse {
  success: boolean;
  message: string;
  total: number;
  data: ProjectPropItem[];
}

/**
 * 项目道具项
 */
export interface ProjectPropItem {
  id: number;
  name: string;
  description?: string;
  category?: string;
  significance?: string;
  origin?: string;
  abilities?: string;
  current_state?: string;
  owner_character_id?: number;
  owner_character_name?: string;
  current_image_id?: string;
  image_url?: string;
  image_path?: string;
  image_status?: 'none' | 'pending' | 'generating' | 'downloading' | 'completed' | 'failed';
  thumbnails?: Thumbnails | null;  // 多尺寸缩略图
  created_at?: string;
}

/**
 * 项目场景列表响应
 */
export interface ProjectSceneListResponse {
  success: boolean;
  message: string;
  total: number;
  data: ProjectSceneItem[];
}

/**
 * 项目场景项
 */
export interface ProjectSceneItem {
  id: number;
  name: string;
  description?: string;
  location?: string;
  time_of_day?: string;
  weather?: string;
  atmosphere?: string;
  sequence_order?: number;
  chapter?: string;
  current_image_id?: string;
  image_url?: string;
  image_path?: string;
  image_status?: 'none' | 'pending' | 'generating' | 'downloading' | 'completed' | 'failed';
  thumbnails?: Thumbnails | null;  // 多尺寸缩略图
  shot_count?: number;
  created_at?: string;
  // 多角度镜头
  camera_angles?: SceneCameraAngle[];
}

/**
 * 通用操作响应
 */
export interface OperationResponse {
  success: boolean;
  message: string;
  scene_id?: number;
}

/**
 * 场景镜头角度
 */
export interface SceneCameraAngle {
  id: number;
  scene_id: number;
  angle_index: number;
  angle_name: string;
  shot_type?: string;
  camera_position?: string;
  camera_height?: string;
  focal_length?: string;
  shooting_distance?: string;
  depth_of_field?: string;
  focus_point?: string;
  camera_angle_sentence?: string;
  composition_description?: string;
  prompt?: string;
  image_url?: string;
  status?: 'pending' | 'generating' | 'completed' | 'failed';
  created_at?: string;
  updated_at?: string;
}

/**
 * 场景镜头角度列表响应
 */
export interface SceneCameraAnglesResponse {
  success: boolean;
  message: string;
  scene_id: number;
  count: number;
  camera_angles: SceneCameraAngle[];
}

/**
 * 创建/更新镜头角度请求
 */
export interface CameraAngleRequest {
  angle_index: number;
  angle_name: string;
  shot_type?: string;
  camera_position?: string;
  camera_height?: string;
  focal_length?: string;
  shooting_distance?: string;
  depth_of_field?: string;
  focus_point?: string;
  camera_angle_sentence?: string;
  composition_description?: string;
  prompt?: string;
}

/**
 * 批量创建镜头角度请求
 */
export interface BatchCameraAnglesRequest {
  angles: CameraAngleRequest[];
}

/**
 * 项目分镜列表响应
 */
export interface ProjectShotListResponse {
  success: boolean;
  message: string;
  total: number;
  data: ProjectShotItem[];
}

/**
 * 项目分镜项
 */
export interface ProjectShotItem {
  id: number;
  scene_id: number;
  scene_name?: string;
  shot_number: number;
  shot_type?: string;
  camera_angle?: string;
  camera_movement?: string;
  composition?: string;
  lighting?: string;
  description?: string;
  action?: string;
  dialogue?: string;
  dialogue_character?: string;
  duration?: number;
  transition?: string;
  audio_hints?: string;
  image_prompt?: string;
  current_image_id?: string;
  image_url?: string;
  image_path?: string;
  created_at?: string;
}

/**
 * 项目风格响应
 */
export interface ProjectStyleResponse {
  success: boolean;
  message: string;
  data?: ProjectStyleData;
}

/**
 * 风格模版列表响应
 */
export interface StyleTemplateListResponse {
  success: boolean;
  message: string;
  total: number;
  data: StyleTemplateItem[];
}

/**
 * 风格模版项
 */
export interface StyleTemplateItem {
  id: number;
  name: string;
  description?: string;
  category?: string;
  base_style?: string;
  art_style?: string;
  style_prompt?: string;
  negative_prompt?: string;
  preview_image?: string;
  preview_image_path?: string;  // 预览图路径（后端返回）
  reference_images?: string[];  // 参考图片列表
  is_builtin: boolean;
  usage_count: number;
}

