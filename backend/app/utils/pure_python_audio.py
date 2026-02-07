"""
纯Python音频拼接工具（不依赖ffmpeg）
使用 mutagen 和其他Python库来处理MP3文件拼接
"""
import os
import logging
from typing import List
from pathlib import Path

logger = logging.getLogger(__name__)


def _get_mp3_info(data: bytes) -> tuple:
    """
    获取MP3帧信息
    Returns: (version, layer, sample_rate, channel_mode)
    """
    start = _find_mp3_frame_start(data)
    if start < 0 or start + 4 > len(data):
        return (0, 0, 0, 0)
        
    header = data[start:start+4]
    b1 = header[1]
    b2 = header[2]
    
    version_bits = (b1 >> 3) & 0x03
    layer_bits = (b1 >> 1) & 0x03
    
    samplerate_idx = (b2 >> 2) & 0x03
    channel_mode = (b2 >> 6) & 0x03
    
    # Samplerate lookup (Hz)
    samplerates = {}
    samplerates[3] = [44100, 48000, 32000] # V1
    samplerates[2] = [22050, 24000, 16000] # V2
    samplerates[0] = [11025, 12000, 8000]  # V2.5
    
    try:
        sample_rate = samplerates[version_bits][samplerate_idx]
    except KeyError:
        sample_rate = 0
        
    return (version_bits, layer_bits, sample_rate, channel_mode)

def merge_mp3_pure_python(file_paths: List[str], silence_path: str, output_path: str) -> bool:
    """
    使用纯Python方法拼接MP3文件（不依赖ffmpeg）
    自动检测采样率，如果静音文件采样率不匹配则跳过静音插入，避免破坏流结构
    """
    try:
        output_data = bytearray()
        total_files = len(file_paths)
        
        logger.info(f"Starting MP3 merge with {total_files} files")
        
        # 1. 确定目标采样率 (根据第一个文件)
        target_sample_rate = 0
        target_version = 0
        target_layer = 0
        
        # 预读取第一个有效文件
        for fp in file_paths:
            if os.path.exists(fp):
                try:
                    with open(fp, 'rb') as f:
                        header_chunk = f.read(4096)
                        info = _get_mp3_info(header_chunk)
                        if info[2] > 0:
                            target_version, target_layer, target_sample_rate, _ = info
                            logger.info(f"Target audio format detected: Version={target_version}, Layer={target_layer}, Rate={target_sample_rate}Hz")
                            break
                except:
                    continue
        
        # 2. 检查静音文件兼容性
        use_silence = False
        silence_data_content = b""
        
        if os.path.exists(silence_path) and target_sample_rate > 0:
            try:
                with open(silence_path, 'rb') as f:
                    silence_raw = f.read()
                    s_info = _get_mp3_info(silence_raw)
                    if s_info[2] == target_sample_rate:
                        use_silence = True
                        # 预处理静音数据：移除ID3和Xing
                        silence_data_content = _extract_mp3_audio_data(silence_raw)
                        # 再次移除 Xing (以防 extract 没移干净)
                        silence_data_content = _remove_xing_frame(silence_data_content)
                        logger.info("Silence file compatible, will be used.")
                    else:
                        logger.warning(f"Silence file sample rate ({s_info[2]}Hz) mismatch with target ({target_sample_rate}Hz). Skipping silence insertion.")
            except Exception as e:
                logger.warning(f"Failed to check silence file: {e}")

        # 3. 开始拼接
        for i, file_path in enumerate(file_paths):
            if not os.path.exists(file_path):
                continue
                
            try:
                with open(file_path, 'rb') as f:
                    data = f.read()
                
                # 检查该文件采样率是否一致（可选，但推荐）
                curr_info = _get_mp3_info(data[:4096])
                if curr_info[2] > 0 and curr_info[2] != target_sample_rate:
                    logger.warning(f"File {file_path} sample rate {curr_info[2]}Hz mismatch target {target_sample_rate}Hz. Concatenation may produce glitches.")
                
                # 提取音频并移除 Xing
                audio_data = _extract_mp3_audio_data(data)
                audio_data = _remove_xing_frame(audio_data)
                
                output_data.extend(audio_data)
                
                # 插入静音
                if i < len(file_paths) - 1 and use_silence:
                    output_data.extend(silence_data_content)
                    
            except Exception as e:
                logger.error(f"Error processing file {file_path}: {e}")
                continue
                
        if len(output_data) == 0:
            return False
            
        with open(output_path, 'wb') as f:
            f.write(output_data)
            
        return True
        
    except Exception as e:
        logger.error(f"Pure Python MP3 merge failed: {e}")
        return False


def _find_mp3_frame_start(data: bytes, start_pos: int = 0) -> int:
    """
    查找MP3帧的起始位置
    MP3帧同步字：0xFF 0xFB/0xFA/0xF9/0xF2等（第二个字节高4位为0xF）
    """
    # 扩大搜索范围，最多搜索前10KB
    search_end = min(len(data) - 1, start_pos + 10240)
    
    for i in range(start_pos, search_end):
        if data[i] == 0xFF and i + 1 < len(data):
            next_byte = data[i + 1]
            # MP3帧同步特征：0xFF 后跟 0xF0-0xFF 范围的值
            # 检查：第二个字节的高3位应该是 111 (0xE0)
            if (next_byte & 0xE0) == 0xE0:  # 匹配 0xE0-0xFF (111xxxxx)
                # 进一步验证：确保是有效的MP3帧头
                if i + 3 < len(data):
                    frame_header_byte2 = data[i + 1]
                    # MP3帧头格式：
                    # Byte 1: 0xFF
                    # Byte 2: 111xxxxx (sync bits + version + layer)
                    version = (frame_header_byte2 >> 3) & 0x03  # bits 3-4: version
                    layer = (frame_header_byte2 >> 1) & 0x03     # bits 1-2: layer
                    # 有效的MP3帧：
                    # - version: 00=2.5, 01=reserved, 10=2, 11=1
                    # - layer: 00=reserved, 01=III, 10=II, 11=I
                    # 我们接受所有非保留的组合
                    if version != 1 and layer != 0:
                        # 验证bitrate和samplerate字段不是保留值
                        byte3 = data[i + 2]
                        bitrate_index = (byte3 >> 4) & 0x0F
                        samplerate_index = (byte3 >> 2) & 0x03
                        # bitrate_index和samplerate_index都不应该是全0或全1（通常）
                        if bitrate_index != 0x00 and bitrate_index != 0x0F:
                            if samplerate_index != 0x03:  # samplerate_index 0x03在某些情况下是有效的，但这里保守处理
                                return i
                        # 即使bitrate检查失败，如果版本和层是正确的，也接受
                        if version in [0, 2, 3] and layer in [1, 2, 3]:
                            return i
    return -1


def _find_last_mp3_frame_end(data: bytes) -> int:
    """
    查找最后一个MP3帧的结束位置
    保守策略：只跳过ID3v1标签，保留所有数据
    """
    # 检查是否有ID3v1标签（在文件末尾128字节）
    if len(data) >= 128:
        id3v1_start = len(data) - 128
        if data[id3v1_start:id3v1_start+3] == b'TAG':
            # 找到ID3v1标签，返回标签开始位置
            return id3v1_start
    
    # 没有ID3v1标签，返回文件末尾
    return len(data)


def _get_frame_size(header: bytes) -> int:
    """
    计算MP3帧大小
    Header: 4 bytes
    AAAA AAAA AAAB BCCD EEEE FFGH IIJJ KLMM
    A: Sync (11 bits)
    B: Version (2 bits): 00=2.5, 01=res, 10=2, 11=1
    C: Layer (2 bits): 00=res, 01=III, 10=II, 11=I
    D: Protection (1 bit): 0=CRC, 1=No CRC
    E: Bitrate Index (4 bits)
    F: Sample Rate Index (2 bits)
    G: Padding (1 bit)
    """
    if len(header) < 4:
        return 0
        
    b1 = header[1]
    b2 = header[2]
    
    version_bits = (b1 >> 3) & 0x03
    layer_bits = (b1 >> 1) & 0x03
    
    # Simple mapping
    # Versions: 0=2.5, 2=2, 3=1
    # Layers: 1=III, 2=II, 3=I
    
    bitrate_idx = (b2 >> 4) & 0x0F
    samplerate_idx = (b2 >> 2) & 0x03
    padding = (b2 >> 1) & 0x01
    
    if version_bits == 1 or layer_bits == 0:
        return 0 # Invalid
    if bitrate_idx == 0 or bitrate_idx == 15:
        return 0 # Free or Bad
    if samplerate_idx == 3:
        return 0 # Reserved
        
    # Bitrate lookup (kbps)
    bitrates = {}
    # V1 L1
    bitrates[(3, 3)] = [0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448]
    # V1 L2
    bitrates[(3, 2)] = [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384]
    # V1 L3
    bitrates[(3, 1)] = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
    # V2/2.5 L1
    bitrates[(2, 3)] = [0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256]
    bitrates[(0, 3)] = bitrates[(2, 3)]
    # V2/2.5 L2/L3
    v2_l23 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
    bitrates[(2, 2)] = v2_l23
    bitrates[(2, 1)] = v2_l23
    bitrates[(0, 2)] = v2_l23
    bitrates[(0, 1)] = v2_l23
    
    # Samplerate lookup (Hz)
    samplerates = {}
    samplerates[3] = [44100, 48000, 32000]
    samplerates[2] = [22050, 24000, 16000]
    samplerates[0] = [11025, 12000, 8000]
    
    try:
        bitrate = bitrates[(version_bits, layer_bits)][bitrate_idx] * 1000
        samplerate = samplerates[version_bits][samplerate_idx]
    except KeyError:
        return 0
        
    if layer_bits == 3: # Layer I
        return int((12 * bitrate / samplerate + padding) * 4)
    else: # Layer II/III
        # For V1, slot is 144 * BR / SR
        # For V2/2.5 L3, slot is 72 * BR / SR (Wait, is it?)
        # Layer III ISO/IEC 11172-3 (V1): 144 * bitrate / samplerate
        # Layer III ISO/IEC 13818-3 (V2): 72 * bitrate / samplerate
        factor = 144
        if layer_bits == 1 and version_bits != 3: # V2/2.5 Layer III
            factor = 72
            
        return int(factor * bitrate / samplerate + padding)

def _remove_xing_frame(data: bytes) -> bytes:
    """
    检查并移除第一个帧如果是Xing/Info帧
    这对合并MP3至关重要，因为Xing头包含的持续时间信息在合并后会失效，导致播放器只播放第一段
    """
    # 查找第一帧
    start = _find_mp3_frame_start(data)
    if start < 0 or start + 4 > len(data):
        return data
        
    # 解析头部
    header = data[start:start+4]
    b1 = header[1]
    b2 = header[2]
    
    version_idx = (b1 >> 3) & 0x03
    layer_idx = (b1 >> 1) & 0x03
    protection_bit = (b1 & 0x01)
    
    # 只处理 Layer III
    if layer_idx != 1: 
        return data 
    
    version = 1.0
    if version_idx == 0: version = 2.5
    elif version_idx == 2: version = 2.0
    # version_idx 1 is reserved, 3 is version 1.0
    
    channel_mode = (b2 >> 6) & 0x03
    is_mono = (channel_mode == 3)
    
    # 计算 Xing/Info 偏移量 (相对于帧起始位置)
    # Side Info 长度:
    # MPEG 1 Stereo: 32 bytes
    # MPEG 1 Mono: 17 bytes
    # MPEG 2 Stereo: 17 bytes
    # MPEG 2 Mono: 9 bytes
    # Header 长度: 4 bytes
    # Xing ID 位于 Header + Side Info 之后
    
    side_info_len = 0
    if version == 1.0:
        side_info_len = 17 if is_mono else 32
    else: # 2.0 or 2.5
        side_info_len = 9 if is_mono else 17
        
    # Xing/Info 标签位置 = start + header(4) + [CRC(2)] + side_info
    extra_offset = 0
    if protection_bit == 0: # 0 means CRC follows
        extra_offset = 2
        
    sig_start = start + 4 + extra_offset + side_info_len
    
    if sig_start + 4 > len(data):
        return data
        
    signature = data[sig_start:sig_start+4]
    
    is_xing = False
    if signature == b'Xing' or signature == b'Info':
        is_xing = True
        logger.info(f"Found Xing/Info header at offset {sig_start}")
    else:
        # 暴力搜索 fallback
        nearby = data[start:start+120]
        xing_pos = nearby.find(b'Xing')
        if xing_pos == -1:
            xing_pos = nearby.find(b'Info')
        
        if xing_pos > 0:
            is_xing = True
            logger.info(f"Found Xing/Info header at non-standard offset {start + xing_pos}")

    if is_xing:
        # Calculate frame size to skip exactly one frame
        frame_size = _get_frame_size(header)
        if frame_size > 0 and start + frame_size <= len(data):
            logger.info(f"Removing Xing frame of size {frame_size} bytes")
            return data[start + frame_size:]
        else:
            # Fallback if frame size calculation fails
            logger.warning("Could not calculate frame size, searching for next sync")
            next_sync = _find_mp3_frame_start(data, start + 4)
            if next_sync > 0:
                return data[next_sync:]
            # If no next sync found, maybe it's the only frame
            return data[start + 4:] # Risky but better than keeping it?
            
    return data


def _extract_mp3_audio_data(data: bytes) -> bytes:
    """
    从MP3文件中提取音频数据（跳过ID3标签，保留所有音频数据）
    保守策略：只跳过确定的ID3标签，保留所有其他数据
    """
    audio_start = 0
    audio_end = len(data)
    
    # 1. 跳过ID3v2标签（如果在文件开头）
    if data.startswith(b'ID3'):
        try:
            if len(data) >= 10:
                # ID3v2标签大小在偏移6-9（4字节，每个字节的最高位不使用）
                size_bytes = data[6:10]
                id3v2_size = (size_bytes[0] << 21) | (size_bytes[1] << 14) | (size_bytes[2] << 7) | size_bytes[3]
                tag_end = 10 + id3v2_size
                if tag_end <= len(data):
                    audio_start = tag_end
                    logger.debug(f"Found ID3v2 tag, skipping {tag_end} bytes")
                else:
                    # 标签大小异常，保守处理：只跳过头部
                    audio_start = 10
                    logger.warning(f"ID3v2 tag size {id3v2_size} exceeds file size, skipping only header")
        except (IndexError, ValueError) as e:
            logger.warning(f"Failed to parse ID3v2 tag: {e}, skipping only header")
            audio_start = 10 if len(data) >= 10 else 0
    
    # 2. 跳过ID3v1标签（如果在文件末尾）
    if len(data) >= 128:
        id3v1_start = len(data) - 128
        if data[id3v1_start:id3v1_start+3] == b'TAG':
            audio_end = id3v1_start
            logger.debug(f"Found ID3v1 tag, excluding last 128 bytes")
    
    # 3. 提取音频数据
    if audio_start >= audio_end:
        logger.warning(f"audio_start ({audio_start}) >= audio_end ({audio_end}), using all data")
        return _remove_xing_frame(data)
    
    audio_data = data[audio_start:audio_end]
    
    # 4. 验证数据不为空
    if len(audio_data) == 0:
        logger.warning("Extracted audio data is empty, returning all data")
        return _remove_xing_frame(data)
    
    # 5. Remove Xing/Info frame if present
    audio_data = _remove_xing_frame(audio_data)
    
    return audio_data


def _merge_mp3_with_mutagen(file_paths: List[str], silence_path: str, output_path: str) -> bool:
    """使用改进的方法进行MP3拼接（正确识别MP3帧边界）"""
    try:
        output_data = bytearray()
        total_files = len(file_paths)
        
        logger.info(f"Starting MP3 merge with {total_files} files")
        
        for i, file_path in enumerate(file_paths):
            logger.info(f"Processing file {i+1}/{total_files}: {file_path}")
            
            if not os.path.exists(file_path):
                logger.error(f"File not found: {file_path}, skipping...")
                continue  # 跳过不存在的文件，而不是返回False
                
            # 读取文件
            try:
                with open(file_path, 'rb') as f:
                    data = f.read()
                logger.info(f"Read {len(data)} bytes from {file_path}")
            except Exception as e:
                logger.error(f"Failed to read file {file_path}: {e}, skipping...")
                continue
            
            # 提取音频数据（跳过ID3标签，保留所有MP3帧）
            audio_data = _extract_mp3_audio_data(data)
            logger.info(f"Extracted {len(audio_data)} bytes of audio data from {file_path}")
            
            if len(audio_data) == 0:
                logger.warning(f"No audio data extracted from {file_path}, using fallback method")
                # 如果提取失败，至少尝试跳过ID3标签
                if data.startswith(b'ID3'):
                    try:
                        if len(data) >= 10:
                            size_bytes = data[6:10]
                            id3v2_size = (size_bytes[0] << 21) | (size_bytes[1] << 14) | (size_bytes[2] << 7) | size_bytes[3]
                            tag_end = 10 + id3v2_size
                            if tag_end < len(data):
                                audio_data = data[tag_end:]
                            else:
                                audio_data = data
                    except Exception as e:
                        logger.warning(f"Failed to parse ID3v2 tag: {e}, skipping first 1024 bytes")
                        audio_data = data[1024:] if len(data) > 1024 else data
                else:
                    audio_data = data
                
                # 移除ID3v1标签
                if len(audio_data) >= 128 and audio_data[-128:].startswith(b'TAG'):
                    audio_data = audio_data[:-128]
                    logger.info(f"Removed ID3v1 tag, remaining: {len(audio_data)} bytes")
            
            # 添加到输出数据
            before_size = len(output_data)
            output_data.extend(audio_data)
            after_size = len(output_data)
            logger.info(f"Added {after_size - before_size} bytes to output (total: {after_size} bytes)")
            
            # 在文件之间插入静音
            if i < len(file_paths) - 1 and os.path.exists(silence_path):
                try:
                    with open(silence_path, 'rb') as f:
                        silence_data = f.read()
                    logger.info(f"Read {len(silence_data)} bytes from silence file")
                    
                    # 提取静音文件的音频数据
                    silence_audio = _extract_mp3_audio_data(silence_data)
                    logger.info(f"Extracted {len(silence_audio)} bytes of silence audio")
                    
                    if len(silence_audio) == 0:
                        logger.warning("No silence audio extracted, using fallback method")
                        # Fallback：简单跳过ID3标签
                        if silence_data.startswith(b'ID3'):
                            try:
                                if len(silence_data) >= 10:
                                    size_bytes = silence_data[6:10]
                                    id3v2_size = (size_bytes[0] << 21) | (size_bytes[1] << 14) | (size_bytes[2] << 7) | size_bytes[3]
                                    tag_end = 10 + id3v2_size
                                    if tag_end < len(silence_data):
                                        silence_audio = silence_data[tag_end:]
                                    else:
                                        silence_audio = silence_data
                            except Exception as e:
                                logger.warning(f"Failed to parse silence ID3v2 tag: {e}")
                                silence_audio = silence_data[1024:] if len(silence_data) > 1024 else silence_data
                        else:
                            silence_audio = silence_data
                        
                        # 移除ID3v1标签
                        if len(silence_audio) >= 128 and silence_audio[-128:].startswith(b'TAG'):
                            silence_audio = silence_audio[:-128]
                    
                    before_silence = len(output_data)
                    output_data.extend(silence_audio)
                    after_silence = len(output_data)
                    logger.info(f"Added {after_silence - before_silence} bytes of silence (total: {after_silence} bytes)")
                except Exception as e:
                    logger.error(f"Failed to add silence between files: {e}, continuing...")
                    # 即使静音插入失败，也继续处理后续文件
        
        # 写入输出文件
        if len(output_data) == 0:
            logger.error("No data to write! All files may have been skipped or failed.")
            return False
            
        try:
            with open(output_path, 'wb') as f:
                f.write(output_data)
            file_size = len(output_data)
            logger.info(f"MP3 merged successfully: {output_path}, total size: {file_size} bytes ({file_size/1024:.2f} KB)")
            logger.info(f"Successfully merged {total_files} files")
            return True
        except Exception as e:
            logger.error(f"Failed to write output file {output_path}: {e}")
            return False
        
    except Exception as e:
        logger.error(f"Improved merge method failed: {e}", exc_info=True)
        return False


def _merge_mp3_simple_bytes(file_paths: List[str], silence_path: str, output_path: str) -> bool:
    """简单的字节拼接方法（不处理ID3标签，可能导致问题）"""
    try:
        output_data = bytearray()
        
        for i, file_path in enumerate(file_paths):
            if not os.path.exists(file_path):
                logger.error(f"File not found: {file_path}")
                return False
                
            with open(file_path, 'rb') as f:
                data = f.read()
            
            # 尝试跳过ID3v2标签
            if data.startswith(b'ID3'):
                # 简化处理：跳过前10字节头部，然后根据大小字段跳过
                try:
                    id3v2_size = int.from_bytes(data[6:10], 'big')
                    tag_end = 10 + id3v2_size
                    # 确保不超出文件大小
                    tag_end = min(tag_end, len(data))
                    data = data[tag_end:]
                except:
                    # 如果解析失败，尝试跳过前1024字节（通常足够包含ID3标签）
                    if len(data) > 1024:
                        data = data[1024:]
            
            output_data.extend(data)
            
            # 插入静音
            if i < len(file_paths) - 1 and os.path.exists(silence_path):
                with open(silence_path, 'rb') as f:
                    silence_data = f.read()
                
                # 同样处理静音文件
                if silence_data.startswith(b'ID3'):
                    try:
                        id3v2_size = int.from_bytes(silence_data[6:10], 'big')
                        tag_end = 10 + id3v2_size
                        tag_end = min(tag_end, len(silence_data))
                        silence_data = silence_data[tag_end:]
                    except:
                        if len(silence_data) > 1024:
                            silence_data = silence_data[1024:]
                
                output_data.extend(silence_data)
        
        # 写入输出文件
        with open(output_path, 'wb') as f:
            f.write(output_data)
        
        logger.info(f"MP3 merged using simple byte concatenation: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Simple byte merge failed: {e}")
        return False


def merge_mp3_with_numpy(file_paths: List[str], silence_path: str, output_path: str) -> bool:
    """
    使用 numpy + scipy 拼接音频（需要先转换为WAV，然后转回MP3）
    注意：这个方法需要能够将MP3转换为WAV，但转换本身可能需要ffmpeg
    所以这个方法并不是完全不依赖ffmpeg的，但可以作为参考
    """
    try:
        import numpy as np
        from scipy.io import wavfile
        import tempfile
        
        # 这个方法需要先将MP3转换为WAV，通常需要ffmpeg
        # 所以实际使用价值有限
        logger.warning("numpy method requires MP3 to WAV conversion, which typically needs ffmpeg")
        return False
        
    except ImportError:
        logger.warning("numpy or scipy not available")
        return False
