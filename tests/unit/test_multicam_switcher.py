# -*- coding: utf-8 -*-
"""
Multicam Switcher Unit Tests
"""

import os
import pytest
import sys
from unittest.mock import Mock, patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from core.multicam_switcher import MulticamSwitcher, AngleScore, SwitchAction


class TestMulticamSwitcher:
    """MulticamSwitcher 测试类"""

    @pytest.fixture
    def switcher(self):
        """创建 MulticamSwitcher 实例"""
        return MulticamSwitcher()

    def test_init(self, switcher):
        """测试初始化"""
        assert switcher.timeline_manager is None
        assert switcher.switch_plan == []

    @patch('librosa.load')
    def test_analyze_angle_audio_with_librosa(self, mock_load, switcher):
        """测试使用 librosa 分析音频"""
        # Mock librosa 返回值
        import numpy as np
        
        mock_y = np.random.random(16000)  # 1 second at 16kHz
        mock_sr = 16000
        mock_load.return_value = (mock_y, mock_sr)
        
        # 由于 librosa 依赖可能不存在，这个测试会回退
        # 这里主要测试回退逻辑
        result = switcher.analyze_angle_audio("test.wav", 0.0)
        
        assert isinstance(result, float)
        assert 0.0 <= result <= 1.0

    def test_analyze_angle_audio_without_librosa(self, switcher):
        """测试无 librosa 时的回退分析"""
        # 模拟 librosa 不可用
        switcher._librosa_available = False
        
        with patch('subprocess.run') as mock_run:
            # Mock FFmpeg 输出
            mock_run.return_value = Mock(
                returncode=0,
                stderr="mean_volume: -20.5 dB"
            )
            
            result = switcher.analyze_angle_audio("test.wav", 0.0)
            
            assert isinstance(result, float)

    def test_score_all_angles(self, switcher):
        """测试对所有机位评分"""
        angle_paths = ["angle1.wav", "angle2.wav", "angle3.wav"]
        
        with patch.object(switcher, 'analyze_angle_audio', return_value=0.7):
            scores = switcher.score_all_angles(angle_paths, 5.0)
            
            assert len(scores) == 3
            assert all(isinstance(s, AngleScore) for s in scores)

    def test_score_all_angles_with_missing_files(self, switcher):
        """测试不存在的文件得分为 0"""
        angle_paths = ["existing.wav", "missing.wav", "another_missing.wav"]
        
        with patch('os.path.exists', side_effect=[True, False, False]):
            scores = switcher.score_all_angles(angle_paths, 5.0)
            
            assert len(scores) == 3
            assert scores[0].total_score >= 0
            assert scores[1].total_score == 0
            assert scores[2].total_score == 0

    def test_generate_switch_plan_best_quality(self, switcher):
        """测试生成最佳质量切换计划"""
        filler_segments = [
            {"word": "啊", "start": 5.0, "end": 5.5},
            {"word": "那个", "start": 10.0, "end": 10.3}
        ]
        
        angle_paths = ["a1.wav", "a2.wav", "a3.wav"]
        
        # Mock 评分返回不同质量
        def mock_score(path, time_point):
            if time_point == 5.5:
                return 0.9 if "a1" in path else 0.5
            return 0.7
        
        with patch.object(switcher, 'analyze_angle_audio', side_effect=mock_score):
            with patch('os.path.exists', return_value=True):
                plan = switcher.generate_switch_plan(
                    filler_segments, 
                    angle_paths,
                    strategy="best_quality"
                )
                
                assert len(plan) == 2
                assert all(isinstance(p, SwitchAction) for p in plan)

    def test_generate_switch_plan_different_strategies(self, switcher):
        """测试不同策略"""
        filler_segments = [{"word": "啊", "start": 5.0, "end": 5.5}]
        angle_paths = ["a1.wav", "a2.wav"]
        
        with patch.object(switcher, 'analyze_angle_audio', return_value=0.7):
            with patch('os.path.exists', return_value=True):
                # 测试最佳质量策略
                plan1 = switcher.generate_switch_plan(
                    filler_segments, angle_paths, "best_quality"
                )
                
                # 测试同步说话人策略
                plan2 = switcher.generate_switch_plan(
                    filler_segments, angle_paths, "sync_speaker"
                )
                
                # 测试平衡策略
                plan3 = switcher.generate_switch_plan(
                    filler_segments, angle_paths, "balanced"
                )
                
                assert len(plan1) == len(plan2) == len(plan3) == 1

    def test_optimize_switch_plan_merge_close(self, switcher):
        """测试优化：合并相近的切换点"""
        switcher.switch_plan = [
            SwitchAction(5.0, 0, 1, "reason 1", 0.8),
            SwitchAction(5.2, 1, 2, "reason 2", 0.9),  # 间隔 < 1.0s
            SwitchAction(10.0, 2, 1, "reason 3", 0.7),  # 间隔 > 1.0s
        ]
        
        optimized = switcher.optimize_switch_plan(min_gap=1.0)
        
        # 5.0 和 5.2 应该合并，保留置信度更高的 (0.9)
        assert len(optimized) == 2

    def test_optimize_switch_plan_limit_count(self, switcher):
        """测试优化：限制最大切换次数"""
        # 创建超过限制的切换计划
        switcher.switch_plan = [
            SwitchAction(float(i), 0, i % 4, f"reason {i}", 0.5 + i * 0.05)
            for i in range(60)
        ]
        
        optimized = switcher.optimize_switch_plan(max_switches=50)
        
        assert len(optimized) == 50
        # 确认按置信度排序
        confidences = [s.confidence for s in optimized]
        assert confidences == sorted(confidences, reverse=True)

    def test_export_edl(self, switcher, temp_dir):
        """测试导出 EDL"""
        switcher.switch_plan = [
            SwitchAction(5.0, 0, 1, "Replace filler", 0.9),
            SwitchAction(10.5, 1, 2, "Replace filler", 0.8)
        ]
        
        output_path = os.path.join(temp_dir, "test.edl")
        result = switcher.export_edl(output_path)
        
        assert result is True
        assert os.path.exists(output_path)
        
        # 验证内容
        with open(output_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "TITLE: Auto Multicam Switch" in content
            assert "CAM2" in content  # 机位索引 + 1

    def test_export_edl_empty_plan(self, switcher, temp_dir):
        """测试空计划导出"""
        output_path = os.path.join(temp_dir, "empty.edl")
        result = switcher.export_edl(output_path)
        
        assert result is False

    def test_get_switch_timeline(self, switcher):
        """测试获取切换时间线"""
        switcher.switch_plan = [
            SwitchAction(5.0, 0, 1, "reason", 0.9),
            SwitchAction(10.0, 1, 2, "reason", 0.8)
        ]
        
        timeline = switcher.get_switch_timeline()
        
        assert len(timeline) == 2
        assert timeline[0]["position"] == 5.0
        assert timeline[0]["to_angle"] == 1
        assert timeline[0]["confidence"] == 0.9

    def test_seconds_to_tc_conversion(self):
        """测试时间码转换"""
        # 24fps
        tc = MulticamSwitcher._seconds_to_tc(5.5, fps=24.0)
        assert tc == "00:00:05:12"  # 5.5s = 5s + 0.5*24 = 12 frames
        
        tc2 = MulticamSwitcher._seconds_to_tc(65.0, fps=24.0)
        assert tc2 == "00:01:05:00"  # 65s = 1m + 5s

    def test_execute_switches_no_plan(self, switcher):
        """测试无计划时不执行"""
        switcher.switch_plan = []
        
        mock_timeline = Mock()
        result = switcher.execute_switches(mock_timeline)
        
        assert result is False

    def test_execute_switches_with_plan(self, switcher):
        """测试执行切换计划"""
        switcher.switch_plan = [
            SwitchAction(5.0, 0, 1, "reason", 0.9)
        ]
        
        mock_timeline = Mock()
        mock_timeline.get_fps.return_value = 24.0
        
        result = switcher.execute_switches(mock_timeline)
        
        assert result is True


class TestAngleScore:
    """AngleScore 数据类测试"""

    def test_creation(self):
        """测试创建"""
        score = AngleScore(
            angle_index=2,
            audio_quality=0.8,
            speaker_clarity=0.7,
            noise_level=0.3,
            total_score=0.75
        )
        
        assert score.angle_index == 2
        assert score.audio_quality == 0.8
        assert score.total_score == 0.75


class TestSwitchAction:
    """SwitchAction 数据类测试"""

    def test_creation(self):
        """测试创建"""
        action = SwitchAction(
            position=10.5,
            from_angle=0,
            to_angle=2,
            reason="Replace filler",
            confidence=0.9
        )
        
        assert action.position == 10.5
        assert action.to_angle == 2
        assert action.reason == "Replace filler"
        assert action.confidence == 0.9


# ==================== 运行测试 ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])