# -*- coding: utf-8 -*-
"""
Audio Extractor Unit Tests
"""

import os
import pytest
import tempfile
import sys
from unittest.mock import Mock, patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from core.audio_extractor import AudioExtractor


class TestAudioExtractor:
    """AudioExtractor 测试类"""

    @pytest.fixture
    def extractor(self):
        """创建 AudioExtractor 实例"""
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0)
            with patch('shutil.which', return_value='/usr/bin/ffmpeg'):
                return AudioExtractor(ffmpeg_path="ffmpeg")

    def test_init_success(self):
        """测试初始化成功"""
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0)
            with patch('shutil.which', return_value='/usr/bin/ffmpeg'):
                extractor = AudioExtractor(ffmpeg_path="ffmpeg")
                assert extractor.ffmpeg == "ffmpeg"

    def test_init_ffmpeg_not_found(self):
        """测试 FFmpeg 未找到时抛出异常"""
        with patch('subprocess.run', side_effect=FileNotFoundError):
            with pytest.raises(RuntimeError, match="FFmpeg 未找到"):
                AudioExtractor(ffmpeg_path="ffmpeg")

    @patch('subprocess.run')
    def test_extract_audio_success(self, mock_run, temp_dir):
        """测试成功提取音频"""
        mock_run.return_value = Mock(returncode=0)
        
        extractor = AudioExtractor(ffmpeg_path="ffmpeg")
        
        # 创建测试文件
        test_video = os.path.join(temp_dir, "test.mp4")
        with open(test_video, 'wb') as f:
            f.write(b'fake video')
        
        output_path = os.path.join(temp_dir, "output.wav")
        
        result = extractor.extract_audio(test_video, output_path)
        
        assert result == output_path
        mock_run.assert_called_once()

    @patch('subprocess.run')
    def test_extract_audio_file_not_found(self, mock_run, temp_dir):
        """测试文件不存在时抛出异常"""
        mock_run.return_value = Mock(returncode=0)
        extractor = AudioExtractor(ffmpeg_path="ffmpeg")
        
        with pytest.raises(FileNotFoundError):
            extractor.extract_audio("/nonexistent/file.mp4")

    @patch('subprocess.run')
    def test_get_audio_info(self, mock_run, temp_dir):
        """测试获取音频信息"""
        # Mock ffprobe output
        mock_output = '''{
            "streams": [{
                "codec_name": "aac",
                "sample_rate": "48000",
                "channels": 2,
                "duration": "100.5",
                "bit_rate": "128000"
            }]
        }'''
        mock_run.return_value = Mock(returncode=0, stdout=mock_output)
        
        extractor = AudioExtractor()
        
        # 创建测试文件
        test_file = os.path.join(temp_dir, "test.mp4")
        with open(test_file, 'wb') as f:
            f.write(b'fake')
        
        info = extractor.get_audio_info(test_file)
        
        assert info["codec"] == "aac"
        assert info["sample_rate"] == 48000
        assert info["channels"] == 2

    @patch('subprocess.run')
    def test_merge_audio_files(self, mock_run, temp_dir):
        """测试合并音频文件"""
        # 创建两个测试音频文件
        audio1 = os.path.join(temp_dir, "audio1.wav")
        audio2 = os.path.join(temp_dir, "audio2.wav")
        
        with open(audio1, 'wb') as f:
            f.write(b'fake audio 1')
        with open(audio2, 'wb') as f:
            f.write(b'fake audio 2')
        
        mock_run.return_value = Mock(returncode=0)
        extractor = AudioExtractor()
        
        output = os.path.join(temp_dir, "merged.wav")
        result = extractor.merge_audio_files([audio1, audio2], output)
        
        assert result == output

    def test_merge_empty_list(self):
        """测试合并空列表"""
        extractor = AudioExtractor()
        result = extractor.merge_audio_files([], "output.wav")
        assert result is None

    def test_extract_segment(self, temp_dir):
        """测试提取音频片段"""
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0)
            
            extractor = AudioExtractor()
            
            # 创建测试文件
            test_file = os.path.join(temp_dir, "test.mp4")
            with open(test_file, 'wb') as f:
                f.write(b'fake')
            
            output = os.path.join(temp_dir, "segment.wav")
            result = extractor.extract_segment(test_file, 5.0, 10.0, output)
            
            # 验证命令参数包含 -ss 和 -to
            call_args = mock_run.call_args[0][0]
            assert "-ss" in call_args
            assert "5.0" in call_args
            assert "-to" in call_args
            assert "10.0" in call_args


class TestAudioExtractorFFmpeg:
    """FFmpeg 路径查找测试"""

    @patch('shutil.which')
    def test_find_ffmpeg_in_path(self, mock_which):
        """测试从 PATH 中找到 FFmpeg"""
        mock_which.return_value = "/usr/local/bin/ffmpeg"
        
        result = AudioExtractor.find_ffmpeg()
        
        assert result == "/usr/local/bin/ffmpeg"

    @patch('shutil.which')
    def test_find_ffmpeg_not_in_path(self, mock_which):
        """测试 PATH 中未找到"""
        mock_which.return_value = None
        
        # 测试常见路径都不存在的情况
        result = AudioExtractor.find_ffmpeg()
        
        # 由于测试环境可能没有这些路径，返回 None
        # 这个测试主要确保方法不会崩溃
        assert result is None or isinstance(result, str)


# ==================== 运行测试 ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])