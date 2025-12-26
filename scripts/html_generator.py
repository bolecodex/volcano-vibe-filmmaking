#!/usr/bin/env python3
"""
HTML Generator for Worldbuilding Data Visualization

Generates an interactive HTML page from worldbuilding JSON data.
Uses Bootstrap 5 for responsive styling.
"""

import json
import html
from typing import Dict, Any, Optional, List
from pathlib import Path


class HTMLGenerator:
    """Generates HTML visualization from worldbuilding data"""
    
    def __init__(self, worldbuilding_data: Dict[str, Any], novel_title: str):
        """
        Initialize generator.
        
        Args:
            worldbuilding_data: The worldbuilding JSON data
            novel_title: Title of the novel for display
        """
        self.data = worldbuilding_data
        self.novel_title = novel_title
        self._html_content: Optional[str] = None
    
    def generate(self) -> str:
        """
        Generate complete HTML content.
        
        Returns:
            Complete HTML string
        """
        sections = [
            self._generate_header(),
            self._generate_styles(),
            self._generate_body_start(),
            self._generate_title_section(),
            self._generate_search_section(),
            self._generate_stats_section(),
            self._generate_tabs_start(),
            self._generate_overview_tab(),
            self._generate_era_section(),
            self._generate_geography_section(),
            self._generate_society_section(),
            self._generate_power_system_section(),
            self._generate_factions_section(),
            self._generate_locations_section(),
            self._generate_artifacts_section(),
            self._generate_visual_guidelines_section(),
            self._generate_tabs_end(),
            self._generate_json_embed(),
            self._generate_scripts(),
            self._generate_footer()
        ]
        
        self._html_content = '\n'.join(sections)
        return self._html_content
    
    def _escape(self, text: Any) -> str:
        """Escape HTML special characters"""
        if text is None:
            return ''
        return html.escape(str(text))
    
    def _get_worldbuilding(self) -> Dict[str, Any]:
        """Get worldbuilding_data section - handles both nested and flat structures"""
        # Support both nested structure (with worldbuilding_data key) and flat structure
        if 'worldbuilding_data' in self.data:
            return self.data.get('worldbuilding_data', {})
        # If no worldbuilding_data key, assume the data is at root level
        return self.data
    
    def _generate_header(self) -> str:
        """Generate HTML header"""
        return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>《{self._escape(self.novel_title)}》世界观数据查看器</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.10.0/font/bootstrap-icons.css" rel="stylesheet">
</head>'''

    def _generate_styles(self) -> str:
        """Generate CSS styles"""
        return '''<style>
    body {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        min-height: 100vh;
        font-family: 'Microsoft YaHei', '微软雅黑', sans-serif;
    }
    .container-fluid {
        padding: 20px;
    }
    .card {
        background: rgba(255, 255, 255, 0.95);
        backdrop-filter: blur(10px);
        border: none;
        border-radius: 15px;
        box-shadow: 0 8px 32px rgba(31, 38, 135, 0.37);
        margin-bottom: 20px;
    }
    .card-header {
        background: linear-gradient(45deg, #1e3c72, #2a5298);
        color: white;
        border-radius: 15px 15px 0 0 !important;
        border: none;
    }
    .nav-tabs .nav-link {
        color: #495057;
        border: none;
        border-radius: 10px 10px 0 0;
    }
    .nav-tabs .nav-link.active {
        background: linear-gradient(45deg, #667eea, #764ba2);
        color: white;
        border: none;
    }
    .json-value {
        background: #f8f9fa;
        padding: 8px 12px;
        border-radius: 6px;
        margin: 2px 0;
        font-family: 'Consolas', 'Monaco', monospace;
        font-size: 0.9em;
    }
    .location-card {
        border-left: 4px solid #667eea;
        background: linear-gradient(135deg, rgba(255,255,255,0.9) 0%, rgba(255,255,255,0.7) 100%);
    }
    .power-system-card {
        border-left: 4px solid #764ba2;
        background: linear-gradient(135deg, rgba(255,255,255,0.9) 0%, rgba(255,255,255,0.7) 100%);
    }
    .faction-card {
        border-left: 4px solid #2a5298;
        background: linear-gradient(135deg, rgba(255,255,255,0.9) 0%, rgba(255,255,255,0.7) 100%);
    }
    .artifact-card {
        border-left: 4px solid #1e3c72;
        background: linear-gradient(135deg, rgba(255,255,255,0.9) 0%, rgba(255,255,255,0.7) 100%);
    }
    .search-container {
        background: rgba(255, 255, 255, 0.95);
        backdrop-filter: blur(10px);
        border-radius: 15px;
        padding: 20px;
        margin-bottom: 20px;
        box-shadow: 0 8px 32px rgba(31, 38, 135, 0.37);
    }
    .btn-custom {
        background: linear-gradient(45deg, #667eea, #764ba2);
        border: none;
        color: white;
        border-radius: 25px;
        padding: 10px 20px;
        transition: all 0.3s ease;
    }
    .btn-custom:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        color: white;
    }
    .stat-card {
        text-align: center;
        background: linear-gradient(45deg, #667eea, #764ba2);
        color: white;
        border-radius: 15px;
        padding: 20px;
        margin-bottom: 20px;
    }
    .badge-custom {
        background: linear-gradient(45deg, #764ba2, #667eea);
        color: white;
    }
    .timeline-item {
        position: relative;
        padding-left: 30px;
        margin-bottom: 20px;
    }
    .timeline-item::before {
        content: '';
        position: absolute;
        left: 0;
        top: 0;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        background: linear-gradient(45deg, #667eea, #764ba2);
    }
    .timeline-item::after {
        content: '';
        position: absolute;
        left: 5px;
        top: 12px;
        width: 2px;
        height: calc(100% + 8px);
        background: linear-gradient(45deg, #667eea, #764ba2);
    }
    .timeline-item:last-child::after {
        display: none;
    }
    .color-palette {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
    }
    .color-sample {
        width: 40px;
        height: 40px;
        border-radius: 8px;
        border: 2px solid white;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        cursor: pointer;
    }
    .color-sample:hover {
        transform: scale(1.1);
    }
    .searchable {
        transition: opacity 0.3s ease;
    }
    .searchable.hidden {
        display: none !important;
    }
</style>'''

    def _generate_body_start(self) -> str:
        """Generate body opening tag"""
        return '''<body>
    <div class="container-fluid">'''
    
    def _generate_title_section(self) -> str:
        """Generate title section"""
        novel_type = self._get_worldbuilding().get('meta', {}).get('novel_type', '小说')
        return f'''
        <!-- 标题区域 -->
        <div class="text-center mb-5">
            <h1 class="display-4 text-white mb-3">
                <i class="bi bi-globe-americas"></i>
                《{self._escape(self.novel_title)}》世界观数据查看器
            </h1>
            <p class="lead text-white-50">{self._escape(novel_type)}小说世界观构建数据可视化</p>
        </div>'''
    
    def _generate_search_section(self) -> str:
        """Generate search functionality section"""
        return '''
        <!-- 搜索功能 -->
        <div class="search-container">
            <div class="row">
                <div class="col-md-8">
                    <input type="text" id="searchInput" class="form-control form-control-lg" 
                           placeholder="搜索世界观数据..." onkeyup="searchContent()">
                </div>
                <div class="col-md-4">
                    <button class="btn btn-custom btn-lg w-100" onclick="searchContent()">
                        <i class="bi bi-search"></i> 搜索
                    </button>
                </div>
            </div>
        </div>'''

    def _generate_stats_section(self) -> str:
        """Generate statistics cards section"""
        chapter_count = self.data.get('chapter_count', 0)
        processed_chapters = self.data.get('processed_chapters', 0)
        novel_type = self._get_worldbuilding().get('meta', {}).get('novel_type', '未知')
        num_groups = self.data.get('num_groups', 0)
        
        return f'''
        <!-- 统计卡片 -->
        <div class="row mb-4">
            <div class="col-md-3">
                <div class="stat-card">
                    <i class="bi bi-book fs-1 mb-2"></i>
                    <h3>{chapter_count}</h3>
                    <p>总章节数</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stat-card">
                    <i class="bi bi-check-circle fs-1 mb-2"></i>
                    <h3>{processed_chapters}</h3>
                    <p>处理章节数</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stat-card">
                    <i class="bi bi-collection fs-1 mb-2"></i>
                    <h3>{num_groups}</h3>
                    <p>数据分组数</p>
                </div>
            </div>
            <div class="col-md-3">
                <div class="stat-card">
                    <i class="bi bi-tag fs-1 mb-2"></i>
                    <h3>{self._escape(novel_type)}</h3>
                    <p>检测小说类型</p>
                </div>
            </div>
        </div>'''

    def _generate_tabs_start(self) -> str:
        """Generate tabs navigation start"""
        return '''
        <!-- 主要内容选项卡 -->
        <div class="card">
            <div class="card-header">
                <ul class="nav nav-tabs card-header-tabs" id="mainTabs" role="tablist">
                    <li class="nav-item" role="presentation">
                        <button class="nav-link active" id="overview-tab" data-bs-toggle="tab" 
                                data-bs-target="#overview" type="button" role="tab">
                            <i class="bi bi-house-door"></i> 概览
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="era-tab" data-bs-toggle="tab" 
                                data-bs-target="#era" type="button" role="tab">
                            <i class="bi bi-clock-history"></i> 时代
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="geography-tab" data-bs-toggle="tab" 
                                data-bs-target="#geography" type="button" role="tab">
                            <i class="bi bi-map"></i> 地理
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="society-tab" data-bs-toggle="tab" 
                                data-bs-target="#society" type="button" role="tab">
                            <i class="bi bi-people"></i> 社会
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="power-tab" data-bs-toggle="tab" 
                                data-bs-target="#power" type="button" role="tab">
                            <i class="bi bi-lightning"></i> 力量体系
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="factions-tab" data-bs-toggle="tab" 
                                data-bs-target="#factions" type="button" role="tab">
                            <i class="bi bi-flag"></i> 势力
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="locations-tab" data-bs-toggle="tab" 
                                data-bs-target="#locations" type="button" role="tab">
                            <i class="bi bi-geo-alt"></i> 地点
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="artifacts-tab" data-bs-toggle="tab" 
                                data-bs-target="#artifacts" type="button" role="tab">
                            <i class="bi bi-gem"></i> 物品
                        </button>
                    </li>
                    <li class="nav-item" role="presentation">
                        <button class="nav-link" id="visual-tab" data-bs-toggle="tab" 
                                data-bs-target="#visual" type="button" role="tab">
                            <i class="bi bi-palette"></i> 视觉指南
                        </button>
                    </li>
                </ul>
            </div>
            <div class="card-body">
                <div class="tab-content" id="mainTabContent">'''

    def _generate_overview_tab(self) -> str:
        """Generate overview tab content"""
        meta = self._get_worldbuilding().get('meta', {})
        novel_type = meta.get('novel_type', '未知')
        world_type = meta.get('world_type', '未知')
        confidence = meta.get('analysis_confidence', 0)
        chapters_per_group = self.data.get('chapters_per_group', 0)
        
        # Power system summary
        power = self._get_worldbuilding().get('power_system', {})
        power_type = power.get('system_type', '未知')
        power_name = power.get('system_name', '未知')
        power_source = power.get('power_source', '未知')
        levels_count = len(power.get('levels', []))
        
        return f'''
                    <!-- 概览选项卡 -->
                    <div class="tab-pane fade show active" id="overview" role="tabpanel">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="card location-card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-info-circle"></i> 基本信息
                                        </h5>
                                        <div class="mb-3">
                                            <strong>小说类型：</strong>
                                            <span class="badge badge-custom">{self._escape(novel_type)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>世界类型：</strong>
                                            <span class="badge badge-custom">{self._escape(world_type)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>分析置信度：</strong>
                                            <span class="json-value">{confidence}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>章节分组：</strong>
                                            <span class="json-value">{chapters_per_group} 章/组</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card power-system-card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-lightning"></i> 力量体系概览
                                        </h5>
                                        <div class="mb-3">
                                            <strong>体系类型：</strong>
                                            <span class="badge badge-custom">{self._escape(power_type)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>体系名称：</strong>
                                            <span class="json-value">{self._escape(power_name)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>力量来源：</strong>
                                            <p class="text-muted small">{self._escape(power_source)}</p>
                                        </div>
                                        <div class="mb-3">
                                            <strong>等级数量：</strong>
                                            <span class="json-value">{levels_count} 个等级</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>'''

    def _generate_era_section(self) -> str:
        """Generate era section with period type, name, and historical events timeline"""
        era = self._get_worldbuilding().get('era', {})
        period_type = era.get('period_type', '未知')
        period_name = era.get('period_name', '未知')
        time_description = era.get('time_description', '暂无描述')
        historical_events = era.get('historical_events', [])
        
        # Generate timeline items
        timeline_html = ''
        for event in historical_events:
            event_name = self._escape(event.get('name', '未知事件'))
            event_time = self._escape(event.get('time', '未知时间'))
            event_desc = self._escape(event.get('description', ''))
            event_impact = self._escape(event.get('impact', ''))
            
            timeline_html += f'''
                            <div class="timeline-item searchable">
                                <strong>{event_name}</strong>
                                <div class="text-muted small">时间: {event_time}</div>
                                <div class="text-muted small">{event_desc}</div>
                                {f'<div class="text-info small mt-1">影响: {event_impact}</div>' if event_impact else ''}
                            </div>'''
        
        if not timeline_html:
            timeline_html = '<p class="text-muted">暂无历史事件数据</p>'
        
        return f'''
                    <!-- 时代选项卡 -->
                    <div class="tab-pane fade" id="era" role="tabpanel">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-clock-history"></i> 时代设定
                                        </h5>
                                        <div class="mb-3">
                                            <strong>时代类型：</strong>
                                            <span class="badge badge-custom">{self._escape(period_type)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>时代名称：</strong>
                                            <span class="json-value">{self._escape(period_name)}</span>
                                        </div>
                                        <div class="mb-3">
                                            <strong>时间描述：</strong>
                                            <p class="text-muted small">{self._escape(time_description)}</p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-calendar-event"></i> 历史事件时间线
                                        </h5>
                                        <div class="timeline">
                                            {timeline_html}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>'''

    def _generate_geography_section(self) -> str:
        """Generate geography section with world scope and regions"""
        geography = self._get_worldbuilding().get('geography', {})
        world_scope = geography.get('world_scope', '暂无描述')
        main_regions = geography.get('main_regions', [])
        special_locations = geography.get('special_locations', [])
        
        # Generate regions HTML
        regions_html = ''
        for region in main_regions:
            region_name = self._escape(region.get('name', '未知区域'))
            region_type = self._escape(region.get('type', '未知'))
            region_desc = self._escape(region.get('description', ''))
            region_climate = self._escape(region.get('climate', ''))
            region_significance = self._escape(region.get('significance', ''))
            
            regions_html += f'''
                            <div class="json-value mb-3 searchable">
                                <strong>{region_name}</strong>
                                <span class="badge bg-secondary ms-2">{region_type}</span>
                                <div class="text-muted small mt-1">{region_desc}</div>
                                {f'<div class="text-info small">气候: {region_climate}</div>' if region_climate else ''}
                                {f'<div class="text-success small">重要性: {region_significance}</div>' if region_significance else ''}
                            </div>'''
        
        if not regions_html:
            regions_html = '<p class="text-muted">暂无区域数据</p>'
        
        # Generate special locations summary
        locations_summary = ''
        for loc in special_locations[:5]:  # Show first 5
            loc_name = self._escape(loc.get('name', '未知'))
            loc_type = self._escape(loc.get('type', ''))
            locations_summary += f'<span class="badge bg-primary me-1 mb-1">{loc_name}</span>'
        
        if len(special_locations) > 5:
            locations_summary += f'<span class="badge bg-secondary">+{len(special_locations) - 5} 更多</span>'
        
        return f'''
                    <!-- 地理选项卡 -->
                    <div class="tab-pane fade" id="geography" role="tabpanel">
                        <div class="row">
                            <div class="col-md-12 mb-4">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-globe"></i> 世界范围
                                        </h5>
                                        <p class="text-muted">{self._escape(world_scope)}</p>
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-8">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-map"></i> 主要区域
                                        </h5>
                                        {regions_html}
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-4">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-geo-alt"></i> 特殊地点
                                        </h5>
                                        <p class="small text-muted">共 {len(special_locations)} 个特殊地点</p>
                                        <div>{locations_summary if locations_summary else '<p class="text-muted">暂无数据</p>'}</div>
                                        <p class="small text-muted mt-2">详细信息请查看"地点"选项卡</p>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>'''

    def _generate_society_section(self) -> str:
        """Generate society section with political structure and social classes"""
        society = self._get_worldbuilding().get('society', {})
        political_structure = society.get('political_structure', '暂无描述')
        social_classes = society.get('social_classes', [])
        economy = society.get('economy', {})
        cultural_practices = society.get('cultural_practices', [])
        
        # Generate social classes HTML
        classes_html = ''
        for cls in social_classes:
            cls_name = self._escape(cls.get('name', '未知阶层'))
            cls_chars = self._escape(cls.get('characteristics', ''))
            cls_ratio = self._escape(cls.get('population_ratio', ''))
            
            classes_html += f'''
                            <div class="json-value mb-3 searchable">
                                <strong>{cls_name}</strong>
                                {f'<span class="badge bg-info ms-2">{cls_ratio}</span>' if cls_ratio else ''}
                                <div class="text-muted small mt-1">{cls_chars}</div>
                            </div>'''
        
        if not classes_html:
            classes_html = '<p class="text-muted">暂无社会阶层数据</p>'
        
        # Generate economy HTML
        currency = self._escape(economy.get('currency', '未知'))
        trade_goods = economy.get('trade_goods', [])
        occupations = economy.get('occupations', [])
        
        economy_html = f'''
                            <div class="mb-3">
                                <strong>货币：</strong>
                                <span class="badge badge-custom">{currency}</span>
                            </div>'''
        
        if trade_goods:
            goods_badges = ' '.join([f'<span class="badge bg-secondary me-1">{self._escape(g)}</span>' for g in trade_goods])
            economy_html += f'''
                            <div class="mb-3">
                                <strong>贸易商品：</strong>
                                <div class="mt-1">{goods_badges}</div>
                            </div>'''
        
        if occupations:
            occ_badges = ' '.join([f'<span class="badge bg-primary me-1">{self._escape(o)}</span>' for o in occupations])
            economy_html += f'''
                            <div class="mb-3">
                                <strong>职业：</strong>
                                <div class="mt-1">{occ_badges}</div>
                            </div>'''
        
        # Generate cultural practices HTML
        culture_html = ''
        for practice in cultural_practices:
            p_name = self._escape(practice.get('name', '未知'))
            p_type = self._escape(practice.get('type', ''))
            p_desc = self._escape(practice.get('description', ''))
            
            culture_html += f'''
                            <div class="json-value mb-2 searchable">
                                <strong>{p_name}</strong>
                                {f'<span class="badge bg-secondary ms-2">{p_type}</span>' if p_type else ''}
                                <div class="text-muted small">{p_desc}</div>
                            </div>'''
        
        if not culture_html:
            culture_html = '<p class="text-muted">暂无文化习俗数据</p>'
        
        return f'''
                    <!-- 社会选项卡 -->
                    <div class="tab-pane fade" id="society" role="tabpanel">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-building"></i> 政治结构
                                        </h5>
                                        <p class="text-muted">{self._escape(political_structure)}</p>
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-people"></i> 社会阶层
                                        </h5>
                                        {classes_html}
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-currency-exchange"></i> 经济体系
                                        </h5>
                                        {economy_html}
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-calendar-heart"></i> 文化习俗
                                        </h5>
                                        {culture_html}
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>'''

    def _generate_power_system_section(self) -> str:
        """Generate power system section with levels and abilities"""
        power = self._get_worldbuilding().get('power_system', {})
        system_type = power.get('system_type', '未知')
        system_name = power.get('system_name', '未知')
        power_source = power.get('power_source', '暂无描述')
        levels = power.get('levels', [])
        special_abilities = power.get('special_abilities', [])
        rules_and_limits = power.get('rules_and_limits', [])
        
        # Generate levels HTML
        levels_html = ''
        for level in levels:
            level_num = level.get('level_number', '?')
            level_name = self._escape(level.get('name', '未知'))
            level_desc = self._escape(level.get('description', ''))
            level_abilities = level.get('abilities', [])
            level_reqs = self._escape(level.get('requirements', ''))
            
            abilities_badges = ' '.join([f'<span class="badge bg-info me-1">{self._escape(a)}</span>' for a in level_abilities])
            
            levels_html += f'''
                            <div class="card mb-3 power-system-card searchable">
                                <div class="card-body">
                                    <h6 class="card-title">
                                        <span class="badge badge-custom me-2">Lv.{level_num}</span>
                                        {level_name}
                                    </h6>
                                    <p class="text-muted small">{level_desc}</p>
                                    {f'<div class="mb-2">{abilities_badges}</div>' if abilities_badges else ''}
                                    {f'<div class="text-info small"><strong>要求：</strong>{level_reqs}</div>' if level_reqs else ''}
                                </div>
                            </div>'''
        
        if not levels_html:
            levels_html = '<p class="text-muted">暂无等级数据</p>'
        
        # Generate special abilities HTML
        abilities_html = ''
        for ability in special_abilities:
            ab_name = self._escape(ability.get('name', '未知'))
            ab_type = self._escape(ability.get('type', ''))
            ab_effect = self._escape(ability.get('effect', ''))
            ab_user = self._escape(ability.get('user', ''))
            
            abilities_html += f'''
                            <div class="json-value mb-2 searchable">
                                <strong>{ab_name}</strong>
                                {f'<span class="badge bg-secondary ms-2">{ab_type}</span>' if ab_type else ''}
                                <div class="text-muted small">{ab_effect}</div>
                                {f'<div class="text-info small">使用者: {ab_user}</div>' if ab_user else ''}
                            </div>'''
        
        if not abilities_html:
            abilities_html = '<p class="text-muted">暂无特殊能力数据</p>'
        
        # Generate rules HTML
        rules_html = ''
        for rule in rules_and_limits:
            rules_html += f'<li class="list-group-item searchable">{self._escape(rule)}</li>'
        
        if not rules_html:
            rules_html = '<li class="list-group-item text-muted">暂无规则数据</li>'
        
        return f'''
                    <!-- 力量体系选项卡 -->
                    <div class="tab-pane fade" id="power" role="tabpanel">
                        <div class="row">
                            <div class="col-md-12 mb-4">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-lightning"></i> 体系概述
                                        </h5>
                                        <div class="row">
                                            <div class="col-md-4">
                                                <strong>体系类型：</strong>
                                                <span class="badge badge-custom">{self._escape(system_type)}</span>
                                            </div>
                                            <div class="col-md-4">
                                                <strong>体系名称：</strong>
                                                <span class="json-value">{self._escape(system_name)}</span>
                                            </div>
                                            <div class="col-md-4">
                                                <strong>力量来源：</strong>
                                                <span class="text-muted small">{self._escape(power_source)}</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <h5><i class="bi bi-bar-chart-steps"></i> 等级体系</h5>
                                {levels_html}
                            </div>
                            <div class="col-md-6">
                                <h5><i class="bi bi-stars"></i> 特殊能力</h5>
                                {abilities_html}
                                <h5 class="mt-4"><i class="bi bi-exclamation-triangle"></i> 规则与限制</h5>
                                <ul class="list-group">
                                    {rules_html}
                                </ul>
                            </div>
                        </div>
                    </div>'''

    def _generate_factions_section(self) -> str:
        """Generate faction cards with name, type, description, relationships"""
        factions = self._get_worldbuilding().get('factions', [])
        
        cards_html = ''
        for faction in factions:
            f_name = self._escape(faction.get('name', '未知势力'))
            f_type = self._escape(faction.get('type', ''))
            f_desc = self._escape(faction.get('description', ''))
            f_power = self._escape(faction.get('power_level', ''))
            f_territory = self._escape(faction.get('territory', ''))
            f_leader = self._escape(faction.get('leader', ''))
            f_allies = faction.get('allies', [])
            f_enemies = faction.get('enemies', [])
            f_signature = faction.get('signature_elements', [])
            f_members = faction.get('key_members', [])
            
            # Generate allies/enemies badges
            allies_html = ' '.join([f'<span class="badge bg-success me-1">{self._escape(a)}</span>' for a in f_allies]) if f_allies else '<span class="text-muted small">无</span>'
            enemies_html = ' '.join([f'<span class="badge bg-danger me-1">{self._escape(e)}</span>' for e in f_enemies]) if f_enemies else '<span class="text-muted small">无</span>'
            signature_html = ' '.join([f'<span class="badge bg-info me-1">{self._escape(s)}</span>' for s in f_signature]) if f_signature else ''
            members_html = ', '.join([self._escape(m) for m in f_members]) if f_members else '未知'
            
            cards_html += f'''
                        <div class="col-md-6 mb-4">
                            <div class="card faction-card h-100 searchable">
                                <div class="card-body">
                                    <h5 class="card-title">
                                        <i class="bi bi-flag"></i> {f_name}
                                    </h5>
                                    {f'<span class="badge badge-custom mb-2">{f_type}</span>' if f_type else ''}
                                    <p class="card-text">{f_desc}</p>
                                    <div class="row">
                                        <div class="col-6">
                                            <small class="text-muted">势力等级</small>
                                            <div class="json-value">{f_power if f_power else '未知'}</div>
                                        </div>
                                        <div class="col-6">
                                            <small class="text-muted">领袖</small>
                                            <div class="json-value">{f_leader if f_leader else '未知'}</div>
                                        </div>
                                    </div>
                                    {f'<div class="mt-2"><small class="text-muted">领地：</small> {f_territory}</div>' if f_territory else ''}
                                    {f'<div class="mt-2"><small class="text-muted">核心成员：</small> {members_html}</div>' if f_members else ''}
                                    <div class="mt-3">
                                        <div class="mb-2">
                                            <small class="text-muted">盟友：</small> {allies_html}
                                        </div>
                                        <div class="mb-2">
                                            <small class="text-muted">敌人：</small> {enemies_html}
                                        </div>
                                        {f'<div><small class="text-muted">标志性元素：</small><div class="mt-1">{signature_html}</div></div>' if signature_html else ''}
                                    </div>
                                </div>
                            </div>
                        </div>'''
        
        if not cards_html:
            cards_html = '<div class="col-12"><p class="text-muted text-center">暂无势力数据</p></div>'
        
        return f'''
                    <!-- 势力选项卡 -->
                    <div class="tab-pane fade" id="factions" role="tabpanel">
                        <div class="row">
                            {cards_html}
                        </div>
                    </div>'''

    def _generate_locations_section(self) -> str:
        """Generate location cards with visual descriptions and atmosphere"""
        locations = self._get_worldbuilding().get('locations', [])
        
        cards_html = ''
        for loc in locations:
            l_name = self._escape(loc.get('name', '未知地点'))
            l_type = self._escape(loc.get('type', ''))
            l_region = self._escape(loc.get('region', ''))
            l_desc = self._escape(loc.get('description', ''))
            l_visual = self._escape(loc.get('visual_description', ''))
            l_atmosphere = self._escape(loc.get('atmosphere', ''))
            l_significance = self._escape(loc.get('significance', ''))
            l_first_appearance = loc.get('first_appearance', None)
            
            cards_html += f'''
                        <div class="col-md-6 mb-4">
                            <div class="card location-card h-100 searchable">
                                <div class="card-body">
                                    <h5 class="card-title">
                                        <i class="bi bi-geo-alt"></i> {l_name}
                                    </h5>
                                    <div class="mb-2">
                                        {f'<span class="badge bg-primary me-1">{l_type}</span>' if l_type else ''}
                                        {f'<span class="badge bg-secondary">{l_region}</span>' if l_region else ''}
                                    </div>
                                    <p class="card-text">{l_desc}</p>
                                    {f'<div class="alert alert-light mb-2"><strong>视觉描述：</strong> {l_visual}</div>' if l_visual else ''}
                                    {f'<div class="mb-2"><small class="text-muted">氛围：</small> <span class="text-info">{l_atmosphere}</span></div>' if l_atmosphere else ''}
                                    {f'<div class="mb-2"><small class="text-muted">重要性：</small> {l_significance}</div>' if l_significance else ''}
                                    {f'<div class="text-muted small">首次出现: 第{l_first_appearance}章</div>' if l_first_appearance is not None else ''}
                                </div>
                            </div>
                        </div>'''
        
        if not cards_html:
            cards_html = '<div class="col-12"><p class="text-muted text-center">暂无地点数据</p></div>'
        
        return f'''
                    <!-- 地点选项卡 -->
                    <div class="tab-pane fade" id="locations" role="tabpanel">
                        <div class="row">
                            {cards_html}
                        </div>
                    </div>'''

    def _generate_artifacts_section(self) -> str:
        """Generate artifact cards with name, type, abilities"""
        artifacts = self._get_worldbuilding().get('artifacts', [])
        
        cards_html = ''
        for artifact in artifacts:
            a_name = self._escape(artifact.get('name', '未知物品'))
            a_type = self._escape(artifact.get('type', ''))
            a_rarity = self._escape(artifact.get('rarity', ''))
            a_desc = self._escape(artifact.get('description', ''))
            a_visual = self._escape(artifact.get('visual_description', ''))
            a_abilities = artifact.get('abilities', [])
            a_owner = self._escape(artifact.get('owner', ''))
            a_significance = self._escape(artifact.get('significance', ''))
            
            # Rarity color mapping
            rarity_colors = {
                'common': 'bg-secondary',
                'uncommon': 'bg-success',
                'rare': 'bg-primary',
                'epic': 'bg-warning',
                'legendary': 'bg-danger'
            }
            rarity_color = rarity_colors.get(a_rarity.lower(), 'bg-secondary') if a_rarity else 'bg-secondary'
            
            abilities_html = ' '.join([f'<span class="badge bg-info me-1">{self._escape(ab)}</span>' for ab in a_abilities]) if a_abilities else '<span class="text-muted small">无特殊能力</span>'
            
            cards_html += f'''
                        <div class="col-md-4 mb-4">
                            <div class="card artifact-card h-100 searchable">
                                <div class="card-body">
                                    <h5 class="card-title">
                                        <i class="bi bi-gem"></i> {a_name}
                                    </h5>
                                    <div class="mb-2">
                                        {f'<span class="badge bg-secondary me-1">{a_type}</span>' if a_type else ''}
                                        {f'<span class="badge {rarity_color}">{a_rarity}</span>' if a_rarity else ''}
                                    </div>
                                    <p class="card-text small">{a_desc}</p>
                                    {f'<div class="text-muted small mb-2"><strong>外观：</strong> {a_visual}</div>' if a_visual else ''}
                                    <div class="mb-2">
                                        <small class="text-muted">能力：</small>
                                        <div class="mt-1">{abilities_html}</div>
                                    </div>
                                    {f'<div class="text-info small"><strong>持有者：</strong> {a_owner}</div>' if a_owner else ''}
                                    {f'<div class="text-success small mt-1"><strong>重要性：</strong> {a_significance}</div>' if a_significance else ''}
                                </div>
                            </div>
                        </div>'''
        
        if not cards_html:
            cards_html = '<div class="col-12"><p class="text-muted text-center">暂无物品数据</p></div>'
        
        return f'''
                    <!-- 物品选项卡 -->
                    <div class="tab-pane fade" id="artifacts" role="tabpanel">
                        <div class="row">
                            {cards_html}
                        </div>
                    </div>'''

    def _generate_visual_guidelines_section(self) -> str:
        """Generate visual guidelines with color palette samples and aesthetic keywords"""
        visual = self._get_worldbuilding().get('visual_guidelines', {})
        
        overall_aesthetic = self._escape(visual.get('overall_aesthetic', '暂无描述'))
        architecture_style = self._escape(visual.get('architecture_style', '暂无描述'))
        clothing_style = self._escape(visual.get('clothing_style', '暂无描述'))
        weapon_style = self._escape(visual.get('weapon_style', '暂无描述'))
        lighting_atmosphere = self._escape(visual.get('lighting_atmosphere', '暂无描述'))
        color_palette = visual.get('color_palette', [])
        aesthetic_keywords = visual.get('aesthetic_keywords', [])
        reference_inspirations = visual.get('reference_inspirations', [])
        
        # Generate color palette HTML
        colors_html = ''
        for color in color_palette:
            colors_html += f'<div class="color-sample" style="background-color: {self._escape(color)};" title="{self._escape(color)}" onclick="copyColor(\'{self._escape(color)}\')"></div>'
        
        if not colors_html:
            colors_html = '<span class="text-muted">暂无配色数据</span>'
        
        # Generate keywords HTML
        keywords_html = ' '.join([f'<span class="badge badge-custom me-1 mb-1">{self._escape(kw)}</span>' for kw in aesthetic_keywords]) if aesthetic_keywords else '<span class="text-muted">暂无关键词</span>'
        
        # Generate references HTML
        refs_html = ' '.join([f'<span class="badge bg-secondary me-1 mb-1">{self._escape(ref)}</span>' for ref in reference_inspirations]) if reference_inspirations else '<span class="text-muted">暂无参考</span>'
        
        return f'''
                    <!-- 视觉指南选项卡 -->
                    <div class="tab-pane fade" id="visual" role="tabpanel">
                        <div class="row">
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-brush"></i> 整体美学
                                        </h5>
                                        <p class="text-muted">{overall_aesthetic}</p>
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-building"></i> 建筑风格
                                        </h5>
                                        <p class="text-muted">{architecture_style}</p>
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-person-badge"></i> 服饰风格
                                        </h5>
                                        <p class="text-muted">{clothing_style}</p>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-shield"></i> 武器风格
                                        </h5>
                                        <p class="text-muted">{weapon_style}</p>
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-lightbulb"></i> 光影氛围
                                        </h5>
                                        <p class="text-muted">{lighting_atmosphere}</p>
                                    </div>
                                </div>
                                <div class="card mt-3">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-palette"></i> 配色方案
                                        </h5>
                                        <p class="small text-muted">点击颜色可复制色值</p>
                                        <div class="color-palette mt-2">
                                            {colors_html}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="row mt-4">
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-tags"></i> 美学关键词
                                        </h5>
                                        <div class="mt-2">
                                            {keywords_html}
                                        </div>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-body">
                                        <h5 class="card-title">
                                            <i class="bi bi-film"></i> 参考灵感
                                        </h5>
                                        <div class="mt-2">
                                            {refs_html}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>'''

    def _generate_tabs_end(self) -> str:
        """Generate tabs closing tags"""
        return '''
                </div>
            </div>
        </div>'''
    
    def _generate_json_embed(self) -> str:
        """Embed worldbuilding JSON data in script tag"""
        json_str = json.dumps(self.data, ensure_ascii=False, indent=2)
        return f'''
        <!-- 嵌入JSON数据 -->
        <script type="application/json" id="worldbuildingData">
{json_str}
        </script>'''
    
    def _generate_scripts(self) -> str:
        """Generate JavaScript for search functionality"""
        return '''
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // 搜索功能
        function searchContent() {
            const searchTerm = document.getElementById('searchInput').value.toLowerCase().trim();
            const searchableElements = document.querySelectorAll('.searchable');
            
            if (!searchTerm) {
                // 如果搜索词为空，显示所有元素
                searchableElements.forEach(el => {
                    el.classList.remove('hidden');
                });
                return;
            }
            
            searchableElements.forEach(el => {
                const text = el.textContent.toLowerCase();
                if (text.includes(searchTerm)) {
                    el.classList.remove('hidden');
                } else {
                    el.classList.add('hidden');
                }
            });
        }
        
        // 复制颜色值
        function copyColor(color) {
            navigator.clipboard.writeText(color).then(() => {
                // 创建提示
                const toast = document.createElement('div');
                toast.className = 'position-fixed bottom-0 end-0 p-3';
                toast.style.zIndex = '11';
                toast.innerHTML = `
                    <div class="toast show" role="alert">
                        <div class="toast-body">
                            <i class="bi bi-check-circle text-success"></i>
                            已复制颜色: ${color}
                        </div>
                    </div>
                `;
                document.body.appendChild(toast);
                
                // 3秒后移除提示
                setTimeout(() => {
                    toast.remove();
                }, 3000);
            }).catch(err => {
                console.error('复制失败:', err);
            });
        }
        
        // 获取嵌入的JSON数据
        function getWorldbuildingData() {
            const dataElement = document.getElementById('worldbuildingData');
            if (dataElement) {
                try {
                    return JSON.parse(dataElement.textContent);
                } catch (e) {
                    console.error('解析JSON数据失败:', e);
                    return null;
                }
            }
            return null;
        }
        
        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', function() {
            // 绑定搜索框回车事件
            document.getElementById('searchInput').addEventListener('keypress', function(e) {
                if (e.key === 'Enter') {
                    searchContent();
                }
            });
            
            console.log('世界观数据查看器已加载');
        });
    </script>'''
    
    def _generate_footer(self) -> str:
        """Generate HTML footer"""
        return '''
    </div>
</body>
</html>'''
    
    def save(self, output_path: str) -> None:
        """
        Save HTML to file.
        
        Args:
            output_path: Path to save the HTML file
        """
        if self._html_content is None:
            self.generate()
        
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(self._html_content)


# ============================================================================
# 便捷函数
# ============================================================================

def generate_worldbuilding_html(
    worldbuilding_data: Dict[str, Any],
    novel_title: str,
    output_path: str
) -> str:
    """
    便捷函数：生成世界观HTML可视化文件
    
    Args:
        worldbuilding_data: 世界观JSON数据
        novel_title: 小说标题
        output_path: 输出文件路径
        
    Returns:
        生成的HTML内容
    """
    generator = HTMLGenerator(worldbuilding_data, novel_title)
    html_content = generator.generate()
    generator.save(output_path)
    return html_content


if __name__ == '__main__':
    # 测试代码
    import sys
    
    if len(sys.argv) > 1:
        json_path = sys.argv[1]
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        output_path = sys.argv[2] if len(sys.argv) > 2 else 'worldbuilding_output.html'
        novel_title = sys.argv[3] if len(sys.argv) > 3 else '测试小说'
        
        generate_worldbuilding_html(data, novel_title, output_path)
        print(f'HTML已生成: {output_path}')
    else:
        print('用法: python html_generator.py <worldbuilding.json> [output.html] [novel_title]')
