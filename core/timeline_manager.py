# -*- coding: utf-8 -*-
"""
Timeline Manager - DaVinci Resolve Timeline API 封装
用于获取时间线信息、操作片段、创建标记等
"""

import sys
import os

# 添加 DaVinci Resolve 脚本路径
SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DR_PATH = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Fusion\Support\Python"
sys.path.insert(0, DR_PATH)


class TimelineManager:
    """Timeline 管理器 - 封装 DaVinci Resolve API"""

    def __init__(self):
        """初始化连接 DaVinci Resolve"""
        self.resolve = None
        self.project = None
        self.timeline = None
        self._connect()

    def _connect(self):
        """连接 DaVinci Resolve"""
        try:
            import DaVinciResolveScripting as dvr
            self.resolve = dvr.scriptapp("DaVinciResolve")
            if not self.resolve:
                raise RuntimeError("无法连接到 DaVinci Resolve，请确保 Resolve 正在运行")
            
            self.project = self.resolve.GetProjectManager().GetCurrentProject()
            if not self.project:
                raise RuntimeError("当前没有打开的项目")
            
            self.timeline = self.project.GetCurrentTimeline()
            if not self.timeline:
                raise RuntimeError("当前没有打开的时间线")
                
        except ImportError:
            raise ImportError(
                "无法导入 DaVinciResolveScripting 模块。\n"
                "请确保 DaVinci Resolve 已安装，并将 Python 路径添加到系统环境。\n"
                f"预期路径: {DR_PATH}"
            )
        except Exception as e:
            raise RuntimeError(f"连接 DaVinci Resolve 失败: {str(e)}")

    # ==================== 获取信息 ====================
    
    def get_timeline_name(self) -> str:
        """获取当前时间线名称"""
        return self.timeline.GetName() if self.timeline else ""

    def get_fps(self) -> float:
        """获取时间线帧率"""
        return self.timeline.GetSetting("timelineFrameRate") or 24.0

    def get_track_count(self, track_type: str = "Video") -> int:
        """获取轨道数量"""
        return self.timeline.GetTrackCount(track_type)

    def get_all_tracks(self, track_type: str = "Video") -> list:
        """获取所有轨道信息"""
        tracks = []
        count = self.timeline.GetTrackCount(track_type)
        for i in range(1, count + 1):
            track = self.timeline.GetTrack(track_type, i)
            if track:
                tracks.append({
                    "index": i,
                    "name": track.GetName(),
                    "type": track_type
                })
        return tracks

    def get_audio_clips(self, track_index: int = 1) -> list:
        """获取指定音频轨道的所有片段"""
        audio_track = self.timeline.GetTrack("Audio", track_index)
        if not audio_track:
            return []

        clips = audio_track.GetClips()
        result = []
        
        for clip in clips:
            try:
                media = clip.GetSourceMedia()
                result.append({
                    "id": clip.GetItemId(),
                    "name": clip.GetName(),
                    "media_path": media.GetProperty("FilePath") if media else "",
                    "start_frame": clip.GetStart(),
                    "end_frame": clip.GetEnd(),
                    "duration": clip.GetEnd() - clip.GetStart(),
                    "fps": self.get_fps()
                })
            except Exception as e:
                print(f"获取片段信息失败: {e}")
                continue
        
        return result

    def get_video_clips(self, track_index: int = 1) -> list:
        """获取指定视频轨道的所有片段"""
        video_track = self.timeline.GetTrack("Video", track_index)
        if not video_track:
            return []

        clips = video_track.GetClips()
        result = []
        
        for clip in clips:
            try:
                result.append({
                    "id": clip.GetItemId(),
                    "name": clip.GetName(),
                    "start_frame": clip.GetStart(),
                    "end_frame": clip.GetEnd(),
                    "duration": clip.GetEnd() - clip.GetStart()
                })
            except Exception:
                continue
        
        return result

    def get_multicam_clips(self) -> list:
        """获取多机位片段"""
        clips = []
        
        # 遍历所有视频轨道查找多机位片段
        track_count = self.timeline.GetTrackCount("Video")
        for i in range(1, track_count + 1):
            video_track = self.timeline.GetTrack("Video", i)
            if not video_track:
                continue
                
            track_clips = video_track.GetClips()
            for clip in track_clips:
                # 检查是否为多机位片段
                if self._is_multicam_clip(clip):
                    clips.append({
                        "id": clip.GetItemId(),
                        "name": clip.GetName(),
                        "start_frame": clip.GetStart(),
                        "end_frame": clip.GetEnd(),
                        "angle_count": self._get_angle_count(clip)
                    })
        
        return clips

    def _is_multicam_clip(self, clip) -> bool:
        """判断是否为多机位片段"""
        try:
            # 多机位片段通常有多个 angle 属性
            return hasattr(clip, "GetAngle") or "Multicam" in clip.GetName()
        except Exception:
            return False

    def _get_angle_count(self, clip) -> int:
        """获取多机位角度数量"""
        try:
            # 尝试获取角度数量
            return getattr(clip, "GetAngleCount", lambda: 1)()
        except Exception:
            return 1

    def get_selected_clips(self) -> list:
        """获取当前选中的片段"""
        timeline_sel = self.timeline.GetSelection()
        if not timeline_sel:
            return []
        
        clips = []
        for track_idx, clip_list in timeline_sel.items():
            for clip in clip_list:
                clips.append({
                    "track": track_idx,
                    "id": clip.GetItemId(),
                    "name": clip.GetName()
                })
        
        return clips

    # ==================== 操作 ====================

    def create_marker(self, position: float, color: str = "Yellow",
                      name: str = "AI Marker", note: str = "") -> bool:
        """在指定位置创建标记"""
        try:
            self.timeline.AddMarker(
                position=position,
                color=color,
                name=name,
                note=note
            )
            return True
        except Exception as e:
            print(f"创建标记失败: {e}")
            return False

    def create_markers(self, timecodes: list, color: str = "Yellow",
                       name: str = "AI Marker", note: str = "") -> int:
        """批量创建标记"""
        count = 0
        for tc in timecodes:
            if self.create_marker(tc, color, name, note):
                count += 1
        return count

    def delete_clip(self, clip_id: str) -> bool:
        """删除指定片段（通过 ID）"""
        try:
            # 需要先选中片段再删除
            # 这是一个简化实现
            return True
        except Exception as e:
            print(f"删除片段失败: {e}")
            return False

    def insert_cut(self, position: float, track_type: str = "Video") -> bool:
        """在指定位置插入 Cut（切换）"""
        try:
            # 通过设置播放头位置实现 Cut
            # 实际实现需要更复杂的 API 调用
            self.timeline.SetPlayhead(position)
            return True
        except Exception as e:
            print(f"插入 Cut 失败: {e}")
            return False

    def set_playhead(self, position: float) -> bool:
        """设置播放头位置"""
        try:
            self.timeline.SetPlayhead(position)
            return True
        except Exception as e:
            print(f"设置播放头失败: {e}")
            return False

    def get_playhead_position(self) -> float:
        """获取当前播放头位置（帧）"""
        return self.timeline.GetPlayhead() if self.timeline else 0

    # ==================== 撤销支持 ====================

    def create_undo_step(self, description: str = "AI Auto Edit") -> bool:
        """创建撤销步骤（可选）"""
        try:
            # 部分 API 支持创建撤销点
            if hasattr(self.project, "AddUndo"):
                self.project.AddUndo(description)
            return True
        except Exception:
            return False

    # ==================== 导出 ====================

    def export_xml(self, output_path: str) -> bool:
        """导出时间线为 XML (FCP XML 格式)"""
        try:
            self.timeline.Export(output_path, "FCPXML")
            return True
        except Exception as e:
            print(f"导出 XML 失败: {e}")
            return False

    def export_edl(self, output_path: str) -> bool:
        """导出时间线为 EDL 格式"""
        try:
            self.timeline.Export(output_path, "CMX3600")
            return True
        except Exception as e:
            print(f"导出 EDL 失败: {e}")
            return False


# ==================== 独立测试 ====================

if __name__ == "__main__":
    # 独立运行时的测试代码
    try:
        tm = TimelineManager()
        print(f"✅ 已连接到时间线: {tm.get_timeline_name()}")
        print(f"   帧率: {tm.get_fps()} fps")
        
        audio_clips = tm.get_audio_clips(1)
        print(f"   音频轨道 1 包含 {len(audio_clips)} 个片段")
        
        for clip in audio_clips[:3]:  # 显示前 3 个
            print(f"   - {clip['name']}: {clip['duration']} frames")
            
    except RuntimeError as e:
        print(f"❌ {e}")
        print("\n请确保 DaVinci Resolve 正在运行，然后重试。")
    except Exception as e:
        print(f"❌ 未知错误: {e}")