# -*- coding: utf-8 -*-
"""
统一素材中心服务层

基于 docs/asset_hub_architecture.md 设计文档实现

提供素材的 CRUD 操作、关联查询、版本管理等功能
"""
import os
import json
import uuid
import time
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

from ..models.analysis_db import (
    get_database, Character, Scene, StoryboardShot, ShotCharacter, NovelAnalysis
)
from ..models.asset_db import Asset, AssetEntityLink, PromptTemplate
from ..models.asset_models import (
    AssetType, AssetSubtype, AssetStatus, RelationType, GenerationMode,
    AssetCreate, AssetUpdate, AssetInfo, AssetQueryParams,
    AssetEntityLinkCreate, AssetEntityLinkInfo,
    CharacterAssetView, ShotAssetView,
    PromptTemplateCreate, PromptTemplateInfo,
)

# 图片生成工具
from agents.image_tools import (
    seedream_text_to_image, seedream_image_to_image,
    get_model_id, get_model_version, DEFAULT_MODEL
)

# 默认模型配置
DEFAULT_IMAGE_MODEL = DEFAULT_MODEL  # "seedream-4.5"
DEFAULT_IMAGE_MODEL_ID = "fal-ai/bytedance/seedream/v4.5/text-to-image"


class AssetService:
    """
    素材服务类
    
    提供统一的素材管理功能：
    - CRUD 操作
    - 关联查询
    - 版本管理
    - 文件管理
    """
    
    def __init__(self, session: Optional[Session] = None):
        """
        初始化素材服务
        
        Args:
            session: 数据库会话，如果不提供则自动创建
        """
        self._session = session
        self._own_session = session is None
    
    @property
    def session(self) -> Session:
        """获取数据库会话"""
        if self._session is None:
            db = get_database()
            self._session = db.get_session()
        return self._session
    
    def close(self):
        """关闭会话"""
        if self._own_session and self._session:
            self._session.close()
            self._session = None
    
    # ============ 素材 CRUD ============
    
    def create_asset(self, data: AssetCreate) -> Asset:
        """
        创建素材记录
        
        Args:
            data: 创建素材请求数据
            
        Returns:
            创建的素材对象
        """
        asset = Asset(
            id=str(uuid.uuid4()),
            asset_type=data.asset_type.value if isinstance(data.asset_type, AssetType) else data.asset_type,
            asset_subtype=data.asset_subtype.value if isinstance(data.asset_subtype, AssetSubtype) else data.asset_subtype,
            asset_category=data.asset_category,
            owner_type=data.owner_type,
            owner_id=data.owner_id,
            project_id=data.project_id,
            analysis_id=data.analysis_id,
            file_path=data.file_path,
            file_url=data.file_url,
            file_format=data.file_format,
            width=data.width,
            height=data.height,
            aspect_ratio=data.aspect_ratio,
            generation_mode=data.generation_mode.value if data.generation_mode else None,
            model_id=data.model_id,
            model_version=data.model_version,
            prompt_cn=data.prompt_cn,
            prompt_en=data.prompt_en,
            negative_prompt=data.negative_prompt,
            style_anchor=data.style_anchor,
            status=AssetStatus.PENDING.value,
        )
        
        if data.generation_params:
            asset.generation_params = json.dumps(data.generation_params)
        
        if data.tags:
            asset.tags = data.tags
        
        self.session.add(asset)
        self.session.commit()
        self.session.refresh(asset)
        
        return asset
    
    def get_asset(self, asset_id: str) -> Optional[Asset]:
        """
        获取素材
        
        Args:
            asset_id: 素材ID
            
        Returns:
            素材对象，不存在返回 None
        """
        return self.session.query(Asset).filter(Asset.id == asset_id).first()
    
    def get_asset_with_links(self, asset_id: str) -> Tuple[Optional[Asset], List[AssetEntityLink]]:
        """
        获取素材及其关联信息
        
        Args:
            asset_id: 素材ID
            
        Returns:
            (素材对象, 关联列表)
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return None, []
        
        links = self.session.query(AssetEntityLink).filter(
            AssetEntityLink.asset_id == asset_id
        ).all()
        
        return asset, links
    
    def update_asset(self, asset_id: str, data: AssetUpdate) -> Optional[Asset]:
        """
        更新素材
        
        Args:
            asset_id: 素材ID
            data: 更新数据
            
        Returns:
            更新后的素材对象
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return None
        
        update_dict = data.model_dump(exclude_none=True)
        
        for key, value in update_dict.items():
            if key == 'status' and isinstance(value, AssetStatus):
                value = value.value
            if key == 'tags':
                asset.tags = value
            elif key == 'metadata':
                asset.extra_metadata = value
            elif hasattr(asset, key):
                setattr(asset, key, value)
        
        asset.updated_at = datetime.utcnow()
        self.session.commit()
        self.session.refresh(asset)
        
        return asset
    
    def delete_asset(self, asset_id: str, delete_file: bool = False) -> Tuple[bool, List[str]]:
        """
        删除素材
        
        Args:
            asset_id: 素材ID
            delete_file: 是否同时删除文件
            
        Returns:
            (是否成功, 删除的文件列表)
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return False, []
        
        deleted_files = []
        
        if delete_file:
            # 删除主文件
            if asset.file_path and os.path.exists(asset.file_path):
                try:
                    os.remove(asset.file_path)
                    deleted_files.append(asset.file_path)
                except Exception:
                    pass
            
            # 删除缩略图
            if asset.thumbnail_path and os.path.exists(asset.thumbnail_path):
                try:
                    os.remove(asset.thumbnail_path)
                    deleted_files.append(asset.thumbnail_path)
                except Exception:
                    pass
        
        self.session.delete(asset)
        self.session.commit()
        
        return True, deleted_files
    
    def list_assets(self, params: AssetQueryParams) -> Tuple[List[Asset], int]:
        """
        查询素材列表
        
        Args:
            params: 查询参数
            
        Returns:
            (素材列表, 总数)
        """
        query = self.session.query(Asset)
        
        # 应用过滤条件
        if params.asset_type:
            query = query.filter(Asset.asset_type == params.asset_type.value)
        if params.asset_subtype:
            query = query.filter(Asset.asset_subtype == params.asset_subtype.value)
        if params.asset_category:
            query = query.filter(Asset.asset_category == params.asset_category)
        if params.owner_type:
            query = query.filter(Asset.owner_type == params.owner_type)
        if params.owner_id is not None:
            query = query.filter(Asset.owner_id == params.owner_id)
        if params.analysis_id:
            query = query.filter(Asset.analysis_id == params.analysis_id)
        if params.status:
            query = query.filter(Asset.status == params.status.value)
        if params.is_current is not None:
            query = query.filter(Asset.is_current == params.is_current)
        
        # 获取总数
        total = query.count()
        
        # 排序和分页
        query = query.order_by(desc(Asset.created_at))
        query = query.offset(params.offset).limit(params.limit)
        
        return query.all(), total
    
    # ============ 关联管理 ============
    
    def create_entity_link(self, data: AssetEntityLinkCreate) -> AssetEntityLink:
        """
        创建素材-实体关联
        
        Args:
            data: 关联创建数据
            
        Returns:
            创建的关联对象
        """
        link = AssetEntityLink(
            asset_id=data.asset_id,
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            relation_type=data.relation_type.value if isinstance(data.relation_type, RelationType) else data.relation_type,
            confidence=data.confidence,
            position_hint=data.position_hint,
        )
        
        if data.metadata:
            link.extra_metadata = data.metadata
        
        self.session.add(link)
        self.session.commit()
        self.session.refresh(link)
        
        return link
    
    def get_entity_links(
        self,
        entity_type: str,
        entity_id: int,
        relation_type: Optional[str] = None
    ) -> List[AssetEntityLink]:
        """
        获取实体的所有关联
        
        Args:
            entity_type: 实体类型
            entity_id: 实体ID
            relation_type: 可选的关联类型过滤
            
        Returns:
            关联列表
        """
        query = self.session.query(AssetEntityLink).filter(
            AssetEntityLink.entity_type == entity_type,
            AssetEntityLink.entity_id == entity_id
        )
        
        if relation_type:
            query = query.filter(AssetEntityLink.relation_type == relation_type)
        
        return query.all()
    
    def get_assets_by_entity(
        self,
        entity_type: str,
        entity_id: int,
        relation_type: Optional[str] = None,
        current_only: bool = True
    ) -> List[Asset]:
        """
        获取实体关联的所有素材
        
        Args:
            entity_type: 实体类型
            entity_id: 实体ID
            relation_type: 可选的关联类型过滤
            current_only: 是否只返回当前版本
            
        Returns:
            素材列表
        """
        links = self.get_entity_links(entity_type, entity_id, relation_type)
        asset_ids = [link.asset_id for link in links]
        
        if not asset_ids:
            return []
        
        query = self.session.query(Asset).filter(Asset.id.in_(asset_ids))
        
        if current_only:
            query = query.filter(Asset.is_current == True)
        
        return query.all()
    
    def delete_entity_link(
        self,
        asset_id: str,
        entity_type: str,
        entity_id: int,
        relation_type: str
    ) -> bool:
        """
        删除素材-实体关联
        
        Returns:
            是否成功删除
        """
        link = self.session.query(AssetEntityLink).filter(
            AssetEntityLink.asset_id == asset_id,
            AssetEntityLink.entity_type == entity_type,
            AssetEntityLink.entity_id == entity_id,
            AssetEntityLink.relation_type == relation_type
        ).first()
        
        if link:
            self.session.delete(link)
            self.session.commit()
            return True
        
        return False
    
    # ============ 版本管理 ============
    
    def create_new_version(self, parent_asset_id: str, data: AssetCreate) -> Optional[Asset]:
        """
        创建素材的新版本
        
        Args:
            parent_asset_id: 父版本素材ID
            data: 新版本数据
            
        Returns:
            新版本素材对象
        """
        parent = self.get_asset(parent_asset_id)
        if not parent:
            return None
        
        # 将父版本标记为非当前
        parent.is_current = False
        
        # 创建新版本
        new_asset = self.create_asset(data)
        new_asset.parent_id = parent_asset_id
        new_asset.version = parent.version + 1
        new_asset.is_current = True
        
        self.session.commit()
        self.session.refresh(new_asset)
        
        return new_asset
    
    def get_version_history(self, asset_id: str) -> List[Asset]:
        """
        获取素材的版本历史
        
        Args:
            asset_id: 素材ID（任何版本）
            
        Returns:
            版本历史列表（从新到旧）
        """
        # 找到当前版本
        asset = self.get_asset(asset_id)
        if not asset:
            return []
        
        # 找到所有相关版本
        versions = []
        
        # 向上查找所有祖先
        current = asset
        while current:
            versions.append(current)
            if current.parent_id:
                current = self.get_asset(current.parent_id)
            else:
                break
        
        # 向下查找所有后代
        children = self.session.query(Asset).filter(
            Asset.parent_id == asset_id
        ).order_by(desc(Asset.version)).all()
        
        versions = children + versions
        versions.sort(key=lambda x: x.version, reverse=True)
        
        return versions
    
    def set_current_version(self, asset_id: str) -> Optional[Asset]:
        """
        设置素材为当前版本
        
        Args:
            asset_id: 要设为当前的素材ID
            
        Returns:
            设置后的素材对象
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return None
        
        # 获取同系列的所有版本
        history = self.get_version_history(asset_id)
        
        # 将所有版本设为非当前
        for v in history:
            v.is_current = False
        
        # 设置指定版本为当前
        asset.is_current = True
        
        self.session.commit()
        self.session.refresh(asset)
        
        return asset
    
    # ============ 角色素材视图 ============
    
    def get_character_asset_view(self, character_id: int) -> Optional[CharacterAssetView]:
        """
        获取角色的完整素材视图
        
        Args:
            character_id: 角色ID
            
        Returns:
            角色素材视图
        """
        # 获取角色信息
        character = self.session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return None
        
        # 获取角色自己的素材
        own_assets = self.session.query(Asset).filter(
            Asset.owner_type == 'character',
            Asset.owner_id == character_id,
            Asset.is_current == True
        ).all()
        
        # 按类别分组
        own_by_category: Dict[str, List[AssetInfo]] = {}
        for asset in own_assets:
            cat = asset.asset_category
            if cat not in own_by_category:
                own_by_category[cat] = []
            own_by_category[cat].append(self._asset_to_info(asset))
        
        # 获取角色出镜的素材
        appearance_links = self.session.query(AssetEntityLink).filter(
            AssetEntityLink.entity_type == 'character',
            AssetEntityLink.entity_id == character_id,
            AssetEntityLink.relation_type == 'appears_in'
        ).all()
        
        appearance_asset_ids = [link.asset_id for link in appearance_links]
        appearance_assets = []
        if appearance_asset_ids:
            appearance_assets = self.session.query(Asset).filter(
                Asset.id.in_(appearance_asset_ids),
                Asset.is_current == True
            ).all()
        
        # 统计信息
        stats = {
            "own_image_count": len([a for a in own_assets if a.asset_type == 'image']),
            "own_video_count": len([a for a in own_assets if a.asset_type == 'video']),
            "own_audio_count": len([a for a in own_assets if a.asset_type == 'audio']),
            "appearance_count": len(appearance_assets),
            "total_versions": self.session.query(Asset).filter(
                Asset.owner_type == 'character',
                Asset.owner_id == character_id
            ).count()
        }
        
        return CharacterAssetView(
            character_id=character_id,
            character_name=character.name,
            own_assets=own_by_category,
            appearances=[self._asset_to_info(a) for a in appearance_assets],
            statistics=stats
        )
    
    # ============ 镜头素材视图 ============
    
    def get_shot_asset_view(self, shot_id: int) -> Optional[ShotAssetView]:
        """
        获取镜头的所有素材
        
        Args:
            shot_id: 镜头ID
            
        Returns:
            镜头素材视图
        """
        # 获取镜头直属素材
        shot_assets = self.session.query(Asset).filter(
            Asset.owner_type == 'shot',
            Asset.owner_id == shot_id,
            Asset.is_current == True
        ).all()
        
        # 获取该镜头中出现的角色
        shot_chars = self.session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).all()
        
        # 获取这些角色的参考图片
        character_refs: Dict[str, AssetInfo] = {}
        for sc in shot_chars:
            if sc.character_id:
                char_portrait = self.session.query(Asset).filter(
                    Asset.owner_type == 'character',
                    Asset.owner_id == sc.character_id,
                    Asset.asset_category == 'portrait',
                    Asset.is_current == True
                ).first()
                if char_portrait:
                    character_refs[sc.character_name] = self._asset_to_info(char_portrait)
        
        return ShotAssetView(
            shot_id=shot_id,
            images=[self._asset_to_info(a) for a in shot_assets if a.asset_type == 'image'],
            videos=[self._asset_to_info(a) for a in shot_assets if a.asset_type == 'video'],
            audios=[self._asset_to_info(a) for a in shot_assets if a.asset_type == 'audio'],
            character_references=character_refs,
            characters_in_shot=[sc.character_name for sc in shot_chars]
        )
    
    # ============ 提示词模板 ============
    
    def create_prompt_template(self, data: PromptTemplateCreate) -> PromptTemplate:
        """创建提示词模板"""
        template = PromptTemplate(
            id=str(uuid.uuid4()),
            name=data.name,
            asset_type=data.asset_type.value if isinstance(data.asset_type, AssetType) else data.asset_type,
            asset_subtype=data.asset_subtype.value if data.asset_subtype and isinstance(data.asset_subtype, AssetSubtype) else data.asset_subtype,
            asset_category=data.asset_category,
            template_cn=data.template_cn,
            template_en=data.template_en,
            negative_template=data.negative_template,
            recommended_model=data.recommended_model,
            is_default=data.is_default,
        )
        
        if data.variables:
            template.variables = data.variables
        if data.recommended_params:
            template.recommended_params = data.recommended_params
        
        self.session.add(template)
        self.session.commit()
        self.session.refresh(template)
        
        return template
    
    def get_prompt_template(self, template_id: str) -> Optional[PromptTemplate]:
        """获取提示词模板"""
        return self.session.query(PromptTemplate).filter(
            PromptTemplate.id == template_id
        ).first()
    
    def list_prompt_templates(
        self,
        asset_type: Optional[str] = None,
        asset_subtype: Optional[str] = None,
        asset_category: Optional[str] = None,
        active_only: bool = True
    ) -> List[PromptTemplate]:
        """获取提示词模板列表"""
        query = self.session.query(PromptTemplate)
        
        if asset_type:
            query = query.filter(PromptTemplate.asset_type == asset_type)
        if asset_subtype:
            query = query.filter(PromptTemplate.asset_subtype == asset_subtype)
        if asset_category:
            query = query.filter(PromptTemplate.asset_category == asset_category)
        if active_only:
            query = query.filter(PromptTemplate.is_active == True)
        
        return query.order_by(desc(PromptTemplate.is_default), PromptTemplate.name).all()
    
    def get_default_template(
        self,
        asset_type: str,
        asset_subtype: Optional[str] = None,
        asset_category: Optional[str] = None
    ) -> Optional[PromptTemplate]:
        """获取默认提示词模板"""
        query = self.session.query(PromptTemplate).filter(
            PromptTemplate.asset_type == asset_type,
            PromptTemplate.is_default == True,
            PromptTemplate.is_active == True
        )
        
        if asset_subtype:
            query = query.filter(PromptTemplate.asset_subtype == asset_subtype)
        if asset_category:
            query = query.filter(PromptTemplate.asset_category == asset_category)
        
        return query.first()
    
    # ============ 角色图片历史方法 ============
    
    def get_character_image_history(
        self,
        character_id: int,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        获取角色的图片历史记录
        
        Args:
            character_id: 角色ID
            category: 图片类别过滤（可选，默认返回所有类别）
            
        Returns:
            包含历史记录的字典
        """
        # 获取角色信息
        character = self.session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return {
                "success": False,
                "error": f"角色不存在: {character_id}",
                "history": []
            }
        
        # 构建查询
        query = self.session.query(Asset).filter(
            Asset.owner_type == "character",
            Asset.owner_id == character_id,
            Asset.asset_type == AssetType.IMAGE.value,
        )
        
        if category:
            query = query.filter(Asset.asset_category == category)
        
        # 按版本降序排列
        assets = query.order_by(desc(Asset.version)).all()
        
        # 找到当前版本
        current_asset = next((a for a in assets if a.is_current), None)
        current_version = current_asset.version if current_asset else None
        
        return {
            "success": True,
            "character_id": character_id,
            "character_name": character.name,
            "current_version": current_version,
            "total_versions": len(assets),
            "history": [self._asset_to_info(a) for a in assets]
        }
    
    def set_character_image_version(
        self,
        character_id: int,
        asset_id: str,
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """
        设置角色的当前图片版本
        
        Args:
            character_id: 角色ID
            asset_id: 要设为当前的素材ID
            
        Returns:
            (Asset对象, 错误信息)
        """
        # 获取目标素材
        target_asset = self.get_asset(asset_id)
        if not target_asset:
            return None, f"素材不存在: {asset_id}"
        
        if target_asset.owner_type != "character" or target_asset.owner_id != character_id:
            return None, f"素材 {asset_id} 不属于角色 {character_id}"
        
        # 获取该角色同类别的所有素材
        all_assets = self.session.query(Asset).filter(
            Asset.owner_type == "character",
            Asset.owner_id == character_id,
            Asset.asset_category == target_asset.asset_category,
            Asset.asset_type == AssetType.IMAGE.value,
        ).all()
        
        # 将所有版本设为非当前
        for asset in all_assets:
            asset.is_current = False
        
        # 设置目标版本为当前
        target_asset.is_current = True
        
        # 同步更新 Character 表
        character = self.session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if character:
            character.front_image_url = target_asset.file_url
            character.front_image_path = target_asset.file_path
            character.image_status = target_asset.status
            character.generated_at = target_asset.created_at
        
        self.session.commit()
        self.session.refresh(target_asset)
        
        return target_asset, None
    
    def delete_character_image_version(
        self,
        character_id: int,
        asset_id: str,
        delete_file: bool = False,
    ) -> Tuple[bool, Optional[str]]:
        """
        删除角色的某个图片版本
        
        Args:
            character_id: 角色ID
            asset_id: 要删除的素材ID
            delete_file: 是否同时删除文件
            
        Returns:
            (是否成功, 错误信息)
        """
        # 获取目标素材
        target_asset = self.get_asset(asset_id)
        if not target_asset:
            return False, f"素材不存在: {asset_id}"
        
        if target_asset.owner_type != "character" or target_asset.owner_id != character_id:
            return False, f"素材 {asset_id} 不属于角色 {character_id}"
        
        was_current = target_asset.is_current
        
        # 删除素材
        success, deleted_files = self.delete_asset(asset_id, delete_file)
        
        if not success:
            return False, "删除失败"
        
        # 如果删除的是当前版本，需要设置新的当前版本
        if was_current:
            # 找到最新的一个版本设为当前
            latest = self.session.query(Asset).filter(
                Asset.owner_type == "character",
                Asset.owner_id == character_id,
                Asset.asset_category == target_asset.asset_category,
                Asset.asset_type == AssetType.IMAGE.value,
            ).order_by(desc(Asset.version)).first()
            
            if latest:
                latest.is_current = True
                
                # 同步更新 Character 表
                character = self.session.query(Character).filter(
                    Character.id == character_id
                ).first()
                
                if character:
                    character.front_image_url = latest.file_url
                    character.front_image_path = latest.file_path
                    character.image_status = latest.status
            else:
                # 没有其他版本了，清空 Character 表的图片字段
                character = self.session.query(Character).filter(
                    Character.id == character_id
                ).first()
                
                if character:
                    character.front_image_url = None
                    character.front_image_path = None
                    character.image_status = 'pending'
            
            self.session.commit()
        
        return True, None
    
    # ============ 辅助方法 ============
    
    def _asset_to_info(self, asset: Asset) -> AssetInfo:
        """将 Asset ORM 对象转换为 AssetInfo Pydantic 模型"""
        return AssetInfo(
            id=asset.id,
            asset_type=AssetType(asset.asset_type),
            asset_subtype=AssetSubtype(asset.asset_subtype),
            asset_category=asset.asset_category,
            owner_type=asset.owner_type,
            owner_id=asset.owner_id,
            project_id=asset.project_id,
            analysis_id=asset.analysis_id,
            file_path=asset.file_path,
            file_url=asset.file_url,
            file_format=asset.file_format,
            file_size=asset.file_size,
            thumbnail_path=asset.thumbnail_path,
            width=asset.width,
            height=asset.height,
            aspect_ratio=asset.aspect_ratio,
            duration_ms=asset.duration_ms,
            generation_mode=asset.generation_mode,
            model_id=asset.model_id,
            model_version=asset.model_version,
            prompt_cn=asset.prompt_cn,
            prompt_en=asset.prompt_en,
            negative_prompt=asset.negative_prompt,
            style_anchor=asset.style_anchor,
            generation_params=asset.generation_params_dict,
            generation_time_ms=asset.generation_time_ms,
            version=asset.version,
            is_current=asset.is_current,
            parent_id=asset.parent_id,
            status=AssetStatus(asset.status),
            error_message=asset.error_message,
            tags=asset.tags,
            metadata=asset.extra_metadata,
            created_by=asset.created_by,
            created_at=asset.created_at,
            updated_at=asset.updated_at,
        )
    
    def _link_to_info(self, link: AssetEntityLink) -> AssetEntityLinkInfo:
        """将 AssetEntityLink ORM 对象转换为 Pydantic 模型"""
        return AssetEntityLinkInfo(
            id=link.id,
            asset_id=link.asset_id,
            entity_type=link.entity_type,
            entity_id=link.entity_id,
            relation_type=link.relation_type,
            metadata=link.extra_metadata,
            confidence=link.confidence,
            position_hint=link.position_hint,
            created_at=link.created_at,
        )
    
    # ============ 图片生成核心方法 ============
    
    def generate_character_image(
        self,
        character_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "3:4",
        category: str = "portrait",
        prompt_override: Optional[str] = None,
        model: str = "seedream-4.5",
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """
        生成角色图片（支持版本控制）
        
        统一入口，同时更新 Asset 表和 Character 表
        每次生成新图片会创建新版本，保留历史记录
        
        Args:
            character_id: 角色ID
            analysis_uuid: 分析记录UUID
            size: 图像分辨率 (2K/4K)
            aspect_ratio: 宽高比
            category: 图片类别 (portrait/full_body等)
            prompt_override: 覆盖提示词（可选）
            model: 绘图模型 (seedream-4.5/seedream-4.0)
            
        Returns:
            (Asset对象, 错误信息)
        """
        # 1. 获取角色信息
        character = self.session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return None, f"角色不存在: character_id={character_id}"
        
        # 获取 analysis 信息
        analysis = self.session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == analysis_uuid
        ).first()
        
        if not analysis:
            return None, f"分析记录不存在: analysis_id={analysis_uuid}"
        
        analysis_db_id = analysis.id
        
        # 使用提示词
        prompt = prompt_override or character.prompt
        if not prompt:
            return None, f"角色 '{character.name}' 没有绘画提示词(prompt)"
        
        # 2. 获取模型配置
        model_id = get_model_id(model, mode="text-to-image")
        model_version = get_model_version(model)
        
        # 3. 版本控制：查找该角色现有的素材
        existing_assets = self.session.query(Asset).filter(
            Asset.owner_type == "character",
            Asset.owner_id == character_id,
            Asset.asset_category == category,
            Asset.asset_type == AssetType.IMAGE.value,
        ).order_by(desc(Asset.version)).all()
        
        # 计算新版本号
        if existing_assets:
            max_version = max(a.version for a in existing_assets)
            new_version = max_version + 1
            # 获取当前版本作为父版本
            current_asset = next((a for a in existing_assets if a.is_current), existing_assets[0])
            parent_id = current_asset.id
            # 将所有旧版本标记为非当前
            for asset in existing_assets:
                if asset.is_current:
                    asset.is_current = False
        else:
            new_version = 1
            parent_id = None
        
        # 4. 创建素材记录（状态为 generating）
        asset = Asset(
            id=str(uuid.uuid4()),
            asset_type=AssetType.IMAGE.value,
            asset_subtype=AssetSubtype.CHARACTER.value,
            asset_category=category,
            owner_type="character",
            owner_id=character_id,
            analysis_id=analysis_uuid,
            generation_mode=GenerationMode.TXT2IMG.value,
            model_id=model_id,
            model_version=model_version,
            prompt_cn=prompt,
            aspect_ratio=aspect_ratio,
            status=AssetStatus.GENERATING.value,
            version=new_version,
            is_current=True,
            parent_id=parent_id,
        )
        
        self.session.add(asset)
        self.session.commit()
        self.session.refresh(asset)
        
        # 4. 同步更新 Character 表状态
        character.image_status = 'generating'
        self.session.commit()
        
        # 5. 准备保存路径
        output_base = Path(__file__).parent.parent.parent / "output" / "character_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        # 文件名前缀
        safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in character.name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"char_{character_id}_{safe_name}_{timestamp}"
        
        # 6. 调用图像生成
        start_time = time.time()
        try:
            result_json = seedream_text_to_image.invoke({
                "prompt": prompt,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "save_path": str(output_base),
                "filename_prefix": filename_prefix,
                "model": model,
            })
            result = json.loads(result_json)
        except Exception as e:
            # 生成失败
            error_msg = str(e)
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            character.image_status = 'failed'
            character.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        generation_time_ms = int((time.time() - start_time) * 1000)
        
        # 7. 处理结果
        if not result.get("success"):
            error_msg = result.get("error", "生成失败")
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            character.image_status = 'failed'
            character.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        # 成功
        urls = result.get("urls", [])
        files = result.get("files", [])
        seed = result.get("seed")
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 更新 Asset
        asset.status = AssetStatus.COMPLETED.value
        asset.file_url = image_url
        asset.file_path = image_path
        asset.file_format = "png"
        asset.generation_time_ms = generation_time_ms
        asset.generation_params = json.dumps({
            "size": size,
            "aspect_ratio": aspect_ratio,
            "seed": seed,
        })
        
        # 8. 同步更新 Character 表（保持兼容性）
        character.image_status = 'completed'
        character.front_image_url = image_url
        character.front_image_path = image_path
        character.generation_params = json.dumps({
            "model": model,
            "model_id": model_id,
            "model_version": model_version,
            "size": size,
            "aspect_ratio": aspect_ratio,
            "prompt": prompt,
            "seed": seed,
            "asset_id": asset.id,  # 关联素材ID
        }, ensure_ascii=False)
        character.generated_at = datetime.utcnow()
        
        self.session.commit()
        self.session.refresh(asset)
        
        return asset, None
    
    def generate_scene_image(
        self,
        scene_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "16:9",
        prompt_override: Optional[str] = None,
        model: str = "seedream-4.5",
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """
        生成场景图片
        
        Args:
            scene_id: 场景ID
            analysis_uuid: 分析记录UUID
            size: 图像分辨率
            aspect_ratio: 宽高比
            prompt_override: 覆盖提示词
            model: 绘图模型 (seedream-4.5/seedream-4.0)
            
        Returns:
            (Asset对象, 错误信息)
        """
        # 1. 获取场景信息
        scene = self.session.query(Scene).filter(
            Scene.id == scene_id
        ).first()
        
        if not scene:
            return None, f"场景不存在: scene_id={scene_id}"
        
        # 获取 analysis 信息
        analysis = self.session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == analysis_uuid
        ).first()
        
        if not analysis:
            return None, f"分析记录不存在: analysis_id={analysis_uuid}"
        
        analysis_db_id = analysis.id
        
        prompt = prompt_override or scene.prompt
        if not prompt:
            return None, f"场景 '{scene.name}' 没有绘画提示词(prompt)"
        
        # 2. 获取模型配置
        model_id = get_model_id(model, mode="text-to-image")
        model_version = get_model_version(model)
        
        # 3. 创建素材记录
        asset = Asset(
            id=str(uuid.uuid4()),
            asset_type=AssetType.IMAGE.value,
            asset_subtype=AssetSubtype.SCENE.value,
            asset_category="background",
            owner_type="scene",
            owner_id=scene_id,
            analysis_id=analysis_uuid,
            generation_mode=GenerationMode.TXT2IMG.value,
            model_id=model_id,
            model_version=model_version,
            prompt_cn=prompt,
            aspect_ratio=aspect_ratio,
            status=AssetStatus.GENERATING.value,
        )
        
        self.session.add(asset)
        self.session.commit()
        self.session.refresh(asset)
        
        # 4. 更新 Scene 表状态
        scene.image_status = 'generating'
        self.session.commit()
        
        # 5. 准备保存路径
        output_base = Path(__file__).parent.parent.parent / "output" / "scene_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in scene.name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"scene_{scene_id}_{safe_name}_{timestamp}"
        
        # 6. 调用图像生成
        start_time = time.time()
        try:
            result_json = seedream_text_to_image.invoke({
                "prompt": prompt,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "save_path": str(output_base),
                "filename_prefix": filename_prefix,
                "model": model,
            })
            result = json.loads(result_json)
        except Exception as e:
            error_msg = str(e)
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            scene.image_status = 'failed'
            scene.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        generation_time_ms = int((time.time() - start_time) * 1000)
        
        if not result.get("success"):
            error_msg = result.get("error", "生成失败")
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            scene.image_status = 'failed'
            scene.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        # 成功
        urls = result.get("urls", [])
        files = result.get("files", [])
        seed = result.get("seed")
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 更新 Asset
        asset.status = AssetStatus.COMPLETED.value
        asset.file_url = image_url
        asset.file_path = image_path
        asset.file_format = "png"
        asset.generation_time_ms = generation_time_ms
        asset.generation_params = json.dumps({
            "size": size,
            "aspect_ratio": aspect_ratio,
            "seed": seed,
        })
        
        # 7. 同步更新 Scene 表
        scene.image_status = 'completed'
        scene.image_url = image_url
        scene.image_path = image_path
        scene.generation_params = json.dumps({
            "model": model,
            "model_id": model_id,
            "model_version": model_version,
            "size": size,
            "aspect_ratio": aspect_ratio,
            "prompt": prompt,
            "seed": seed,
            "asset_id": asset.id,
        }, ensure_ascii=False)
        scene.generated_at = datetime.utcnow()
        
        self.session.commit()
        self.session.refresh(asset)
        
        return asset, None
    
    def generate_shot_image(
        self,
        shot_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "16:9",
        prompt_override: Optional[str] = None,
        reference_image_urls: Optional[List[str]] = None,
        model: str = "seedream-4.5",
        use_character_reference: bool = True,
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """
        生成分镜图片
        
        Args:
            shot_id: 镜头ID
            analysis_uuid: 分析记录UUID
            size: 图像分辨率
            aspect_ratio: 宽高比
            prompt_override: 覆盖提示词
            reference_image_urls: 参考图片URL列表（用于图生图）
            model: 绘图模型 (seedream-4.5/seedream-4.0)
            use_character_reference: 是否自动获取角色参考图（默认True）
            
        Returns:
            (Asset对象, 错误信息)
        """
        # 1. 获取镜头信息
        shot = self.session.query(StoryboardShot).filter(
            StoryboardShot.id == shot_id
        ).first()
        
        if not shot:
            return None, f"镜头不存在: shot_id={shot_id}"
        
        # 获取 analysis 信息
        analysis = self.session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == analysis_uuid
        ).first()
        
        if not analysis:
            return None, f"分析记录不存在: analysis_id={analysis_uuid}"
        
        analysis_db_id = analysis.id
        
        prompt = prompt_override or shot.image_prompt
        if not prompt:
            return None, f"镜头没有绘画提示词(image_prompt)"
        
        # ========== 新增：自动查找角色参考图片 ==========
        character_ref_urls = []
        found_characters = []
        
        if use_character_reference and not reference_image_urls:
            # 查询镜头包含的角色
            shot_chars = self.session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot_id
            ).all()
            
            for sc in shot_chars:
                char_id = sc.character_id
                char_name = sc.character_name
                
                # 如果 character_id 为空，根据 character_name 查找角色
                if not char_id and char_name:
                    character = self.session.query(Character).filter(
                        Character.analysis_id == analysis_db_id,
                        Character.name == char_name
                    ).first()
                    if character:
                        char_id = character.id
                        # 更新 ShotCharacter 的 character_id
                        sc.character_id = char_id
                
                if char_id:
                    # 获取角色的参考图片
                    character = self.session.query(Character).filter(
                        Character.id == char_id
                    ).first()
                    
                    if character:
                        # 优先使用本地路径（更稳定），其次使用 URL
                        ref_image = character.front_image_path or character.front_image_url
                        if ref_image and character.image_status == 'completed':
                            character_ref_urls.append(ref_image)
                            found_characters.append(character.name)
            
            # 提交 character_id 的更新
            if shot_chars:
                self.session.commit()
            
            # 如果找到角色参考图，使用它们
            if character_ref_urls:
                reference_image_urls = character_ref_urls
                print(f"🎭 镜头 {shot_id} 找到 {len(character_ref_urls)} 个角色参考图: {', '.join(found_characters)}")
            else:
                print(f"📷 镜头 {shot_id} 未找到角色参考图，将使用文生图模式")
        # ========== 结束：自动查找角色参考图片 ==========
        
        # 判断生成模式
        generation_mode = GenerationMode.TXT2IMG.value
        if reference_image_urls:
            generation_mode = GenerationMode.IMG2IMG.value
        
        # 2. 获取模型配置
        model_id = get_model_id(model, mode="text-to-image" if not reference_image_urls else "edit")
        model_version_str = get_model_version(model)
        
        # 3. 创建素材记录
        asset = Asset(
            id=str(uuid.uuid4()),
            asset_type=AssetType.IMAGE.value,
            asset_subtype=AssetSubtype.SHOT.value,
            asset_category="keyframe",
            owner_type="shot",
            owner_id=shot_id,
            analysis_id=analysis_uuid,
            generation_mode=generation_mode,
            model_id=model_id,
            model_version=model_version_str,
            prompt_cn=prompt,
            aspect_ratio=aspect_ratio,
            status=AssetStatus.GENERATING.value,
        )
        
        self.session.add(asset)
        self.session.commit()
        self.session.refresh(asset)
        
        # 4. 更新 Shot 表状态
        shot.image_status = 'generating'
        self.session.commit()
        
        # 5. 准备保存路径
        output_base = Path(__file__).parent.parent.parent / "output" / "shot_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"shot_{shot_id}_{timestamp}"
        
        # 6. 调用图像生成
        start_time = time.time()
        try:
            if reference_image_urls:
                # 图生图
                result_json = seedream_image_to_image.invoke({
                    "prompt": prompt,
                    "reference_images": "|".join(reference_image_urls),
                    "size": size,
                    "aspect_ratio": aspect_ratio,
                    "save_path": str(output_base),
                    "filename_prefix": filename_prefix,
                    "model": model,
                })
            else:
                # 文生图
                result_json = seedream_text_to_image.invoke({
                    "prompt": prompt,
                    "size": size,
                    "aspect_ratio": aspect_ratio,
                    "save_path": str(output_base),
                    "filename_prefix": filename_prefix,
                    "model": model,
                })
            result = json.loads(result_json)
        except Exception as e:
            error_msg = str(e)
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            shot.image_status = 'failed'
            shot.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        generation_time_ms = int((time.time() - start_time) * 1000)
        
        if not result.get("success"):
            error_msg = result.get("error", "生成失败")
            asset.status = AssetStatus.FAILED.value
            asset.error_message = error_msg
            shot.image_status = 'failed'
            shot.generation_params = json.dumps({"error": error_msg}, ensure_ascii=False)
            self.session.commit()
            return None, error_msg
        
        # 成功
        urls = result.get("urls", [])
        files = result.get("files", [])
        seed = result.get("seed")
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 更新 Asset
        asset.status = AssetStatus.COMPLETED.value
        asset.file_url = image_url
        asset.file_path = image_path
        asset.file_format = "png"
        asset.generation_time_ms = generation_time_ms
        asset.generation_params = json.dumps({
            "size": size,
            "aspect_ratio": aspect_ratio,
            "seed": seed,
            "reference_images": reference_image_urls,
        })
        
        # 7. 同步更新 Shot 表
        shot.image_status = 'completed'
        shot.image_url = image_url
        shot.image_path = image_path
        shot.generation_params = json.dumps({
            "model": model,
            "model_id": model_id,
            "model_version": model_version_str,
            "size": size,
            "aspect_ratio": aspect_ratio,
            "prompt": prompt,
            "seed": seed,
            "asset_id": asset.id,
        }, ensure_ascii=False)
        shot.generated_at = datetime.utcnow()
        
        self.session.commit()
        self.session.refresh(asset)
        
        # 7. 创建角色关联（如果镜头包含角色）
        shot_chars = self.session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).all()
        
        links_created = False
        for sc in shot_chars:
            char_id = sc.character_id
            
            # 如果 character_id 为空，尝试根据 character_name 查找角色
            if not char_id and sc.character_name:
                character = self.session.query(Character).filter(
                    Character.analysis_id == analysis_db_id,
                    Character.name == sc.character_name
                ).first()
                
                if character:
                    char_id = character.id
                    # 同时更新 ShotCharacter 的 character_id 以便后续使用
                    sc.character_id = char_id
            
            if char_id:
                link = AssetEntityLink(
                    asset_id=asset.id,
                    entity_type="character",
                    entity_id=char_id,
                    relation_type=RelationType.APPEARS_IN.value,
                )
                link.extra_metadata = {"character_name": sc.character_name}
                self.session.add(link)
                links_created = True
        
        if links_created or shot_chars:
            self.session.commit()
        
        return asset, None
    
    async def generate_character_image_async(
        self,
        character_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "3:4",
        category: str = "portrait",
        prompt_override: Optional[str] = None,
        model: str = "seedream-4.5",
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """异步版本的角色图片生成"""
        return await asyncio.to_thread(
            self.generate_character_image,
            character_id, analysis_uuid, size, aspect_ratio, category, prompt_override, model
        )
    
    async def generate_scene_image_async(
        self,
        scene_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "16:9",
        prompt_override: Optional[str] = None,
        model: str = "seedream-4.5",
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """异步版本的场景图片生成"""
        return await asyncio.to_thread(
            self.generate_scene_image,
            scene_id, analysis_uuid, size, aspect_ratio, prompt_override, model
        )
    
    async def generate_shot_image_async(
        self,
        shot_id: int,
        analysis_uuid: str,
        size: str = "2K",
        aspect_ratio: str = "16:9",
        prompt_override: Optional[str] = None,
        reference_image_urls: Optional[List[str]] = None,
        model: str = "seedream-4.5",
        use_character_reference: bool = True,
    ) -> Tuple[Optional[Asset], Optional[str]]:
        """异步版本的镜头图片生成"""
        return await asyncio.to_thread(
            self.generate_shot_image,
            shot_id, analysis_uuid, size, aspect_ratio, prompt_override, reference_image_urls, model, use_character_reference
        )


# ============ 全局服务实例 ============

_asset_service: Optional[AssetService] = None


def get_asset_service() -> AssetService:
    """获取全局 AssetService 实例"""
    global _asset_service
    if _asset_service is None:
        _asset_service = AssetService()
    return _asset_service

