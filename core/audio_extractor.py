# -*- coding: utf-8 -*-
"""
Audio Extractor - 音频提取模块
使用 FFmpeg 从视频中提取音频，支持多种格式输出
"""

import os
import subprocess
import tempfile
from typing import Optional, List
import shutil


class AudioExtractor:
    """音频提取器 - 使用 FFmpeg 提取音频"""

    def __init__(self, ffmpeg_path: str = "ffmpeg", ffprobe_path: str = "ffprobe"):
        """
        初始化音频提取器
        
        Args:
            ffmpeg_path: FFmpeg 可执行文件路径
            ffprobe_path: FFprobe 可执行文件路径
        """
        self.ffmpeg = ffmpeg_path
        self.ffprobe = ffprobe_path
        
        # 检查 FFmpeg 是否可用
        if not self._check_ffmpeg():
            raise RuntimeError(
                "FFmpeg 未找到。请确保 FFmpeg 已安装并添加到系统 PATH。\n"
                "下载地址: https://ffmpeg.org/download.html"
            )

    def _check_ffmpeg(self) -> bool:
        """检查 FFmpeg 是否可用"""
        try:
            result = subprocess.run(
                [self.ffmpeg, "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    def _check_ffprobe(self) -> bool:
        """检查 FFprobe 是否可用"""
        try:
            result = subprocess.run(
                [self.ffprobe, "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    # ==================== 基础提取 ====================

    def extract_audio(self, media_path: str, output_path: str = None,
                      sample_rate: int = 16000, channels: int = 1,
                      codec: str = "pcm_s16le") -> Optional[str]:
        """
        从视频中提取音频
        
        Args:
            media_path: 媒体文件路径
            output_path: 输出文件路径 (默认自动生成)
            sample_rate: 采样率 (默认 16000Hz, 适合 Whisper)
            channels: 声道数 (默认 1, 单声道)
            codec: 音频编码 (默认 pcm_s16le, 无压缩 WAV)
        
        Returns:
            输出文件路径，或失败返回 None
        """
        if not os.path.exists(media_path):
            raise FileNotFoundError(f"媒体文件不存在: {media_path}")

        # 自动生成输出路径
        if not output_path:
            base = os.path.splitext(media_path)[0]
            output_path = f"{base}_audio.wav"

        cmd = [
            self.ffmpeg, "-y",
            "-i", media_path,
            "-vn",  # 不处理视频
            "-acodec", codec,
            "-ar", str(sample_rate),
            "-ac", str(channels),
            output_path
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 分钟超时
            )
            
            if result.returncode == 0 and os.path.exists(output_path):
                return output_path
            else:
                print(f"FFmpeg 错误: {result.stderr}")
                return None
                
        except subprocess.TimeoutExpired:
            raise TimeoutError("音频提取超时 (超过 5 分钟)")
        except Exception as e:
            raise RuntimeError(f"音频提取失败: {str(e)}")

    def extract_audio_fast(self, media_path: str, output_path: str = None) -> Optional[str]:
        """
        快速提取音频 (MP3 格式, 适合预览)
        """
        if not output_path:
            base = os.path.splitext(media_path)[0]
            output_path = f"{base}_audio.mp3"

        cmd = [
            self.ffmpeg, "-y",
            "-i", media_path,
            "-vn",
            "-acodec", "libmp3lame",
            "-q:a", "2",  # 高质量 MP3
            output_path
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return output_path if result.returncode == 0 else None
        except Exception as e:
            print(f"快速提取失败: {e}")
            return None

    # ==================== 高级功能 ====================

    def extract_segment(self, media_path: str, start_time: float, 
                       end_time: float, output_path: str = None) -> Optional[str]:
        """
        提取音频片段
        
        Args:
            media_path: 媒体文件路径
            start_time: 开始时间 (秒)
            end_time: 结束时间 (秒)
            output_path: 输出路径
        """
        if not output_path:
            base = os.path.splitext(media_path)[0]
            output_path = f"{base}_segment.wav"

        cmd = [
            self.ffmpeg, "-y",
            "-i", media_path,
            "-ss", str(start_time),
            "-to", str(end_time),
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            output_path
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return output_path if result.returncode == 0 else None
        except Exception as e:
            print(f"片段提取失败: {e}")
            return None

    def get_audio_info(self, media_path: str) -> dict:
        """
        获取音频信息
        
        Returns:
            包含音频信息的字典
        """
        if not os.path.exists(media_path):
            raise FileNotFoundError(f"文件不存在: {media_path}")

        cmd = [
            self.ffprobe, "-v", "quiet",
            "-print_format", "json",
            "-show_streams",
            "-select_streams", "a:0",
            media_path
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            import json
            data = json.loads(result.stdout)
            
            if "streams" in data and len(data["streams"]) > 0:
                stream = data["streams"][0]
                return {
                    "codec": stream.get("codec_name"),
                    "sample_rate": int(stream.get("sample_rate", 0)),
                    "channels": int(stream.get("channels", 0)),
                    "duration": float(stream.get("duration", 0)),
                    "bitrate": int(stream.get("bit_rate", 0))
                }
        except Exception as e:
            print(f"获取音频信息失败: {e}")
        
        return {}

    def merge_audio_files(self, audio_paths: List[str], output_path: str) -> Optional[str]:
        """
        合并多个音频文件
        
        Args:
            audio_paths: 音频文件路径列表
            output_path: 输出文件路径
        
        Returns:
            输出路径，或失败返回 None
        """
        if not audio_paths:
            return None

        # 创建临时文件列表
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            for path in audio_paths:
                f.write(f"file '{os.path.abspath(path)}'\n")
            list_file = f.name

        try:
            cmd = [
                self.ffmpeg, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", list_file,
                "-c", "copy",
                output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return output_path if result.returncode == 0 else None
            
        except Exception as e:
            print(f"合并音频失败: {e}")
            return None
        finally:
            try:
                os.unlink(list_file)
            except Exception:
                pass

    # ==================== 时间线音频提取 ====================

    def extract_timeline_audio(self, timeline_info: dict, output_dir: str = None) -> Optional[str]:
        """
        从时间线信息提取合并后的音频
        
        Args:
            timeline_info: 从 TimelineManager 获取的片段信息
            output_dir: 输出目录
        
        Returns:
            合并后的音频文件路径
        """
        if not output_dir:
            output_dir = tempfile.gettempdir()

        audio_files = []
        
        for clip in timeline_info.get("clips", []):
            media_path = clip.get("media_path")
            if media_path and os.path.exists(media_path):
                # 提取每个片段的音频
                base_name = os.path.splitext(os.path.basename(media_path))[0]
                output_path = os.path.join(output_dir, f"{base_name}_clip.wav")
                
                result = self.extract_audio(media_path, output_path)
                if result:
                    audio_files.append(result)
        
        if not audio_files:
            return None

        # 合并所有音频
        merged_path = os.path.join(output_dir, "timeline_merged.wav")
        return self.merge_audio_files(audio_files, merged_path)

    # ==================== 实用工具 ====================

    @staticmethod
    def find_ffmpeg() -> Optional[str]:
        """尝试自动查找 FFmpeg 路径"""
        # 检查系统 PATH
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            return ffmpeg

        # 常见安装位置
        common_paths = [
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"/usr/local/bin/ffmpeg",
            r"/usr/bin/ffmpeg",
        ]

        for path in common_paths:
            if os.path.exists(path):
                return path

        return None


# ==================== 独立测试 ====================

if __name__ == "__main__":
    # 测试代码
    extractor = AudioExtractor()
    
    # 测试 FFmpeg 可用性
    print("✅ FFmpeg 已就绪")
    
    # 示例用法
    sample_video = "test_video.mp4"
    if os.path.exists(sample_video):
        info = extractor.get_audio_info(sample_video)
        print(f"音频信息: {info}")
        
        output = extractor.extract_audio(sample_video)
        print(f"提取完成: {output}")
    else:
        print(f"测试视频不存在: {sample_video}")
        print("请提供有效的视频文件路径进行测试")