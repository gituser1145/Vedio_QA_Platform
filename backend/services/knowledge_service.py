import json
import logging
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document
from backend.config import VECTOR_DB_PATH, EMBEDDING_MODEL_NAME
from backend.models.video import Video

# 配置日志，便于追踪字幕解析问题
logger = logging.getLogger(__name__)

class KnowledgeService:
    def __init__(self):
        # 初始化嵌入模型（确保与入库/检索时一致）
        self.embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
        logger.info(f"使用嵌入模型: {EMBEDDING_MODEL_NAME}")
        
        # 初始化向量库（连接到video_transcripts集合）
        self.vector_db = Chroma(
            persist_directory=VECTOR_DB_PATH,
            embedding_function=self.embeddings,
            collection_name="video_transcripts"
        )
        logger.info(f"向量库初始化完成，路径: {VECTOR_DB_PATH}，集合: video_transcripts")
        
        # 初始化文本分割器（优化中文分割）
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=300,
            chunk_overlap=50,
            separators=["。", "！", "？", ".", "!", "?", "\n", "，", ","]  # 增加中文逗号分割
        )
    
    def add_video_to_knowledge(self, video: Video):
        """将视频字幕添加到知识库，添加详细日志追踪解析过程"""
        # 前置检查：视频未分析或字幕为空
        if not video.analyzed:
            error_msg = f"视频未分析（ID: {video.id}, video_id: {video.video_id}）"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        if not video.transcript:
            error_msg = f"视频字幕为空（ID: {video.id}, video_id: {video.video_id}）"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        try:
            # 解析字幕：从字符串转为列表（关键步骤，容易出错）
            logger.info(f"开始解析字幕（video_id: {video.video_id}，原始字幕长度: {len(video.transcript)}）")
            try:
                transcript = json.loads(video.transcript)
                # 验证字幕格式是否正确（是否为列表，是否包含必要字段）
                if not isinstance(transcript, list):
                    raise ValueError("字幕解析结果不是列表")
                if len(transcript) == 0:
                    raise ValueError("字幕列表为空")
                # 检查第一个片段是否包含必要字段
                first_segment = transcript[0]
                required_fields = ["text", "start", "duration"]
                if not all(field in first_segment for field in required_fields):
                    raise ValueError(f"字幕片段缺少必要字段，需要: {required_fields}")
                logger.info(f"字幕解析成功，共{len(transcript)}个片段（video_id: {video.video_id}）")
            except json.JSONDecodeError as e:
                # JSON格式错误（常见：字幕存储时未正确序列化）
                error_msg = f"字幕JSON解析失败（video_id: {video.video_id}）：{str(e)}，原始字幕: {video.transcript[:100]}..."
                logger.error(error_msg)
                raise Exception(error_msg)
            except ValueError as e:
                # 字幕格式不符合预期
                error_msg = f"字幕格式错误（video_id: {video.video_id}）：{str(e)}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            # 构建文档列表（包含时间戳元数据）
            documents = []
            for idx, segment in enumerate(transcript):
                content = segment["text"].strip()
                if not content:
                    logger.warning(f"跳过空字幕片段（video_id: {video.video_id}, 片段索引: {idx}）")
                    continue
                
                # 组装元数据（后续生成链接需要的信息）
                metadata = {
                    "video_id": video.video_id,
                    "title": video.title,
                    "start_time": segment["start"],  # 时间戳（秒）
                    "duration": segment["duration"],
                    "video_url": video.url,
                    "segment_index": idx  # 片段索引，便于调试
                }
                documents.append(Document(page_content=content, metadata=metadata))
                logger.debug(f"构建文档成功（video_id: {video.video_id}, 片段索引: {idx}, 内容: {content[:30]}...）")
            
            if not documents:
                error_msg = f"所有字幕片段均为空（video_id: {video.video_id}）"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            # 分割长文本（避免单段文本过长影响检索精度）
            split_docs = self.text_splitter.split_documents(documents)
            logger.info(f"文本分割完成，原始{len(documents)}个片段 → 分割后{len(split_docs)}个文档（video_id: {video.video_id}）")
            
            # 添加到向量库并持久化
            self.vector_db.add_documents(split_docs)
            self.vector_db.persist()
            logger.info(f"成功添加到向量库（video_id: {video.video_id}，文档数: {len(split_docs)}）")
            
            return len(split_docs)
            
        except Exception as e:
            logger.error(f"添加视频到知识库失败（video_id: {video.video_id}）：{str(e)}", exc_info=True)
            raise
    