# 在文件顶部的依赖导入区添加（确保只导入一次）
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound
import os
import re
import json
import time
import requests
from urllib.parse import urlparse, parse_qs
from pytube import YouTube, exceptions as pytube_exceptions, request
import logging

# -------------------------- 基础配置 --------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - YouTubeService - %(levelname)s - %(message)s"
)
logger = logging.getLogger("YouTubeService")

# 全局请求头
request.default_headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1"
}

# 代理配置（按需启用）
PROXY_HOST = "127.0.0.1"
PROXY_PORT = "7890"
PROXY_URL = f"http://{PROXY_HOST}:{PROXY_PORT}"
os.environ["HTTP_PROXY"] = PROXY_URL
os.environ["HTTPS_PROXY"] = PROXY_URL
logger.info(f"已设置全局代理: {PROXY_URL}")

# 外部依赖
from backend.config import YOUTUBE_TRANSCRIPT_LANGUAGES, YOUTUBE_API_KEY
  # 新增API密钥配置
from backend.models.video import Video


# -------------------------- 核心工具函数 --------------------------
def _test_proxy_connection():
    """验证代理可用性"""
    try:
        time.sleep(1)
        response = requests.get(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            proxies={"http": PROXY_URL, "https": PROXY_URL},
            timeout=15,
            headers=request.default_headers
        )
        if response.status_code == 200 and "YouTube" in response.text:
            logger.info("代理连接测试成功")
            return True
        elif response.status_code == 429:
            raise Exception("代理请求过于频繁（429），请更换节点或稍后重试")
        else:
            raise Exception(f"代理无效，状态码: {response.status_code}")
    except Exception as e:
        logger.error(f"代理测试失败: {str(e)}")
        raise


# -------------------------- YouTube API 核心方法 --------------------------
class YouTubeAPIService:
    """使用官方API获取视频信息和字幕，替代部分爬虫逻辑"""
    BASE_URL = "https://www.googleapis.com/youtube/v3"
    
    @staticmethod
    def get_video_details(video_id):
        """通过API获取视频基本信息（替代pytube和HTML解析）"""
        if not YOUTUBE_API_KEY:
            raise Exception("未配置YouTube API密钥（YOUTUBE_API_KEY）")
            
        url = f"{YouTubeAPIService.BASE_URL}/videos"
        params = {
            "part": "snippet,contentDetails",
            "id": video_id,
            "key": YOUTUBE_API_KEY
        }
        
        try:
            logger.info(f"调用YouTube API获取视频信息: {video_id}")
            response = requests.get(
                url,
                params=params,
                proxies={"http": PROXY_URL, "https": PROXY_URL},
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            # 处理API错误（如配额用尽、权限问题）
            if "error" in data:
                error_msg = data["error"]["message"]
                logger.error(f"YouTube API错误: {error_msg}")
                raise Exception(f"API调用失败: {error_msg}")
                
            if not data.get("items"):
                raise Exception(f"视频ID不存在: {video_id}")
                
            item = data["items"][0]
            snippet = item["snippet"]
            content_details = item["contentDetails"]
            
            # 解析时长（ISO 8601格式转秒数，如PT3M33S → 213秒）
            duration_str = content_details["duration"]
            duration_seconds = YouTubeAPIService._parse_iso_duration(duration_str)
            
            return {
                "title": snippet["title"],
                "duration_seconds": duration_seconds,
                "thumbnail": snippet["thumbnails"]["high"]["url"],  # 高清缩略图
                "channel_title": snippet["channelTitle"],
                "published_at": snippet["publishedAt"]
            }
        except Exception as e:
            logger.warning(f"YouTube API获取视频信息失败: {str(e)}")
            raise  # 允许 fallback 到原有逻辑
    
    @staticmethod
    def get_captions(video_id):
        """通过API获取字幕轨道列表（替代HTML解析）"""
        if not YOUTUBE_API_KEY:
            raise Exception("未配置YouTube API密钥")
            
        url = f"{YouTubeAPIService.BASE_URL}/captions"
        params = {
            "part": "snippet",
            "videoId": video_id,
            "key": YOUTUBE_API_KEY
        }
        
        try:
            logger.info(f"调用YouTube API获取字幕列表: {video_id}")
            response = requests.get(
                url,
                params=params,
                proxies={"http": PROXY_URL, "https": PROXY_URL},
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            if "error" in data:
                error_msg = data["error"]["message"]
                logger.warning(f"字幕API错误（可能无权限）: {error_msg}")
                return None  # 不中断，允许fallback到其他方式
                
            return data.get("items", [])
        except Exception as e:
            logger.warning(f"API获取字幕列表失败: {str(e)}")
            return None
    
    @staticmethod
    def _parse_iso_duration(duration_str):
        """将ISO 8601时长（如PT3M33S）转换为秒数"""
        match = re.match(r'PT(\d+H)?(\d+M)?(\d+S)?', duration_str)
        if not match:
            return 0
        hours = int(match.group(1)[:-1]) if match.group(1) else 0
        minutes = int(match.group(2)[:-1]) if match.group(2) else 0
        seconds = int(match.group(3)[:-1]) if match.group(3) else 0
        return hours * 3600 + minutes * 60 + seconds


# -------------------------- 核心服务类 --------------------------
class YouTubeService:
    @staticmethod
    def clean_youtube_url(url):
        """清理YouTube URL，提取纯视频链接（去除list等冗余参数）"""
        logger.info(f"开始清理URL: {url}")
        try:
            parsed = urlparse(url)
            query_params = parse_qs(parsed.query)

            # 提取视频ID（支持两种URL格式：watch?v=xxx / youtu.be/xxx）
            if "v" in query_params:
                video_id = query_params["v"][0]
            elif "youtu.be" in parsed.netloc:
                video_id = parsed.path.lstrip("/").split("?")[0]
            else:
                raise Exception("无法提取视频ID（URL格式不支持）")

            # 生成干净的视频链接
            clean_url = f"https://www.youtube.com/watch?v={video_id}"
            logger.info(f"URL清理完成: 视频ID={video_id}, 干净链接={clean_url}")
            return clean_url, video_id
        except Exception as e:
            logger.error(f"URL清理失败: {str(e)}")
            raise
    @staticmethod
    def get_video_info(video_url):
        """获取视频信息：优先API → 次选pytube → 最后手动手动解析"""
        logger.info(f"开始获取视频信息: {video_url}")
        try:
            _test_proxy_connection()
            clean_url, video_id = YouTubeService.clean_youtube_url(video_url)

            # 1. 优先使用YouTube API（最稳定，无反爬问题）
            try:
                api_details = YouTubeAPIService.get_video_details(video_id)
                info = {
                    "video_id": video_id,
                    "title": api_details["title"],
                    "duration_seconds": api_details["duration_seconds"],
                    "thumbnail": api_details["thumbnail"],
                    "url": clean_url
                }
                logger.info("通过YouTube API获取视频信息成功")
                return info
            except Exception as api_err:
                logger.warning(f"API获取失败，尝试pytube: {str(api_err)}")

            # 2. 次选pytube
            try:
                yt = YouTube(clean_url, proxies={"http": PROXY_URL, "https": PROXY_URL})
                info = {
                    "video_id": video_id,
                    "title": yt.title,
                    "duration_seconds": yt.length,
                    "thumbnail": yt.thumbnail_url.replace("\\u0026", "&"),
                    "url": clean_url
                }
                logger.info("通过pytube获取视频信息成功")
                return info
            except Exception as pytube_err:
                logger.warning(f"pytube获取失败，尝试手动解析: {str(pytube_err)}")

            # 3. 最后手动解析（备用方案）
            from bs4 import BeautifulSoup  # 延迟导入，仅在需要时使用
            url = f"https://www.youtube.com/watch?v={video_id}"
            # 使用自定义headers替代request.default_headers
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh,en,en-US;q=0.9,en;q=0.8"
            }
            response = requests.get(
                url,
                proxies={"http": PROXY_URL, "https": PROXY_URL},
                headers=headers,  # 使用自定义headers
                timeout=15
            )
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            title = soup.title.string.replace(" - YouTube", "").strip() if soup.title else f"Video {video_id}"
            duration_match = re.search(r'"lengthSeconds":"(\d+)"', response.text)
            duration_seconds = int(duration_match.group(1)) if duration_match else 0
            thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

            logger.info("通过手动解析获取视频信息成功")
            return {
                "video_id": video_id,
                "title": title,
                "duration_seconds": duration_seconds,
                "thumbnail": thumbnail,
                "url": clean_url
            }
        except Exception as e:
            logger.error(f"获取视频信息失败: {str(e)}")
            raise

    @staticmethod
    def get_transcript(video_id):
        """获取字幕：优先官方播放器接口 → 最后第三方库（移除API方案）"""
        logger.info(f"开始获取字幕: video_id={video_id}")
        try:
        # 强制从当前环境导入
            import importlib
            yt_transcript_module = importlib.import_module("youtube_transcript_api")
            YouTubeTranscriptApi = yt_transcript_module.YouTubeTranscriptApi
            NoTranscriptFound = yt_transcript_module.NoTranscriptFound
            if not hasattr(YouTubeTranscriptApi, "get_transcript"):
                raise AttributeError("YouTubeTranscriptApi 中没有 get_transcript 方法")
            logger.debug("✅ 第三方字幕库验证通过")
        except ImportError:
            logger.error("❌ 未安装 youtube-transcript-api，请执行：pip install youtube-transcript-api==0.6.2")
            raise Exception("第三方字幕库未安装")
        
        # 关键修复：显式导入并验证第三方库
        try:
            logger.debug("✅ youtube-transcript-api 库导入成功")
        except ImportError as e:
            logger.error(f"❌ youtube-transcript-api 库未安装: {str(e)}")
            raise Exception("请安装第三方字幕库: pip install youtube-transcript-api==0.6.2")
        except AttributeError as e:
            logger.error(f"❌ youtube-transcript-api 库版本错误: {str(e)}")
            raise Exception("请升级第三方字幕库: pip install --upgrade youtube-transcript-api==0.6.2")

        proxies = {"http": PROXY_URL, "https": PROXY_URL}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }

        # 1. 优先使用官方播放器接口（替代原API方案，无权限问题）
        try:
            player_url = "https://www.youtube.com/youtubei/v1/player?key=AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"
            payload = {
                "videoId": video_id,
                "context": {
                    "client": {
                        "clientName": "WEB",
                        "clientVersion": "2.20241001.00.00"
                    }
                }
            }

            response = requests.post(
                player_url,
                json=payload,
                proxies=proxies,
                headers=headers,
                timeout=15
            )
            response.raise_for_status()
            player_data = response.json()

            # 提取字幕轨道
            captions = player_data.get("captions", {}).get(
                "playerCaptionsTracklistRenderer", {}
            ).get("captionTracks", [])
            if not captions:
                raise Exception("未找到字幕轨道")

            # 筛选目标语言字幕
            target_caption = None
            for lang in YOUTUBE_TRANSCRIPT_LANGUAGES:
                for cap in captions:
                    if cap.get("languageCode") == lang:
                        target_caption = cap
                        break
                if target_caption:
                    break
            if not target_caption:
                target_caption = captions[0]
                logger.warning(f"未匹配配置语言，使用默认字幕: {target_caption['languageCode']}")

            # 下载并解析字幕
            caption_url = f"{target_caption['baseUrl']}&fmt=json3"
            caption_res = requests.get(
                caption_url,
                proxies=proxies,
                headers=headers,
                timeout=15
            )
            caption_res.raise_for_status()
            caption_data = caption_res.json()

            transcript = []
            for event in caption_data.get("events", []):
                if "segs" in event and "tStartMs" in event:
                    text = "".join([seg.get("utf8", "").strip() for seg in event["segs"]])
                    if text:
                        transcript.append({
                            "text": text,
                            "start": event["tStartMs"] / 1000,
                            "duration": event.get("dDurationMs", 2000) / 1000
                        })

            if transcript:
                logger.info(f"播放器接口获取字幕成功: 语言={target_caption['languageCode']}, 条数={len(transcript)}")
                return transcript
            else:
                raise Exception("播放器接口下载的字幕为空")
        except Exception as e:
            logger.warning(f"播放器接口失败，尝试第三方库: {str(e)}")

        # 2. 第三方库fallback
        try:
            # 优先尝试配置语言
            for lang in YOUTUBE_TRANSCRIPT_LANGUAGES:
                try:
                    transcript = YouTubeTranscriptApi.get_transcript(
                        video_id, 
                        languages=[lang], 
                        proxies=proxies
                    )
                    logger.info(f"第三方库获取字幕成功: {lang}")
                    return transcript
                except NoTranscriptFound:
                    continue
                
            # 尝试自动生成字幕
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id, proxies=proxies)
            for transcript in transcript_list:
                if transcript.is_generated:
                    logger.info(f"获取自动生成字幕: {transcript.language_code}")
                    return transcript.fetch()

            raise NoTranscriptFound("无可用字幕（人工/自动均无）")
        except Exception as e:
            logger.error(f"字幕获取完全失败: {str(e)}")
            raise


    @staticmethod
    def format_duration(seconds):
        """格式化时长为 时:分:秒"""
        minutes, seconds = divmod(int(seconds), 60)
        hours, minutes = divmod(minutes, 60)
        if hours > 0:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    @staticmethod
    def process_video(video_url, category, notes, db):
        """完整处理流程：API优先，多重fallback保障稳定性"""
        logger.info(f"开始处理视频: URL={video_url}, 分类={category}")
        try:
            video_info = YouTubeService.get_video_info(video_url)
            video_id = video_info["video_id"]

            existing_video = db.query(Video).filter(Video.video_id == video_id).first()
            if existing_video:
                logger.info(f"视频已存在，跳过处理: {existing_video.title}")
                return existing_video

            new_video = Video(
                video_id=video_id,
                url=video_url,
                title=video_info["title"],
                category=category,
                notes=notes,
                duration=YouTubeService.format_duration(video_info["duration_seconds"]),
                thumbnail=video_info["thumbnail"],
                analyzed=False,
                transcript=None
            )
            db.add(new_video)
            db.commit()
            db.refresh(new_video)
            logger.info(f"创建视频记录成功: ID={new_video.id}")

            try:
                transcript = YouTubeService.get_transcript(video_id)
                new_video.transcript = json.dumps(transcript)
                new_video.analyzed = True
                db.commit()
                db.refresh(new_video)
                logger.info(f"字幕更新成功: 条数={len(transcript)}")
            except Exception as e:
                logger.warning(f"字幕处理失败（视频已保留）: {str(e)}")

            logger.info(f"视频处理完成: {new_video.title}")
            return new_video
        except Exception as e:
            logger.error(f"视频处理失败: {str(e)}", exc_info=True)
            raise
    