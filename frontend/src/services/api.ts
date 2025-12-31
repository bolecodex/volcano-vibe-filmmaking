import axios, { AxiosInstance } from 'axios';
import type { 
  ProjectResponse, 
  ProjectStatus, 
  RecentProjectsResponse,
  ChaptersListResponse,
  ChapterDetailResponse
} from '@/types/project';
import type {
  TaskStatusResponse,
  TaskListResponse,
} from '@/types/workflow';
import type {
  CharactersListResponse,
  CharacterDetailResponse,
  CharacterUpdateResponse,
  CharacterCreateResponse,
  CharacterDeleteResponse,
  CharacterCreateRequest,
  CharacterUpdateRequest,
  FilteredCharactersListResponse,
  CharacterRestoreResponse,
  RelationshipsListResponse,
  RelationshipInfo,
  RelationshipUpdateRequest,
  RelationshipUpdateResponse,
  CharacterStatusResponse,
  CharacterRunResponse,
} from '@/types/character';
import type {
  NarrativeStatusResponse,
  NarrativeStructureResponse,
  NarrativeSummaryResponse,
  NarrativeActsListResponse,
  NarrativeStorylinesResponse,
  NarrativePlotPointsListResponse,
  NarrativeCharacterArcsListResponse,
  NarrativeTimelineResponse,
  NarrativeConflictsListResponse,
  NarrativeChapterAnalysesResponse,
  NarrativeGroupAnalysesResponse,
  NarrativeRunResponse,
} from '@/types/narrative';
import type {
  WorldbuildingResponse,
  WorldbuildingSummaryResponse,
  WorldbuildingStatusResponse,
  WorldbuildingRunResponse,
  FactionsListResponse,
  LocationsListResponse,
  ArtifactsListResponse,
  CreaturesListResponse,
  FactionInfo,
  LocationInfo,
  ArtifactInfo,
  CreatureInfo,
  PowerLevel,
  HistoricalEvent,
  SocialClass,
  CulturalPractice,
  HonorificInfo,
  TermInfo,
  EraInfo,
  PowerSystemInfo,
  VisualGuidelinesInfo,
  FactionCreateRequest,
  FactionUpdateRequest,
  LocationCreateRequest,
  LocationUpdateRequest,
  ArtifactCreateRequest,
  ArtifactUpdateRequest,
  CreatureCreateRequest,
  CreatureUpdateRequest,
  PowerLevelCreateRequest,
  PowerLevelUpdateRequest,
  PowerSystemUpdateRequest,
  HistoricalEventCreateRequest,
  HistoricalEventUpdateRequest,
  EraUpdateRequest,
  VisualGuidelinesUpdateRequest,
  SocialClassCreateRequest,
  SocialClassUpdateRequest,
  CulturalPracticeCreateRequest,
  CulturalPracticeUpdateRequest,
  HonorificCreateRequest,
  HonorificUpdateRequest,
  TermCreateRequest,
  TermUpdateRequest,
} from '@/types/worldbuilding';
import type {
  ScreenplaySummaryResponse,
  ScreenplayEpisodesListResponse,
  ScreenplayEpisodeDetailResponse,
  ScreenplayScenesListResponse,
  ScreenplayCharactersStatsResponse,
  ScreenplayLocationsStatsResponse,
  ScreenplayRunResponse,
  ScreenplayGenerateRequest,
} from '@/types/screenplay';
import type {
  StoryboardSummaryResponse,
  StoryboardStatusResponse,
  EpisodesListResponse as StoryboardEpisodesListResponse,
  EpisodeDetailResponse as StoryboardEpisodeDetailResponse,
  ScenesListResponse as StoryboardScenesListResponse,
  SceneDetailResponse as StoryboardSceneDetailResponse,
  FramesListResponse,
  FrameDetailResponse,
  FrameOperationResponse,
  FrameSplitResponse,
  FrameMergeResponse,
  StoryboardRunResponse,
  StoryboardResponse,
  FrameCreateRequest,
  FrameUpdateRequest,
  SceneMetadataUpdateRequest,
  FrameReorderRequest,
  FrameMergeRequest,
  FrameSplitRequest,
  BatchFrameUpdateRequest,
} from '@/types/storyboard';
import type {
  StyleAnchorStatusResponse,
  StyleAnchorResponse,
  StyleAnchorRunResponse,
  StyleAnchorDimensionsBatchUpdateRequest,
  StyleAnchorDimensionsBatchUpdateResponse,
  StyleAnchorDeleteResponse,
  StyleAnchorValidateResponse,
  StyleAnchorDependenciesResponse,
} from '@/types/styleAnchor';
import type {
  CharacterVisualStatusResponse,
  CharacterVisualListResponse,
  CharacterVisualDetailResponse,
  CharacterVisualUpdateResponse,
  CharacterVisualDeleteResponse,
  CharacterVisualRegenerateResponse,
  CharacterVisualImagePathResponse,
  CharacterVisualExportResponse,
  CharacterVisualRunResponse,
  CharacterVisualTaskResponse,
  CharacterVisualPromptsUpdateRequest,
  CharacterVisualRegenerateRequest,
  CharacterVisualExportRequest,
  ImageType,
} from '@/types/characterVisual';
import type {
  NovelAnalyzeRequest,
  NovelAnalyzeResponse,
  NovelAnalysisResultResponse,
  NovelAnalysisStatusResponse,
  NovelAnalysisResult,
  AnalysisProgressEvent,
  AnalysisLogEvent,
  CheckpointsListResponse,
  CheckpointDetailResponse,
  CheckpointResumeRequest,
  CheckpointResumeResponse,
  CheckpointDeleteResponse,
  CheckpointCleanupRequest,
  CheckpointCleanupResponse,
} from '@/types/novelAnalyzer';

const API_BASE = 'http://127.0.0.1:8765';

// ========== REST API 客户端 ==========

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_BASE}/api`,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  // ========== 项目管理 ==========

  /**
   * 打开项目文件夹
   */
  async openProject(path: string) {
    const { data } = await this.client.post<ProjectResponse>('/projects/open', { path });
    return data;
  }

  /**
   * 关闭当前项目
   */
  async closeProject() {
    const { data } = await this.client.post<ProjectResponse>('/projects/close');
    return data;
  }

  /**
   * 获取当前项目信息
   */
  async getCurrentProject() {
    const { data } = await this.client.get<ProjectResponse>('/projects/current');
    return data;
  }

  /**
   * 获取最近项目列表
   */
  async getRecentProjects(limit: number = 10) {
    const { data } = await this.client.get<RecentProjectsResponse>('/projects/recent', {
      params: { limit },
    });
    return data;
  }

  /**
   * 检查项目状态
   */
  async checkProjectStatus(path: string) {
    const { data } = await this.client.get<ProjectStatus>('/projects/check', {
      params: { path },
    });
    return data;
  }

  /**
   * 上传小说文件
   */
  async uploadNovel(file: File, encoding: string = 'utf-8') {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('encoding', encoding);

    const { data } = await this.client.post('/projects/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return data;
  }

  /**
   * 通过文件路径上传小说
   */
  async uploadNovelByPath(filePath: string, encoding: string = 'utf-8') {
    const { data } = await this.client.post('/projects/upload-by-path', {
      file_path: filePath,
      encoding,
    });
    return data;
  }

  /**
   * 切割章节
   */
  async splitChapters() {
    const { data } = await this.client.post('/projects/split-chapters', null, {
      timeout: 800000, // 800秒超时，章节切割可能耗时较长
    });
    return data;
  }

  /**
   * 重新切割章节
   */
  async resplitChapters() {
    const { data } = await this.client.post('/projects/resplit-chapters', null, {
      timeout: 800000, // 800秒超时，章节切割可能耗时较长
    });
    return data;
  }

  // ========== 章节管理 ==========

  /**
   * 获取章节列表
   */
  async getChaptersList() {
    const { data } = await this.client.get<ChaptersListResponse>('/projects/chapters');
    return data;
  }

  /**
   * 获取章节内容
   */
  async getChapterContent(chapterIndex: number) {
    const { data } = await this.client.get<ChapterDetailResponse>(`/projects/chapters/${chapterIndex}`);
    return data;
  }

  // ========== 分析状态 ==========

  /**
   * 获取角色分析状态
   */
  async getCharactersStatus(): Promise<CharacterStatusResponse> {
    const { data } = await this.client.get<CharacterStatusResponse>('/characters/status');
    return data;
  }

  /**
   * 获取世界观分析状态
   */
  async getWorldbuildingStatus() {
    const { data } = await this.client.get('/worldbuilding/status');
    return data;
  }

  // ========== 分析任务 ==========

  /**
   * 运行角色提取
   */
  async runCharacterExtraction(): Promise<CharacterRunResponse> {
    const { data } = await this.client.post<CharacterRunResponse>('/characters/run', null, {
      timeout: 600000, // 10分钟超时
    });
    return data;
  }

  // ========== 角色管理 ==========

  /**
   * 获取角色列表
   */
  async getCharactersList(): Promise<CharactersListResponse> {
    const { data } = await this.client.get<CharactersListResponse>('/characters');
    return data;
  }

  /**
   * 获取角色详情
   */
  async getCharacterDetail(characterId: string): Promise<CharacterDetailResponse> {
    const { data } = await this.client.get<CharacterDetailResponse>(`/characters/${characterId}`);
    return data;
  }

  /**
   * 更新角色信息
   */
  async updateCharacter(characterId: string, updateData: CharacterUpdateRequest): Promise<CharacterUpdateResponse> {
    const { data } = await this.client.put<CharacterUpdateResponse>(`/characters/${characterId}`, updateData);
    return data;
  }

  /**
   * 创建角色
   */
  async createCharacter(characterData: CharacterCreateRequest): Promise<CharacterCreateResponse> {
    const { data } = await this.client.post<CharacterCreateResponse>('/characters', characterData);
    return data;
  }

  /**
   * 删除角色
   */
  async deleteCharacter(characterId: string): Promise<CharacterDeleteResponse> {
    const { data } = await this.client.delete<CharacterDeleteResponse>(`/characters/${characterId}`);
    return data;
  }

  /**
   * 获取被过滤角色列表
   */
  async getFilteredCharacters(): Promise<FilteredCharactersListResponse> {
    const { data } = await this.client.get<FilteredCharactersListResponse>('/characters/filtered/list');
    return data;
  }

  /**
   * 恢复被过滤角色
   */
  async restoreFilteredCharacter(name: string): Promise<CharacterRestoreResponse> {
    const { data } = await this.client.post<CharacterRestoreResponse>(`/characters/filtered/${encodeURIComponent(name)}/restore`);
    return data;
  }

  // ========== 角色关系管理 ==========

  /**
   * 获取关系列表
   */
  async getRelationshipsList(): Promise<RelationshipsListResponse> {
    const { data } = await this.client.get<RelationshipsListResponse>('/characters/relationships/list');
    return data;
  }

  /**
   * 更新关系
   */
  async updateRelationship(fromId: string, toId: string, updateData: RelationshipUpdateRequest): Promise<RelationshipUpdateResponse> {
    const { data } = await this.client.put<RelationshipUpdateResponse>(
      `/characters/relationships/${fromId}/${toId}`,
      updateData
    );
    return data;
  }

  /**
   * 删除关系
   */
  async deleteRelationship(fromId: string, toId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/characters/relationships/${fromId}/${toId}`);
    return data;
  }

  /**
   * 创建关系
   */
  async createRelationship(relationship: RelationshipInfo): Promise<{ success: boolean; message: string; relationship?: RelationshipInfo }> {
    const { data } = await this.client.post('/characters/relationships', relationship);
    return data;
  }

  /**
   * 运行世界观分析
   */
  async runWorldbuildingExtraction(): Promise<WorldbuildingRunResponse> {
    const { data } = await this.client.post<WorldbuildingRunResponse>('/worldbuilding/run', null, {
      timeout: 600000,
    });
    return data;
  }

  // ========== 世界观管理 ==========

  /**
   * 获取完整世界观数据
   */
  async getWorldbuilding(): Promise<WorldbuildingResponse> {
    const { data } = await this.client.get<WorldbuildingResponse>('/worldbuilding');
    return data;
  }

  /**
   * 获取世界观摘要
   */
  async getWorldbuildingSummary(): Promise<WorldbuildingSummaryResponse> {
    const { data } = await this.client.get<WorldbuildingSummaryResponse>('/worldbuilding/summary');
    return data;
  }

  /**
   * 获取时代设定
   */
  async getEra(): Promise<{ success: boolean; message: string; era: EraInfo }> {
    const { data } = await this.client.get('/worldbuilding/era');
    return data;
  }

  /**
   * 更新时代设定
   */
  async updateEra(updateData: EraUpdateRequest): Promise<{ success: boolean; message: string; era: EraInfo }> {
    const { data } = await this.client.put('/worldbuilding/era', updateData);
    return data;
  }

  /**
   * 获取历史事件列表
   */
  async getHistoricalEvents(): Promise<{ success: boolean; message: string; events: HistoricalEvent[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/era/events');
    return data;
  }

  /**
   * 创建历史事件
   */
  async createHistoricalEvent(eventData: HistoricalEventCreateRequest): Promise<{ success: boolean; message: string; event: HistoricalEvent }> {
    const { data } = await this.client.post('/worldbuilding/era/events', eventData);
    return data;
  }

  /**
   * 更新历史事件
   */
  async updateHistoricalEvent(name: string, updateData: HistoricalEventUpdateRequest): Promise<{ success: boolean; message: string; event: HistoricalEvent }> {
    const { data } = await this.client.put(`/worldbuilding/era/events/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除历史事件
   */
  async deleteHistoricalEvent(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/era/events/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取力量体系
   */
  async getPowerSystem(): Promise<{ success: boolean; message: string; power_system: PowerSystemInfo }> {
    const { data } = await this.client.get('/worldbuilding/power-system');
    return data;
  }

  /**
   * 更新力量体系
   */
  async updatePowerSystem(updateData: PowerSystemUpdateRequest): Promise<{ success: boolean; message: string; power_system: PowerSystemInfo }> {
    const { data } = await this.client.put('/worldbuilding/power-system', updateData);
    return data;
  }

  /**
   * 获取力量等级列表
   */
  async getPowerLevels(): Promise<{ success: boolean; message: string; levels: PowerLevel[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/power-system/levels');
    return data;
  }

  /**
   * 创建力量等级
   */
  async createPowerLevel(levelData: PowerLevelCreateRequest): Promise<{ success: boolean; message: string; level: PowerLevel }> {
    const { data } = await this.client.post('/worldbuilding/power-system/levels', levelData);
    return data;
  }

  /**
   * 更新力量等级
   */
  async updatePowerLevel(name: string, updateData: PowerLevelUpdateRequest): Promise<{ success: boolean; message: string; level: PowerLevel }> {
    const { data } = await this.client.put(`/worldbuilding/power-system/levels/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除力量等级
   */
  async deletePowerLevel(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/power-system/levels/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取势力列表
   */
  async getFactions(): Promise<FactionsListResponse> {
    const { data } = await this.client.get<FactionsListResponse>('/worldbuilding/factions');
    return data;
  }

  /**
   * 获取势力详情
   */
  async getFactionDetail(name: string): Promise<{ success: boolean; message: string; faction: FactionInfo }> {
    const { data } = await this.client.get(`/worldbuilding/factions/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 创建势力
   */
  async createFaction(factionData: FactionCreateRequest): Promise<{ success: boolean; message: string; faction: FactionInfo }> {
    const { data } = await this.client.post('/worldbuilding/factions', factionData);
    return data;
  }

  /**
   * 更新势力
   */
  async updateFaction(name: string, updateData: FactionUpdateRequest): Promise<{ success: boolean; message: string; faction: FactionInfo }> {
    const { data } = await this.client.put(`/worldbuilding/factions/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除势力
   */
  async deleteFaction(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/factions/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取地点列表
   */
  async getLocations(): Promise<LocationsListResponse> {
    const { data } = await this.client.get<LocationsListResponse>('/worldbuilding/locations');
    return data;
  }

  /**
   * 创建地点
   */
  async createLocation(locationData: LocationCreateRequest): Promise<{ success: boolean; message: string; location: LocationInfo }> {
    const { data } = await this.client.post('/worldbuilding/locations', locationData);
    return data;
  }

  /**
   * 更新地点
   */
  async updateLocation(name: string, updateData: LocationUpdateRequest): Promise<{ success: boolean; message: string; location: LocationInfo }> {
    const { data } = await this.client.put(`/worldbuilding/locations/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除地点
   */
  async deleteLocation(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/locations/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取物品列表
   */
  async getArtifacts(): Promise<ArtifactsListResponse> {
    const { data } = await this.client.get<ArtifactsListResponse>('/worldbuilding/artifacts');
    return data;
  }

  /**
   * 创建物品
   */
  async createArtifact(artifactData: ArtifactCreateRequest): Promise<{ success: boolean; message: string; artifact: ArtifactInfo }> {
    const { data } = await this.client.post('/worldbuilding/artifacts', artifactData);
    return data;
  }

  /**
   * 更新物品
   */
  async updateArtifact(name: string, updateData: ArtifactUpdateRequest): Promise<{ success: boolean; message: string; artifact: ArtifactInfo }> {
    const { data } = await this.client.put(`/worldbuilding/artifacts/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除物品
   */
  async deleteArtifact(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/artifacts/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取生物列表
   */
  async getCreatures(): Promise<CreaturesListResponse> {
    const { data } = await this.client.get<CreaturesListResponse>('/worldbuilding/creatures');
    return data;
  }

  /**
   * 创建生物
   */
  async createCreature(creatureData: CreatureCreateRequest): Promise<{ success: boolean; message: string; creature: CreatureInfo }> {
    const { data } = await this.client.post('/worldbuilding/creatures', creatureData);
    return data;
  }

  /**
   * 更新生物
   */
  async updateCreature(name: string, updateData: CreatureUpdateRequest): Promise<{ success: boolean; message: string; creature: CreatureInfo }> {
    const { data } = await this.client.put(`/worldbuilding/creatures/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除生物
   */
  async deleteCreature(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/creatures/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取视觉指南
   */
  async getVisualGuidelines(): Promise<{ success: boolean; message: string; visual_guidelines: VisualGuidelinesInfo }> {
    const { data } = await this.client.get('/worldbuilding/visual-guidelines');
    return data;
  }

  /**
   * 更新视觉指南
   */
  async updateVisualGuidelines(updateData: VisualGuidelinesUpdateRequest): Promise<{ success: boolean; message: string; visual_guidelines: VisualGuidelinesInfo }> {
    const { data } = await this.client.put('/worldbuilding/visual-guidelines', updateData);
    return data;
  }

  /**
   * 添加美学关键词
   */
  async addAestheticKeyword(keyword: string): Promise<{ success: boolean; message: string; aesthetic_keywords: string[] }> {
    const { data } = await this.client.post('/worldbuilding/visual-guidelines/keywords', null, {
      params: { keyword }
    });
    return data;
  }

  /**
   * 删除美学关键词
   */
  async removeAestheticKeyword(keyword: string): Promise<{ success: boolean; message: string; aesthetic_keywords: string[] }> {
    const { data } = await this.client.delete(`/worldbuilding/visual-guidelines/keywords/${encodeURIComponent(keyword)}`);
    return data;
  }

  /**
   * 获取语言术语
   */
  async getLanguageTerms(): Promise<{ success: boolean; message: string; language_and_terms: { honorifics: HonorificInfo[]; special_terms: TermInfo[]; speech_style: string } }> {
    const { data } = await this.client.get('/worldbuilding/language-terms');
    return data;
  }

  /**
   * 获取称谓列表
   */
  async getHonorifics(): Promise<{ success: boolean; message: string; honorifics: HonorificInfo[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/language-terms/honorifics');
    return data;
  }

  /**
   * 创建称谓
   */
  async createHonorific(honorificData: HonorificCreateRequest): Promise<{ success: boolean; message: string; honorific: HonorificInfo }> {
    const { data } = await this.client.post('/worldbuilding/language-terms/honorifics', honorificData);
    return data;
  }

  /**
   * 更新称谓
   */
  async updateHonorific(term: string, updateData: HonorificUpdateRequest): Promise<{ success: boolean; message: string; honorific: HonorificInfo }> {
    const { data } = await this.client.put(`/worldbuilding/language-terms/honorifics/${encodeURIComponent(term)}`, updateData);
    return data;
  }

  /**
   * 删除称谓
   */
  async deleteHonorific(term: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/language-terms/honorifics/${encodeURIComponent(term)}`);
    return data;
  }

  /**
   * 获取专有名词列表
   */
  async getTerms(): Promise<{ success: boolean; message: string; terms: TermInfo[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/language-terms/terms');
    return data;
  }

  /**
   * 创建专有名词
   */
  async createTerm(termData: TermCreateRequest): Promise<{ success: boolean; message: string; term: TermInfo }> {
    const { data } = await this.client.post('/worldbuilding/language-terms/terms', termData);
    return data;
  }

  /**
   * 更新专有名词
   */
  async updateTerm(term: string, updateData: TermUpdateRequest): Promise<{ success: boolean; message: string; term: TermInfo }> {
    const { data } = await this.client.put(`/worldbuilding/language-terms/terms/${encodeURIComponent(term)}`, updateData);
    return data;
  }

  /**
   * 删除专有名词
   */
  async deleteTerm(term: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/language-terms/terms/${encodeURIComponent(term)}`);
    return data;
  }

  /**
   * 更新语言风格
   */
  async updateSpeechStyle(speechStyle: string): Promise<{ success: boolean; message: string; speech_style: string }> {
    const { data } = await this.client.put('/worldbuilding/language-terms/speech-style', { speech_style: speechStyle });
    return data;
  }

  /**
   * 获取社会阶层列表
   */
  async getSocialClasses(): Promise<{ success: boolean; message: string; classes: SocialClass[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/society/classes');
    return data;
  }

  /**
   * 创建社会阶层
   */
  async createSocialClass(classData: SocialClassCreateRequest): Promise<{ success: boolean; message: string; social_class: SocialClass }> {
    const { data } = await this.client.post('/worldbuilding/society/classes', classData);
    return data;
  }

  /**
   * 更新社会阶层
   */
  async updateSocialClass(name: string, updateData: SocialClassUpdateRequest): Promise<{ success: boolean; message: string; social_class: SocialClass }> {
    const { data } = await this.client.put(`/worldbuilding/society/classes/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除社会阶层
   */
  async deleteSocialClass(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/society/classes/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 获取文化习俗列表
   */
  async getCulturalPractices(): Promise<{ success: boolean; message: string; practices: CulturalPractice[]; total_count: number }> {
    const { data } = await this.client.get('/worldbuilding/society/practices');
    return data;
  }

  /**
   * 创建文化习俗
   */
  async createCulturalPractice(practiceData: CulturalPracticeCreateRequest): Promise<{ success: boolean; message: string; cultural_practice: CulturalPractice }> {
    const { data } = await this.client.post('/worldbuilding/society/practices', practiceData);
    return data;
  }

  /**
   * 更新文化习俗
   */
  async updateCulturalPractice(name: string, updateData: CulturalPracticeUpdateRequest): Promise<{ success: boolean; message: string; cultural_practice: CulturalPractice }> {
    const { data } = await this.client.put(`/worldbuilding/society/practices/${encodeURIComponent(name)}`, updateData);
    return data;
  }

  /**
   * 删除文化习俗
   */
  async deleteCulturalPractice(name: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete(`/worldbuilding/society/practices/${encodeURIComponent(name)}`);
    return data;
  }

  /**
   * 更新社会体系基本信息
   */
  async updateSociety(politicalStructure: string): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.put('/worldbuilding/society', { political_structure: politicalStructure });
    return data;
  }

  /**
   * 获取地理设定
   */
  async getGeography(): Promise<{ success: boolean; message: string; geography: { world_scope: string; main_regions: any[]; special_locations: string[] } }> {
    const { data } = await this.client.get('/worldbuilding/geography');
    return data;
  }

  /**
   * 获取社会体系
   */
  async getSociety(): Promise<{ success: boolean; message: string; society: { political_structure: string; social_classes: SocialClass[]; economy: any; cultural_practices: CulturalPractice[] } }> {
    const { data } = await this.client.get('/worldbuilding/society');
    return data;
  }

  // ========== 任务管理 ==========

  /**
   * 获取任务状态
   */
  async getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
    const { data } = await this.client.get<TaskStatusResponse>(`/tasks/${taskId}`);
    return data;
  }

  /**
   * 获取任务列表
   */
  async getTasksList(params?: {
    project_path?: string;
    status?: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
    limit?: number;
  }): Promise<TaskListResponse> {
    const { data } = await this.client.get<TaskListResponse>('/tasks', { params });
    return data;
  }

  /**
   * 获取指定类型的运行中任务
   */
  async getRunningTask(taskType: string): Promise<TaskStatusResponse> {
    const { data } = await this.client.get<TaskStatusResponse>(`/tasks/running/${taskType}`);
    return data;
  }

  /**
   * 取消任务
   */
  async cancelTask(taskId: string) {
    const { data } = await this.client.post(`/tasks/${taskId}/cancel`);
    return data;
  }

  /**
   * 订阅任务进度（SSE）
   */
  subscribeTaskProgress(taskId: string, callbacks: {
    onProgress: (data: { progress: number; current_step: string; status?: string }) => void;
    onComplete: (data: any) => void;
    onError: (error: string) => void;
  }): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
    
    // 任务结束标志，用于区分正常关闭和异常错误
    let isTaskFinished = false;

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress(data);
      } catch {}
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress(data);
      } catch {}
    });

    eventSource.addEventListener('completed', (e) => {
      isTaskFinished = true;
      eventSource.close(); // 关闭连接，防止自动重连
      try {
        const data = JSON.parse(e.data);
        callbacks.onComplete(data);
      } catch {
        callbacks.onComplete({});
      }
    });
    
    eventSource.addEventListener('cancelled', () => {
      isTaskFinished = true;
      eventSource.close(); // 关闭连接，防止自动重连
      // 取消被视为一种完成状态，不是错误
      callbacks.onComplete({ cancelled: true });
    });

    eventSource.addEventListener('error', (e: any) => {
      // 如果任务已完成/取消，忽略后续的连接关闭错误
      if (isTaskFinished) {
        return;
      }
      
      if (e.data) {
        isTaskFinished = true;
        eventSource.close(); // 关闭连接，防止自动重连
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '任务失败');
        } catch {
          callbacks.onError('任务失败');
        }
      }
      // 注意：不再对空 data 报告"连接错误"，因为可能是正常的流结束
    });

    eventSource.onerror = () => {
      // 连接错误时不立即报错，可能是正常关闭
      // 只有在任务未完成且连接意外断开时才应该报错
      // 但由于 EventSource 会自动重连，这里暂不处理
    };

    return eventSource;
  }

  // ========== 叙事结构管理 ==========

  /**
   * 获取叙事分析状态
   */
  async getNarrativeStatus(): Promise<NarrativeStatusResponse> {
    const { data } = await this.client.get<NarrativeStatusResponse>('/narrative/status');
    return data;
  }

  /**
   * 获取完整叙事结构
   */
  async getNarrativeStructure(): Promise<NarrativeStructureResponse> {
    const { data } = await this.client.get<NarrativeStructureResponse>('/narrative');
    return data;
  }

  /**
   * 获取叙事摘要
   */
  async getNarrativeSummary(): Promise<NarrativeSummaryResponse> {
    const { data } = await this.client.get<NarrativeSummaryResponse>('/narrative/summary');
    return data;
  }

  /**
   * 获取幕结构列表
   */
  async getNarrativeActs(): Promise<NarrativeActsListResponse> {
    const { data } = await this.client.get<NarrativeActsListResponse>('/narrative/acts');
    return data;
  }

  /**
   * 获取故事线
   */
  async getNarrativeStorylines(): Promise<NarrativeStorylinesResponse> {
    const { data } = await this.client.get<NarrativeStorylinesResponse>('/narrative/storylines');
    return data;
  }

  /**
   * 获取情节节点
   */
  async getNarrativePlotPoints(): Promise<NarrativePlotPointsListResponse> {
    const { data } = await this.client.get<NarrativePlotPointsListResponse>('/narrative/plot-points');
    return data;
  }

  /**
   * 获取人物弧光
   */
  async getNarrativeCharacterArcs(): Promise<NarrativeCharacterArcsListResponse> {
    const { data } = await this.client.get<NarrativeCharacterArcsListResponse>('/narrative/character-arcs');
    return data;
  }

  /**
   * 获取时间线
   */
  async getNarrativeTimeline(): Promise<NarrativeTimelineResponse> {
    const { data } = await this.client.get<NarrativeTimelineResponse>('/narrative/timeline');
    return data;
  }

  /**
   * 获取冲突列表
   */
  async getNarrativeConflicts(): Promise<NarrativeConflictsListResponse> {
    const { data } = await this.client.get<NarrativeConflictsListResponse>('/narrative/conflicts');
    return data;
  }

  /**
   * 获取章节分析列表
   */
  async getNarrativeChapterAnalyses(): Promise<NarrativeChapterAnalysesResponse> {
    const { data } = await this.client.get<NarrativeChapterAnalysesResponse>('/narrative/chapter-analyses');
    return data;
  }

  /**
   * 获取分组分析列表
   */
  async getNarrativeGroupAnalyses(): Promise<NarrativeGroupAnalysesResponse> {
    const { data } = await this.client.get<NarrativeGroupAnalysesResponse>('/narrative/group-analyses');
    return data;
  }

  /**
   * 运行叙事分析（异步任务）
   */
  async runNarrativeExtraction(): Promise<NarrativeRunResponse> {
    const { data } = await this.client.post<NarrativeRunResponse>('/narrative/run', null, {
      timeout: 600000,
    });
    return data;
  }

  // ========== 剧情改编管理 ==========

  /**
   * 获取剧本摘要
   */
  async getScreenplaySummary(): Promise<ScreenplaySummaryResponse> {
    const { data } = await this.client.get<ScreenplaySummaryResponse>('/screenplay/summary');
    return data;
  }

  /**
   * 获取剧本状态（检查是否已有剧本数据）
   */
  async getScreenplayStatus(): Promise<ScreenplaySummaryResponse> {
    const { data } = await this.client.get<ScreenplaySummaryResponse>('/screenplay/summary');
    return data;
  }

  /**
   * 获取集数列表
   */
  async getScreenplayEpisodes(): Promise<ScreenplayEpisodesListResponse> {
    const { data } = await this.client.get<ScreenplayEpisodesListResponse>('/screenplay/episodes');
    return data;
  }

  /**
   * 获取单集详情
   */
  async getScreenplayEpisodeDetail(episodeNumber: number): Promise<ScreenplayEpisodeDetailResponse> {
    const { data } = await this.client.get<ScreenplayEpisodeDetailResponse>(`/screenplay/episodes/${episodeNumber}`);
    return data;
  }

  /**
   * 获取场景列表
   */
  async getScreenplayScenes(params?: {
    episode_number?: number;
    importance?: string;
    character?: string;
    location?: string;
    limit?: number;
    offset?: number;
  }): Promise<ScreenplayScenesListResponse> {
    const { data } = await this.client.get<ScreenplayScenesListResponse>('/screenplay/scenes', { params });
    return data;
  }

  /**
   * 获取剧本角色统计
   */
  async getScreenplayCharacters(): Promise<ScreenplayCharactersStatsResponse> {
    const { data } = await this.client.get<ScreenplayCharactersStatsResponse>('/screenplay/characters');
    return data;
  }

  /**
   * 获取剧本地点统计
   */
  async getScreenplayLocations(): Promise<ScreenplayLocationsStatsResponse> {
    const { data } = await this.client.get<ScreenplayLocationsStatsResponse>('/screenplay/locations');
    return data;
  }

  /**
   * 运行剧本生成（异步任务）
   */
  async runScreenplayGeneration(config?: ScreenplayGenerateRequest): Promise<ScreenplayRunResponse> {
    const { data } = await this.client.post<ScreenplayRunResponse>('/screenplay/run', config || {});
    return data;
  }

  /**
   * 删除剧本数据
   */
  async deleteScreenplay(): Promise<{ success: boolean; message: string }> {
    const { data } = await this.client.delete('/screenplay');
    return data;
  }

  // ========== 分镜管理 ==========

  /**
   * 获取分镜汇总
   */
  async getStoryboardSummary(): Promise<StoryboardSummaryResponse> {
    const { data } = await this.client.get<StoryboardSummaryResponse>('/storyboard/summary');
    return data;
  }

  /**
   * 获取分镜状态（检查是否有分镜数据）
   */
  async getStoryboardStatus(): Promise<StoryboardStatusResponse> {
    try {
      const summaryData = await this.getStoryboardSummary();
      if (summaryData.success && summaryData.data) {
        return {
          exists: true,
          total_episodes: summaryData.data.total_episodes,
          total_scenes: summaryData.data.total_scenes,
          total_frames: summaryData.data.total_frames,
          total_duration: summaryData.data.total_duration,
        };
      }
      return { exists: false };
    } catch {
      return { exists: false };
    }
  }

  /**
   * 获取所有集列表
   */
  async getStoryboardEpisodes(): Promise<StoryboardEpisodesListResponse> {
    const { data } = await this.client.get<StoryboardEpisodesListResponse>('/storyboard/episodes');
    return data;
  }

  /**
   * 获取指定集详情
   */
  async getStoryboardEpisode(episodeNumber: number): Promise<StoryboardEpisodeDetailResponse> {
    const { data } = await this.client.get<StoryboardEpisodeDetailResponse>(`/storyboard/episodes/${episodeNumber}`);
    return data;
  }

  /**
   * 获取场景列表
   */
  async getStoryboardScenes(episodeNumber: number): Promise<StoryboardScenesListResponse> {
    const { data } = await this.client.get<StoryboardScenesListResponse>(`/storyboard/episodes/${episodeNumber}/scenes`);
    return data;
  }

  /**
   * 获取场景详情
   */
  async getStoryboardScene(episodeNumber: number, sceneNumber: number): Promise<StoryboardSceneDetailResponse> {
    const { data } = await this.client.get<StoryboardSceneDetailResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}`
    );
    return data;
  }

  /**
   * 获取帧列表
   */
  async getStoryboardFrames(episodeNumber: number, sceneNumber: number): Promise<FramesListResponse> {
    const { data } = await this.client.get<FramesListResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames`
    );
    return data;
  }

  /**
   * 获取帧详情
   */
  async getStoryboardFrame(episodeNumber: number, sceneNumber: number, frameNumber: number): Promise<FrameDetailResponse> {
    const { data } = await this.client.get<FrameDetailResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/${frameNumber}`
    );
    return data;
  }

  /**
   * 更新帧
   */
  async updateStoryboardFrame(
    episodeNumber: number,
    sceneNumber: number,
    frameNumber: number,
    updateData: FrameUpdateRequest
  ): Promise<FrameOperationResponse> {
    const { data } = await this.client.put<FrameOperationResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/${frameNumber}`,
      updateData
    );
    return data;
  }

  /**
   * 删除帧
   */
  async deleteStoryboardFrame(
    episodeNumber: number,
    sceneNumber: number,
    frameNumber: number
  ): Promise<FrameOperationResponse> {
    const { data } = await this.client.delete<FrameOperationResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/${frameNumber}`
    );
    return data;
  }

  /**
   * 添加帧
   */
  async createStoryboardFrame(
    episodeNumber: number,
    sceneNumber: number,
    frameData: FrameCreateRequest,
    position?: number
  ): Promise<FrameOperationResponse> {
    const { data } = await this.client.post<FrameOperationResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames`,
      frameData,
      { params: position !== undefined ? { position } : undefined }
    );
    return data;
  }

  /**
   * 复制帧
   */
  async copyStoryboardFrame(
    episodeNumber: number,
    sceneNumber: number,
    frameNumber: number,
    targetPosition?: number
  ): Promise<FrameOperationResponse> {
    const { data } = await this.client.post<FrameOperationResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/${frameNumber}/copy`,
      null,
      { params: targetPosition !== undefined ? { target_position: targetPosition } : undefined }
    );
    return data;
  }

  /**
   * 重排序帧
   */
  async reorderStoryboardFrames(
    episodeNumber: number,
    sceneNumber: number,
    frameOrder: number[]
  ): Promise<StoryboardResponse> {
    const { data } = await this.client.post<StoryboardResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/reorder`,
      { frame_order: frameOrder } as FrameReorderRequest
    );
    return data;
  }

  /**
   * 拆分帧
   */
  async splitStoryboardFrame(
    episodeNumber: number,
    sceneNumber: number,
    frameNumber: number,
    splitAtDuration?: number
  ): Promise<FrameSplitResponse> {
    const { data } = await this.client.post<FrameSplitResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/${frameNumber}/split`,
      { split_at_duration: splitAtDuration } as FrameSplitRequest
    );
    return data;
  }

  /**
   * 合并帧
   */
  async mergeStoryboardFrames(
    episodeNumber: number,
    sceneNumber: number,
    frameNumbers: number[]
  ): Promise<FrameMergeResponse> {
    const { data } = await this.client.post<FrameMergeResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/merge`,
      { frame_numbers: frameNumbers } as FrameMergeRequest
    );
    return data;
  }

  /**
   * 更新场景元数据
   */
  async updateStoryboardSceneMetadata(
    episodeNumber: number,
    sceneNumber: number,
    updateData: SceneMetadataUpdateRequest
  ): Promise<StoryboardResponse> {
    const { data } = await this.client.put<StoryboardResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/metadata`,
      updateData
    );
    return data;
  }

  /**
   * 批量更新帧
   */
  async batchUpdateStoryboardFrames(
    episodeNumber: number,
    sceneNumber: number,
    updates: BatchFrameUpdateRequest
  ): Promise<StoryboardResponse> {
    const { data } = await this.client.post<StoryboardResponse>(
      `/storyboard/episodes/${episodeNumber}/scenes/${sceneNumber}/frames/batch-update`,
      updates
    );
    return data;
  }

  /**
   * 运行分镜生成（异步任务）
   */
  async runStoryboardGeneration(): Promise<StoryboardRunResponse> {
    const { data } = await this.client.post<StoryboardRunResponse>('/storyboard/run');
    return data;
  }

  /**
   * 验证分镜数据
   */
  async validateStoryboard(): Promise<StoryboardResponse> {
    const { data } = await this.client.post<StoryboardResponse>('/storyboard/validate');
    return data;
  }

  // ========== 风格锚点管理 ==========

  /**
   * 获取风格锚点状态
   */
  async getStyleAnchorStatus(): Promise<StyleAnchorStatusResponse> {
    const { data } = await this.client.get<StyleAnchorStatusResponse>('/style-anchor/status');
    return data;
  }

  /**
   * 获取风格锚点
   */
  async getStyleAnchor(): Promise<StyleAnchorResponse> {
    const { data } = await this.client.get<StyleAnchorResponse>('/style-anchor');
    return data;
  }

  /**
   * 检查风格锚点依赖项
   */
  async getStyleAnchorDependencies(): Promise<StyleAnchorDependenciesResponse> {
    const { data } = await this.client.get<StyleAnchorDependenciesResponse>('/style-anchor/dependencies');
    return data;
  }

  /**
   * 运行风格提取（异步任务）- 使用世界观模式
   */
  async runStyleAnchorExtraction(mode: string = 'worldbuilding'): Promise<StyleAnchorRunResponse> {
    const { data } = await this.client.post<StyleAnchorRunResponse>('/style-anchor/run', null, {
      params: { mode },
    });
    return data;
  }

  /**
   * 更新锚点句
   */
  async updateStyleAnchorLine(anchorLine: string): Promise<StyleAnchorResponse> {
    const { data } = await this.client.put<StyleAnchorResponse>('/style-anchor/anchor-line', {
      anchor_line: anchorLine,
    });
    return data;
  }

  /**
   * 批量更新维度
   */
  async updateStyleAnchorDimensions(dimensions: StyleAnchorDimensionsBatchUpdateRequest): Promise<StyleAnchorDimensionsBatchUpdateResponse> {
    const { data } = await this.client.put<StyleAnchorDimensionsBatchUpdateResponse>('/style-anchor/dimensions', dimensions);
    return data;
  }

  /**
   * 验证风格锚点
   */
  async validateStyleAnchor(): Promise<StyleAnchorValidateResponse> {
    const { data } = await this.client.post<StyleAnchorValidateResponse>('/style-anchor/validate');
    return data;
  }

  /**
   * 修正风格锚点
   */
  async fixStyleAnchor(): Promise<StyleAnchorResponse> {
    const { data } = await this.client.post<StyleAnchorResponse>('/style-anchor/fix');
    return data;
  }

  /**
   * 重新生成锚点句
   */
  async regenerateStyleAnchorLine(): Promise<StyleAnchorResponse> {
    const { data } = await this.client.post<StyleAnchorResponse>('/style-anchor/regenerate');
    return data;
  }

  /**
   * 删除风格锚点
   */
  async deleteStyleAnchor(): Promise<StyleAnchorDeleteResponse> {
    const { data } = await this.client.delete<StyleAnchorDeleteResponse>('/style-anchor');
    return data;
  }

  // ========== 角色视觉管理 ==========

  /**
   * 获取角色视觉生成状态
   */
  async getCharacterVisualStatus(): Promise<CharacterVisualStatusResponse> {
    const { data } = await this.client.get<CharacterVisualStatusResponse>('/character-visual/status');
    return data;
  }

  /**
   * 获取角色视觉列表
   */
  async getCharacterVisualList(): Promise<CharacterVisualListResponse> {
    const { data } = await this.client.get<CharacterVisualListResponse>('/character-visual');
    return data;
  }

  /**
   * 获取角色视觉详情
   */
  async getCharacterVisualDetail(characterName: string): Promise<CharacterVisualDetailResponse> {
    const { data } = await this.client.get<CharacterVisualDetailResponse>(
      `/character-visual/${encodeURIComponent(characterName)}`
    );
    return data;
  }

  /**
   * 更新角色提示词
   */
  async updateCharacterVisualPrompts(
    characterName: string,
    prompts: CharacterVisualPromptsUpdateRequest
  ): Promise<CharacterVisualUpdateResponse> {
    const { data } = await this.client.put<CharacterVisualUpdateResponse>(
      `/character-visual/${encodeURIComponent(characterName)}/prompts`,
      prompts
    );
    return data;
  }

  /**
   * 删除角色视觉数据
   */
  async deleteCharacterVisual(characterName: string): Promise<CharacterVisualDeleteResponse> {
    const { data } = await this.client.delete<CharacterVisualDeleteResponse>(
      `/character-visual/${encodeURIComponent(characterName)}`
    );
    return data;
  }

  /**
   * 重新生成角色图像
   */
  async regenerateCharacterVisual(
    characterName: string,
    request?: CharacterVisualRegenerateRequest
  ): Promise<CharacterVisualRegenerateResponse> {
    const { data } = await this.client.post<CharacterVisualRegenerateResponse>(
      `/character-visual/${encodeURIComponent(characterName)}/regenerate`,
      request || {},
      { timeout: 300000 } // 5分钟超时，生成图像需要时间
    );
    return data;
  }

  /**
   * 获取角色图像URL（用于直接显示）
   */
  getCharacterVisualImageUrl(characterName: string, imageType: ImageType): string {
    return `${API_BASE}/api/character-visual/${encodeURIComponent(characterName)}/image/${imageType}`;
  }

  /**
   * 获取角色图像路径
   */
  async getCharacterVisualImagePath(
    characterName: string,
    imageType: ImageType
  ): Promise<CharacterVisualImagePathResponse> {
    const { data } = await this.client.get<CharacterVisualImagePathResponse>(
      `/character-visual/${encodeURIComponent(characterName)}/image-path/${imageType}`
    );
    return data;
  }

  /**
   * 导出视觉数据
   */
  async exportCharacterVisuals(request?: CharacterVisualExportRequest): Promise<CharacterVisualExportResponse> {
    const { data } = await this.client.post<CharacterVisualExportResponse>(
      '/character-visual/export',
      request || {}
    );
    return data;
  }

  /**
   * 异步运行角色视觉生成（返回任务ID）
   */
  async runCharacterVisualGeneration(generateImages: boolean = true): Promise<CharacterVisualTaskResponse> {
    const { data } = await this.client.post<CharacterVisualTaskResponse>(
      '/character-visual/run',
      null,
      { params: { generate_images: generateImages } }
    );
    return data;
  }

  /**
   * 同步运行角色视觉生成（阻塞式）
   */
  async runCharacterVisualGenerationSync(generateImages: boolean = true): Promise<CharacterVisualRunResponse> {
    const { data } = await this.client.post<CharacterVisualRunResponse>(
      '/character-visual/run-sync',
      null,
      {
        params: { generate_images: generateImages },
        timeout: 600000, // 10分钟超时
      }
    );
    return data;
  }

  // ========== 小说分析 ==========

  /**
   * 提交小说分析任务
   */
  async runNovelAnalysis(request: NovelAnalyzeRequest): Promise<NovelAnalyzeResponse> {
    const { data } = await this.client.post<NovelAnalyzeResponse>('/novel-analyzer/run', request);
    return data;
  }

  /**
   * 获取分析结果
   */
  async getNovelAnalysisResult(taskId: string): Promise<NovelAnalysisResultResponse> {
    const { data } = await this.client.get<NovelAnalysisResultResponse>(`/novel-analyzer/${taskId}/result`);
    return data;
  }

  /**
   * 获取分析任务状态
   */
  async getNovelAnalysisStatus(taskId: string): Promise<NovelAnalysisStatusResponse> {
    const { data } = await this.client.get<NovelAnalysisStatusResponse>(`/novel-analyzer/${taskId}/status`);
    return data;
  }

  /**
   * 订阅小说分析进度（SSE）
   * 
   * 使用通用的任务进度订阅接口，并处理额外的日志事件
   */
  subscribeNovelAnalysisProgress(
    taskId: string,
    callbacks: {
      onProgress: (event: { progress: number; current_step: string; phase?: string }) => void;
      onLog: (message: string, level?: string) => void;
      onComplete: (result: NovelAnalysisResult) => void;
      onError: (error: string) => void;
    }
  ): EventSource {
    const eventSource = new EventSource(`${API_BASE}/api/tasks/${taskId}/stream`);
    
    let isTaskFinished = false;

    eventSource.addEventListener('status', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
        });
      } catch {}
    });

    eventSource.addEventListener('progress', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onProgress({
          progress: data.progress,
          current_step: data.current_step,
          phase: data.phase,
        });
      } catch {}
    });

    eventSource.addEventListener('log', (e) => {
      try {
        const data = JSON.parse(e.data);
        callbacks.onLog(data.message, data.level);
      } catch {}
    });

    eventSource.addEventListener('completed', (e) => {
      isTaskFinished = true;
      eventSource.close();
      try {
        const data = JSON.parse(e.data);
        callbacks.onComplete(data.result || {});
      } catch {
        callbacks.onComplete({} as NovelAnalysisResult);
      }
    });

    eventSource.addEventListener('cancelled', () => {
      isTaskFinished = true;
      eventSource.close();
      callbacks.onError('任务已取消');
    });

    eventSource.addEventListener('error', (e: any) => {
      if (isTaskFinished) return;
      
      if (e.data) {
        isTaskFinished = true;
        eventSource.close();
        try {
          const data = JSON.parse(e.data);
          callbacks.onError(data.error || '分析失败');
        } catch {
          callbacks.onError('分析失败');
        }
      }
    });

    return eventSource;
  }

  // ========== 检查点/执行记录管理 ==========

  /**
   * 列出执行记录
   */
  async getCheckpointsList(includeCompleted: boolean = false, checkpointDir?: string): Promise<CheckpointsListResponse> {
    const { data } = await this.client.get<CheckpointsListResponse>('/novel-analyzer/checkpoints/list', {
      params: {
        include_completed: includeCompleted,
        checkpoint_dir: checkpointDir,
      },
    });
    return data;
  }

  /**
   * 获取执行记录详情
   */
  async getCheckpointDetail(executionId: string): Promise<CheckpointDetailResponse> {
    const { data } = await this.client.get<CheckpointDetailResponse>(`/novel-analyzer/checkpoints/${executionId}`);
    return data;
  }

  /**
   * 恢复中断执行
   */
  async resumeCheckpoint(request: CheckpointResumeRequest): Promise<CheckpointResumeResponse> {
    const { data } = await this.client.post<CheckpointResumeResponse>('/novel-analyzer/checkpoints/resume', request);
    return data;
  }

  /**
   * 删除执行记录
   */
  async deleteCheckpoint(executionId: string): Promise<CheckpointDeleteResponse> {
    const { data } = await this.client.delete<CheckpointDeleteResponse>(`/novel-analyzer/checkpoints/${executionId}`);
    return data;
  }

  /**
   * 清理旧记录
   */
  async cleanupCheckpoints(request: CheckpointCleanupRequest): Promise<CheckpointCleanupResponse> {
    const { data } = await this.client.post<CheckpointCleanupResponse>('/novel-analyzer/checkpoints/cleanup', request);
    return data;
  }
}

export const api = new ApiService();

