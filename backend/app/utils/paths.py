"""路径工具函数 - 统一处理静态文件路径"""
from pathlib import Path
import os


def get_static_dir() -> Path:
    """
    获取静态文件目录的绝对路径
    
    在不同环境中返回正确的静态文件目录：
    - Docker 环境：/app/static (PYTHONPATH=/app, backend在/app/backend/)
    - 本地环境：项目根目录/static (backend 的父目录)
    
    Returns:
        Path: 静态文件目录的绝对路径
    """
    # 尝试从环境变量获取（可以在 docker-compose 中设置）
    static_dir_env = os.getenv("STATIC_DIR")
    if static_dir_env:
        static_dir = Path(static_dir_env)
        if static_dir.exists():
            return static_dir
    
    # 从当前文件位置计算项目根目录
    # backend/app/utils/paths.py -> backend/app/utils -> backend/app -> backend -> project_root
    current_file = Path(__file__).resolve()
    backend_root = current_file.parent.parent.parent  # backend/
    project_root = backend_root.parent  # project_root/
    
    # 尝试项目根目录的 static
    static_dir = project_root / "static"
    if static_dir.exists():
        return static_dir
    
    # 如果项目根目录的 static 不存在，尝试当前工作目录的 static（Docker 环境）
    cwd_static = Path.cwd() / "static"
    if cwd_static.exists():
        return cwd_static
    
    # 如果都不存在，返回项目根目录的 static（会被自动创建）
    return static_dir


def get_data_dir() -> Path:
    """
    获取数据目录的绝对路径
    
    Returns:
        Path: 数据目录的绝对路径
    """
    # 尝试从环境变量获取
    data_dir_env = os.getenv("DATA_DIR")
    if data_dir_env:
        data_dir = Path(data_dir_env)
        if data_dir.exists():
            return data_dir
    
    # 从当前文件位置计算项目根目录
    current_file = Path(__file__).resolve()
    backend_root = current_file.parent.parent.parent  # backend/
    project_root = backend_root.parent  # project_root/
    
    # 尝试项目根目录的 data
    data_dir = project_root / "data"
    if data_dir.exists():
        return data_dir
    
    # 如果项目根目录的 data 不存在，尝试当前工作目录的 data（Docker 环境）
    cwd_data = Path.cwd() / "data"
    if cwd_data.exists():
        return cwd_data
    
    # 如果都不存在，返回项目根目录的 data（会被自动创建）
    return data_dir


def ensure_static_dirs():
    """确保所有必要的静态文件目录存在"""
    static_dir = get_static_dir()
    
    # 创建必要的子目录
    dirs_to_create = [
        static_dir,
        static_dir / "audio",
        static_dir / "images",
        static_dir / "images" / "scenes",
        static_dir / "images" / "characters",
        static_dir / "video",
        static_dir / "video" / "scenes",
    ]
    
    for dir_path in dirs_to_create:
        dir_path.mkdir(parents=True, exist_ok=True)
    
    return static_dir


def ensure_data_dirs():
    """确保数据目录存在"""
    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir
