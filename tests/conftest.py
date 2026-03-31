# -*- coding: utf-8 -*-
"""
Test Fixtures - 测试夹具和公共函数
"""

import os
import sys
import pytest
import tempfile
import json
from typing import Dict, List

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


# ==================== Fixtures ====================

@pytest.fixture
def temp_dir():
    """临时目录 fixture"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_audio_path(temp_dir):
    """示例音频文件路径 (测试用)"""
    return os.path.join(temp_dir, "sample.wav")


@pytest.fixture
def sample_filler_config():
    """示例语气词配置"""
    return {
        "zh": ["啊", "嗯", "这个", "那个", "就是"],
        "en": ["uh", "um", "like", "you know"]
    }


@pytest.fixture
def filler_config_path(temp_dir, sample_filler_config):
    """创建临时语气词配置文件"""
    config_path = os.path.join(temp_dir, "filler_words.json")
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(sample_filler_config, f, ensure_ascii=False)
    return config_path


@pytest.fixture
def mock_timeline_info():
    """模拟时间线信息"""
    return {
        "name": "Test Timeline",
        "fps": 24.0,
        "duration": 1000,
        "video_tracks": 2,
        "audio_tracks": 3,
        "clips": [
            {
                "id": "clip_001",
                "name": "Interview_01",
                "media_path": "/path/to/video_01.mp4",
                "start_frame": 0,
                "end_frame": 500,
                "duration": 500
            },
            {
                "id": "clip_002", 
                "name": "Interview_02",
                "media_path": "/path/to/video_02.mp4",
                "start_frame": 500,
                "end_frame": 1000,
                "duration": 500
            }
        ]
    }


@pytest.fixture
def mock_filler_results():
    """模拟语气词检测结果"""
    return [
        {"word": "啊", "start": 5.2, "end": 5.5, "confidence": 0.95},
        {"word": "那个", "start": 10.1, "end": 10.4, "confidence": 0.88},
        {"word": "um", "start": 15.3, "end": 15.6, "confidence": 0.92},
        {"word": "嗯", "start": 20.5, "end": 20.7, "confidence": 0.85}
    ]


@pytest.fixture
def mock_multicam_angles():
    """模拟多机位角度"""
    return [
        {"index": 0, "name": "Camera A", "path": "angle_a.wav"},
        {"index": 1, "name": "Camera B", "path": "angle_b.wav"},
        {"index": 2, "name": "Camera C", "path": "angle_c.wav"},
        {"index": 3, "name": "Camera D", "path": "angle_d.wav"}
    ]


# ==================== Mock Classes ====================

class MockResolve:
    """Mock DaVinci Resolve"""
    
    def __init__(self):
        self._project_manager = MockProjectManager()
    
    def GetProjectManager(self):
        return self._project_manager
    
    def Fusion(self):
        return MockFusion()


class MockProjectManager:
    """Mock Project Manager"""
    
    def GetCurrentProject(self):
        return MockProject()


class MockProject:
    """Mock Project"""
    
    def __init__(self):
        self._timeline = MockTimeline()
    
    def GetCurrentTimeline(self):
        return self._timeline
    
    def AddUndo(self, description):
        pass


class MockTimeline:
    """Mock Timeline"""
    
    def __init__(self):
        self._name = "Test Timeline"
        self._fps = 24.0
        self._playhead = 0
    
    def GetName(self):
        return self._name
    
    def GetSetting(self, key):
        if key == "timelineFrameRate":
            return str(self._fps)
        return None
    
    def GetTrackCount(self, track_type):
        return 2
    
    def GetTrack(self, track_type, index):
        return MockTrack(track_type, index)
    
    def GetClips(self):
        return []
    
    def GetPlayhead(self):
        return self._playhead
    
    def SetPlayhead(self, position):
        self._playhead = position
    
    def AddMarker(self, position, color, name, note):
        print(f"Marker added: {position} {color} {name}")


class MockTrack:
    """Mock Track"""
    
    def __init__(self, track_type, index):
        self._type = track_type
        self._index = index
    
    def GetName(self):
        return f"{self._type} {self._index}"
    
    def GetClips(self):
        return [MockClip()]


class MockClip:
    """Mock Clip"""
    
    def __init__(self):
        self._name = "Test Clip"
        self._start = 0
        self._end = 100
    
    def GetName(self):
        return self._name
    
    def GetItemId(self):
        return "clip_001"
    
    def GetStart(self):
        return self._start
    
    def GetEnd(self):
        return self._end
    
    def GetSourceMedia(self):
        return MockMedia()


class MockMedia:
    """Mock Media"""
    
    def __init__(self):
        self._path = "/path/to/test.mp4"
    
    def GetProperty(self, key):
        if key == "FilePath":
            return self._path
        return None


class MockFusion:
    """Mock Fusion"""
    pass


# ==================== 辅助函数 ====================

def create_dummy_audio(path: str, duration_sec: float = 1.0, sample_rate: int = 16000):
    """创建测试用 dummy 音频文件"""
    try:
        import numpy as np
        import wave
        
        samples = int(duration_sec * sample_rate)
        data = np.random.randint(-32768, 32767, samples, dtype=np.int16)
        
        with wave.open(path, 'wb') as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(sample_rate)
            f.writeframes(data.tobytes())
        
        return True
    except Exception as e:
        print(f"创建 dummy 音频失败: {e}")
        return False


# ==================== Pytest 配置 ====================

def pytest_configure(config):
    """Pytest 配置"""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "requires_resolve: marks tests that require DaVinci Resolve"
    )