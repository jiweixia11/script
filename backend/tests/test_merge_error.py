"""
测试音频合并并捕获详细错误
"""
import asyncio
import sys
import os
import traceback
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def test_merge_with_error_capture():
    """测试音频合并并捕获所有错误"""
    print("=" * 60)
    print("音频合并错误诊断")
    print("=" * 60)
    
    try:
        # 1. 检查基本导入
        print("\n1. 检查基本导入...")
        from backend.app.routers.audio import merge_audio, MergeRequest
        from backend.app.models.database import async_session_maker
        print("   ✓ 导入成功")
        
        # 2. 查找测试文件
        print("\n2. 查找测试音频文件...")
        audio_dir = Path("static/audio")
        if not audio_dir.exists():
            print(f"   ✗ 音频目录不存在: {audio_dir.absolute()}")
            return
        
        mp3_files = [
            f for f in audio_dir.iterdir()
            if f.suffix == '.mp3' and not f.name.startswith('merged_') 
            and not f.name.startswith('list_') and f.name != 'silence_temp.mp3'
        ]
        
        if len(mp3_files) < 2:
            print(f"   ✗ 文件数量不足 (需要至少 2 个，找到 {len(mp3_files)} 个)")
            return
        
        test_files = mp3_files[:2]
        audio_urls = [f"/static/audio/{f.name}" for f in test_files]
        print(f"   ✓ 找到测试文件: {[f.name for f in test_files]}")
        
        # 3. 检查 pydub
        print("\n3. 检查 pydub...")
        try:
            import pydub
            print("   ✓ pydub 已安装")
            try:
                from pydub import AudioSegment
                print("   ✓ AudioSegment 导入成功")
            except Exception as e:
                print(f"   ✗ AudioSegment 导入失败: {e}")
                traceback.print_exc()
                return
        except ImportError as e:
            print(f"   ✗ pydub 未安装: {e}")
            print("   请运行: pip install pydub")
            return
        
        # 4. 检查 FFmpeg
        print("\n4. 检查 FFmpeg...")
        import subprocess
        try:
            result = subprocess.run(["ffmpeg", "-version"], 
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                print("   ✓ FFmpeg 可用")
            else:
                print("   ⚠ FFmpeg 命令返回非零状态")
        except FileNotFoundError:
            print("   ⚠ FFmpeg 未找到 (pydub 需要 FFmpeg)")
            print("   建议安装: brew install ffmpeg (macOS)")
        except Exception as e:
            print(f"   ⚠ FFmpeg 检查失败: {e}")
        
        # 5. 执行合并测试
        print("\n5. 执行合并测试...")
        request = MergeRequest(
            audio_urls=audio_urls,
            scene_id=None
        )
        
        print(f"   请求音频 URLs: {audio_urls}")
        
        async with async_session_maker() as db:
            try:
                print("   开始合并...")
                result = await merge_audio(request, db)
                print(f"\n   ✓ 合并成功!")
                print(f"   结果 URL: {result.merged_audio_url}")
                
                # 检查文件
                merged_file = Path(result.merged_audio_url.lstrip("/"))
                if merged_file.exists():
                    size = merged_file.stat().st_size
                    print(f"   文件大小: {size} 字节")
                    if size > 0:
                        print("   ✓ 文件正常")
                    else:
                        print("   ✗ 文件为空!")
                else:
                    print(f"   ✗ 文件不存在: {merged_file}")
                    
            except Exception as e:
                print(f"\n   ✗ 合并失败!")
                print(f"   错误类型: {type(e).__name__}")
                print(f"   错误信息: {str(e)}")
                print(f"\n   详细错误堆栈:")
                traceback.print_exc()
                
                # 提供解决建议
                print(f"\n   可能的解决方案:")
                error_str = str(e).lower()
                if "pydub" in error_str or "audiosegment" in error_str:
                    print("   1. 安装 pydub: pip install pydub")
                    print("   2. 安装 FFmpeg: brew install ffmpeg (macOS)")
                elif "ffmpeg" in error_str or "not found" in error_str:
                    print("   1. 安装 FFmpeg: brew install ffmpeg (macOS)")
                    print("   2. 确保 FFmpeg 在 PATH 中")
                elif "file" in error_str and ("not found" in error_str or "不存在" in error_str):
                    print("   1. 检查音频文件路径是否正确")
                    print("   2. 确保音频文件存在且可读")
                else:
                    print("   1. 检查后端日志获取更多信息")
                    print("   2. 确保所有依赖已正确安装")
                return False
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        traceback.print_exc()
        return False
    
    print("\n" + "=" * 60)
    return True

if __name__ == "__main__":
    success = asyncio.run(test_merge_with_error_capture())
    if not success:
        sys.exit(1)
