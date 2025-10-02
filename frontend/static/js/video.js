// YouTube播放器对象
let youtubePlayer = null;

// 初始化YouTube播放器API
function onYouTubeIframeAPIReady() {
    // 播放器将在需要时初始化
    console.log('YouTube iframe API 已加载');
}

// 播放指定时间点的视频
function playVideoAtTimestamp(videoId, timestampSeconds, title, description) {
    if (!videoId) {
        alert('无效的视频ID');
        return;
    }
    
    // 更新模态框信息
    document.getElementById('modal-video-title').textContent = title || '视频播放';
    document.getElementById('video-timestamp-info').textContent = description || 
        `从 ${formatSecondsToTime(timestampSeconds)} 开始播放`;
    
    // 显示模态框
    const modal = document.getElementById('video-modal');
    modal.style.display = 'flex';
    
    // 销毁现有播放器
    if (youtubePlayer) {
        youtubePlayer.destroy();
    }
    
    // 显示加载状态
    document.getElementById('video-container').innerHTML = 
        '<div style="display: flex; justify-content: center; align-items: center; height: 100%;"><div class="loading"></div></div>';
    
    // 创建新播放器
    youtubePlayer = new YT.Player('video-container', {
        videoId: videoId,
        playerVars: { 
            'start': timestampSeconds,
            'rel': 0, // 不显示相关视频
            'modestbranding': 1, // 减少YouTube品牌标识
            'autoplay': 1 // 自动播放
        },
        events: {
            'onReady': (event) => {
                event.target.playVideo();
            },
            'onError': (event) => {
                console.error('视频播放错误:', event.data);
                let errorMessage = '视频播放失败';
                switch(event.data) {
                    case 2: errorMessage = '无效的视频URL'; break;
                    case 5: errorMessage = '视频播放被阻止'; break;
                    case 100: errorMessage = '视频不存在或已被删除'; break;
                    case 101:
                    case 150: errorMessage = '视频无法在此处播放'; break;
                }
                document.getElementById('video-container').innerHTML = 
                    `<div style="text-align: center; padding: 20px; color: #dc3545;">${errorMessage}</div>`;
            }
        }
    });
}

// 关闭视频播放模态框
function closeVideoModal() {
    const modal = document.getElementById('video-modal');
    modal.style.display = 'none';
    
    // 停止视频播放并销毁播放器
    if (youtubePlayer) {
        youtubePlayer.stopVideo();
        youtubePlayer.destroy();
        youtubePlayer = null;
    }
}

// 将秒数格式化为时分秒
function formatSecondsToTime(seconds) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = Math.floor(seconds % 60);
    
    if (minutes < 60) {
        return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
    } else {
        const hours = Math.floor(minutes / 60);
        const remainingMinutes = minutes % 60;
        return `${hours}:${remainingMinutes.toString().padStart(2, '0')}:${remainingSeconds.toString().padStart(2, '0')}`;
    }
}

// 解析YouTube URL获取视频ID
function getYouTubeVideoId(url) {
    let videoId = '';
    
    // 处理标准YouTube URL
    if (url.includes('youtube.com/watch?v=')) {
        videoId = url.split('v=')[1].split('&')[0];
    }
    // 处理短链接
    else if (url.includes('youtu.be/')) {
        videoId = url.split('youtu.be/')[1].split('?')[0];
    }
    
    return videoId;
}
    