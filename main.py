# -*- coding: utf-8 -*-
"""
AI Auto Editor - DaVinci Resolve 插件主入口
自动剪掉视频中的语气词并切换多机位

使用方法:
    1. 作为独立面板运行: python main.py
    2. 作为 Resolve 脚本运行: 放在 Scripts/User/ 目录下
"""

import os
import sys
import tempfile
import traceback
from typing import Optional, List, Dict

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)


# ==================== 核心模块 ====================

from core.timeline_manager import TimelineManager
from core.audio_extractor import AudioExtractor
from core.filler_detector import FillerDetector
from core.multicam_switcher import MulticamSwitcher


class AutoEditor:
    """AI Auto Editor 主逻辑"""

    def __init__(self, config: dict = None):
        """
        初始化
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        
        # 核心组件
        self.timeline_manager: Optional[TimelineManager] = None
        self.audio_extractor: Optional[AudioExtractor] = None
        self.detector: Optional[FillerDetector] = None
        self.switcher: Optional[MulticamSwitcher] = None
        
        # 状态
        self.fillers: List[Dict] = []
        self.audio_path: Optional[str] = None
        self.is_connected: bool = False
        
    def initialize(self) -> bool:
        """初始化所有组件"""
        try:
            # 1. 连接 Timeline
            print("正在连接 DaVinci Resolve...")
            self.timeline_manager = TimelineManager()
            print(f"✅ 已连接到时间线: {self.timeline_manager.get_timeline_name()}")
            
            # 2. 音频提取器
            self.audio_extractor = AudioExtractor()
            print("✅ 音频提取器就绪")
            
            # 3. 语气词检测器
            model_size = self.config.get("model_size", "medium")
            device = self.config.get("device", "auto")
            compute_type = self.config.get("compute_type", "float16")
            
            print(f"正在加载 AI 模型 ({model_size}, {device})...")
            self.detector = FillerDetector(
                model_size=model_size,
                device=device,
                compute_type=compute_type
            )
            print("✅ AI 模型加载完成")
            
            # 4. 多机位切换器
            self.switcher = MulticamSwitcher(self.timeline_manager)
            print("✅ 多机位切换器就绪")
            
            self.is_connected = True
            return True
            
        except Exception as e:
            print(f"❌ 初始化失败: {e}")
            traceback.print_exc()
            return False

    def run_full_pipeline(self, progress_callback=None) -> Dict:
        """
        运行完整流程
        
        Args:
            progress_callback: 进度回调函数 callback(percent, message)
        
        Returns:
            结果字典
        """
        if not self.is_connected:
            return {"success": False, "error": "未初始化"}
        
        result = {
            "success": True,
            "filler_count": 0,
            "switch_count": 0,
            "markers_created": 0
        }
        
        try:
            # ===== Step 1: 提取音频 =====
            if progress_callback:
                progress_callback(10, "正在提取音频...")
            
            audio_clips = self.timeline_manager.get_audio_clips(1)
            if not audio_clips:
                return {"success": False, "error": "时间线中没有音频轨道"}
            
            # 提取第一个音频片段作为分析目标
            first_clip = audio_clips[0]
            media_path = first_clip.get("media_path")
            
            if not media_path or not os.path.exists(media_path):
                return {"success": False, "error": "无法获取媒体文件路径"}
            
            # 创建临时音频文件
            temp_dir = tempfile.gettempdir()
            self.audio_path = os.path.join(temp_dir, "ai_editor_audio.wav")
            
            extracted = self.audio_extractor.extract_audio(
                media_path, 
                self.audio_path
            )
            
            if not extracted:
                return {"success": False, "error": "音频提取失败"}
            
            self.audio_path = extracted
            print(f"音频已提取: {self.audio_path}")
            
            # ===== Step 2: 语气词检测 =====
            if progress_callback:
                progress_callback(30, "正在分析语气词...")
            
            language = self.config.get("language", "auto")
            min_conf = self.config.get("min_confidence", 0.5)
            merge_gap = self.config.get("merge_gap", 0.3)
            
            self.fillers = self.detector.detect_fillers(
                self.audio_path,
                language=language,
                min_confidence=min_conf,
                merge_gap=merge_gap
            )
            
            result["filler_count"] = len(self.fillers)
            print(f"检测到 {len(self.fillers)} 处语气词")
            
            # ===== Step 3: 生成切换计划 (如果有多个机位) =====
            if progress_callback:
                progress_callback(60, "正在生成切换计划...")
            
            switch_plan = []
            if self.config.get("switch_angle", False):
                # 模拟多机位路径 (实际需要从 Timeline 获取)
                # angle_paths = ["angle1.wav", "angle2.wav", ...]
                pass
            
            result["switch_plan"] = switch_plan
            
            # ===== Step 4: 执行操作 =====
            if progress_callback:
                progress_callback(80, "正在应用修改...")
            
            # 4.1 添加标记
            if self.config.get("add_markers", True):
                marker_positions = [f["start"] for f in self.fillers]
                self.timeline_manager.create_markers(
                    marker_positions,
                    color="Yellow",
                    name="语气词"
                )
                result["markers_created"] = len(marker_positions)
            
            # 4.2 删除语气词 (需要更复杂的 Timeline API)
            # 此处仅做标记，实际删除需要更精细的控制
            
            if progress_callback:
                progress_callback(100, "完成!")
            
            return result
            
        except Exception as e:
            print(f"❌ 执行失败: {e}")
            traceback.print_exc()
            return {"success": False, "error": str(e)}

    def get_fillers(self) -> List[Dict]:
        """获取检测到的语气词列表"""
        return [
            {
                "word": f.word,
                "start": f.start,
                "end": f.end,
                "confidence": f.confidence
            }
            for f in self.fillers
        ]

    def cleanup(self):
        """清理临时文件"""
        if self.audio_path and os.path.exists(self.audio_path):
            try:
                os.unlink(self.audio_path)
                print("临时文件已清理")
            except Exception:
                pass


# ==================== Resolve 脚本入口 ====================

def run_in_resolve():
    """在 DaVinci Resolve 中运行"""
    print("=" * 50)
    print("AI Auto Editor for DaVinci Resolve")
    print("=" * 50)
    
    # 默认配置
    config = {
        "model_size": "medium",
        "device": "cuda",
        "compute_type": "float16",
        "language": "auto",
        "min_confidence": 0.5,
        "merge_gap": 0.3,
        "delete_filler": True,
        "switch_angle": True,
        "add_markers": True,
        "auto_preview": False
    }
    
    # 创建编辑器
    editor = AutoEditor(config)
    
    # 初始化
    if not editor.initialize():
        print("初始化失败，请检查 DaVinci Resolve 是否正在运行")
        input("按回车键退出...")
        return
    
    # 运行
    result = editor.run_full_pipeline()
    
    print("\n" + "=" * 50)
    if result["success"]:
        print(f"✅ 完成!")
        print(f"   检测到语气词: {result['filler_count']} 处")
        print(f"   创建标记: {result['markers_created']} 个")
    else:
        print(f"❌ 失败: {result.get('error', '未知错误')}")
    print("=" * 50)
    
    # 清理
    editor.cleanup()
    
    input("\n按回车键退出...")


# ==================== 独立 UI 入口 ====================

def run_gui():
    """运行独立 GUI"""
    from ui.panel import AutoEditorPanel
    from PySide2.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # 创建面板
    panel = AutoEditorPanel()
    panel.show()
    
    sys.exit(app.exec_())


# ==================== 主入口 ====================

if __name__ == "__main__":
    # 检测运行模式
    if len(sys.argv) > 1 and sys.argv[1] == "--gui":
        run_gui()
    else:
        # 默认尝试 Resolve 模式
        try:
            import DaVinciResolveScripting
            run_in_resolve()
        except ImportError:
            # 如果没有 Resolve 模块，运行 GUI
            print("DaVinci Resolve 未检测到，运行 GUI 模式...")
            run_gui()