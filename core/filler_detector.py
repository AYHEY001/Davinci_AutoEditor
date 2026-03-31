# -*- coding: utf-8 -*-
"""
Filler Detector - 语气词检测模块
使用 faster-whisper 进行语音识别和语气词检测
"""

import os
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class FillerWord:
    """语气词数据结构"""
    word: str
    start: float  # 开始时间 (秒)
    end: float    # 结束时间 (秒)
    confidence: float = 1.0
    language: str = ""


@dataclass
class TranscriptionResult:
    """转写结果"""
    text: str
    words: List[Dict]  # 词级时间戳
    language: str
    duration: float


class FillerDetector:
    """语气词检测器 - 基于 faster-whisper"""

    # 模型大小与性能对照
    MODEL_SIZES = {
        "tiny": {"params": "39M", "speed": "最快", "memory": "~1GB"},
        "base": {"params": "74M", "speed": "快", "memory": "~1GB"},
        "small": {"params": "244M", "speed": "中等", "memory": "~2GB"},
        "medium": {"params": "769M", "speed": "较慢", "memory": "~5GB"},
        "large-v3": {"params": "1550M", "speed": "慢", "memory": "~10GB"},
    }

    def __init__(self, model_size: str = "medium", 
                 device: str = "auto",
                 compute_type: str = "float16",
                 models_dir: str = None):
        """
        初始化语气词检测器
        
        Args:
            model_size: 模型大小 (tiny/base/small/medium/large-v3)
            device: 运行设备 ("cuda"/"cpu"/"auto")
            compute_type: 计算精度 ("float16"/"int8"/"float32")
            models_dir: 模型缓存目录
        """
        self.model_size = model_size
        self.device = self._resolve_device(device)
        self.compute_type = compute_type if self.device == "cuda" else "float32"
        
        # 模型目录
        self.models_dir = models_dir or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 
            "models"
        )
        os.makedirs(self.models_dir, exist_ok=True)
        
        # 加载语气词词典
        self.filler_words = self._load_filler_dict()
        
        # 模型实例 (延迟加载)
        self._model = None
        
    def _resolve_device(self, device: str) -> str:
        """自动解析设备"""
        if device == "auto":
            try:
                import torch
                if torch.cuda.is_available():
                    return "cuda"
            except ImportError:
                pass
            return "cpu"
        return device

    def _load_filler_dict(self) -> Dict[str, set]:
        """加载语气词词典"""
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "config", 
            "filler_words.json"
        )
        
        if not os.path.exists(config_path):
            # 使用默认词典
            return {
                "zh": {"啊", "嗯", "呃", "这个", "那个", "就是", "然后", "所以"},
                "en": {"uh", "um", "ah", "er", "like", "you know", "basically", "actually"}
            }
        
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return {
            "zh": set(data.get("zh", [])),
            "en": set(data.get("en", []))
        }

    @property
    def model(self):
        """延迟加载模型"""
        if self._model is None:
            self._load_model()
        return self._model

    def _load_model(self):
        """加载 faster-whisper 模型"""
        try:
            from faster_whisper import WhisperModel
            
            print(f"正在加载模型: {self.model_size} ({self.device})...")
            
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=self.models_dir
            )
            
            print(f"✅ 模型加载完成")
            
        except ImportError:
            raise ImportError(
                "faster-whisper 未安装。请运行: pip install faster-whisper"
            )

    def transcribe(self, audio_path: str, 
                   language: str = "auto",
                   initial_prompt: str = None) -> TranscriptionResult:
        """
        转写音频
        
        Args:
            audio_path: 音频文件路径
            language: 语言 ("auto"/"zh"/"en"/etc.)
            initial_prompt: 初始提示词
        
        Returns:
            TranscriptionResult 对象
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音频文件不存在: {audio_path}")

        # 设置提示词引导模型保留语气词
        if initial_prompt is None:
            initial_prompt = "以下是一段对话，包含语气词和停顿。请完整转写，包括所有语气词如啊、嗯、这个、那个、uh、um等。"
        
        segments, info = self.model.transcribe(
            audio_path,
            language=language if language != "auto" else None,
            initial_prompt=initial_prompt,
            word_timestamps=True,  # 关键：启用词级时间戳
            vad_filter=True,       # 启用语音活动检测
            vad_parameters=dict(min_silence_duration=0.5)
        )

        # 收集结果
        all_words = []
        full_text = ""
        
        for segment in segments:
            if segment.words:
                for word in segment.words:
                    all_words.append({
                        "word": word.word,
                        "start": word.start,
                        "end": word.end,
                        "probability": getattr(word, "probability", 1.0)
                    })
                full_text += segment.text + " "

        return TranscriptionResult(
            text=full_text.strip(),
            words=all_words,
            language=info.language if hasattr(info, "language") else "unknown",
            duration=all_words[-1]["end"] if all_words else 0.0
        )

    def detect_fillers(self, audio_path: str,
                       language: str = "auto",
                       min_confidence: float = 0.5,
                       merge_gap: float = 0.3) -> List[FillerWord]:
        """
        检测语气词
        
        Args:
            audio_path: 音频文件路径
            language: 语言
            min_confidence: 最低置信度
            merge_gap: 合并间隔阈值 (秒)
        
        Returns:
            FillerWord 列表
        """
        # 1. 转写音频
        result = self.transcribe(audio_path, language=language)
        
        # 2. 检测语气词
        fillers = []
        
        for word_data in result.words:
            word = word_data["word"].strip().lower()
            confidence = word_data.get("probability", 1.0)
            
            # 过滤低置信度
            if confidence < min_confidence:
                continue
            
            # 检查是否为语气词
            is_filler = False
            detected_lang = ""
            
            # 中文语气词
            if word in self.filler_words["zh"]:
                is_filler = True
                detected_lang = "zh"
            # 英文语气词 (不区分大小写)
            elif word in self.filler_words["en"]:
                is_filler = True
                detected_lang = "en"
            
            if is_filler:
                fillers.append(FillerWord(
                    word=word_data["word"],
                    start=word_data["start"],
                    end=word_data["end"],
                    confidence=confidence,
                    language=detected_lang
                ))
        
        # 3. 合并相邻的语气词
        if merge_gap > 0:
            fillers = self._merge_adjacent_fillers(fillers, merge_gap)
        
        return fillers

    def _merge_adjacent_fillers(self, fillers: List[FillerWord], 
                                gap_threshold: float) -> List[FillerWord]:
        """合并相邻的语气词"""
        if not fillers:
            return []
        
        merged = [fillers[0]]
        
        for filler in fillers[1:]:
            # 如果间隔小于阈值，合并
            if filler.start - merged[-1].end < gap_threshold:
                merged[-1].end = filler.end
                merged[-1].word = merged[-1].word + filler.word
            else:
                merged.append(filler)
        
        return merged

    def detect_with_semantic_context(self, audio_path: str) -> List[Dict]:
        """
        检测语气词并保留语义上下文
        
        返回包含前后词语的详细信息
        """
        result = self.transcribe(audio_path)
        
        findings = []
        
        for i, word_data in enumerate(result.words):
            word = word_data["word"].strip().lower()
            
            if word in self.filler_words["zh"] or word in self.filler_words["en"]:
                # 获取上下文
                prev_word = result.words[i-1]["word"] if i > 0 else ""
                next_word = result.words[i+1]["word"] if i < len(result.words) - 1 else ""
                
                findings.append({
                    "filler": word_data["word"],
                    "start": word_data["start"],
                    "end": word_data["end"],
                    "confidence": word_data.get("probability", 1.0),
                    "context": {
                        "before": prev_word,
                        "after": next_word
                    },
                    "suggestion": "delete" if prev_word and next_word else "review"
                })
        
        return findings

    def get_model_info(self) -> Dict:
        """获取模型信息"""
        size_info = self.MODEL_SIZES.get(self.model_size, {})
        return {
            "model_size": self.model_size,
            "device": self.device,
            "compute_type": self.compute_type,
            "params": size_info.get("params", "unknown"),
            "speed": size_info.get("speed", "unknown"),
            "memory": size_info.get("memory", "unknown")
        }


# ==================== 便捷函数 ====================

def quick_detect(audio_path: str, 
                 model_size: str = "medium") -> List[FillerWord]:
    """
    快速检测语气词 (单函数接口)
    
    Args:
        audio_path: 音频文件路径
        model_size: 模型大小
    
    Returns:
        FillerWord 列表
    """
    detector = FillerDetector(model_size=model_size)
    return detector.detect_fillers(audio_path)


# ==================== 独立测试 ====================

if __name__ == "__main__":
    # 测试代码
    detector = FillerDetector(model_size="medium")
    
    print(f"模型信息: {detector.get_model_info()}")
    print(f"语气词词典: {detector.filler_words}")
    
    # 测试音频
    test_audio = "test_audio.wav"
    if os.path.exists(test_audio):
        print(f"\n正在分析: {test_audio}")
        fillers = detector.detect_fillers(test_audio)
        
        print(f"\n检测到 {len(fillers)} 处语气词:")
        for f in fillers:
            print(f"  - '{f.word}' @ {f.start:.2f}s - {f.end:.2f}s (conf: {f.confidence:.2f})")
    else:
        print(f"测试音频不存在: {test_audio}")
        print("请提供有效的音频文件进行测试")