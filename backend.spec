# -*- mode: python ; coding: utf-8 -*-
"""
AI影视 后端 PyInstaller 打包配置

使用方式:
    pyinstaller backend.spec
"""

import sys
from pathlib import Path

block_cipher = None

# 项目根目录
ROOT_DIR = Path(SPECPATH)

# ============================================================================
# 收集项目模块（agents, core, backend）和依赖
# ============================================================================
from PyInstaller.utils.hooks import collect_submodules, collect_data_files, collect_all

# 收集项目模块的所有子模块
agents_imports = collect_submodules('agents')
core_imports = collect_submodules('core')
backend_imports = collect_submodules('backend')

# 收集 jaraco 及相关依赖 (pkg_resources 需要)
jaraco_datas, jaraco_binaries, jaraco_hiddenimports = collect_all('jaraco')
jaraco_text_datas, jaraco_text_binaries, jaraco_text_hiddenimports = collect_all('jaraco.text')

# 收集其他可能需要的包
pydantic_datas, pydantic_binaries, pydantic_hiddenimports = collect_all('pydantic')
httpx_datas, httpx_binaries, httpx_hiddenimports = collect_all('httpx')

# 需要包含的数据文件
datas = [
    # 数据配置文件
    (str(ROOT_DIR / 'data' / 'llm_config.json'), 'data'),
    # 风格配置
    (str(ROOT_DIR / 'styles'), 'styles'),
    
    # ======== 项目源代码模块 ========
    # agents 模块 - AI Agent 核心逻辑
    (str(ROOT_DIR / 'agents'), 'agents'),
    # core 模块 - 配置和公共模块
    (str(ROOT_DIR / 'core'), 'core'),
    # backend 模块 - 后端服务
    (str(ROOT_DIR / 'backend'), 'backend'),
]

# 隐藏导入（一些动态导入的模块）
hiddenimports = [
    # FastAPI 相关
    'uvicorn',
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    'uvicorn.config',
    'uvicorn.main',
    # Starlette
    'starlette',
    'starlette.routing',
    'starlette.middleware',
    'starlette.staticfiles',
    # Pydantic
    'pydantic',
    'pydantic_core',
    'pydantic_settings',
    # LangChain 相关
    'langchain',
    'langchain_core',
    'langchain_openai',
    'langchain_community',
    'langgraph',
    'langgraph.graph',
    'langgraph.prebuilt',
    # LangGraph checkpoint
    'langgraph_checkpoint_sqlite',
    # DeepAgents
    'deepagents',
    # 其他
    'aiofiles',
    'orjson',
    'sse_starlette',
    'sse_starlette.sse',
    'httpx',
    'httpx._transports',
    'httpx._transports.default',
    'json_repair',
    # 媒体处理
    'PIL',
    'PIL.Image',
    'PIL.ImageDraw',
    'PIL.ImageFont',
    'moviepy',
    'moviepy.editor',
    'mutagen',
    # 网络/存储
    'oss2',
    'tos',
    'replicate',
    'aiohttp',
    # 加密
    'cryptography',
    # 多进程
    'multiprocessing',
    # Email (有些库依赖)
    'email.mime.text',
    'email.mime.multipart',
    # SQLite
    'sqlite3',
    # Anyio (FastAPI 依赖)
    'anyio',
    'anyio._backends',
    'anyio._backends._asyncio',
    # pkg_resources 依赖
    'jaraco',
    'jaraco.text',
    'jaraco.functools',
    'jaraco.context',
    'pkg_resources',
    'pkg_resources.extern',
    # importlib 相关
    'importlib',
    'importlib.metadata',
    'importlib.resources',
    # 其他可能的依赖
    'zipp',
    'more_itertools',
]

# 合并自动收集的隐藏导入
hiddenimports.extend(agents_imports)
hiddenimports.extend(core_imports)
hiddenimports.extend(backend_imports)
hiddenimports.extend(jaraco_hiddenimports)
hiddenimports.extend(jaraco_text_hiddenimports)
hiddenimports.extend(pydantic_hiddenimports)
hiddenimports.extend(httpx_hiddenimports)

# 去重
hiddenimports = list(set(hiddenimports))

# 合并 datas
additional_datas = jaraco_datas + jaraco_text_datas + pydantic_datas + httpx_datas

# 合并 binaries
additional_binaries = jaraco_binaries + jaraco_text_binaries + pydantic_binaries + httpx_binaries

a = Analysis(
    ['backend/server.py'],
    pathex=[str(ROOT_DIR)],
    binaries=additional_binaries,
    datas=datas + additional_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'scipy',
        'numpy.testing',
        'pytest',
        'setuptools',
        '_pytest',
        'IPython',
        'jupyter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='ai-movie-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # 开发测试阶段保持 True，便于查看日志
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# macOS App Bundle (可选，生产环境使用)
if sys.platform == 'darwin':
    app = BUNDLE(
        exe,
        name='ai-movie-backend.app',
        icon=None,
        bundle_identifier='com.sutui.aimovie.backend',
    )
