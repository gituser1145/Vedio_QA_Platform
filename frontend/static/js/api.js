// API基础URL
const API_BASE_URL = 'http://localhost:8000/api/v1';

// 视频相关API
const VideoAPI = {
    // 添加视频到库中
    addVideo: async (videoData) => {
        try {
            const response = await fetch(`${API_BASE_URL}/videos`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(videoData),
            });
            
            if (!response.ok) {
                throw new Error('添加视频失败');
            }
            
            return await response.json();
        } catch (error) {
            console.error('添加视频时出错:', error);
            throw error;
        }
    },
    
    // 获取视频列表
    getVideos: async (filters = {}) => {
        try {
            // 构建查询参数
            const params = new URLSearchParams();
            if (filters.search) params.append('search', filters.search);
            if (filters.category) params.append('category', filters.category);
            
            const queryString = params.toString() ? `?${params.toString()}` : '';
            const response = await fetch(`${API_BASE_URL}/videos${queryString}`);
            
            if (!response.ok) {
                throw new Error('获取视频列表失败');
            }
            
            return await response.json();
        } catch (error) {
            console.error('获取视频列表时出错:', error);
            throw error;
        }
    },
    
    // 获取视频统计信息
    getVideoStats: async () => {
        try {
            const response = await fetch(`${API_BASE_URL}/videos/stats`);
            
            if (!response.ok) {
                throw new Error('获取视频统计失败');
            }
            
            return await response.json();
        } catch (error) {
            console.error('获取视频统计时出错:', error);
            throw error;
        }
    }
};

// 问答相关API
const QAApi = {
    askQuestion: async (data) => { // 接收包含question和context的对象
        try {
            const response = await fetch(`${API_BASE_URL}/qa/ask`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(data), // 发送完整数据（含上下文）
            });
            
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.message || '获取回答失败');
            }
            
            return await response.json();
        } catch (error) {
            console.error('提问时出错:', error);
            throw error;
        }
    },
    
    // 获取问答统计
    getQAStats: async () => {
        try {
            const response = await fetch(`${API_BASE_URL}/qa/stats`);
            
            if (!response.ok) {
                throw new Error('获取问答统计失败');
            }
            
            return await response.json();
        } catch (error) {
            console.error('获取问答统计时出错:', error);
            throw error;
        }
    }
};
    