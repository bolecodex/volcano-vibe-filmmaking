"""
小说分析结果导入服务

负责将 novel_analyzer 的推理结果导入到 SQLite 数据库
基于 docs/novel_analysis_sqlite_design.md 设计文档实现
"""
import json
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.models.analysis_db import (
    NovelAnalysis, Synopsis, SynopsisMainCharacter,
    ArtStyle, StyleKeyword, Highlight, HighlightKeyElement,
    Character, Scene, StoryboardScene, StoryboardShot,
    ShotCharacter, ShotDialogue, ImportLog, ShotImageHistory, get_database
)


class AnalysisImportError(Exception):
    """导入错误异常"""
    pass


class DuplicateImportError(AnalysisImportError):
    """重复导入异常"""
    pass


class AnalysisImportService:
    """
    分析结果导入服务
    
    将 novel_analyzer 的 full_result.json 导入到数据库
    """
    
    def __init__(self, db=None):
        """
        初始化导入服务
        
        Args:
            db: 数据库实例，默认使用全局实例
        """
        self.db = db or get_database()
    
    def check_duplicate(self, session: Session, analysis_id: str) -> bool:
        """
        检查是否重复导入
        
        Args:
            session: 数据库会话
            analysis_id: 分析任务ID
            
        Returns:
            True 表示已存在（重复），False 表示不存在
        """
        existing = session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == analysis_id
        ).first()
        return existing is not None
    
    def check_content_hash(self, session: Session, content_hash: str) -> Optional[str]:
        """
        检查内容哈希是否已存在
        
        Args:
            session: 数据库会话
            content_hash: 内容哈希值
            
        Returns:
            如果存在，返回已存在的 analysis_id，否则返回 None
        """
        existing = session.query(NovelAnalysis).filter(
            NovelAnalysis.content_hash == content_hash
        ).first()
        return existing.analysis_id if existing else None
    
    def compute_content_hash(self, content: str) -> str:
        """计算内容哈希值"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()[:32]
    
    def _normalize_phases(self, raw_phases: Dict[str, Any]) -> Dict[str, Any]:
        """
        规范化 phases 数据结构
        
        支持两种格式:
        1. full_result.json 格式: {phase1_highlight: {...}, phase1_style: {...}, phase2_entity: {...}}
        2. checkpoint 格式: {phase1: {phase1_highlight: {...}}, phase2: {phase2_entity: {...}}}
        
        统一转换为格式1
        """
        # 检查是否是 checkpoint 格式（包含 phase1, phase2 等顶级 key）
        if 'phase1' in raw_phases or 'phase2' in raw_phases or 'phase4' in raw_phases:
            # 是 checkpoint 格式，需要展平
            normalized = {}
            for phase_key, phase_data in raw_phases.items():
                if isinstance(phase_data, dict):
                    # 展平嵌套结构
                    for sub_key, sub_data in phase_data.items():
                        normalized[sub_key] = sub_data
            return normalized
        else:
            # 已经是 full_result 格式
            return raw_phases
    
    def import_from_json(
        self,
        analysis_id: str,
        result_json: Dict[str, Any],
        novel_content: Optional[str] = None,
        source_file: Optional[str] = None,
        source_json_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        从 JSON 结果导入到数据库
        
        Args:
            analysis_id: 分析任务唯一ID (UUID)
            result_json: full_result.json 的内容
            novel_content: 小说原文内容（可选）
            source_file: 源文件路径（可选）
            source_json_path: 源 JSON 文件路径（可选）
            
        Returns:
            导入结果信息
            
        Raises:
            DuplicateImportError: 如果该分析ID已导入
            AnalysisImportError: 其他导入错误
        """
        session = self.db.get_session()
        
        try:
            # 1. 检查重复导入
            if self.check_duplicate(session, analysis_id):
                raise DuplicateImportError(f"分析ID '{analysis_id}' 已存在，禁止重复导入")
            
            # 2. 计算内容哈希（如果提供了内容）
            content_hash = None
            if novel_content:
                content_hash = self.compute_content_hash(novel_content)
                existing_id = self.check_content_hash(session, content_hash)
                if existing_id:
                    raise DuplicateImportError(
                        f"相同内容已被分析过，已存在的分析ID: {existing_id}"
                    )
            
            # 3. 解析数据
            data = result_json.get('data', result_json)
            raw_phases = data.get('phases', {})
            parsed_results = data.get('parsed_results', {})
            
            # 规范化 phases 结构
            # 支持两种格式:
            # 1. full_result.json 格式: phases.phase1_highlight, phases.phase2_entity...
            # 2. checkpoint 格式: phases.phase1.phase1_highlight, phases.phase2.phase2_entity...
            phases = self._normalize_phases(raw_phases)
            
            # 4. 开始事务导入
            # 创建主记录
            analysis = NovelAnalysis(
                analysis_id=analysis_id,
                content_hash=content_hash,
                source_file=source_file or data.get('source_file'),
                novel_content=novel_content,
                content_length=data.get('content_length', 0),
                import_status='importing'
            )
            session.add(analysis)
            session.flush()  # 获取 ID
            
            # 导入各阶段数据
            character_count = 0
            scene_count = 0
            shot_count = 0
            
            # Phase 1: 概要和亮点
            phase1_highlight = phases.get('phase1_highlight', {})
            if phase1_highlight.get('success'):
                p1_analysis = phase1_highlight.get('analysis', {})
                synopsis_data = p1_analysis.get('synopsis', {})
                if synopsis_data:
                    self._import_synopsis(session, analysis.id, synopsis_data)
                
                highlights_data = p1_analysis.get('highlights', [])
                for h in highlights_data:
                    self._import_highlight(session, analysis.id, h)
            
            # Phase 1: 美术风格
            phase1_style = phases.get('phase1_style', {})
            if phase1_style.get('success'):
                style_result = phase1_style.get('result', {})
                if style_result:
                    self._import_art_style(session, analysis.id, style_result)
            
            # Phase 2: 角色和场景
            phase2_entity = phases.get('phase2_entity', {})
            if phase2_entity.get('success'):
                characters = phase2_entity.get('characters', [])
                for char in characters:
                    self._import_character(session, analysis.id, char)
                    character_count += 1
                
                scenes = phase2_entity.get('scenes', [])
                for scene in scenes:
                    self._import_scene(session, analysis.id, scene)
                    scene_count += 1
            
            # Phase 4: 分镜
            phase4_storyboard = phases.get('phase4_storyboard', {})
            if phase4_storyboard.get('success'):
                storyboard_data = phase4_storyboard.get('storyboard', {})
                inner_storyboard = storyboard_data.get('storyboard', storyboard_data)
                scenes_list = inner_storyboard.get('scenes', [])
                
                for scene_data in scenes_list:
                    shot_count += self._import_storyboard_scene(session, analysis.id, scene_data)
            
            # 更新导入状态
            analysis.import_status = 'imported'
            
            # 记录导入日志
            import_log = ImportLog(
                analysis_id=analysis.id,
                source_json_path=source_json_path,
                import_result='success',
                phase_data=json.dumps(phases, ensure_ascii=False) if phases else None
            )
            session.add(import_log)
            
            # 提交事务
            session.commit()
            
            return {
                'success': True,
                'analysis_db_id': analysis.id,
                'analysis_id': analysis_id,
                'character_count': character_count,
                'scene_count': scene_count,
                'shot_count': shot_count
            }
            
        except DuplicateImportError:
            session.rollback()
            raise
        except Exception as e:
            session.rollback()
            # 记录失败日志
            try:
                error_log = ImportLog(
                    analysis_id=0,  # 可能还没创建
                    source_json_path=source_json_path,
                    import_result='failed',
                    error_message=str(e)
                )
                # 由于事务已回滚，这里需要新会话
            except:
                pass
            raise AnalysisImportError(f"导入失败: {str(e)}")
        finally:
            session.close()
    
    def _import_synopsis(self, session: Session, analysis_db_id: int, data: Dict[str, Any]):
        """导入概要信息"""
        synopsis = Synopsis(
            analysis_id=analysis_db_id,
            title=data.get('title'),
            genre=data.get('genre'),
            summary=data.get('summary'),
            core_conflict=data.get('core_conflict'),
            setting=data.get('setting'),
            tone=data.get('tone'),
            target_audience=data.get('target_audience')
        )
        session.add(synopsis)
        session.flush()
        
        # 导入主要角色
        main_chars = data.get('main_characters', [])
        for char_name in main_chars:
            mc = SynopsisMainCharacter(
                synopsis_id=synopsis.id,
                character_name=char_name
            )
            session.add(mc)
    
    def _import_art_style(self, session: Session, analysis_db_id: int, data: Dict[str, Any]):
        """导入美术风格"""
        art_style = ArtStyle(
            analysis_id=analysis_db_id,
            matched_style_id=data.get('matched_style_id'),
            matched_style_name=data.get('matched_style_name'),
            matched_style_desc=data.get('matched_style_description') or data.get('matched_style_desc'),
            matched_style_image=data.get('matched_style_image'),
            match_reason=data.get('match_reason'),
            match_confidence=data.get('match_confidence'),
            base_style=data.get('base_style'),
            genre=data.get('genre'),
            mood=data.get('mood'),
            era=data.get('era'),
            visual_direction=data.get('visual_direction')
        )
        session.add(art_style)
        session.flush()
        
        # 导入关键词
        keywords = data.get('keywords', [])
        for kw in keywords:
            sk = StyleKeyword(
                art_style_id=art_style.id,
                keyword=kw
            )
            session.add(sk)
    
    def _import_highlight(self, session: Session, analysis_db_id: int, data: Dict[str, Any]):
        """导入亮点"""
        highlight = Highlight(
            analysis_id=analysis_db_id,
            index=data.get('index', 0),
            title=data.get('title'),
            description=data.get('description'),
            highlight_type=data.get('highlight_type'),
            scene_description=data.get('scene_description'),
            emotional_impact=data.get('emotional_impact')
        )
        session.add(highlight)
        session.flush()
        
        # 导入关键元素
        key_elements = data.get('key_elements', [])
        for elem in key_elements:
            hke = HighlightKeyElement(
                highlight_id=highlight.id,
                element=elem
            )
            session.add(hke)
    
    def _import_character(self, session: Session, analysis_db_id: int, data: Dict[str, Any]):
        """导入角色"""
        ctx = data.get('elementCtx', {})
        character = Character(
            analysis_id=analysis_db_id,
            element_id=data.get('elementId'),
            trans_id=data.get('transId'),
            name=ctx.get('name', '未知角色'),
            tone=ctx.get('tone'),
            style=ctx.get('style'),
            gender=ctx.get('gender'),
            age_group=ctx.get('ageGroup'),
            character_type=ctx.get('characterType'),
            prompt=ctx.get('prompt'),
            image_status='pending',
            front_image_url=ctx.get('images', {}).get('frontPath') or None
        )
        session.add(character)
    
    def _import_scene(self, session: Session, analysis_db_id: int, data: Dict[str, Any]):
        """导入场景"""
        ctx = data.get('elementCtx', {})
        scene = Scene(
            analysis_id=analysis_db_id,
            element_id=data.get('elementId'),
            trans_id=data.get('transId'),
            name=ctx.get('name', '未知场景'),
            style=ctx.get('style'),
            prompt=ctx.get('prompt'),
            image_status='pending',
            image_url=ctx.get('image') or None
        )
        session.add(scene)
    
    def _import_storyboard_scene(self, session: Session, analysis_db_id: int, data: Dict[str, Any]) -> int:
        """
        导入分镜场景
        
        Returns:
            导入的镜头数量
        """
        sb_scene = StoryboardScene(
            analysis_id=analysis_db_id,
            scene_id=data.get('sceneId', 0),
            scene_name=data.get('sceneName'),
            location=data.get('location'),
            time_of_day=data.get('timeOfDay'),
            description=data.get('description'),
            atmosphere=data.get('atmosphere')
        )
        session.add(sb_scene)
        session.flush()
        
        # 导入镜头
        shots = data.get('shots', [])
        shot_count = 0
        
        for shot_data in shots:
            self._import_shot(session, sb_scene.id, shot_data)
            shot_count += 1
        
        return shot_count
    
    def _import_shot(self, session: Session, scene_db_id: int, data: Dict[str, Any]):
        """导入镜头"""
        camera = data.get('camera', {})
        prompts = data.get('prompts', {})
        
        shot = StoryboardShot(
            storyboard_scene_id=scene_db_id,
            shot_number=data.get('shotNumber', 0),
            shot_type=data.get('shotType'),
            camera_angle=camera.get('angle'),
            camera_movement=camera.get('movement'),
            composition=data.get('composition'),
            image_prompt=prompts.get('image'),
            video_prompt=prompts.get('video'),
            image_status='pending',
            video_status='pending'
        )
        session.add(shot)
        session.flush()
        
        # 导入镜头中的角色
        characters = data.get('characters', [])
        for char_name in characters:
            sc = ShotCharacter(
                shot_id=shot.id,
                character_name=char_name
            )
            session.add(sc)
        
        # 导入对白
        dialogues = data.get('dialogues', [])
        for dlg in dialogues:
            sd = ShotDialogue(
                shot_id=shot.id,
                dialogue_type=dlg.get('type'),
                speaker=dlg.get('speaker'),
                text=dlg.get('text')
            )
            session.add(sd)
    
    def import_from_file(self, json_file_path: str) -> Dict[str, Any]:
        """
        从 JSON 文件导入
        
        Args:
            json_file_path: JSON 文件路径（支持 full_result.json 或 checkpoint.json）
            
        Returns:
            导入结果信息
        """
        file_path = Path(json_file_path)
        if not file_path.exists():
            raise AnalysisImportError(f"文件不存在: {json_file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            result_json = json.load(f)
        
        # 尝试从文件名或内容中获取 analysis_id
        analysis_id = None
        
        # 如果是 checkpoint 文件，从内容中获取
        if 'execution_id' in result_json:
            analysis_id = result_json['execution_id']
        
        # 如果文件名包含 UUID 格式
        if not analysis_id:
            file_stem = file_path.stem
            if '.checkpoint' in file_stem:
                analysis_id = file_stem.replace('.checkpoint', '')
        
        if not analysis_id:
            raise AnalysisImportError("无法从文件中提取 analysis_id，请手动指定")
        
        return self.import_from_json(
            analysis_id=analysis_id,
            result_json=result_json,
            source_json_path=str(file_path)
        )
    
    def import_by_analysis_id(
        self,
        analysis_id: str,
        checkpoint_dirs: Optional[List[str]] = None,
        output_base_dir: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        根据 analysis_id 自动查找分析结果文件并导入
        
        查找顺序:
        1. 尝试从 UUID 目录读取 full_result.json: {output_base_dir}/{analysis_id}/full_result.json
        2. 尝试从检查点目录读取: {checkpoint_dir}/{analysis_id}.checkpoint.json
        3. 如果检查点包含 task_output_dir，也尝试从该目录读取 full_result.json
        
        Args:
            analysis_id: 分析任务唯一ID (UUID)
            checkpoint_dirs: 可选的检查点目录列表
            output_base_dir: 可选的输出基础目录，默认 ./output/novel_analysis
            
        Returns:
            导入结果信息
            
        Raises:
            AnalysisImportError: 如果找不到分析结果文件
            DuplicateImportError: 如果该分析ID已导入
        """
        # 默认的输出基础目录
        base_dir = output_base_dir or "./output/novel_analysis"
        
        # 默认的检查点目录列表
        default_checkpoint_dirs = [
            f"{base_dir}/.checkpoints",
            "./.novel_analyzer_checkpoints",
        ]
        
        search_checkpoint_dirs = checkpoint_dirs or default_checkpoint_dirs
        
        # ========== 策略1: 直接从 UUID 目录读取 full_result.json ==========
        uuid_dir = Path(base_dir) / analysis_id
        full_result_file = uuid_dir / "full_result.json"
        
        if full_result_file.exists():
            with open(full_result_file, 'r', encoding='utf-8') as f:
                result_json = json.load(f)
            
            # full_result.json 格式: { "data": { "phases": {...}, "parsed_results": {...} } }
            data = result_json.get('data', result_json)
            
            return self.import_from_json(
                analysis_id=analysis_id,
                result_json=result_json,
                source_file=data.get("source_file"),
                source_json_path=str(full_result_file)
            )
        
        # ========== 策略2: 从检查点文件读取 ==========
        checkpoint_file = None
        checkpoint_data = None
        
        for dir_path in search_checkpoint_dirs:
            candidate = Path(dir_path) / f"{analysis_id}.checkpoint.json"
            if candidate.exists():
                checkpoint_file = candidate
                break
        
        if checkpoint_file:
            with open(checkpoint_file, 'r', encoding='utf-8') as f:
                checkpoint_data = json.load(f)
            
            # 检查检查点中是否有 task_output_dir，尝试从该目录读取 full_result.json
            task_output_dir = checkpoint_data.get("task_output_dir")
            if task_output_dir:
                task_full_result = Path(task_output_dir) / "full_result.json"
                if task_full_result.exists():
                    with open(task_full_result, 'r', encoding='utf-8') as f:
                        result_json = json.load(f)
                    
                    data = result_json.get('data', result_json)
                    
                    return self.import_from_json(
                        analysis_id=analysis_id,
                        result_json=result_json,
                        source_file=data.get("source_file"),
                        source_json_path=str(task_full_result)
                    )
            
            # 如果没有 task_output_dir 或 full_result.json 不存在，使用检查点数据
            # 从检查点构造 result_json 格式
            # 检查点格式: { "phase_results": { "phase1": {...}, "phase2": {...} } }
            # 需要转换为: { "data": { "phases": {...} } }
            result_json = {
                "data": {
                    "source_file": checkpoint_data.get("source_file"),
                    "content_length": checkpoint_data.get("content_length", 0),
                    "phases": checkpoint_data.get("phase_results", {}),
                }
            }
            
            return self.import_from_json(
                analysis_id=analysis_id,
                result_json=result_json,
                source_file=checkpoint_data.get("source_file"),
                source_json_path=str(checkpoint_file)
            )
        
        # ========== 找不到任何文件 ==========
        searched_paths = [
            str(full_result_file),
            *[str(Path(d) / f"{analysis_id}.checkpoint.json") for d in search_checkpoint_dirs]
        ]
        raise AnalysisImportError(
            f"找不到 analysis_id='{analysis_id}' 对应的分析结果文件。\n"
            f"已搜索路径:\n" + "\n".join(f"  - {p}" for p in searched_paths)
        )
    
    def get_analysis_list(
        self,
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        获取分析记录列表
        
        Args:
            limit: 每页数量
            offset: 偏移量
            status: 筛选状态
            
        Returns:
            (记录列表, 总数)
        """
        session = self.db.get_session()
        try:
            query = session.query(NovelAnalysis)
            if status:
                query = query.filter(NovelAnalysis.import_status == status)
            
            total = query.count()
            analyses = query.order_by(NovelAnalysis.created_at.desc()).offset(offset).limit(limit).all()
            
            result = []
            for a in analyses:
                # 统计各项数量
                char_count = session.query(Character).filter(Character.analysis_id == a.id).count()
                scene_count = session.query(Scene).filter(Scene.analysis_id == a.id).count()
                sb_scene_count = session.query(StoryboardScene).filter(StoryboardScene.analysis_id == a.id).count()
                
                # 获取标题
                synopsis = session.query(Synopsis).filter(Synopsis.analysis_id == a.id).first()
                title = synopsis.title if synopsis else None
                
                result.append({
                    'id': a.id,
                    'analysis_id': a.analysis_id,
                    'title': title,
                    'source_file': a.source_file,
                    'content_length': a.content_length,
                    'import_status': a.import_status,
                    'character_count': char_count,
                    'scene_count': scene_count,
                    'storyboard_scene_count': sb_scene_count,
                    'created_at': a.created_at.isoformat() if a.created_at else None,
                    'updated_at': a.updated_at.isoformat() if a.updated_at else None
                })
            
            return result, total
        finally:
            session.close()
    
    def get_analysis_detail(self, analysis_db_id: int) -> Optional[Dict[str, Any]]:
        """
        获取分析详情
        
        Args:
            analysis_db_id: 数据库中的分析记录ID
            
        Returns:
            完整分析数据，如果不存在返回 None
        """
        session = self.db.get_session()
        try:
            analysis = session.query(NovelAnalysis).filter(NovelAnalysis.id == analysis_db_id).first()
            if not analysis:
                return None
            
            # 获取概要
            synopsis = session.query(Synopsis).filter(Synopsis.analysis_id == analysis.id).first()
            synopsis_data = None
            if synopsis:
                main_chars = session.query(SynopsisMainCharacter).filter(
                    SynopsisMainCharacter.synopsis_id == synopsis.id
                ).all()
                synopsis_data = {
                    'title': synopsis.title,
                    'genre': synopsis.genre,
                    'summary': synopsis.summary,
                    'core_conflict': synopsis.core_conflict,
                    'setting': synopsis.setting,
                    'tone': synopsis.tone,
                    'target_audience': synopsis.target_audience,
                    'main_characters': [mc.character_name for mc in main_chars]
                }
            
            # 获取美术风格
            art_style = session.query(ArtStyle).filter(ArtStyle.analysis_id == analysis.id).first()
            art_style_data = None
            if art_style:
                keywords = session.query(StyleKeyword).filter(
                    StyleKeyword.art_style_id == art_style.id
                ).all()
                art_style_data = {
                    'matched_style_id': art_style.matched_style_id,
                    'matched_style_name': art_style.matched_style_name,
                    'matched_style_desc': art_style.matched_style_desc,
                    'matched_style_image': art_style.matched_style_image,
                    'match_reason': art_style.match_reason,
                    'match_confidence': art_style.match_confidence,
                    'base_style': art_style.base_style,
                    'genre': art_style.genre,
                    'mood': art_style.mood,
                    'era': art_style.era,
                    'visual_direction': art_style.visual_direction,
                    'keywords': [kw.keyword for kw in keywords]
                }
            
            # 获取亮点
            highlights = session.query(Highlight).filter(
                Highlight.analysis_id == analysis.id
            ).order_by(Highlight.index).all()
            highlights_data = []
            for h in highlights:
                key_elems = session.query(HighlightKeyElement).filter(
                    HighlightKeyElement.highlight_id == h.id
                ).all()
                highlights_data.append({
                    'index': h.index,
                    'title': h.title,
                    'description': h.description,
                    'highlight_type': h.highlight_type,
                    'scene_description': h.scene_description,
                    'emotional_impact': h.emotional_impact,
                    'key_elements': [e.element for e in key_elems]
                })
            
            # 获取角色
            characters = session.query(Character).filter(
                Character.analysis_id == analysis.id
            ).all()
            characters_data = [{
                'id': c.id,
                'element_id': c.element_id,
                'trans_id': c.trans_id,
                'name': c.name,
                'tone': c.tone,
                'style': c.style,
                'gender': c.gender,
                'age_group': c.age_group,
                'character_type': c.character_type,
                'prompt': c.prompt,
                'image_status': c.image_status,
                'front_image_url': c.front_image_url,
                'front_image_path': c.front_image_path
            } for c in characters]
            
            # 获取场景
            scenes = session.query(Scene).filter(
                Scene.analysis_id == analysis.id
            ).all()
            scenes_data = [{
                'id': s.id,
                'element_id': s.element_id,
                'trans_id': s.trans_id,
                'name': s.name,
                'style': s.style,
                'prompt': s.prompt,
                'image_status': s.image_status,
                'image_url': s.image_url,
                'image_path': s.image_path
            } for s in scenes]
            
            return {
                'id': analysis.id,
                'analysis_id': analysis.analysis_id,
                'content_hash': analysis.content_hash,
                'source_file': analysis.source_file,
                'content_length': analysis.content_length,
                'import_status': analysis.import_status,
                'created_at': analysis.created_at.isoformat() if analysis.created_at else None,
                'updated_at': analysis.updated_at.isoformat() if analysis.updated_at else None,
                'synopsis': synopsis_data,
                'art_style': art_style_data,
                'highlights': highlights_data,
                'characters': characters_data,
                'scenes': scenes_data
            }
        finally:
            session.close()
    
    def get_storyboard(self, analysis_db_id: int) -> Optional[Dict[str, Any]]:
        """
        获取分镜数据
        
        Args:
            analysis_db_id: 数据库中的分析记录ID
            
        Returns:
            分镜数据
        """
        session = self.db.get_session()
        try:
            sb_scenes = session.query(StoryboardScene).filter(
                StoryboardScene.analysis_id == analysis_db_id
            ).order_by(StoryboardScene.scene_id).all()
            
            if not sb_scenes:
                return None
            
            scenes_data = []
            for sb_scene in sb_scenes:
                shots = session.query(StoryboardShot).filter(
                    StoryboardShot.storyboard_scene_id == sb_scene.id
                ).order_by(StoryboardShot.shot_number).all()
                
                shots_data = []
                for shot in shots:
                    # 获取角色
                    shot_chars = session.query(ShotCharacter).filter(
                        ShotCharacter.shot_id == shot.id
                    ).all()
                    
                    # 获取对白
                    shot_dlgs = session.query(ShotDialogue).filter(
                        ShotDialogue.shot_id == shot.id
                    ).all()
                    
                    shots_data.append({
                        'id': shot.id,
                        'shot_number': shot.shot_number,
                        'shot_type': shot.shot_type,
                        'camera_angle': shot.camera_angle,
                        'camera_movement': shot.camera_movement,
                        'composition': shot.composition,
                        'image_prompt': shot.image_prompt,
                        'video_prompt': shot.video_prompt,
                        'image_status': shot.image_status,
                        'image_url': shot.image_url,
                        'image_path': shot.image_path,
                        'video_status': shot.video_status,
                        'video_url': shot.video_url,
                        'video_path': shot.video_path,
                        'characters': [sc.character_name for sc in shot_chars],
                        'dialogues': [{
                            'type': d.dialogue_type,
                            'speaker': d.speaker,
                            'text': d.text
                        } for d in shot_dlgs]
                    })
                
                scenes_data.append({
                    'id': sb_scene.id,
                    'scene_id': sb_scene.scene_id,
                    'scene_name': sb_scene.scene_name,
                    'location': sb_scene.location,
                    'time_of_day': sb_scene.time_of_day,
                    'description': sb_scene.description,
                    'atmosphere': sb_scene.atmosphere,
                    'shots': shots_data
                })
            
            return {'scenes': scenes_data}
        finally:
            session.close()
    
    def delete_analysis(self, analysis_db_id: int) -> bool:
        """
        删除分析记录（级联删除所有关联数据）
        
        Args:
            analysis_db_id: 数据库中的分析记录ID
            
        Returns:
            是否删除成功
        """
        session = self.db.get_session()
        try:
            analysis = session.query(NovelAnalysis).filter(NovelAnalysis.id == analysis_db_id).first()
            if not analysis:
                return False
            
            session.delete(analysis)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"删除失败: {str(e)}")
        finally:
            session.close()
    
    def update_character_image(
        self,
        character_id: int,
        image_status: str,
        image_url: Optional[str] = None,
        image_path: Optional[str] = None,
        generation_params: Optional[Dict] = None
    ) -> bool:
        """
        更新角色图片信息
        
        Args:
            character_id: 角色记录ID
            image_status: 图片状态
            image_url: 图片URL
            image_path: 本地路径
            generation_params: 生成参数
            
        Returns:
            是否更新成功
        """
        session = self.db.get_session()
        try:
            character = session.query(Character).filter(Character.id == character_id).first()
            if not character:
                return False
            
            character.image_status = image_status
            if image_url:
                character.front_image_url = image_url
            if image_path:
                character.front_image_path = image_path
            if generation_params:
                character.generation_params = json.dumps(generation_params, ensure_ascii=False)
            if image_status == 'completed':
                character.generated_at = datetime.utcnow()
            
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"更新失败: {str(e)}")
        finally:
            session.close()
    
    def update_character_info(
        self,
        character_id: int,
        name: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> Optional[Dict]:
        """
        更新角色基本信息（名字、提示词）
        
        Args:
            character_id: 角色记录ID
            name: 新的角色名（可选）
            prompt: 新的提示词（可选）
            
        Returns:
            更新后的角色信息，如果角色不存在则返回 None
        """
        session = self.db.get_session()
        try:
            character = session.query(Character).filter(Character.id == character_id).first()
            if not character:
                return None
            
            if name is not None:
                character.name = name
            if prompt is not None:
                character.prompt = prompt
            
            session.commit()
            
            # 返回更新后的角色信息
            return {
                "id": character.id,
                "name": character.name,
                "prompt": character.prompt,
                "gender": character.gender,
                "age_group": character.age_group,
                "image_status": character.image_status,
                "front_image_path": character.front_image_path,
                "front_image_url": character.front_image_url,
            }
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"更新失败: {str(e)}")
        finally:
            session.close()
    
    def create_character(
        self,
        analysis_db_id: int,
        name: str,
        gender: Optional[str] = None,
        age_group: Optional[str] = None,
        character_type: Optional[str] = "human",
        prompt: Optional[str] = None,
        tone: Optional[str] = None,
        style: Optional[str] = None
    ) -> Optional[Dict]:
        """
        创建新角色
        
        Args:
            analysis_db_id: 分析记录数据库ID
            name: 角色名称
            gender: 性别
            age_group: 年龄段
            character_type: 类型 human/non-human
            prompt: 绘画提示词
            tone: 语调/性格
            style: 绘画风格
            
        Returns:
            创建的角色信息字典，失败返回 None
        """
        session = self.db.get_session()
        try:
            # 创建角色
            character = Character(
                analysis_id=analysis_db_id,
                name=name,
                gender=gender,
                age_group=age_group,
                character_type=character_type,
                prompt=prompt,
                tone=tone,
                style=style,
                image_status='pending'
            )
            session.add(character)
            session.commit()
            
            # 返回创建的角色信息
            return {
                "id": character.id,
                "name": character.name,
                "prompt": character.prompt,
                "gender": character.gender,
                "age_group": character.age_group,
                "character_type": character.character_type,
                "tone": character.tone,
                "style": character.style,
                "image_status": character.image_status,
                "front_image_path": character.front_image_path,
                "front_image_url": character.front_image_url,
                "elementCtx": {
                    "name": character.name,
                    "gender": character.gender,
                    "ageGroup": character.age_group,
                    "characterType": character.character_type,
                    "prompt": character.prompt,
                    "tone": character.tone,
                    "style": character.style,
                }
            }
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"创建角色失败: {str(e)}")
        finally:
            session.close()
    
    def delete_character(
        self,
        analysis_db_id: int,
        character_id: int
    ) -> Optional[Dict]:
        """
        删除角色
        
        Args:
            analysis_db_id: 分析记录数据库ID
            character_id: 角色ID
            
        Returns:
            被删除的角色信息字典，如果角色不存在或不属于该分析记录则返回 None
        """
        session = self.db.get_session()
        try:
            # 查找角色并验证归属
            character = session.query(Character).filter(
                Character.id == character_id,
                Character.analysis_id == analysis_db_id
            ).first()
            
            if not character:
                return None
            
            # 保存被删除角色的信息
            deleted_info = {
                "id": character.id,
                "name": character.name,
                "gender": character.gender,
                "age_group": character.age_group,
            }
            
            # 删除角色
            session.delete(character)
            session.commit()
            
            return deleted_info
            
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"删除角色失败: {str(e)}")
        finally:
            session.close()
    
    def update_shot_image(
        self,
        shot_id: int,
        image_status: str,
        image_url: Optional[str] = None,
        image_path: Optional[str] = None,
        generation_params: Optional[Dict] = None
    ) -> bool:
        """
        更新镜头图片信息
        
        Args:
            shot_id: 镜头记录ID
            image_status: 图片状态
            image_url: 图片URL
            image_path: 本地路径
            generation_params: 生成参数
            
        Returns:
            是否更新成功
        """
        session = self.db.get_session()
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                return False
            
            shot.image_status = image_status
            if image_url:
                shot.image_url = image_url
            if image_path:
                shot.image_path = image_path
            if generation_params:
                shot.generation_params = json.dumps(generation_params, ensure_ascii=False)
            if image_status == 'completed':
                shot.generated_at = datetime.utcnow()
            
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"更新失败: {str(e)}")
        finally:
            session.close()
    
    def update_scene_image(
        self,
        scene_id: int,
        image_status: str,
        image_url: Optional[str] = None,
        image_path: Optional[str] = None,
        generation_params: Optional[Dict] = None
    ) -> bool:
        """
        更新场景图片信息
        
        Args:
            scene_id: 场景记录ID
            image_status: 图片状态
            image_url: 图片URL
            image_path: 本地路径
            generation_params: 生成参数
            
        Returns:
            是否更新成功
        """
        session = self.db.get_session()
        try:
            scene = session.query(Scene).filter(Scene.id == scene_id).first()
            if not scene:
                return False
            
            scene.image_status = image_status
            if image_url:
                scene.image_url = image_url
            if image_path:
                scene.image_path = image_path
            if generation_params:
                scene.generation_params = json.dumps(generation_params, ensure_ascii=False)
            if image_status == 'completed':
                scene.generated_at = datetime.utcnow()
            
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"更新失败: {str(e)}")
        finally:
            session.close()
    
    def get_pending_characters(self, analysis_db_id: int) -> List[Dict[str, Any]]:
        """获取待绘画的角色列表"""
        session = self.db.get_session()
        try:
            characters = session.query(Character).filter(
                Character.analysis_id == analysis_db_id,
                Character.image_status == 'pending'
            ).all()
            
            return [{
                'id': c.id,
                'name': c.name,
                'prompt': c.prompt,
                'style': c.style
            } for c in characters]
        finally:
            session.close()
    
    def get_pending_shots(self, analysis_db_id: int) -> List[Dict[str, Any]]:
        """获取待绘画的镜头列表"""
        session = self.db.get_session()
        try:
            # 通过 storyboard_scenes 关联查询
            shots = session.query(StoryboardShot).join(StoryboardScene).filter(
                StoryboardScene.analysis_id == analysis_db_id,
                StoryboardShot.image_status == 'pending'
            ).order_by(StoryboardScene.scene_id, StoryboardShot.shot_number).all()
            
            return [{
                'id': s.id,
                'shot_number': s.shot_number,
                'image_prompt': s.image_prompt,
                'shot_type': s.shot_type
            } for s in shots]
        finally:
            session.close()
    
    def get_pending_scenes(self, analysis_db_id: int) -> List[Dict[str, Any]]:
        """获取待绘画的场景列表"""
        session = self.db.get_session()
        try:
            scenes = session.query(Scene).filter(
                Scene.analysis_id == analysis_db_id,
                Scene.image_status == 'pending'
            ).all()
            
            return [{
                'id': s.id,
                'name': s.name,
                'prompt': s.prompt,
                'style': s.style
            } for s in scenes]
        finally:
            session.close()
    
    # ============ 分镜头图片历史记录方法 ============
    
    def add_shot_image_history(
        self,
        shot_id: int,
        image_url: Optional[str] = None,
        image_path: Optional[str] = None,
        generation_type: Optional[str] = None,
        generation_params: Optional[Dict] = None,
        reference_characters: Optional[List[str]] = None,
        prompt_used: Optional[str] = None,
        status: str = 'completed',
        error_message: Optional[str] = None,
        file_size: Optional[int] = None,
        image_width: Optional[int] = None,
        image_height: Optional[int] = None,
        created_by: str = 'api',
        note: Optional[str] = None,
        set_as_current: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        添加分镜头图片历史记录
        
        自动计算版本号，并可选择设置为当前版本。
        
        Args:
            shot_id: 镜头记录ID
            image_url: 图片URL
            image_path: 本地路径
            generation_type: 生成类型 (txt2img/img2img)
            generation_params: 生成参数
            reference_characters: 参考角色列表
            prompt_used: 实际使用的提示词
            status: 状态 (completed/failed)
            error_message: 错误信息
            file_size: 文件大小
            image_width: 图片宽度
            image_height: 图片高度
            created_by: 创建来源 (api/batch/manual)
            note: 备注
            set_as_current: 是否设置为当前版本
            
        Returns:
            创建的历史记录信息
        """
        session = self.db.get_session()
        try:
            # 验证镜头是否存在
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                return None
            
            # 获取当前最大版本号
            max_version = session.query(ShotImageHistory.version).filter(
                ShotImageHistory.shot_id == shot_id
            ).order_by(ShotImageHistory.version.desc()).first()
            
            new_version = (max_version[0] + 1) if max_version else 1
            
            # 如果设置为当前版本，先取消所有其他版本的 is_current
            if set_as_current:
                session.query(ShotImageHistory).filter(
                    ShotImageHistory.shot_id == shot_id,
                    ShotImageHistory.is_current == True
                ).update({'is_current': False})
            
            # 创建新的历史记录
            history = ShotImageHistory(
                shot_id=shot_id,
                version=new_version,
                is_current=set_as_current,
                image_url=image_url,
                image_path=image_path,
                generation_type=generation_type,
                generation_params=json.dumps(generation_params, ensure_ascii=False) if generation_params else None,
                reference_characters=json.dumps(reference_characters, ensure_ascii=False) if reference_characters else None,
                prompt_used=prompt_used,
                status=status,
                error_message=error_message,
                file_size=file_size,
                image_width=image_width,
                image_height=image_height,
                created_by=created_by,
                note=note
            )
            session.add(history)
            session.flush()
            
            # 如果设置为当前版本，同步更新 storyboard_shots 表
            if set_as_current and status == 'completed':
                shot.image_status = 'completed'
                shot.image_url = image_url
                shot.image_path = image_path
                shot.generation_params = json.dumps(generation_params, ensure_ascii=False) if generation_params else None
                shot.generated_at = datetime.utcnow()
            
            session.commit()
            
            return {
                'id': history.id,
                'shot_id': shot_id,
                'version': new_version,
                'is_current': set_as_current,
                'status': status,
                'created_at': history.created_at.isoformat() if history.created_at else None
            }
            
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"添加历史记录失败: {str(e)}")
        finally:
            session.close()
    
    def get_shot_image_history(
        self,
        shot_id: int,
        include_deleted: bool = False
    ) -> List[Dict[str, Any]]:
        """
        获取镜头的所有图片历史记录
        
        Args:
            shot_id: 镜头记录ID
            include_deleted: 是否包含已删除的记录
            
        Returns:
            历史记录列表，按版本号降序排列
        """
        session = self.db.get_session()
        try:
            query = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id
            )
            
            if not include_deleted:
                query = query.filter(ShotImageHistory.status != 'deleted')
            
            histories = query.order_by(ShotImageHistory.version.desc()).all()
            
            return [{
                'id': h.id,
                'shot_id': h.shot_id,
                'version': h.version,
                'is_current': h.is_current,
                'image_url': h.image_url,
                'image_path': h.image_path,
                'image_thumbnail': h.image_thumbnail,
                'generation_type': h.generation_type,
                'generation_params': json.loads(h.generation_params) if h.generation_params else None,
                'reference_characters': json.loads(h.reference_characters) if h.reference_characters else None,
                'prompt_used': h.prompt_used,
                'status': h.status,
                'error_message': h.error_message,
                'file_size': h.file_size,
                'image_width': h.image_width,
                'image_height': h.image_height,
                'created_by': h.created_by,
                'created_at': h.created_at.isoformat() if h.created_at else None,
                'note': h.note
            } for h in histories]
            
        finally:
            session.close()
    
    def get_shot_image_history_version(
        self,
        shot_id: int,
        version: int
    ) -> Optional[Dict[str, Any]]:
        """
        获取镜头指定版本的历史记录
        
        Args:
            shot_id: 镜头记录ID
            version: 版本号
            
        Returns:
            历史记录详情
        """
        session = self.db.get_session()
        try:
            history = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.version == version
            ).first()
            
            if not history:
                return None
            
            return {
                'id': history.id,
                'shot_id': history.shot_id,
                'version': history.version,
                'is_current': history.is_current,
                'image_url': history.image_url,
                'image_path': history.image_path,
                'image_thumbnail': history.image_thumbnail,
                'generation_type': history.generation_type,
                'generation_params': json.loads(history.generation_params) if history.generation_params else None,
                'reference_characters': json.loads(history.reference_characters) if history.reference_characters else None,
                'prompt_used': history.prompt_used,
                'status': history.status,
                'error_message': history.error_message,
                'file_size': history.file_size,
                'image_width': history.image_width,
                'image_height': history.image_height,
                'created_by': history.created_by,
                'created_at': history.created_at.isoformat() if history.created_at else None,
                'note': history.note
            }
            
        finally:
            session.close()
    
    def set_shot_image_current_version(
        self,
        shot_id: int,
        version: int
    ) -> bool:
        """
        设置指定版本为当前版本
        
        同时更新 storyboard_shots 表中的图片信息
        
        Args:
            shot_id: 镜头记录ID
            version: 要设置的版本号
            
        Returns:
            是否设置成功
        """
        session = self.db.get_session()
        try:
            # 查找目标版本
            target_history = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.version == version,
                ShotImageHistory.status != 'deleted'
            ).first()
            
            if not target_history:
                return False
            
            # 取消所有版本的 is_current
            session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id
            ).update({'is_current': False})
            
            # 设置目标版本为当前版本
            target_history.is_current = True
            
            # 更新 storyboard_shots 表
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if shot:
                shot.image_url = target_history.image_url
                shot.image_path = target_history.image_path
                # 解析并重新保存 generation_params
                if target_history.generation_params:
                    shot.generation_params = target_history.generation_params
                shot.image_status = target_history.status
            
            session.commit()
            return True
            
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"设置当前版本失败: {str(e)}")
        finally:
            session.close()
    
    def delete_shot_image_version(
        self,
        shot_id: int,
        version: int,
        hard_delete: bool = False
    ) -> bool:
        """
        删除指定版本的历史记录
        
        默认为软删除（设置 status='deleted'），如果是当前版本则不允许删除。
        
        Args:
            shot_id: 镜头记录ID
            version: 要删除的版本号
            hard_delete: 是否硬删除（从数据库完全移除）
            
        Returns:
            是否删除成功
        """
        session = self.db.get_session()
        try:
            history = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.version == version
            ).first()
            
            if not history:
                return False
            
            # 不允许删除当前版本
            if history.is_current:
                raise AnalysisImportError("不能删除当前使用的版本，请先切换到其他版本")
            
            if hard_delete:
                session.delete(history)
            else:
                history.status = 'deleted'
            
            session.commit()
            return True
            
        except AnalysisImportError:
            session.rollback()
            raise
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"删除版本失败: {str(e)}")
        finally:
            session.close()
    
    def update_shot_image_version_note(
        self,
        shot_id: int,
        version: int,
        note: str
    ) -> bool:
        """
        更新指定版本的备注
        
        Args:
            shot_id: 镜头记录ID
            version: 版本号
            note: 备注内容
            
        Returns:
            是否更新成功
        """
        session = self.db.get_session()
        try:
            history = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.version == version
            ).first()
            
            if not history:
                return False
            
            history.note = note
            session.commit()
            return True
            
        except Exception as e:
            session.rollback()
            raise AnalysisImportError(f"更新备注失败: {str(e)}")
        finally:
            session.close()
    
    def get_shot_current_version(self, shot_id: int) -> Optional[int]:
        """
        获取镜头当前使用的版本号
        
        Args:
            shot_id: 镜头记录ID
            
        Returns:
            当前版本号，如果没有历史记录则返回 None
        """
        session = self.db.get_session()
        try:
            history = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.is_current == True
            ).first()
            
            return history.version if history else None
        finally:
            session.close()
    
    def get_shot_version_count(self, shot_id: int, include_deleted: bool = False) -> int:
        """
        获取镜头的历史版本数量
        
        Args:
            shot_id: 镜头记录ID
            include_deleted: 是否包含已删除的版本
            
        Returns:
            版本数量
        """
        session = self.db.get_session()
        try:
            query = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id
            )
            if not include_deleted:
                query = query.filter(ShotImageHistory.status != 'deleted')
            
            return query.count()
        finally:
            session.close()


# 创建全局服务实例
_service_instance: Optional[AnalysisImportService] = None


def get_import_service() -> AnalysisImportService:
    """获取全局导入服务实例"""
    global _service_instance
    if _service_instance is None:
        _service_instance = AnalysisImportService()
    return _service_instance

