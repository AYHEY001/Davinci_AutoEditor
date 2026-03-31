# -*- coding: utf-8 -*-
"""
Multicam Switcher - 多机位切换模块
根据音频分析结果自动切换多机位角度
"""

import os
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import subprocess


@dataclass
class AngleScore:
    """机位评分"""
    angle_index: int
    audio_quality: float    # 音频质量分数 (0-1)
    speaker_clarity: float  # 说话清晰度 (0-1)
    noise_level: float      # 噪音水平 (0-1, 越低越好)
    total_score: float      # 综合评分


@dataclass
class SwitchAction:
    """切换动作"""
    position: float          # 切换位置 (秒)
    from_angle: int          # 切换前机位
    to_angle: int            # 切换后机位
    reason: str             # 切换原因
    confidence: float       # 置信度


class MulticamSwitcher:
    """多机位切换器"""

    def __init__(self, timeline_manager=None):
        """
        初始化多机位切换器
        
        Args:
            timeline_manager: TimelineManager 实例
        """
        self.timeline_manager = timeline_manager
        self.switch_plan: List[SwitchAction] = []
        
        # 音频分析依赖
        self._librosa_available = self._check_librosa()
    
    def _check_librosa(self) -> bool:
        """检查 librosa 是否可用"""
        try:
            import librosa
            return True
        except ImportError:
            print("⚠️ librosa 未安装，音频质量分析功能受限")
            print("   安装命令: pip install librosa")
            return False

    # ==================== 音频质量分析 ====================

    def analyze_angle_audio(self, audio_path: str, 
                           time_point: float,
                           duration: float = 1.0) -> float:
        """
        分析指定时间点的音频质量
        
        Args:
            audio_path: 音频文件路径
            time_point: 时间点 (秒)
            duration: 分析时长 (秒)
        
        Returns:
            质量分数 (0-1)
        """
        if not self._librosa_available:
            # 回退方案：使用简单音量检测
            return self._simple_audio_analysis(audio_path, time_point)
        
        try:
            import librosa
            import numpy as np
            
            # 加载音频片段
            y, sr = librosa.load(audio_path, 
                                offset=time_point, 
                                duration=duration)
            
            if len(y) == 0:
                return 0.0
            
            # 1. 计算 RMS 音量
            rms = librosa.feature.rms(y=y)[0].mean()
            rms_db = 20 * np.log10(rms + 1e-10)
            # 归一化到 0-1 (假设 -60dB 到 0dB)
            volume_score = max(0, min(1, (rms_db + 60) / 60))
            
            # 2. 计算信噪比 (简化版)
            # 使用频谱平坦度作为噪音指标
            spectral_flatness = librosa.feature.spectral_flatness(y=y)[0].mean()
            # 平坦度低 = 更多语音内容
            snr_score = 1 - min(1, spectral_flatness * 2)
            
            # 3. 计算清晰度 (基于频谱质心)
            spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0].mean()
            # 语音典型频率 85-255Hz (男) / 165-255Hz (女)
            # 质心在此范围可得高分
            if 100 < spectral_centroid < 300:
                clarity_score = 1.0
            else:
                clarity_score = 0.7
            
            # 综合评分
            total = volume_score * 0.3 + snr_score * 0.4 + clarity_score * 0.3
            return round(total, 3)
            
        except Exception as e:
            print(f"音频分析失败: {e}")
            return 0.5

    def _simple_audio_analysis(self, audio_path: str, time_point: float) -> float:
        """简单音频分析 (无 librosa 时使用)"""
        # 使用 FFmpeg 获取音量
        try:
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(time_point),
                "-t", "1",
                "-i", audio_path,
                "-filter:a", "volumedetect",
                "-f", "null", "-"
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            # 解析输出获取平均音量
            for line in result.stderr.split("\n"):
                if "mean_volume" in line:
                    # 提取 dB 值
                    import re
                    match = re.search(r"(-?\d+\.?\d*) dB", line)
                    if match:
                        db = float(match.group(1))
                        # 归一化
                        return max(0, min(1, (db + 60) / 60))
            
            return 0.5
            
        except Exception:
            return 0.5

    def score_all_angles(self, angle_paths: List[str], 
                        time_point: float) -> List[AngleScore]:
        """
        对所有机位进行评分
        
        Args:
            angle_paths: 各机位音频路径列表
            time_point: 评估时间点
        
        Returns:
            AngleScore 列表
        """
        scores = []
        
        for i, path in enumerate(angle_paths):
            if not os.path.exists(path):
                scores.append(AngleScore(
                    angle_index=i,
                    audio_quality=0.0,
                    speaker_clarity=0.0,
                    noise_level=1.0,
                    total_score=0.0
                ))
                continue
            
            quality = self.analyze_angle_audio(path, time_point)
            
            scores.append(AngleScore(
                angle_index=i,
                audio_quality=quality,
                speaker_clarity=quality * 0.8,
                noise_level=1 - quality,
                total_score=quality
            ))
        
        return scores

    # ==================== 切换策略 ====================

    def generate_switch_plan(self, 
                            filler_segments: List[Dict],
                            angle_paths: List[str],
                            strategy: str = "best_quality") -> List[SwitchAction]:
        """
        生成机位切换计划
        
        Args:
            filler_segments: 语气词时间段列表 [{"start": x, "end": y, ...}]
            angle_paths: 机位音频路径列表
            strategy: 切换策略
                - "best_quality": 选择音频质量最佳的机位
                - "sync_speaker": 选择正在说话的机位
                - "balanced": 综合考虑
        
        Returns:
            SwitchAction 列表
        """
        self.switch_plan = []
        
        for filler in filler_segments:
            # 分析语气词结束后的时间点
            switch_time = filler["end"]
            
            # 获取各机位评分
            scores = self.score_all_angles(angle_paths, switch_time)
            
            if not scores:
                continue
            
            # 根据策略选择最佳机位
            if strategy == "best_quality":
                best = max(scores, key=lambda x: x.total_score)
            elif strategy == "sync_speaker":
                best = max(scores, key=lambda x: x.speaker_clarity)
            else:  # balanced
                best = max(scores, key=lambda x: x.audio_quality * 0.6 + x.speaker_clarity * 0.4)
            
            # 创建切换动作
            action = SwitchAction(
                position=switch_time,
                from_angle=0,  # 需要根据当前机位确定
                to_angle=best.angle_index,
                reason=f"Replace filler '{filler.get('word', '')}' with best angle",
                confidence=best.total_score
            )
            
            self.switch_plan.append(action)
        
        return self.switch_plan

    def optimize_switch_plan(self, 
                            min_gap: float = 1.0,
                            max_switches: int = 50) -> List[SwitchAction]:
        """
        优化切换计划
        
        - 合并过于接近的切换点
        - 限制最大切换次数
        """
        if not self.switch_plan:
            return []
        
        # 按位置排序
        sorted_plan = sorted(self.switch_plan, key=lambda x: x.position)
        
        optimized = [sorted_plan[0]]
        
        for action in sorted_plan[1:]:
            last = optimized[-1]
            
            # 如果距离过近，跳过
            if action.position - last.position < min_gap:
                # 保留置信度更高的
                if action.confidence > last.confidence:
                    optimized[-1] = action
            else:
                optimized.append(action)
        
        # 限制最大切换次数
        if len(optimized) > max_switches:
            # 保留置信度最高的
            optimized = sorted(optimized, key=lambda x: x.confidence, reverse=True)
            optimized = optimized[:max_switches]
            # 重新排序
            optimized = sorted(optimized, key=lambda x: x.position)
        
        self.switch_plan = optimized
        return optimized

    # ==================== 执行切换 ====================

    def execute_switches(self, timeline_manager) -> bool:
        """
        在时间线上执行切换
        
        Args:
            timeline_manager: TimelineManager 实例
        
        Returns:
            是否成功
        """
        if not self.switch_plan:
            print("没有可执行的切换计划")
            return False
        
        try:
            for action in self.switch_plan:
                # 将时间转换为帧
                fps = timeline_manager.get_fps()
                frame = int(action.position * fps)
                
                # 执行切换 (通过在合适位置创建 Cut)
                timeline_manager.insert_cut(frame)
                
                print(f"✅ 切换 @ {action.position:.2f}s → 机位 {action.to_angle}")
            
            return True
            
        except Exception as e:
            print(f"执行切换失败: {e}")
            return False

    # ==================== EDL 导出 ====================

    def export_edl(self, output_path: str) -> bool:
        """
        导出切换计划为 EDL 格式
        
        Args:
            output_path: 输出文件路径
        
        Returns:
            是否成功
        """
        if not self.switch_plan:
            return False
        
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write("TITLE: Auto Multicam Switch\n\n")
                
                for i, action in enumerate(self.switch_plan, 1):
                    # EDL 格式: 序号 FROM TO 源 目标 COMMENT
                    tc_in = self._seconds_to_tc(action.position)
                    tc_out = self._seconds_to_tc(action.position + 1)  # 假设1秒
                    
                    f.write(f"{i:03d}  V     C        {tc_in} {tc_out} "
                           f"{tc_in} {tc_out} CAM{action.to_angle + 1}\n")
                    f.write(f"* FROM CLIP NAME: Camera {action.to_angle + 1}\n")
                    f.write(f"* ACTION: {action.reason}\n\n")
            
            return True
            
        except Exception as e:
            print(f"导出 EDL 失败: {e}")
            return False

    @staticmethod
    def _seconds_to_tc(seconds: float, fps: float = 24.0) -> str:
        """将秒转换为时间码"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        frames = int((seconds % 1) * fps)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d}:{frames:02d}"

    # ==================== 可视化 ====================

    def get_switch_timeline(self) -> List[Dict]:
        """获取切换时间线 (用于 UI 显示)"""
        return [
            {
                "position": action.position,
                "to_angle": action.to_angle,
                "confidence": action.confidence,
                "reason": action.reason
            }
            for action in self.switch_plan
        ]


# ==================== 便捷函数 ====================

def quick_plan(filler_segments: List[Dict], 
               angle_paths: List[str]) -> List[SwitchAction]:
    """
    快速生成切换计划
    """
    switcher = MulticamSwitcher()
    plan = switcher.generate_switch_plan(filler_segments, angle_paths)
    return switcher.optimize_switch_plan(plan)


# ==================== 独立测试 ====================

if __name__ == "__main__":
    # 测试代码
    switcher = MulticamSwitcher()
    
    print(f"✅ MulticamSwitcher 初始化完成")
    print(f"   librosa 可用: {switcher._librosa_available}")
    
    # 测试数据
    test_fillers = [
        {"word": "啊", "start": 5.2, "end": 5.5},
        {"word": "那个", "start": 10.1, "end": 10.4}
    ]
    
    # 模拟机位路径
    test_angles = [
        "angle_1.wav",
        "angle_2.wav", 
        "angle_3.wav",
        "angle_4.wav"
    ]
    
    # 生成计划
    plan = switcher.generate_switch_plan(test_fillers, test_angles)
    print(f"\n生成了 {len(plan)} 个切换动作")
    
    # 优化
    optimized = switcher.optimize_switch_plan()
    print(f"优化后: {len(optimized)} 个切换")