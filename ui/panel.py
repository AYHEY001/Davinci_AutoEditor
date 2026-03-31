# -*- coding: utf-8 -*-
"""
AI Auto Editor Panel - DaVinci Resolve 插件面板
使用 PySide2 构建的现代 UI 面板
"""

import sys
import os
from typing import Optional, List, Callable
from PySide2.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLabel, QProgressBar, QListWidget, QListWidgetItem,
    QGroupBox, QCheckBox, QComboBox, QSpinBox, QDoubleSpinBox,
    QSlider, QTextEdit, QScrollArea, QFrame, QApplication,
    QMessageBox, QFileDialog, QSplitter
)
from PySide2.QtCore import Qt, Signal, QTimer, Slot
from PySide2.QtGui import QFont, QIcon, QPalette, QColor


# 主题颜色
class Theme:
    """UI 主题"""
    PRIMARY = "#007AFF"       # 蓝色主色
    SUCCESS = "#34C759"       # 绿色成功
    WARNING = "#FF9500"      # 橙色警告
    DANGER = "#FF3B30"        # 红色危险
    BACKGROUND = "#1E1E1E"    # 深色背景
    SURFACE = "#2D2D2D"       # 表面
    TEXT_PRIMARY = "#FFFFFF"  # 主文字
    TEXT_SECONDARY = "#8E8E93"  # 次要文字
    BORDER = "#3D3D3D"        # 边框


class AutoEditorPanel(QWidget):
    """
    AI Auto Editor 主面板
    
    信号:
        analyze_clicked: 分析按钮点击
        apply_clicked: 应用按钮点击  
        undo_clicked: 撤销按钮点击
    """
    
    # 信号定义
    analyze_clicked = Signal(dict)  # 参数: 配置字典
    apply_clicked = Signal(dict)
    undo_clicked = Signal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._init_ui()
        self._init_theme()
        
    def _init_ui(self):
        """初始化 UI 组件"""
        self.setMinimumWidth(420)
        self.setMinimumHeight(600)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)
        
        # ===== 标题 =====
        title_label = QLabel("🎬 AI Auto Editor")
        title_label.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # ===== 滚动区域 =====
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(12)
        
        # ===== 1. 模型配置 =====
        model_group = self._create_model_group()
        scroll_layout.addWidget(model_group)
        
        # ===== 2. 检测参数 =====
        detect_group = self._create_detect_group()
        scroll_layout.addWidget(detect_group)
        
        # ===== 3. 执行动作 =====
        action_group = self._create_action_group()
        scroll_layout.addWidget(action_group)
        
        # ===== 4. 状态显示 =====
        status_group = self._create_status_group()
        scroll_layout.addWidget(status_group)
        
        # ===== 5. 结果列表 =====
        result_group = self._create_result_group()
        scroll_layout.addWidget(result_group)
        
        scroll.setWidget(scroll_widget)
        main_layout.addWidget(scroll)
        
        # ===== 6. 底部按钮 =====
        btn_layout = self._create_button_layout()
        main_layout.addWidget(btn_layout)
        
    def _create_model_group(self) -> QGroupBox:
        """模型配置组"""
        group = QGroupBox("🤖 AI 模型配置")
        layout = QGridLayout()
        layout.setSpacing(10)
        
        # 模型大小
        layout.addWidget(QLabel("模型大小:"), 0, 0)
        self.model_size_combo = QComboBox()
        self.model_size_combo.addItems([
            "tiny (39M, 最快)",
            "base (74M, 快)", 
            "small (244M, 中等)",
            "medium (769M, 较强)",
            "large-v3 (1.5G, 最强)"
        ])
        self.model_size_combo.setCurrentText("medium (769M, 较强)")
        layout.addWidget(self.model_size_combo, 0, 1)
        
        # 设备选择
        layout.addWidget(QLabel("运行设备:"), 1, 0)
        self.device_combo = QComboBox()
        self.device_combo.addItems(["GPU (CUDA)", "CPU"])
        layout.addWidget(self.device_combo, 1, 1)
        
        # 计算精度
        layout.addWidget(QLabel("计算精度:"), 2, 0)
        self.compute_combo = QComboBox()
        self.compute_combo.addItems(["float16 (快)", "int8 (省显存)", "float32 (兼容)"])
        self.compute_combo.setCurrentText("float16 (快)")
        layout.addWidget(self.compute_combo, 2, 1)
        
        group.setLayout(layout)
        return group
    
    def _create_detect_group(self) -> QGroupBox:
        """检测参数组"""
        group = QGroupBox("🔍 检测参数")
        layout = QGridLayout()
        layout.setSpacing(10)
        
        # 语言选择
        layout.addWidget(QLabel("音频语言:"), 0, 0)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["自动检测", "中文", "英文", "中英混合"])
        layout.addWidget(self.lang_combo, 0, 1)
        
        # 最低置信度
        layout.addWidget(QLabel("最低置信度:"), 1, 0)
        self.min_conf_spin = QDoubleSpinBox()
        self.min_conf_spin.setRange(0.0, 1.0)
        self.min_conf_spin.setValue(0.5)
        self.min_conf_spin.setSingleStep(0.1)
        self.min_conf_spin.setSuffix(" ")
        layout.addWidget(self.min_conf_spin, 1, 1)
        
        # 合并间隔
        layout.addWidget(QLabel("合并间隔:"), 2, 0)
        self.merge_gap_spin = QDoubleSpinBox()
        self.merge_gap_spin.setRange(0.0, 2.0)
        self.merge_gap_spin.setValue(0.3)
        self.merge_gap_spin.setSuffix(" 秒")
        self.merge_gap_spin.setSingleStep(0.1)
        layout.addWidget(self.merge_gap_spin, 2, 1)
        
        group.setLayout(layout)
        return group
    
    def _create_action_group(self) -> QGroupBox:
        """执行动作组"""
        group = QGroupBox("⚡ 执行动作")
        layout = QVBoxLayout()
        
        self.delete_filler_check = QCheckBox("删除语气词片段")
        self.delete_filler_check.setChecked(True)
        layout.addWidget(self.delete_filler_check)
        
        self.switch_angle_check = QCheckBox("自动切换多机位角度")
        self.switch_angle_check.setChecked(True)
        layout.addWidget(self.switch_angle_check)
        
        self.add_markers_check = QCheckBox("添加审查标记 (黄色)")
        self.add_markers_check.setChecked(True)
        layout.addWidget(self.add_markers_check)
        
        self.auto_preview_check = QCheckBox("完成后自动跳转到第一个标记")
        self.auto_preview_check.setChecked(False)
        layout.addWidget(self.auto_preview_check)
        
        group.setLayout(layout)
        return group
    
    def _create_status_group(self) -> QGroupBox:
        """状态显示组"""
        group = QGroupBox("📊 状态")
        layout = QVBoxLayout()
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(24)
        layout.addWidget(self.progress_bar)
        
        # 状态标签
        self.status_label = QLabel("就绪")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(f"color: {Theme.TEXT_SECONDARY};")
        layout.addWidget(self.status_label)
        
        # 详细信息
        self.detail_label = QLabel("")
        self.detail_label.setAlignment(Qt.AlignCenter)
        self.detail_label.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(self.detail_label)
        
        group.setLayout(layout)
        return group
    
    def _create_result_group(self) -> QGroupBox:
        """结果列表组"""
        group = QGroupBox("📋 检测结果")
        layout = QVBoxLayout()
        
        # 列表
        self.result_list = QListWidget()
        self.result_list.setMaximumHeight(150)
        layout.addWidget(self.result_list)
        
        # 统计
        self.stats_label = QLabel("共 0 处语气词")
        self.stats_label.setStyleSheet(f"color: {Theme.TEXT_SECONDARY};")
        layout.addWidget(self.stats_label)
        
        group.setLayout(layout)
        return group
    
    def _create_button_layout(self) -> QHBoxLayout:
        """底部按钮布局"""
        layout = QHBoxLayout()
        layout.setSpacing(10)
        
        # 分析按钮
        self.analyze_btn = QPushButton("🔍 开始分析")
        self.analyze_btn.setMinimumHeight(40)
        self.analyze_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.analyze_btn.clicked.connect(self._on_analyze_clicked)
        layout.addWidget(self.analyze_btn)
        
        # 应用按钮
        self.apply_btn = QPushButton("✅ 应用修改")
        self.apply_btn.setMinimumHeight(40)
        self.apply_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._on_apply_clicked)
        layout.addWidget(self.apply_btn)
        
        # 撤销按钮
        self.undo_btn = QPushButton("↩️ 撤销")
        self.undo_btn.setMinimumHeight(40)
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self._on_undo_clicked)
        layout.addWidget(self.undo_btn)
        
        return layout
    
    def _init_theme(self):
        """应用主题"""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {Theme.BACKGROUND};
                color: {Theme.TEXT_PRIMARY};
                font-family: "Microsoft YaHei", "Segoe UI";
            }}
            
            QGroupBox {{
                border: 1px solid {Theme.BORDER};
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                font-weight: bold;
            }}
            
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }}
            
            QPushButton {{
                background-color: {Theme.PRIMARY};
                border: none;
                border-radius: 6px;
                color: white;
                padding: 8px 16px;
                font-weight: bold;
            }}
            
            QPushButton:hover {{
                background-color: #0056B3;
            }}
            
            QPushButton:disabled {{
                background-color: {Theme.SURFACE};
                color: {Theme.TEXT_SECONDARY};
            }}
            
            QPushButton[cssClass="success"] {{
                background-color: {Theme.SUCCESS};
            }}
            
            QPushButton[cssClass="danger"] {{
                background-color: {Theme.DANGER};
            }}
            
            QComboBox, QSpinBox, QDoubleSpinBox {{
                background-color: {Theme.SURFACE};
                border: 1px solid {Theme.BORDER};
                border-radius: 4px;
                padding: 6px;
                min-height: 28px;
            }}
            
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            
            QComboBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 6px solid {Theme.TEXT_SECONDARY};
                margin-right: 8px;
            }}
            
            QCheckBox {{
                spacing: 8px;
                padding: 4px;
            }}
            
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 2px solid {Theme.BORDER};
                background-color: {Theme.SURFACE};
            }}
            
            QCheckBox::indicator:checked {{
                background-color: {Theme.PRIMARY};
                border-color: {Theme.PRIMARY};
            }}
            
            QProgressBar {{
                border: none;
                border-radius: 4px;
                background-color: {Theme.SURFACE};
                text-align: center;
                color: white;
            }}
            
            QProgressBar::chunk {{
                background-color: {Theme.PRIMARY};
                border-radius: 4px;
            }}
            
            QListWidget {{
                background-color: {Theme.SURFACE};
                border: 1px solid {Theme.BORDER};
                border-radius: 4px;
            }}
            
            QListWidget::item {{
                padding: 8px;
                border-bottom: 1px solid {Theme.BORDER};
            }}
            
            QListWidget::item:selected {{
                background-color: {Theme.PRIMARY};
            }}
            
            QLabel {{
                color: {Theme.TEXT_PRIMARY};
            }}
        """)
    
    # ===== 事件处理 =====
    
    def _on_analyze_clicked(self):
        """分析按钮点击"""
        config = self.get_config()
        
        # 显示进度
        self.set_progress(10, "正在初始化...")
        self.set_status("分析中...")
        self.analyze_btn.setEnabled(False)
        
        # 发送信号
        self.analyze_clicked.emit(config)
    
    def _on_apply_clicked(self):
        """应用按钮点击"""
        config = self.get_config()
        self.apply_clicked.emit(config)
    
    def _on_undo_clicked(self):
        """撤销按钮点击"""
        self.undo_clicked.emit()
    
    # ===== 公共接口 =====
    
    def get_config(self) -> dict:
        """获取当前配置"""
        model_size_map = {
            "tiny (39M, 最快)": "tiny",
            "base (74M, 快)": "base", 
            "small (244M, 中等)": "small",
            "medium (769M, 较强)": "medium",
            "large-v3 (1.5G, 最强)": "large-v3"
        }
        
        device_map = {
            "GPU (CUDA)": "cuda",
            "CPU": "cpu"
        }
        
        compute_map = {
            "float16 (快)": "float16",
            "int8 (省显存)": "int8",
            "float32 (兼容)": "float32"
        }
        
        lang_map = {
            "自动检测": "auto",
            "中文": "zh",
            "英文": "en",
            "中英混合": "zh-en"
        }
        
        return {
            "model_size": model_size_map.get(
                self.model_size_combo.currentText(), "medium"
            ),
            "device": device_map.get(
                self.device_combo.currentText(), "cuda"
            ),
            "compute_type": compute_map.get(
                self.compute_combo.currentText(), "float16"
            ),
            "language": lang_map.get(
                self.lang_combo.currentText(), "auto"
            ),
            "min_confidence": self.min_conf_spin.value(),
            "merge_gap": self.merge_gap_spin.value(),
            "delete_filler": self.delete_filler_check.isChecked(),
            "switch_angle": self.switch_angle_check.isChecked(),
            "add_markers": self.add_markers_check.isChecked(),
            "auto_preview": self.auto_preview_check.isChecked()
        }
    
    def set_progress(self, value: int, text: str = ""):
        """设置进度"""
        self.progress_bar.setValue(value)
        if text:
            self.detail_label.setText(text)
    
    def set_status(self, text: str, level: str = "info"):
        """设置状态"""
        self.status_label.setText(text)
        
        colors = {
            "info": Theme.TEXT_SECONDARY,
            "success": Theme.SUCCESS,
            "warning": Theme.WARNING,
            "error": Theme.DANGER
        }
        self.status_label.setStyleSheet(f"color: {colors.get(level, Theme.TEXT_SECONDARY)};")
    
    def set_results(self, fillers: List[dict]):
        """设置检测结果"""
        self.result_list.clear()
        
        for f in fillers:
            # 创建列表项
            item = QListWidgetItem()
            
            # 格式化显示文本
            time_range = f"{f.get('start', 0):.2f}s - {f.get('end', 0):.2f}s"
            text = f"「{f.get('word', '')}」 @ {time_range}"
            
            item.setText(text)
            
            # 设置数据
            item.setData(Qt.UserRole, f)
            
            # 颜色标记
            conf = f.get("confidence", 0)
            if conf > 0.8:
                item.setForeground(QColor(Theme.SUCCESS))
            elif conf > 0.5:
                item.setForeground(QColor(Theme.WARNING))
            else:
                item.setForeground(QColor(Theme.DANGER))
            
            self.result_list.addItem(item)
        
        # 更新统计
        self.stats_label.setText(f"共 {len(fillers)} 处语气词")
    
    def set_analyze_complete(self, filler_count: int):
        """设置分析完成状态"""
        self.set_progress(100, f"完成！检测到 {filler_count} 处语气词")
        self.set_status("分析完成", "success")
        self.analyze_btn.setEnabled(True)
        self.apply_btn.setEnabled(filler_count > 0)
        self.undo_btn.setEnabled(True)
    
    def set_apply_complete(self):
        """设置应用完成状态"""
        self.set_progress(100, "修改已应用到时间线")
        self.set_status("已完成", "success")
        self.apply_btn.setEnabled(False)
    
    def show_error(self, message: str):
        """显示错误"""
        self.set_progress(0, message)
        self.set_status("错误", "error")
        self.analyze_btn.setEnabled(True)
        QMessageBox.critical(self, "错误", message)


# ==================== 独立运行入口 ====================

def main():
    """独立运行入口"""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    window = AutoEditorPanel()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()