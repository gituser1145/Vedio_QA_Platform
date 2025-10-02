// 全局变量
let videoLibrary = [];
let questionCount = 0;
let chatHistory = [];
// DOM加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    // 初始化事件监听
    initEventListeners();
    
    // 加载视频库
    loadVideos();
    
    // 加载统计数据
    loadStats();
    loadChatHistory();
});

//加载本地存储的对话历史
function loadChatHistory() {
    const savedHistory = localStorage.getItem('chatHistory');
    if (savedHistory) {
        chatHistory = JSON.parse(savedHistory);
        // 渲染历史消息
        chatHistory.forEach(msg => {
            addMessageToChat(msg.content, msg.sender);
        });
    }
}
// 初始化事件监听
function initEventListeners() {
    // 添加视频表单提交
    document.getElementById('add-video-form').addEventListener('submit', handleAddVideo);
    
    // 提问表单提交
    document.getElementById('question-form').addEventListener('submit', handleAskQuestion);
    
    // 视频搜索和分类筛选
    document.getElementById('video-search').addEventListener('input', debounce(handleVideoFilter, 300));
    document.getElementById('category-filter').addEventListener('change', handleVideoFilter);
    
    // 关闭视频模态框
    document.getElementById('close-modal').addEventListener('click', closeVideoModal);
    
    // 点击模态框外部关闭
    document.getElementById('video-modal').addEventListener('click', (e) => {
        if (e.target === document.getElementById('video-modal')) {
            closeVideoModal();
        }
    });
    // 在 main.js 中添加清空历史按钮事件
    document.getElementById('clear-history').addEventListener('click', () => {
        if (confirm('确定清除对话历史吗？')) {
            chatHistory = [];
            localStorage.removeItem('videoQA_chatHistory');
            document.getElementById('chat-history').innerHTML = '';
            // 重新添加欢迎消息
            addMessageToChat('您好！可以继续提问关于视频的问题～', 'ai');
        }
    });
    }

// 处理添加视频
async function handleAddVideo(e) {
    e.preventDefault();
    
    const urlInput = document.getElementById('video-url');
    const categoryInput = document.getElementById('video-category');
    const notesInput = document.getElementById('video-notes');
    
    const url = urlInput.value.trim();
    const category = categoryInput.value;
    const notes = notesInput.value.trim();
    
    // 提取视频ID
    const videoId = getYouTubeVideoId(url);
    
    if (videoId) {
        try {
            // 调用API添加视频
            const newVideo = await VideoAPI.addVideo({
                url: url,
                category: category,
                notes: notes
            });
            
            // 重新加载视频库
            loadVideos();
            
            // 显示成功提示
            const successMsg = document.getElementById('add-success');
            successMsg.style.display = 'block';
            
            // 3秒后隐藏提示
            setTimeout(() => {
                successMsg.style.display = 'none';
            }, 3000);
            
            // 重置表单
            urlInput.value = '';
            notesInput.value = '';
            
            // 滚动到视频库
            document.getElementById('video-library').scrollIntoView({ behavior: 'smooth' });
            
        } catch (error) {
            alert('添加视频失败: ' + error.message);
        }
    } else {
        alert('请输入有效的YouTube视频URL');
    }
}

// 处理提问
// 修改：处理提问函数（添加历史记录存储）
async function handleAskQuestion(e) {
    e.preventDefault();
    
    const questionInput = document.getElementById('question-input');
    const question = questionInput.value.trim();
    
    if (question) {
        // 添加用户问题到聊天历史
        const userMessage = { content: question, sender: 'user', timestamp: new Date().toISOString() };
        chatHistory.push(userMessage);
        addMessageToChat(question, 'user');
        
        // 保存到本地存储
        saveChatHistory();
        
        // 重置输入
        questionInput.value = '';
        
        try {
            // 显示加载状态
            addMessageToChat('<div class="loading"></div>', 'ai', true);
            
            // 增加问题计数并更新UI
            questionCount++;
            document.getElementById('total-questions').textContent = questionCount;
            
            // 调用API获取回答（携带历史上下文）
            const response = await QAApi.askQuestion({
                question,
                context: chatHistory.map(msg => ({
                    sender: msg.sender,
                    content: msg.content
                }))
            });
            
            // 移除加载状态
            const chatContainer = document.getElementById('chat-history');
            chatContainer.removeChild(chatContainer.lastChild);
            
            // 添加AI回答到聊天历史
            const aiMessage = { content: response.answer, sender: 'ai', timestamp: new Date().toISOString() };
            chatHistory.push(aiMessage);
            addMessageToChat(response.answer, 'ai');
            
            // 保存到本地存储
            saveChatHistory();
            
            // 显示相关视频
            renderRelatedVideos(response.related_videos || []);
            
        } catch (error) {
            // 移除加载状态
            const chatContainer = document.getElementById('chat-history');
            chatContainer.removeChild(chatContainer.lastChild);
            
            const errorMsg = '抱歉，处理您的问题时出错了: ' + error.message;
            addMessageToChat(errorMsg, 'ai');
            // 保存错误消息到历史
            chatHistory.push({ content: errorMsg, sender: 'ai', timestamp: new Date().toISOString() });
            saveChatHistory();
        }
    }
}
// 新增：保存对话历史到本地存储
function saveChatHistory() {
    localStorage.setItem('chatHistory', JSON.stringify(chatHistory));
}
// 处理视频筛选
async function handleVideoFilter() {
    const searchTerm = document.getElementById('video-search').value.trim().toLowerCase();
    const category = document.getElementById('category-filter').value;
    
    // 应用筛选
    const filteredVideos = videoLibrary.filter(video => {
        const matchesSearch = video.title.toLowerCase().includes(searchTerm) || 
                             (video.notes && video.notes.toLowerCase().includes(searchTerm));
        const matchesCategory = category === 'all' || video.category === category;
        
        return matchesSearch && matchesCategory;
    });
    
    // 渲染筛选后的视频
    renderVideoList(filteredVideos);
}

// 加载视频库
async function loadVideos() {
    try {
        const videos = await VideoAPI.getVideos();
        videoLibrary = videos;
        renderVideoList(videos);
    } catch (error) {
        console.error('加载视频库失败:', error);
    }
}

// 加载统计数据
async function loadStats() {
    try {
        // 加载视频统计
        const videoStats = await VideoAPI.getVideoStats();
        document.getElementById('total-videos').textContent = videoStats.total || 0;
        document.getElementById('analyzed-videos').textContent = videoStats.analyzed || 0;
        
        // 加载问答统计
        const qaStats = await QAApi.getQAStats();
        questionCount = qaStats.total_questions || 0;
        document.getElementById('total-questions').textContent = questionCount;
        
    } catch (error) {
        console.error('加载统计数据失败:', error);
    }
}

// 渲染视频列表
function renderVideoList(videos) {
    const videoListElement = document.getElementById('video-list');
    
    if (videos.length === 0) {
        videoListElement.innerHTML = `
            <div style="grid-column: 1 / -1; text-align: center; padding: 40px 0; color: #666;">
                <i class="fa fa-film" style="font-size: 40px; margin-bottom: 10px;"></i>
                <div>没有找到视频</div>
                <p>尝试调整筛选条件或添加新视频</p>
                <a href="#add-video" style="color: #3B82F6; text-decoration: none;">添加视频</a>
            </div>
        `;
        return;
    }
    
    videoListElement.innerHTML = '';
    
    videos.forEach(video => {
        const videoCard = document.createElement('div');
        videoCard.className = 'video-card';
        
        // 格式化日期
        const addedDate = new Date(video.added_at);
        const formattedDate = addedDate.toLocaleDateString();
        
        videoCard.innerHTML = `
            <img src="${video.thumbnail}" alt="${video.title}" class="video-thumbnail" 
                 onclick="playVideoAtTimestamp('${video.video_id}', 0, '${escapeHtml(video.title)}', '完整视频播放')">
            <div class="video-info">
                <div style="font-weight: 500; margin-bottom: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"
                     title="${video.title}">${video.title}</div>
                <div style="font-size: 12px; color: #666; margin-bottom: 5px;">
                    <span>${getCategoryName(video.category)}</span> · 
                    <span>${formattedDate}</span>
                </div>
                <div style="font-size: 12px; color: #666; margin-bottom: 10px;">
                    ${video.analyzed ? 
                        `<span style="color: #28a745;"><i class="fa fa-check"></i> 已分析</span>` : 
                        `<span style="color: #ffc107;"><i class="fa fa-spinner"></i> 分析中</span>`
                    }
                </div>
                ${video.notes ? `<div style="font-size: 12px; color: #333; margin-bottom: 10px;">${video.notes}</div>` : ''}
                <button class="btn btn-secondary" style="width: 100%;"
                        onclick="playVideoAtTimestamp('${video.video_id}', 0, '${escapeHtml(video.title)}', '完整视频播放')">
                    <i class="fa fa-play mr-1"></i>播放视频
                </button>
            </div>
        `;
        
        videoListElement.appendChild(videoCard);
    });
}

// 渲染相关视频
// 修改renderRelatedVideos函数，增强时间戳显示
function renderRelatedVideos(videos) {
    const relatedVideosElement = document.getElementById('related-videos');
    
    if (videos.length === 0) {
        relatedVideosElement.innerHTML = `
            <div style="text-align: center; padding: 40px 0; color: #666;">
                没有找到相关视频
            </div>
        `;
        return;
    }
    
    relatedVideosElement.innerHTML = '';
    
    videos.forEach(video => {
        const videoDiv = document.createElement('div');
        videoDiv.className = 'video-card'; // 复用视频卡片样式
        videoDiv.style.marginBottom = '15px';
        videoDiv.style.cursor = 'pointer';
        
        // 计算时间戳在视频中的位置（用于进度条显示）
        const progressPercent = video.duration ? Math.min(100, (video.timestamp_seconds / video.duration) * 100) : 0;
        
        videoDiv.innerHTML = `
            <div style="display: flex;">
                <img src="${video.thumbnail}" alt="${video.title}" 
                     style="width: 120px; height: 80px; object-fit: cover; border-radius: 4px;">
                <div style="padding: 8px; flex: 1;">
                    <div style="font-size: 14px; font-weight: 500; margin-bottom: 8px; 
                                display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
                                overflow: hidden;"
                         title="${video.title}">${video.title}</div>
                    
                    <div style="font-size: 12px; color: #666; margin-bottom: 5px;">
                        <i class="fa fa-clock-o mr-1"></i>
                        开始于: ${formatSecondsToTime(video.timestamp_seconds)}
                        ${video.duration ? ` / 总时长: ${formatSecondsToTime(video.duration)}` : ''}
                    </div>
                    
                    <!-- 时间进度条 -->
                    ${video.duration ? `
                    <div style="height: 4px; background: #eee; border-radius: 2px; overflow: hidden;">
                        <div style="width: ${progressPercent}%; height: 100%; background: #3B82F6;"></div>
                    </div>
                    ` : ''}
                    
                    ${video.description ? `
                    <div style="font-size: 12px; color: #333; margin-top: 5px;
                                display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
                                overflow: hidden;">
                        ${video.description}
                    </div>
                    ` : ''}
                </div>
            </div>
        `;
        
        // 点击播放视频
        videoDiv.addEventListener('click', () => {
            playVideoAtTimestamp(
                video.video_id, 
                video.timestamp_seconds, 
                video.title, 
                video.description || `相关内容从 ${formatSecondsToTime(video.timestamp_seconds)} 开始`
            );
        });
        
        relatedVideosElement.appendChild(videoDiv);
    });
}

// 新增：保存对话历史到本地存储
function saveChatHistory() {
    localStorage.setItem('chatHistory', JSON.stringify(chatHistory));
}

// 修改：添加消息函数支持临时消息（加载状态）
// 修改：添加消息函数，支持解析隐藏标记并生成时间戳链接
function addMessageToChat(content, sender, isTemporary = false) {
    const chatHistoryElement = document.getElementById('chat-history');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    if (isTemporary) messageDiv.dataset.temporary = 'true';

    // 1. 解析回答文本中的隐藏标记（仅当是AI回答时处理）
    let parsedContent = content;
    if (sender === 'ai') {
        // 正则表达式：匹配 {{video_id:xxx,timestamp:90}} 格式的标记
        const markerRegex = /\{\{video_id:([^,]+),timestamp:(\d+)\}\}/g;
        // 替换标记为YouTube跳转链接
        parsedContent = parsedContent.replace(markerRegex, (match, videoId, timestampSec) => {
            // 生成YouTube时间戳跳转链接（t=秒数s）
            const youtubeUrl = `https://www.youtube.com/watch?v=${videoId}&t=${timestampSec}s`;
            // 返回“可点击的时间文本”（蓝色、下划线，点击新窗口打开）
            return `<a href="${youtubeUrl}" target="_blank" style="color: #3B82F6; text-decoration: underline; margin: 0 2px;">${formatSecondsToDisplay(timestampSec)}</a>`;
        });
    }

    // 2. 渲染解析后的内容（支持HTML标签，因为parsedContent可能包含<a>标签）
    messageDiv.innerHTML = `
        <div class="message-bubble">
            ${parsedContent}
        </div>
    `;

    chatHistoryElement.appendChild(messageDiv);
    // 滚动到底部
    chatHistoryElement.scrollTop = chatHistoryElement.scrollHeight;
}

// 新增辅助函数：将秒数转为“X分X秒”格式（如90秒→“1分30秒”，与后端一致）
function formatSecondsToDisplay(seconds) {
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    if (minutes > 0) {
        return `${minutes}分${secs}秒`;
    }
    return `${secs}秒`;
}

// 辅助函数：获取分类名称
function getCategoryName(category) {
    const categories = {
        'technology': '科技',
        'education': '教育',
        'entertainment': '娱乐',
        'science': '科学',
        'other': '其他'
    };
    return categories[category] || category;
}

// 辅助函数：防抖动
function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

// 辅助函数：HTML转义
function escapeHtml(unsafe) {
    if (!unsafe) return '';
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
    