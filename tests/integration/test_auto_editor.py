# -*- coding: utf-8 -*-
"""
Integration Tests - 集成测试
测试完整的业务流程
"""

import os
import pytest
import sys
import tempfile
import json
from unittest.mock import Mock, patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from main import AutoEditor


class TestAutoEditorIntegration:
    """AutoEditor 集成测试"""

    @pytest.fixture
    def mock_all_components(self):
        """Mock 所有依赖组件"""
        with patch('main.TimelineManager') as mock_tm, \
             patch('main.AudioExtractor') as mock_ae, \
             patch('main.FillerDetector') as mock_fd, \
             patch('main.MulticamSwitcher') as mock_ms:
            
            # Mock TimelineManager
            mock_timeline = MagicMock()
            mock_timeline.get_timeline_name.return_value = "Test Timeline"
            mock_timeline.get_fps.return_value = 24.0
            mock_timeline.get_audio_clips.return_value = [
                {"media_path": "/path/to/test.mp4", "start_frame": 0, "end_frame": 1000}
            ]
            mock_timeline.create_markers.return_value = 5
            mock_tm_instance = MagicMock()
            mock_tm_instance.get_timeline_name.return_value = "Test"
            mock_tm.return_value = mock_tm_instance
            
            # Mock AudioExtractor
            mock_ae_instance = MagicMock()
            mock_ae_instance.extract_audio.return_value = "/tmp/test.wav"
            mock_ae.return_value = mock_ae_instance
            
            # Mock FillerDetector
            from core.filler_detector import FillerWord
            mock_fd_instance = MagicMock()
            mock_fd_instance.detect_fillers.return_value = [
                FillerWord("啊", 5.2, 5.5, 0.95),
                FillerWord("那个", 10.1, 10.4, 0.88),
                FillerWord("um", 15.3, 15.6, 0.92)
            ]
            mock_fd.return_value = mock_fd_instance
            
            # Mock MulticamSwitcher
            mock_ms_instance = MagicMock()
            mock_ms_instance.switch_plan = []
            mock_ms.return_value = mock_ms_instance
            
            yield {
                "tm": mock_tm_instance,
                "ae": mock_ae_instance,
                "fd": mock_fd_instance,
                "ms": mock_ms_instance
            }

    def test_initialization_with_config(self, mock_all_components):
        """测试带配置初始化"""
        config = {
            "model_size": "small",
            "device": "cpu",
            "compute_type": "float32",
            "language": "zh"
        }
        
        editor = AutoEditor(config=config)
        
        assert editor.config == config
        assert not editor.is_connected

    def test_initialize_success(self, mock_all_components):
        """测试成功初始化"""
        editor = AutoEditor()
        
        with patch('main.TimelineManager') as mock_tm, \
             patch('main.AudioExtractor') as mock_ae, \
             patch('main.FillerDetector') as mock_fd, \
             patch('main.MulticamSwitcher') as mock_ms:
            
            # 设置返回值
            mock_tm_instance = MagicMock()
            mock_tm_instance.get_timeline_name.return_value = "Test"
            mock_tm.return_value = mock_tm_instance
            
            mock_ae_instance = MagicMock()
            mock_ae.return_value = mock_ae_instance
            
            mock_fd_instance = MagicMock()
            mock_fd.return_value = mock_fd_instance
            
            mock_ms_instance = MagicMock()
            mock_ms.return_value = mock_ms_instance
            
            result = editor.initialize()
            
            assert result is True
            assert editor.is_connected

    def test_initialize_failure_no_resolve(self):
        """测试初始化失败 - 无 Resolve"""
        editor = AutoEditor()
        
        with patch('main.TimelineManager', side_effect=RuntimeError("No Resolve")):
            result = editor.initialize()
            
            assert result is False
            assert not editor.is_connected

    def test_run_full_pipeline_success(self, mock_all_components):
        """测试完整流程成功"""
        editor = AutoEditor()
        editor.is_connected = True
        
        # 配置
        editor.config = {
            "language": "auto",
            "min_confidence": 0.5,
            "merge_gap": 0.3,
            "switch_angle": False,
            "add_markers": True
        }
        
        # 模拟组件
        mock_tm = MagicMock()
        mock_tm.get_timeline_name.return_value = "Test"
        mock_tm.get_audio_clips.return_value = [
            {"media_path": "/path/test.mp4", "start_frame": 0, "end_frame": 100}
        ]
        mock_tm.create_markers.return_value = 3
        
        mock_ae = MagicMock()
        mock_ae.extract_audio.return_value = "/tmp/audio.wav"
        
        mock_fd = MagicMock()
        from core.filler_detector import FillerWord
        mock_fd.detect_fillers.return_value = [
            FillerWord("啊", 5.0, 5.3, 0.9),
            FillerWord("um", 10.0, 10.2, 0.85)
        ]
        
        mock_ms = MagicMock()
        
        editor.timeline_manager = mock_tm
        editor.audio_extractor = mock_ae
        editor.detector = mock_fd
        editor.switcher = mock_ms
        
        # 执行
        progress_calls = []
        result = editor.run_full_pipeline(
            progress_callback=lambda p, m: progress_calls.append((p, m))
        )
        
        assert result["success"] is True
        assert result["filler_count"] == 2
        assert result["markers_created"] == 2

    def test_run_full_pipeline_no_audio(self, mock_all_components):
        """测试流程失败 - 无音频"""
        editor = AutoEditor()
        editor.is_connected = True
        
        mock_tm = MagicMock()
        mock_tm.get_audio_clips.return_value = []  # 无音频
        
        editor.timeline_manager = mock_tm
        
        result = editor.run_full_pipeline()
        
        assert result["success"] is False
        assert "audio" in result["error"].lower()

    def test_get_fillers(self, mock_all_components):
        """测试获取语气词列表"""
        from core.filler_detector import FillerWord
        
        editor = AutoEditor()
        editor.fillers = [
            FillerWord("啊", 5.0, 5.2, 0.9),
            FillerWord("那个", 10.0, 10.3, 0.85)
        ]
        
        fillers = editor.get_fillers()
        
        assert len(fillers) == 2
        assert fillers[0]["word"] == "啊"
        assert fillers[0]["start"] == 5.0
        assert fillers[1]["word"] == "那个"

    def test_cleanup(self, mock_all_components):
        """测试清理临时文件"""
        editor = AutoEditor()
        
        # 创建临时文件
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            temp_path = f.name
        
        editor.audio_path = temp_path
        
        # 清理
        editor.cleanup()
        
        # 文件应该被删除
        assert not os.path.exists(temp_path)


class TestPipelineFlow:
    """流程测试"""

    def test_config_validation(self):
        """测试配置验证"""
        valid_config = {
            "model_size": "medium",
            "device": "cuda",
            "language": "zh",
            "min_confidence": 0.5
        }
        
        editor = AutoEditor(config=valid_config)
        assert editor.config == valid_config

    def test_progress_callback(self):
        """测试进度回调"""
        progress_log = []
        
        def callback(percent, message):
            progress_log.append({"percent": percent, "message": message})
        
        editor = AutoEditor()
        editor.is_connected = True
        
        # Mock 组件
        mock_tm = MagicMock()
        mock_tm.get_timeline_name.return_value = "Test"
        mock_tm.get_audio_clips.return_value = [
            {"media_path": "/test.mp4", "start_frame": 0, "end_frame": 100}
        ]
        mock_tm.create_markers.return_value = 0
        
        mock_ae = MagicMock()
        mock_ae.extract_audio.return_value = "/tmp/test.wav"
        
        mock_fd = MagicMock()
        from core.filler_detector import FillerWord
        mock_fd.detect_fillers.return_value = []
        
        mock_ms = MagicMock()
        
        editor.timeline_manager = mock_tm
        editor.audio_extractor = mock_ae
        editor.detector = mock_fd
        editor.switcher = mock_ms
        
        result = editor.run_full_pipeline(progress_callback=callback)
        
        # 验证进度回调被调用
        assert len(progress_log) > 0
        # 验证进度递增
        percents = [p["percent"] for p in progress_log]
        assert percents == sorted(percents)


class TestErrorHandling:
    """错误处理测试"""

    def test_audio_extraction_failure(self):
        """测试音频提取失败"""
        editor = AutoEditor()
        editor.is_connected = True
        
        mock_tm = MagicMock()
        mock_tm.get_audio_clips.return_value = [
            {"media_path": "/test.mp4", "start_frame": 0, "end_frame": 100}
        ]
        
        mock_ae = MagicMock()
        mock_ae.extract_audio.return_value = None  # 提取失败
        
        editor.timeline_manager = mock_tm
        editor.audio_extractor = mock_ae
        
        result = editor.run_full_pipeline()
        
        assert result["success"] is False
        assert "提取失败" in result["error"]

    def test_detector_failure(self):
        """测试检测失败"""
        editor = AutoEditor()
        editor.is_connected = True
        
        mock_tm = MagicMock()
        mock_tm.get_timeline_name.return_value = "Test"
        mock_tm.get_audio_clips.return_value = [
            {"media_path": "/test.mp4", "start_frame": 0, "end_frame": 100}
        ]
        
        mock_ae = MagicMock()
        mock_ae.extract_audio.return_value = "/tmp/test.wav"
        
        mock_fd = MagicMock()
        mock_fd.detect_fillers.side_effect = Exception("Model error")
        
        editor.timeline_manager = mock_tm
        editor.audio_extractor = mock_ae
        editor.detector = mock_fd
        
        result = editor.run_full_pipeline()
        
        assert result["success"] is False
        assert "Model error" in result["error"]


# ==================== 运行测试 ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])