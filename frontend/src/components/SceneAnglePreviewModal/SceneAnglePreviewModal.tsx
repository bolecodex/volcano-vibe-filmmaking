import React, { useState } from 'react';
import ReactDOM from 'react-dom';
import './SceneAnglePreviewModal.css';
import type { SceneAngleImage, SceneCameraAngle } from '@/types/novelAnalyzer';

interface SceneAnglePreviewModalProps {
    isOpen: boolean;
    onClose: () => void;
    sceneName: string;
    sceneId?: number;
    analysisId?: string;
    // 支持旧的 SceneAngleImage 格式或新的 SceneCameraAngle 格式
    images?: SceneAngleImage[];
    cameraAngles?: SceneCameraAngle[];
    onImageLoad?: (angle: string) => void;
    loadingAngleImages?: boolean;
    onAnglesGenerated?: (images: SceneAngleImage[]) => void;
    onCameraAnglesGenerated?: (angles: SceneCameraAngle[]) => void;
}

// 角度标签映射（与后端 SCENE_ALL_VIEWS 顺序一致）
const ANGLE_LABELS: Record<string, string> = {
    'wide': '主图',        // 主图
    'left_view': '左视图',
    'top_view': '俯视图',
    'right_view': '右视图',
    'depth_focus': '特写图',
    'close_up': '特写',  // 兼容旧数据
    'main': '主图',      // 兼容旧数据
    // 新的多角度类型
    'extreme_wide': '大远景',
    'full': '全景',
    'medium': '中景',
    'extreme_close': '大特写',
};

// 将 SceneCameraAngle 转换为 SceneAngleImage 格式（兼容旧组件逻辑）
function cameraAngleToImage(angle: SceneCameraAngle): SceneAngleImage {
    return {
        angle: angle.shot_type || 'wide',
        url: angle.image_url || null,
        path: null,
        prompt: angle.prompt || undefined,
        // 保留原始数据
        _cameraAngle: angle,
    } as SceneAngleImage & { _cameraAngle?: SceneCameraAngle };
}

/**
 * 场景多角度图片预览弹窗
 * 
 * 显示场景的主图和3张不同角度的场景图
 */
export default function SceneAnglePreviewModal({
    isOpen,
    onClose,
    sceneName,
    sceneId,
    analysisId,
    images,
    cameraAngles,
    onImageLoad,
    loadingAngleImages = false,
    onAnglesGenerated,
    onCameraAnglesGenerated,
}: SceneAnglePreviewModalProps) {
    const [selectedIndex, setSelectedIndex] = useState(0);
    const [errorStates, setErrorStates] = useState<Record<number, boolean>>({});
    const [generatingAngles, setGeneratingAngles] = useState<Record<string, boolean>>({});

    if (!isOpen) return null;

    // 统一处理：将 cameraAngles 转换为 images 格式
    const displayImages: SceneAngleImage[] = cameraAngles 
        ? cameraAngles.map(cameraAngleToImage)
        : (images || []);

    // 获取选中的图片
    const selectedImage = displayImages[selectedIndex];

    // 处理图片加载完成
    const handleImageLoad = (index: number) => {
        const img = displayImages[index];
        if (img && onImageLoad) {
            onImageLoad(img.angle);
        }
    };

    // 获取角度显示名称（优先使用 camera angle 的 angle_name）
    const getAngleLabel = (image: SceneAngleImage, index: number): string => {
        const cameraAngle = (image as any)._cameraAngle as SceneCameraAngle | undefined;
        if (cameraAngle?.angle_name) {
            return cameraAngle.angle_name;
        }
        return ANGLE_LABELS[image.angle] || image.angle;
    };

    // 处理图片加载错误
    const handleImageError = (index: number) => {
        setErrorStates(prev => ({ ...prev, [index]: true }));
    };

    // 生成单个角度的图片
    const handleGenerateAngle = async (angle: string) => {
        if (!sceneId || !analysisId || generatingAngles[angle]) {
            return;
        }

        console.log(`🎨 开始生成角度图片: ${angle}`);
        setGeneratingAngles(prev => ({ ...prev, [angle]: true }));

        try {
            // TODO: 这里需要调用后端API生成指定角度的图片
            // 暂时模拟一个生成过程
            await new Promise(resolve => setTimeout(resolve, 2000));

            // 生成完成后，刷新数据
            if (onAnglesGenerated) {
                // 这里应该从API获取最新的角度图片列表
                // onAnglesGenerated(newImages);
            }

            console.log(`✅ 角度图片生成完成: ${angle}`);
        } catch (err) {
            console.error(`❌ 生成角度图片失败: ${angle}`, err);
        } finally {
            setGeneratingAngles(prev => ({ ...prev, [angle]: false }));
        }
    };

    // 获取显示用的 URL
    const getDisplayUrl = (image: SceneAngleImage) => {
        if (image.path) {
            // 处理本地路径，转换为静态资源URL
            const path = image.path;
            console.log('🖼️ 原始路径:', path);

            // 如果路径已经是完整URL，直接返回
            if (path.startsWith('http://') || path.startsWith('https://')) {
                return path;
            }

            // 提取 output 之后的路径
            const outputMatch = path.match(/output[/\\](.+)$/);
            if (outputMatch) {
                const url = `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
                console.log('🖼️ 转换后URL:', url);
                return url;
            }

            // 如果没有 output 前缀，尝试直接拼接
            const url = `http://127.0.0.1:8765/static/${path.replace(/\\/g, '/')}`;
            console.log('🖼️ 备用URL:', url);
            return url;
        }

        // 使用 URL 字段
        if (image.url) {
            console.log('🖼️ 使用URL字段:', image.url);
            return image.url;
        }

        console.warn('⚠️ 图片没有有效的 path 或 url');
        return '';
    };

    // 处理背景点击关闭
    const handleBackdropClick = (e: React.MouseEvent) => {
        if (e.target === e.currentTarget) {
            onClose();
        }
    };

    const modalContent = (
        <div className="scene-angle-modal-backdrop" onClick={handleBackdropClick}>
            <div className="scene-angle-modal">
                {/* 头部 */}
                <div className="scene-angle-modal-header">
                    <h3 className="scene-angle-modal-title">
                        {sceneName} - 多角度预览
                    </h3>
                    <button className="scene-angle-modal-close" onClick={onClose}>
                        <span>×</span>
                    </button>
                </div>

                {/* 主内容区 */}
                <div className="scene-angle-modal-content">
                    {/* 主图区域 */}
                    <div className="scene-angle-main-image">
                        {loadingAngleImages ? (
                            <div className="scene-angle-loading">
                                <div className="scene-angle-loading-spinner"></div>
                                <span>正在加载图片...</span>
                            </div>
                        ) : selectedImage ? (
                            errorStates[selectedIndex] ? (
                                <div className="scene-angle-image-error">
                                    <span>图片加载失败</span>
                                </div>
                            ) : (
                                <img
                                    src={getDisplayUrl(selectedImage)}
                                    alt={`${sceneName} - ${ANGLE_LABELS[selectedImage.angle] || selectedImage.angle}`}
                                    onLoad={() => handleImageLoad(selectedIndex)}
                                    onError={() => handleImageError(selectedIndex)}
                                />
                            )
                        ) : (
                            <div className="scene-angle-no-image">
                                <span>暂无图片</span>
                            </div>
                        )}
                        {selectedImage && !loadingAngleImages && (
                            <div className="scene-angle-main-label">
                                {getAngleLabel(selectedImage, selectedIndex)}
                            </div>
                        )}
                    </div>

                    {/* 缩略图列表 */}
                    <div className="scene-angle-thumbnails">
                        {displayImages.map((image, index) => {
                            const hasImage = (image.url || image.path);
                            const isGenerating = generatingAngles[image.angle];
                            const angleLabel = getAngleLabel(image, index);

                            return (
                                <div
                                    key={`${image.angle}-${index}`}
                                    className={`scene-angle-thumbnail ${index === selectedIndex ? 'active' : ''}`}
                                    onClick={() => hasImage && setSelectedIndex(index)}
                                >
                                    {errorStates[index] ? (
                                        <div className="scene-angle-thumb-error">
                                            <span>×</span>
                                        </div>
                                    ) : hasImage ? (
                                        <>
                                            <img
                                                src={getDisplayUrl(image)}
                                                alt={angleLabel}
                                                onLoad={() => handleImageLoad(index)}
                                                onError={() => handleImageError(index)}
                                            />
                                            {/* 生成中的加载覆盖层 */}
                                            {isGenerating && (
                                                <div className="scene-angle-thumb-generating">
                                                    <div className="scene-angle-thumb-spinner"></div>
                                                    <span className="scene-angle-thumb-gen-text">生成中</span>
                                                </div>
                                            )}
                                        </>
                                    ) : (
                                        <div className="scene-angle-thumb-empty">
                                            {isGenerating ? (
                                                <>
                                                    <div className="scene-angle-thumb-spinner"></div>
                                                    <span className="scene-angle-thumb-gen-text">生成中</span>
                                                </>
                                            ) : (
                                                <button
                                                    className="scene-angle-thumb-generate-btn"
                                                    onClick={(e) => {
                                                        e.stopPropagation();
                                                        handleGenerateAngle(image.angle);
                                                    }}
                                                >
                                                    <span className="icon">+</span>
                                                    <span className="text">生成</span>
                                                </button>
                                            )}
                                        </div>
                                    )}
                                    <span className="scene-angle-thumb-label">
                                        {angleLabel}
                                    </span>
                                </div>
                            );
                        })}
                    </div>
                </div>

                {/* 底部信息 */}
                <div className="scene-angle-modal-footer">
                    <span className="scene-angle-count">
                        共 {displayImages.length} 张图片
                    </span>
                    <span className="scene-angle-hint">
                        点击缩略图切换视角
                    </span>
                </div>
            </div>
        </div>
    );

    return ReactDOM.createPortal(modalContent, document.body);
}
