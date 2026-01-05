/**
 * jy_draft Node.js 桥接脚本
 * 
 * Python 通过子进程调用此脚本来操作剪映草稿
 * 使用真正的 jy_draft npm 包
 */

const { Draft, TrackTypes, MATERIAL_TYPE } = require('jy_draft');
const crypto = require('crypto');
const OSS = require('ali-oss');
const axios = require('axios');
const { v4: uuidv4 } = require('uuid');
const { TosClient, TosClientError, TosServerError } = require('@volcengine/tos-sdk');

// 加密配置
const key = '12345678901234567890123456789012';
const iv = '1234567890123456';

// OSS 配置 (阿里云)
const ossConfig = {
    region: 'oss-cn-shanghai',
    accessKeyId: 'REDACTED_ALIBABA_ACCESS_KEY_ID',
    accessKeySecret: 'REDACTED_ALIBABA_ACCESS_KEY_SECRET',
    bucket: 'video-snot-12220',
};

// TOS 配置 (火山云)
const tosConfig = {
    accessKeyId: 'REDACTED_VOLCENGINE_ACCESS_KEY_ID',
    accessKeySecret: 'REDACTED_VOLCENGINE_ACCESS_KEY_SECRET',
    region: 'cn-guangzhou',
    endpoint: 'tos-cn-guangzhou.volces.com',
    bucket: 'jy-json',
};

// ============================================================================
// 加密解密函数
// ============================================================================

function encryptAndEncode(data) {
    const cipher = crypto.createCipheriv('aes-256-cbc', Buffer.from(key, 'utf8'), Buffer.from(iv, 'utf8'));
    let encrypted = cipher.update(data, 'utf8', 'base64');
    encrypted += cipher.final('base64');
    return encrypted;
}

function decodeAndDecrypt(encodedData) {
    const decipher = crypto.createDecipheriv('aes-256-cbc', Buffer.from(key, 'utf8'), Buffer.from(iv, 'utf8'));
    let decrypted = decipher.update(encodedData, 'base64', 'utf8');
    decrypted += decipher.final('utf8');
    return decrypted;
}

// ============================================================================
// OSS 操作函数
// ============================================================================

async function saveDraftToOss(draftContent, existingUrl = null) {
    const ossClient = new OSS(ossConfig);
    
    let fileName;
    if (existingUrl) {
        const match = existingUrl.match(/(\d{4}-\d{2}-\d{2}\/draft\/[^?]+\.json)/);
        if (match) {
            fileName = match[1];
        } else {
            const draftId = uuidv4();
            const currentDate = new Date().toISOString().split('T')[0];
            fileName = `${currentDate}/draft/${draftId}.json`;
        }
    } else {
        const draftId = uuidv4();
        const currentDate = new Date().toISOString().split('T')[0];
        fileName = `${currentDate}/draft/${draftId}.json`;
    }
    
    const result = await ossClient.put(fileName, Buffer.from(draftContent, 'utf-8'));
    let ossUrl = result.url;
    if (ossUrl.startsWith("http://")) {
        ossUrl = ossUrl.replace("http://", "https://");
    }
    
    return {
        success: true,
        draft_url: `https://ts.fyshark.com/#/cozeToJianyin?drafId=${ossUrl}`,
        oss_url: ossUrl,
        draft_id: fileName.match(/([^/]+)\.json$/)[1],
    };
}

async function fetchDraftContent(url) {
    let ossUrl = url;
    if (url.includes('drafId=')) {
        ossUrl = url.split('drafId=')[1];
    }
    const fetchUrl = `${ossUrl}?time=${Date.now()}`;
    const response = await axios.get(fetchUrl);
    return typeof response.data === 'string' ? response.data : JSON.stringify(response.data);
}

// ============================================================================
// 草稿操作命令
// ============================================================================

const commands = {
    // 创建空白草稿
    async create_draft(args) {
        const width = args.width || 1080;
        const height = args.height || 1920;
        const draft = new Draft(width, height);
        draft.duration = 10000000;
        
        const content = encryptAndEncode(JSON.stringify(draft));
        const result = await saveDraftToOss(content);
        
        return {
            success: true,
            ...result,
            canvas: { width, height },
        };
    },
    
    // 加载草稿
    async load_draft(args) {
        const content = await fetchDraftContent(args.draft_url);
        const decrypted = decodeAndDecrypt(content);
        return {
            success: true,
            draft_json: decrypted,
        };
    },
    
    // 添加图片到草稿
    async add_images(args) {
        const { draft_url, image_infos, alpha = 1.0, scale_x, scale_y, transform_x, transform_y } = args;
        
        // 加载草稿
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof image_infos === 'string' ? JSON.parse(image_infos) : image_infos;
        const imageList = infos.infos || infos;
        
        // 添加视频轨道 (使用正确的 API: add_tracks)
        const track = draft.add_tracks(TrackTypes.VIDEO);
        const imageIds = [];
        const segmentIds = [];
        const segmentInfos = [];
        
        for (let i = 0; i < imageList.length; i++) {
            const imgInfo = imageList[i];
            
            // 创建图片素材 (使用正确的 API: create_materials_video)
            const material = draft.create_materials_video(
                imgInfo.image_url,
                5000000,
                imgInfo.width || 1024,
                imgInfo.height || 1024,
                MATERIAL_TYPE.PHOTO
            );
            
            // 添加片段 (使用正确的 API: addSegments)
            const start = imgInfo.start;
            const duration = imgInfo.end - imgInfo.start;
            const segment = track.addSegments(material.id, start, duration);
            
            // 设置透明度
            if (alpha !== undefined && alpha >= 0 && alpha <= 1) {
                segment.clip.alpha = alpha;
            }
            
            // 设置缩放
            if (scale_x !== undefined) segment.clip.scale.x = scale_x;
            if (scale_y !== undefined) segment.clip.scale.y = scale_y;
            
            // 设置位移
            if (transform_x !== undefined) {
                segment.clip.transform.x = transform_x / draft.canvas_config.width;
            }
            if (transform_y !== undefined) {
                segment.clip.transform.y = transform_y / draft.canvas_config.height;
            }
            
            // 添加动画
            const inAnim = imgInfo.in_animation || '';
            const outAnim = imgInfo.out_animation || '';
            const loopAnim = imgInfo.loop_animation || '';
            
            if (inAnim || outAnim || loopAnim) {
                try {
                    const animation = draft.create_materials_image_animations(inAnim, outAnim, loopAnim);
                    if (animation && animation.id) {
                        segment.extra_material_refs.push(animation.id);
                    }
                } catch (e) {
                    // 动画创建失败，忽略
                }
            }
            
            // 添加转场（非最后一个）
            if (i < imageList.length - 1 && imgInfo.transition) {
                try {
                    let transDuration = imgInfo.transition_duration || 500000;
                    if (transDuration < 100000 || transDuration > 2500000) {
                        transDuration = 500000;
                    }
                    const transition = draft.create_materials_transitions(imgInfo.transition, transDuration);
                    if (transition && transition.id) {
                        segment.extra_material_refs.push(transition.id);
                    }
                } catch (e) {
                    // 转场创建失败，忽略
                }
            }
            
            imageIds.push(material.id);
            segmentIds.push(segment.id);
            segmentInfos.push({ id: segment.id, start, end: imgInfo.end });
        }
        
        // 保存草稿
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            image_ids: imageIds,
            segment_ids: segmentIds,
            segment_infos: segmentInfos,
            message: `✅ 成功添加 ${imageList.length} 张图片`,
        };
    },
    
    // 添加视频到草稿
    async add_videos(args) {
        const { draft_url, video_infos, alpha = 1.0, scale_x, scale_y, transform_x, transform_y, scene_timelines } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof video_infos === 'string' ? JSON.parse(video_infos) : video_infos;
        const videoList = infos.infos || infos;
        
        const track = draft.add_tracks(TrackTypes.VIDEO);
        const videoIds = [];
        const segmentIds = [];
        
        for (let i = 0; i < videoList.length; i++) {
            const videoInfo = videoList[i];
            
            const material = draft.create_materials_video(
                videoInfo.video_url,
                videoInfo.duration || (videoInfo.end - videoInfo.start),
                videoInfo.width || 1024,
                videoInfo.height || 1024,
                MATERIAL_TYPE.VIDEO
            );
            
            const start = videoInfo.start;
            const duration = videoInfo.end - videoInfo.start;
            const segment = track.addSegments(material.id, start, duration);
            
            if (alpha !== undefined) segment.clip.alpha = alpha;
            if (scale_x !== undefined) segment.clip.scale.x = scale_x;
            if (scale_y !== undefined) segment.clip.scale.y = scale_y;
            if (transform_x !== undefined) segment.clip.transform.x = transform_x / draft.canvas_config.width;
            if (transform_y !== undefined) segment.clip.transform.y = transform_y / draft.canvas_config.height;
            
            if (videoInfo.volume !== undefined) segment.volume = videoInfo.volume;
            
            // 遮罩
            if (videoInfo.mask) {
                try {
                    const validMasks = ["圆形", "爱心", "星形", "矩形", "线性", "镜面"];
                    const maskTitle = validMasks.includes(videoInfo.mask) ? videoInfo.mask : "圆形";
                    const mask = draft.create_mask(maskTitle);
                    if (mask && mask.id) {
                        segment.extra_material_refs.push(mask.id);
                    }
                } catch (e) {}
            }
            
            // 转场
            if (i < videoList.length - 1 && videoInfo.transition) {
                try {
                    let transDuration = videoInfo.transition_duration || 500000;
                    if (transDuration < 100000 || transDuration > 2500000) transDuration = 500000;
                    const transition = draft.create_materials_transitions(videoInfo.transition, transDuration);
                    if (transition && transition.id) {
                        segment.extra_material_refs.push(transition.id);
                    }
                } catch (e) {}
            }
            
            videoIds.push(material.id);
            segmentIds.push(segment.id);
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            video_ids: videoIds,
            segment_ids: segmentIds,
            message: `✅ 成功添加 ${videoList.length} 个视频`,
        };
    },
    
    // 添加音频到草稿
    async add_audios(args) {
        const { draft_url, audio_infos } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof audio_infos === 'string' ? JSON.parse(audio_infos) : audio_infos;
        const audioList = infos.infos || infos;
        
        const track = draft.add_tracks(TrackTypes.AUDIO);
        const audioIds = [];
        
        for (const audioInfo of audioList) {
            const duration = audioInfo.end - audioInfo.start;
            const material = draft.create_materials_audio(audioInfo.audio_url, duration);
            
            const segment = track.addSegments(material.id, audioInfo.start, duration);
            
            // 音频特效
            if (audioInfo.audio_effect) {
                try {
                    const effect = draft.create_materials_audio_effects(audioInfo.audio_effect);
                    if (effect && effect.id) {
                        segment.extra_material_refs.push(effect.id);
                    }
                } catch (e) {}
            }
            
            // 音量
            if (audioInfo.volume !== undefined) {
                segment.volume = audioInfo.volume;
            }
            
            audioIds.push(material.id);
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            audio_ids: audioIds,
            message: `✅ 成功添加 ${audioList.length} 个音频`,
        };
    },
    
    // 添加字幕到草稿
    async add_captions(args) {
        const { draft_url, caption_infos, font = '', alpha = 1.0, alignment = 1, text_color = '#ffffff', font_size = 15,
                letter_spacing, line_spacing, border_color, has_shadow = false, shadow_info,
                scale_x, scale_y, transform_x, transform_y } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof caption_infos === 'string' ? JSON.parse(caption_infos) : caption_infos;
        const captionList = infos.infos || infos;
        
        const track = draft.add_tracks(TrackTypes.TEXT);
        const textIds = [];
        const segmentIds = [];
        const segmentInfos = [];
        
        for (const caption of captionList) {
            // 创建字幕素材
            const textMaterial = draft.create_materials_subtitle(caption.text, font);
            
            // 设置样式
            if (textMaterial.styles && textMaterial.styles[0]) {
                const style = textMaterial.styles[0];
                style.alignment = [0, 1, 2, 3, 4, 5].includes(alignment) ? alignment : 1;
                style.global_alpha = alpha;
                style.text_color = text_color;
                style.font_size = font_size;
                
                if (letter_spacing !== undefined) style.letter_spacing = letter_spacing / 20;
                if (line_spacing !== undefined) style.line_spacing = line_spacing / 20;
                if (border_color) {
                    style.border_color = border_color;
                    style.border_width = 0.08;
                }
                if (has_shadow) {
                    style.has_shadow = true;
                    style.shadow_color = shadow_info?.shadow_color || '#000000';
                    style.shadow_alpha = shadow_info?.shadow_alpha || 0.9;
                }
            }
            
            const start = caption.start;
            const duration = caption.end - caption.start;
            const segment = track.addSegments(textMaterial.id, start, duration);
            
            if (scale_x !== undefined) segment.clip.scale.x = scale_x;
            if (scale_y !== undefined) segment.clip.scale.y = scale_y;
            if (transform_x !== undefined) segment.clip.transform.x = transform_x / draft.canvas_config.width;
            if (transform_y !== undefined) segment.clip.transform.y = transform_y / draft.canvas_config.height;
            
            // 动画
            const inAnim = caption.in_animation || '';
            const outAnim = caption.out_animation || '';
            const loopAnim = caption.loop_animation || '';
            
            if (inAnim || outAnim || loopAnim) {
                try {
                    const animation = draft.create_materials_text_animations(inAnim, outAnim, loopAnim);
                    if (animation && animation.id) {
                        segment.extra_material_refs.push(animation.id);
                    }
                } catch (e) {}
            }
            
            textIds.push(textMaterial.id);
            segmentIds.push(segment.id);
            segmentInfos.push({ id: segment.id, start, end: caption.end });
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            text_ids: textIds,
            segment_ids: segmentIds,
            segment_infos: segmentInfos,
            message: `✅ 成功添加 ${captionList.length} 条字幕`,
        };
    },
    
    // 添加特效到草稿
    async add_effects(args) {
        const { draft_url, effect_infos } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof effect_infos === 'string' ? JSON.parse(effect_infos) : effect_infos;
        const effectList = infos.infos || infos;
        
        const track = draft.add_tracks(TrackTypes.EFFECT);
        const effectIds = [];
        
        for (const effectInfo of effectList) {
            try {
                const effect = draft.create_materials_video_effects(effectInfo.effect_name);
                const start = effectInfo.start;
                const duration = effectInfo.end - effectInfo.start;
                const segment = track.addSegments(effect.id, start, duration);
                effectIds.push(effect.id);
            } catch (e) {
                // 特效创建失败，跳过
            }
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            effect_ids: effectIds,
            message: `✅ 成功添加 ${effectIds.length} 个特效`,
        };
    },
    
    // 添加滤镜到草稿
    async add_filters(args) {
        const { draft_url, filter_infos } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        const infos = typeof filter_infos === 'string' ? JSON.parse(filter_infos) : filter_infos;
        const filterList = infos.infos || infos;
        
        const track = draft.add_tracks(TrackTypes.FILTER);
        const filterIds = [];
        
        for (const filterInfo of filterList) {
            try {
                const filter = draft.fetch_effect_by_name(filterInfo.filter_name);
                if (filter) {
                    const start = filterInfo.start;
                    const duration = filterInfo.end - filterInfo.start;
                    const segment = track.addSegments(filter.id, start, duration);
                    filterIds.push(filter.id);
                }
            } catch (e) {}
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            track_id: track.id,
            filter_ids: filterIds,
            message: `✅ 成功添加 ${filterIds.length} 个滤镜`,
        };
    },
    
    // 添加关键帧
    async add_keyframes(args) {
        const { draft_url, segment_id, keyframes } = args;
        
        const content = await fetchDraftContent(draft_url);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        // 查找片段
        const targetSegment = draft.get_segment_by_id(segment_id);
        
        if (!targetSegment) {
            return { success: false, error: `找不到片段: ${segment_id}` };
        }
        
        // 添加关键帧
        const kfList = typeof keyframes === 'string' ? JSON.parse(keyframes) : keyframes;
        for (const kf of kfList) {
            if (!targetSegment.common_keyframes) {
                targetSegment.common_keyframes = [];
            }
            targetSegment.common_keyframes.push({
                id: uuidv4(),
                keyframe_list: [{
                    curveType: "Line",
                    graphID: "",
                    id: uuidv4(),
                    left_control: { x: 0, y: 0 },
                    right_control: { x: 0, y: 0 },
                    time_offset: kf.offset,
                    values: [kf.value]
                }],
                property_type: kf.property
            });
        }
        
        const encrypted = encryptAndEncode(JSON.stringify(draft));
        const ossUrl = draft_url.includes('drafId=') ? draft_url.split('drafId=')[1] : draft_url;
        const result = await saveDraftToOss(encrypted, ossUrl);
        
        return {
            success: true,
            ...result,
            message: `✅ 成功添加 ${kfList.length} 个关键帧`,
        };
    },
    
    // 保存草稿到 TOS（火山云）- 完整实现
    async save_draft_to_tos(args) {
        const { draft_url, user_id } = args;
        
        // 获取草稿内容
        let ossUrl = draft_url;
        if (draft_url.includes('drafId=')) {
            ossUrl = draft_url.split('drafId=')[1];
        }
        
        // 获取并解密草稿
        const content = await fetchDraftContent(ossUrl);
        const decrypted = decodeAndDecrypt(content);
        const draft = Draft.fromJSON(decrypted);
        
        // 重新加密
        const draftContent = encryptAndEncode(JSON.stringify(draft));
        
        // 创建 TOS 客户端
        const tosClient = new TosClient({
            accessKeyId: tosConfig.accessKeyId,
            accessKeySecret: tosConfig.accessKeySecret,
            region: tosConfig.region,
            endpoint: tosConfig.endpoint,
        });
        
        // 生成新的草稿 ID 和文件名 (注意：TOS key 不能以 / 开头)
        const draftId = uuidv4();
        const fileName = `0925/draft/${draftId}.json`;
        
        try {
            // 上传到 TOS
            await tosClient.putObject({
                bucket: tosConfig.bucket,
                key: fileName,
                body: Buffer.from(draftContent, 'utf-8'),
            });
            
            // 构建 TOS URL
            const tosUrl = `https://${tosConfig.bucket}.tos-cn-guangzhou.volces.com/${fileName}`;
            const finalDraftUrl = `https://ts.fyshark.com/#/cozeToJianyin?drafId=${tosUrl}`;
            
            // 保存草稿记录到数据库
            if (user_id) {
                try {
                    await axios.post('https://ts-api.fyshark.com/api/save_draft_record', {
                        draft_id: draftId,
                        user_id: user_id,
                        password: '3471qwn'
                    }, {
                        headers: {
                            'accept': 'application/json',
                            'Content-Type': 'application/json'
                        }
                    });
                } catch (e) {
                    // 记录保存失败不影响主流程
                }
            }
            
            return {
                success: true,
                tos_url: tosUrl,
                draft_url: finalDraftUrl,
                draft_id: draftId,
                message: '✅ 已永久保存到火山云 TOS',
            };
        } catch (error) {
            let errorMsg = error.message;
            if (error instanceof TosClientError) {
                errorMsg = `TOS Client Error: ${error.message}`;
            } else if (error instanceof TosServerError) {
                errorMsg = `TOS Server Error: ${error.code} - ${error.message}`;
            }
            return {
                success: false,
                error: errorMsg,
            };
        }
    },
    
    // 加密
    encrypt(args) {
        const content = encryptAndEncode(args.data);
        return { success: true, content };
    },
    
    // 解密
    decrypt(args) {
        const data = decodeAndDecrypt(args.content);
        return { success: true, data };
    },
};

// ============================================================================
// 主入口
// ============================================================================

async function main() {
    const command = process.argv[2];
    const argsJson = process.argv[3];
    
    try {
        const args = argsJson ? JSON.parse(argsJson) : {};
        
        if (!commands[command]) {
            console.log(JSON.stringify({ success: false, error: `Unknown command: ${command}` }));
            return;
        }
        
        const result = await commands[command](args);
        console.log(JSON.stringify(result));
    } catch (error) {
        console.log(JSON.stringify({ success: false, error: error.message, stack: error.stack }));
    }
}

main();
