"""
🎨 ImageGenAgent 上下文加载器

从数据库加载分镜头完整上下文：
- 镜头数据（景别、构图、描述等）
- 场景数据（环境、氛围等）
- 角色信息及参考图片
- 当前图片状态
"""

from typing import Optional, Dict, Any, List
from pathlib import Path


class ContextLoader:
    """
    分镜头上下文加载器
    
    从 SQLite 数据库加载分镜头的完整信息，
    为 ImageGenAgent 提供生图所需的上下文数据。
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """
        初始化上下文加载器
        
        Args:
            db_path: 数据库路径（可选，默认使用全局配置）
        """
        self.db_path = db_path
        self._db = None
    
    def _get_database(self):
        """获取数据库连接"""
        if self._db is None:
            from backend.models.analysis_db import get_database
            self._db = get_database()
        return self._db
    
    def _get_session(self):
        """获取数据库会话"""
        db = self._get_database()
        return db.get_session()
    
    def get_analysis_db_id(self, analysis_id: str) -> Optional[int]:
        """
        根据 analysis_id (UUID) 获取数据库中的记录ID
        
        Args:
            analysis_id: 分析记录的 UUID
            
        Returns:
            数据库中的记录ID，未找到返回 None
        """
        from backend.models.analysis_db import NovelAnalysis
        
        session = self._get_session()
        try:
            record = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            
            if record:
                return record.id
            return None
        finally:
            session.close()
    
    def load_shot_context(
        self,
        analysis_id: str,
        scene_id: int,
        shot_id: int
    ) -> Dict[str, Any]:
        """
        加载镜头完整上下文
        
        Args:
            analysis_id: 分析记录UUID
            scene_id: 场景ID（数据库中的 storyboard_scene.id）
            shot_id: 镜头ID（数据库中的 storyboard_shot.id）
            
        Returns:
            包含镜头、场景、角色等完整信息的字典
        """
        from backend.models.analysis_db import (
            StoryboardScene, StoryboardShot, ShotCharacter,
            ShotDialogue, Character, NovelAnalysis
        )
        
        session = self._get_session()
        
        try:
            # 获取 analysis_db_id
            analysis_record = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            
            if not analysis_record:
                return {"error": f"未找到分析记录: {analysis_id}"}
            
            analysis_db_id = analysis_record.id
            
            # 查询镜头
            shot = session.query(StoryboardShot).filter(
                StoryboardShot.id == shot_id
            ).first()
            
            if not shot:
                return {"error": f"未找到镜头: shot_id={shot_id}"}
            
            # 查询场景，验证归属
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene:
                return {"error": f"未找到场景: scene_id={scene_id}"}
            
            if scene.analysis_id != analysis_db_id:
                return {"error": "镜头不属于该分析记录"}
            
            # 获取镜头中的角色
            shot_chars = session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot_id
            ).all()
            
            character_names = [sc.character_name for sc in shot_chars]
            
            # 获取镜头对白
            shot_dialogues = session.query(ShotDialogue).filter(
                ShotDialogue.shot_id == shot_id
            ).order_by(ShotDialogue.id).all()  # 使用 id 排序，如果没有 dialogue_order 字段
            
            dialogues = [
                {
                    "type": d.dialogue_type,
                    "speaker": d.speaker,
                    "text": d.text,
                }
                for d in shot_dialogues
            ]
            
            # 获取角色参考图片（优先使用本地路径，因为URL会过期）
            character_images = {}
            if character_names:
                characters = session.query(Character).filter(
                    Character.analysis_id == analysis_db_id,
                    Character.name.in_(character_names)
                ).all()
                
                for char in characters:
                    # 检查 Character 模型的字段（优先本地路径）
                    image_path = getattr(char, 'image_path', None) or getattr(char, 'front_image_path', None)
                    image_url = getattr(char, 'image_url', None) or getattr(char, 'front_image_url', None)
                    if image_path:
                        character_images[char.name] = image_path
                    elif image_url:
                        character_images[char.name] = image_url
            
            # 构建镜头数据
            shot_data = {
                "shot_id": shot.id,
                "shot_number": shot.shot_number,
                "shot_type": shot.shot_type,
                "camera_angle": shot.camera_angle,
                "camera_movement": shot.camera_movement,
                "composition": shot.composition,
                "image_prompt": shot.image_prompt,
                "video_prompt": shot.video_prompt,
                "image_status": shot.image_status,
                "image_url": shot.image_url,
                "image_path": shot.image_path,
                "characters": character_names,
                "dialogues": dialogues,
            }
            
            # 构建场景数据
            scene_data = {
                "scene_id": scene.id,
                "scene_number": scene.scene_id,  # 场景编号如 "S01"
                "scene_name": scene.scene_name,
                "location": scene.location,
                "time_of_day": scene.time_of_day,
                "atmosphere": scene.atmosphere,
                "description": scene.description,
            }
            
            # 判断是否已有图片
            has_image = bool(shot.image_url or shot.image_path)
            current_image_url = shot.image_url
            current_image_path = shot.image_path
            
            return {
                "success": True,
                "analysis_db_id": analysis_db_id,
                "shot_data": shot_data,
                "scene_data": scene_data,
                "characters_in_shot": character_names,
                "character_reference_images": character_images,
                "has_image": has_image,
                "current_image_url": current_image_url,
                "current_image_path": current_image_path,
                "base_image_prompt": shot.image_prompt,
            }
            
        except Exception as e:
            return {"error": f"加载上下文失败: {str(e)}"}
        finally:
            session.close()
    
    def get_character_reference_images(
        self,
        analysis_id: str,
        character_names: List[str]
    ) -> Dict[str, str]:
        """
        获取指定角色的参考图片
        
        Args:
            analysis_id: 分析记录UUID
            character_names: 角色名列表
            
        Returns:
            角色名 -> 图片URL/Path 的映射
        """
        from backend.models.analysis_db import Character, NovelAnalysis
        
        if not character_names:
            return {}
        
        session = self._get_session()
        
        try:
            # 获取 analysis_db_id
            analysis_record = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            
            if not analysis_record:
                return {}
            
            # 查询角色图片
            characters = session.query(Character).filter(
                Character.analysis_id == analysis_record.id,
                Character.name.in_(character_names)
            ).all()
            
            result = {}
            for char in characters:
                # 优先使用本地路径，因为URL会过期
                image_path = getattr(char, 'image_path', None) or getattr(char, 'front_image_path', None)
                image_url = getattr(char, 'image_url', None) or getattr(char, 'front_image_url', None)
                if image_path:
                    result[char.name] = image_path
                elif image_url:
                    result[char.name] = image_url
            
            return result
            
        finally:
            session.close()
    
    def get_current_shot_image(self, shot_id: int) -> Optional[Dict[str, str]]:
        """
        获取镜头当前的图片信息
        
        Args:
            shot_id: 镜头ID
            
        Returns:
            包含 image_url 和 image_path 的字典，无图片返回 None
        """
        from backend.models.analysis_db import StoryboardShot
        
        session = self._get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(
                StoryboardShot.id == shot_id
            ).first()
            
            if not shot:
                return None
            
            if shot.image_url or shot.image_path:
                return {
                    "image_url": shot.image_url,
                    "image_path": shot.image_path,
                    "image_status": shot.image_status,
                }
            
            return None
            
        finally:
            session.close()
    
    def get_style_anchor(self, analysis_id: str) -> Dict[str, Any]:
        """
        获取风格锚点数据
        
        Args:
            analysis_id: 分析记录UUID
            
        Returns:
            风格锚点数据
        """
        from backend.models.analysis_db import ArtStyle, NovelAnalysis
        
        session = self._get_session()
        
        try:
            analysis_record = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            
            if not analysis_record:
                return {}
            
            art_style = session.query(ArtStyle).filter(
                ArtStyle.analysis_id == analysis_record.id
            ).first()
            
            if not art_style:
                return {}
            
            return {
                # 使用完整的风格描述而非风格名称
                "art_style": art_style.matched_style_desc or art_style.base_style,
                "art_style_name": art_style.matched_style_name,  # 保留名称供显示用
                "base_style": art_style.base_style,
                "genre": art_style.genre,
                "mood": art_style.mood,
                "era": art_style.era,
                "visual_direction": art_style.visual_direction,
                "match_reason": art_style.match_reason,
            }
            
        except Exception:
            return {}
        finally:
            session.close()
    
    def update_shot_image(
        self,
        shot_id: int,
        image_url: str,
        image_path: Optional[str] = None,
        status: str = "completed"
    ) -> bool:
        """
        更新镜头的图片信息
        
        Args:
            shot_id: 镜头ID
            image_url: 图片URL
            image_path: 本地图片路径（可选）
            status: 状态 (pending/generating/completed/failed)
            
        Returns:
            是否更新成功
        """
        from backend.models.analysis_db import StoryboardShot
        from datetime import datetime
        
        session = self._get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(
                StoryboardShot.id == shot_id
            ).first()
            
            if not shot:
                return False
            
            shot.image_url = image_url
            if image_path:
                shot.image_path = image_path
            shot.image_status = status
            shot.generated_at = datetime.utcnow()
            
            session.commit()
            return True
            
        except Exception:
            session.rollback()
            return False
        finally:
            session.close()
    
    def add_image_history(
        self,
        shot_id: int,
        image_url: str,
        image_path: Optional[str],
        prompt: str,
        generation_params: Optional[Dict] = None
    ) -> bool:
        """
        添加图片生成历史记录
        
        Args:
            shot_id: 镜头ID
            image_url: 图片URL
            image_path: 本地图片路径
            prompt: 使用的提示词
            generation_params: 生成参数
            
        Returns:
            是否添加成功
        """
        from backend.models.analysis_db import ShotImageHistory, StoryboardShot
        from datetime import datetime
        import json
        
        session = self._get_session()
        
        try:
            # 验证镜头是否存在
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                return False
            
            # 获取当前最大版本号
            max_version_result = session.query(ShotImageHistory.version).filter(
                ShotImageHistory.shot_id == shot_id
            ).order_by(ShotImageHistory.version.desc()).first()
            
            new_version = (max_version_result[0] + 1) if max_version_result else 1
            
            # 提取生成类型
            generation_type = generation_params.get("mode", "text_to_image") if generation_params else "text_to_image"
            # 转换为标准格式
            if generation_type == "text_to_image":
                generation_type = "txt2img"
            elif generation_type == "image_to_image":
                generation_type = "img2img"
            
            # 将之前的版本设为非当前
            session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot_id,
                ShotImageHistory.is_current == True
            ).update({"is_current": False})
            
            # 创建新的历史记录
            history = ShotImageHistory(
                shot_id=shot_id,
                version=new_version,
                is_current=True,
                image_url=image_url,
                image_path=image_path,
                generation_type=generation_type,
                generation_params=json.dumps(generation_params, ensure_ascii=False) if generation_params else None,
                prompt_used=prompt,  # 使用正确的字段名 prompt_used
                status='completed',
                created_by='image_gen_agent',
                created_at=datetime.utcnow(),
            )
            
            session.add(history)
            session.flush()
            
            # 同步更新 storyboard_shots 主表
            shot.image_status = 'completed'
            shot.image_url = image_url
            shot.image_path = image_path
            shot.generation_params = json.dumps(generation_params, ensure_ascii=False) if generation_params else None
            shot.generated_at = datetime.utcnow()
            
            session.commit()
            return True
            
        except Exception as e:
            session.rollback()
            print(f"添加图片历史记录失败: {str(e)}")
            return False
        finally:
            session.close()

