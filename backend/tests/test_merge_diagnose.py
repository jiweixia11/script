"""
诊断音频合并功能的问题
"""
import sys
import os
from pathlib import Path

print("=" * 60)
print("音频合并功能诊断")
print("=" * 60)

# 1. 检查 Python 版本
print("\n1. Python 版本检查:")
print(f"   Python 版本: {sys.version}")
print(f"   Python 版本信息: {sys.version_info}")

# 2. 检查 pydub
print("\n2. pydub 检查:")
try:
    import pydub
    print(f"   ✓ pydub 已安装 (版本: {pydub.__version__ if hasattr(pydub, '__version__') else '未知'})")
except ImportError as e:
    print(f"   ✗ pydub 未安装: {e}")
    print("   请运行: pip install pydub")

# 3. 检查 FFmpeg
print("\n3. FFmpeg 检查:")
import subprocess
try:
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=5)
    if result.returncode == 0:
        version_line = result.stdout.split('\n')[0]
        print(f"   ✓ FFmpeg 已安装: {version_line}")
    else:
        print("   ✗ FFmpeg 命令执行失败")
except FileNotFoundError:
    print("   ✗ FFmpeg 未安装或不在 PATH 中")
    print("   请安装 FFmpeg: brew install ffmpeg (macOS) 或 apt-get install ffmpeg (Linux)")
except Exception as e:
    print(f"   ✗ FFmpeg 检查失败: {e}")

# 4. 检查音频目录
print("\n4. 音频目录检查:")
audio_dir = Path("static/audio")
if audio_dir.exists():
    print(f"   ✓ 音频目录存在: {audio_dir.absolute()}")
    mp3_files = [f for f in audio_dir.iterdir() if f.suffix == '.mp3' 
                 and not f.name.startswith('merged_') 
                 and not f.name.startswith('list_') 
                 and f.name != 'silence_temp.mp3']
    print(f"   ✓ 找到 {len(mp3_files)} 个可用音频文件")
    if len(mp3_files) >= 2:
        print(f"   ✓ 有足够的文件进行测试 (至少需要 2 个)")
        print(f"   示例文件: {mp3_files[0].name}, {mp3_files[1].name}")
    else:
        print(f"   ✗ 文件数量不足 (需要至少 2 个，找到 {len(mp3_files)} 个)")
else:
    print(f"   ✗ 音频目录不存在: {audio_dir.absolute()}")

# 5. 检查静音文件
print("\n5. 静音文件检查:")
silence_path = audio_dir / "silence_temp.mp3"
if silence_path.exists():
    print(f"   ✓ 静音文件存在: {silence_path.absolute()}")
    print(f"   文件大小: {silence_path.stat().st_size} 字节")
else:
    print(f"   ⚠ 静音文件不存在 (将在首次运行时创建): {silence_path.absolute()}")

# 6. 测试 pydub 导入和使用
print("\n6. pydub 功能测试:")
try:
    from pydub import AudioSegment
    print("   ✓ AudioSegment 导入成功")
    
    # 测试创建空音频
    try:
        empty = AudioSegment.empty()
        print("   ✓ 可以创建空音频段")
    except Exception as e:
        print(f"   ✗ 创建空音频段失败: {e}")
    
    # 测试创建静音
    try:
        silence = AudioSegment.silent(duration=500)
        print("   ✓ 可以创建静音 (500ms)")
    except Exception as e:
        print(f"   ✗ 创建静音失败: {e}")
    
    # 如果有音频文件，测试加载
    if audio_dir.exists():
        mp3_files = [f for f in audio_dir.iterdir() if f.suffix == '.mp3' 
                     and not f.name.startswith('merged_') 
                     and not f.name.startswith('list_') 
                     and f.name != 'silence_temp.mp3']
        if mp3_files:
            try:
                test_file = mp3_files[0]
                segment = AudioSegment.from_file(str(test_file))
                print(f"   ✓ 可以加载音频文件: {test_file.name} (时长: {len(segment)}ms)")
            except Exception as e:
                print(f"   ✗ 加载音频文件失败: {e}")
                print(f"   这通常意味着需要安装 FFmpeg 或配置正确的路径")
    
except ImportError:
    print("   ✗ pydub 未安装")
except Exception as e:
    print(f"   ✗ pydub 功能测试失败: {e}")

print("\n" + "=" * 60)
print("诊断完成")
print("=" * 60)
