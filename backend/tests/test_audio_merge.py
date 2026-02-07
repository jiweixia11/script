"""
测试音频拼接功能
"""
import asyncio
import sys
import os
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_audio_merge():
    """测试音频拼接功能"""
    print("=" * 60)
    print("音频拼接功能测试")
    print("=" * 60)
    
    # 查找一些现有的音频文件用于测试
    audio_dir = Path("static/audio")
    if not audio_dir.exists():
        print(f"错误: 音频目录不存在: {audio_dir}")
        return False
    
    # 查找一些 MP3 文件（排除 merged 和 list 文件）
    audio_files = [
        f for f in audio_dir.iterdir()
        if f.suffix == '.mp3' and not f.name.startswith('merged_') 
        and not f.name.startswith('list_') and f.name != 'silence_temp.mp3'
    ]
    
    if len(audio_files) < 2:
        print(f"错误: 需要至少 2 个音频文件进行测试，但只找到 {len(audio_files)} 个")
        return False
    
    # 使用前两个文件
    test_files = audio_files[:2]
    audio_urls = [f"/static/audio/{f.name}" for f in test_files]
    
    print(f"\n使用文件进行测试:")
    for url in audio_urls:
        file_path = Path("app") / url.lstrip("/")
        if file_path.exists():
            size = file_path.stat().st_size
            print(f"  - {url} ({size} bytes)")
        else:
            print(f"  - {url} (文件不存在!)")
    
    # 测试合并逻辑
    print(f"\n开始测试合并逻辑...")
    
    try:
        from backend.app.routers.audio import merge_audio, MergeRequest
        from backend.app.models.database import async_session_maker
        from sqlalchemy.ext.asyncio import AsyncSession
        
        request = MergeRequest(
            audio_urls=audio_urls,
            scene_id=None
        )
        
        async with async_session_maker() as db:
            try:
                result = await merge_audio(request, db)
                
                print(f"\n✓ 音频拼接成功!")
                print(f"  合并后的音频 URL: {result.merged_audio_url}")
                
                # 检查文件是否存在
                merged_file = Path("app") / result.merged_audio_url.lstrip("/")
                if merged_file.exists():
                    file_size = merged_file.stat().st_size
                    print(f"  文件大小: {file_size} 字节 ({file_size / 1024:.2f} KB)")
                    
                    if file_size == 0:
                        print("  ⚠ 警告: 合并后的文件为空!")
                        return False
                    else:
                        print("  ✓ 文件大小正常")
                        return True
                else:
                    print(f"  ✗ 错误: 合并后的文件不存在: {merged_file}")
                    return False
                    
            except Exception as e:
                print(f"\n✗ 音频拼接失败: {e}")
                import traceback
                traceback.print_exc()
                return False
                
    except ImportError as e:
        print(f"\n✗ 导入错误: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_audio_merge())
    print("=" * 60)
    if success:
        print("测试完成!")
        sys.exit(0)
    else:
        print("测试失败!")
        sys.exit(1)
