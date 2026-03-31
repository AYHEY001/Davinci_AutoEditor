# -*- coding: utf-8 -*-
"""
Filler Detector Unit Tests
"""

import os
import pytest
import json
import sys
from unittest.mock import Mock, patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from core.filler_detector import FillerDetector, FillerWord, TranscriptionResult


class TestFillerDetector:
    """FillerDetector 测试类"""

    def test_init_with_default_config(self):
        """测试使用默认配置初始化"""
        with patch('faster_whisper.WhisperModel'):
            detector = FillerDetector(model_size="tiny")
            
            assert detector.model_size == "tiny"
            assert detector.device in ["cuda", "cpu"]

    def test_model_sizes_info(self):
        """测试模型大小信息"""
        sizes = FillerDetector.MODEL_SIZES
            
        assert "tiny" in sizes
        assert "medium" in sizes
        assert "large-v3" in sizes
        
        assert sizes["tiny"]["params"] == "39M"
        assert sizes["large-v3"]["params"] == "1550M"

    def test_load_filler_dict_default(self):
        """测试加载默认词典"""
        with patch('os.path.exists', return_value=False):
            with patch('faster_whisper.WhisperModel'):
                detector = FillerDetector(model_size="tiny")
                
                assert "zh" in detector.filler_words
                assert "en" in detector.filler_words
                assert "啊" in detector.filler_words["zh"]
                assert "uh" in detector.filler_words["en"]

    def test_load_filler_dict_from_file(self, temp_dir, sample_filler_config):
        """测试从文件加载词典"""
        # 创建临时配置
        config_path = os.path.join(temp_dir, "filler_words.json")
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(sample_filler_config, f, ensure_ascii=False)
        
        # 临时修改模块使用的路径
        with patch('os.path.exists', return_value=True):
            with patch('builtins.open', create=True) as mock_open:
                mock_open.return_value.__enter__.return_value.read.return_value = json.dumps(sample_filler_config)
                
                with patch('faster_whisper.WhisperModel'):
                    # 需要模拟文件读取
                    pass

    @patch('faster_whisper.WhisperModel')
    def test_transcribe_returns_result(self, mock_model_class):
        """测试转写返回结果"""
        # Mock 模型
        mock_model = MagicMock()
        mock_model_class.return_value = mock_model
        
        # Mock 转写结果
        mock_segment = MagicMock()
        mock_segment.words = [
            MagicMock(word="Hello", start=0.0, end=0.5, probability=0.9),
            MagicMock(word="world", start=0.5, end=1.0, probability=0.95)
        ]
        mock_segment.text = "Hello world"
        
        mock_info = MagicMock()
        mock_info.language = "en"
        
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        
        # 创建检测器
        with patch('os.path.exists', return_value=False):
            detector = FillerDetector(model_size="tiny")
            detector._model = mock_model
        
        # 测试转写
        result = detector.transcribe("test.wav", language="en")
        
        assert isinstance(result, TranscriptionResult)
        assert result.language == "en"
        assert len(result.words) == 2

    @patch('faster_whisper.WhisperModel')
    def test_detect_fillers_basic(self, mock_model_class):
        """测试基本语气词检测"""
        # Mock 模型
        mock_model = MagicMock()
        mock_model_class.return_value = mock_model
        
        # Mock 转写结果 - 包含语气词
        mock_segment = MagicMock()
        mock_segment.words = [
            MagicMock(word="你好", start=0.0, end=0.5, probability=0.9),
            MagicMock(word="啊", start=0.5, end=0.6, probability=0.95),  # 语气词
            MagicMock(word="我", start=0.6, end=0.7, probability=0.9),
            MagicMock(word="那个", start=0.8, end=0.9, probability=0.88),  # 语气词
        ]
        mock_segment.text = "你好 啊 我 那个"
        
        mock_info = MagicMock()
        mock_info.language = "zh"
        
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        
        # 创建检测器
        with patch('os.path.exists', return_value=False):
            detector = FillerDetector(model_size="tiny")
            detector._model = mock_model
        
        # 检测语气词
        fillers = detector.detect_fillers("test.wav", language="zh")
        
        assert len(fillers) >= 2  # 应该检测到 "啊" 和 "那个"
        assert any(f.word == "啊" for f in fillers)
        assert any(f.word == "那个" for f in fillers)

    @patch('faster_whisper.WhisperModel')
    def test_detect_fillers_with_confidence_filter(self, mock_model_class):
        """测试置信度过滤"""
        mock_model = MagicMock()
        mock_model_class.return_value = mock_model
        
        # 混合高低置信度
        mock_segment = MagicMock()
        mock_segment.words = [
            MagicMock(word="啊", start=0.5, end=0.6, probability=0.95),  # 高
            MagicMock(word="那个", start=0.8, end=0.9, probability=0.3),  # 低
        ]
        mock_segment.text = "啊 那个"
        
        mock_info = MagicMock()
        mock_info.language = "zh"
        
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        
        with patch('os.path.exists', return_value=False):
            detector = FillerDetector(model_size="tiny")
            detector._model = mock_model
        
        # 高阈值 - 只保留高置信度
        fillers = detector.detect_fillers("test.wav", language="zh", min_confidence=0.8)
        
        assert len(fillers) == 1
        assert fillers[0].word == "啊"

    @patch('faster_whisper.WhisperModel')
    def test_merge_adjacent_fillers(self, mock_model_class):
        """测试合并相邻语气词"""
        mock_model = MagicMock()
        mock_model_class.return_value = mock_model
        
        with patch('os.path.exists', return_value=False):
            detector = FillerDetector(model_size="tiny")
        
        # 相邻的语气词
        fillers = [
            FillerWord("啊", 5.0, 5.2, 0.9),
            FillerWord("嗯", 5.2, 5.4, 0.9),  # 间隔 < 0.3s，应合并
            FillerWord("那个", 10.0, 10.3, 0.8),  # 间隔 > 0.3s，不合并
            FillerWord("啊", 10.3, 10.5, 0.85),
        ]
        
        merged = detector._merge_adjacent_fillers(fillers, gap_threshold=0.3)
        
        # 应该合并前两个
        assert len(merged) == 3  # (啊+嗯), 那个, 啊
        assert merged[0].word == "啊嗯"
        assert merged[0].end == 5.4

    @patch('faster_whisper.WhisperModel')
    def test_detect_with_semantic_context(self, mock_model_class):
        """测试带语义的检测"""
        mock_model = MagicMock()
        mock_model_class.return_value = mock_model
        
        mock_segment = MagicMock()
        mock_segment.words = [
            MagicMock(word="我", start=1.0, end=1.2, probability=0.9),
            MagicMock(word="啊", start=1.2, end=1.3, probability=0.95),
            MagicMock(word="觉得", start=1.3, end=1.5, probability=0.9),
        ]
        mock_segment.text = "我 啊 觉得"
        
        mock_info = MagicMock()
        mock_info.language = "zh"
        
        mock_model.transcribe.return_value = ([mock_segment], mock_info)
        
        with patch('os.path.exists', return_value=False):
            detector = FillerDetector(model_size="tiny")
            detector._model = mock_model
        
        result = detector.detect_with_semantic_context("test.wav")
        
        assert len(result) == 1
        assert result[0]["filler"] == "啊"
        assert result[0]["context"]["before"] == "我"
        assert result[0]["context"]["after"] == "觉得"

    def test_get_model_info(self):
        """测试获取模型信息"""
        with patch('faster_whisper.WhisperModel'):
            detector = FillerDetector(model_size="medium", device="cuda")
            
            info = detector.get_model_info()
            
            assert info["model_size"] == "medium"
            assert info["device"] == "cuda"
            assert "params" in info
            assert "speed" in info


class TestFillerWord:
    """FillerWord 数据类测试"""

    def test_creation(self):
        """测试创建 FillerWord"""
        filler = FillerWord(
            word="啊",
            start=5.2,
            end=5.5,
            confidence=0.95,
            language="zh"
        )
        
        assert filler.word == "啊"
        assert filler.start == 5.2
        assert filler.end == 5.5
        assert filler.confidence == 0.95
        assert filler.language == "zh"

    def test_default_values(self):
        """测试默认值"""
        filler = FillerWord(word="um", start=0.0, end=0.2)
        
        assert filler.confidence == 1.0
        assert filler.language == ""


class TestTranscriptionResult:
    """TranscriptionResult 测试"""

    def test_creation(self):
        """测试创建 TranscriptionResult"""
        result = TranscriptionResult(
            text="Hello world",
            words=[{"word": "Hello", "start": 0.0, "end": 0.5}],
            language="en",
            duration=1.0
        )
        
        assert result.text == "Hello world"
        assert len(result.words) == 1
        assert result.language == "en"
        assert result.duration == 1.0


# ==================== 运行测试 ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])