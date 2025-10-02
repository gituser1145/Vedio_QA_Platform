from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain.schema import HumanMessage, AIMessage
from langchain.prompts import PromptTemplate
from backend.services.knowledge_service import KnowledgeService
from backend.config import USE_DEEPSEEK, DEEPSEEK_API_KEY, DEEPSEEK_API_BASE
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class QAService:
    def __init__(self):
        self.knowledge_service = KnowledgeService()  # 用于访问数据库
        self.qa_chain = self._init_qa_chain()
        logger.info("QAService 初始化完成")

    def _init_qa_chain(self):
        """初始化QA链，确保连接到数据库检索器"""
        # 1. 从数据库获取检索器（关键：确保连接到你的向量库）
        retriever = self.knowledge_service.vector_db.as_retriever(search_kwargs={"k": 3})
        
        # 2. 初始化LLM（DeepSeek）
        if USE_DEEPSEEK and DEEPSEEK_API_KEY and DEEPSEEK_API_BASE:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model_name="deepseek-chat",
                openai_api_key=DEEPSEEK_API_KEY,
                openai_api_base=DEEPSEEK_API_BASE,
                temperature=0.7
            )
            logger.info("使用DeepSeek LLM")
        else:
            raise Exception("请配置正确的DeepSeek API参数")

        # 3. 对话记忆
        memory = ConversationBufferMemory(
            memory_key="chat_history",
            return_messages=True,
            output_key="answer"
        )

        # 4. 提示模板
        prompt_template = """
        基于视频库内容回答问题，参考历史对话：
        历史对话：{chat_history}
        当前问题：{question}
        视频内容：{context}
        回答：
        """
        qa_prompt = PromptTemplate(
            input_variables=["chat_history", "question", "context"],
            template=prompt_template
        )

        # 5. 创建QA链
        return ConversationalRetrievalChain.from_llm(
            llm=llm,
            retriever=retriever,
            memory=memory,
            return_source_documents=True,
            combine_docs_chain_kwargs={"prompt": qa_prompt}
        )

    def answer_question(self, question, context=None):
        """实际执行查询，返回真实结果"""
        try:
            logger.info(f"处理问题: {question}")

            # 1. 处理历史对话
            chat_history = []
            if context and isinstance(context, list):
                for msg in context:
                    if msg.get("sender") == "user":
                        chat_history.append(HumanMessage(content=msg["content"]))
                    elif msg.get("sender") == "ai":
                        chat_history.append(AIMessage(content=msg["content"]))

            # 2. 调用QA链查询数据库（核心步骤）
            result = self.qa_chain({
                "question": question,
                "chat_history": chat_history
            })

            # 3. 提取相关视频（从数据库查询结果中）
            related_videos = []
            video_info_map = {}  # 新增：存储“时间戳→视频ID”的映射，用于生成回答标记
            for doc in result.get("source_documents", []):
                metadata = doc.metadata
                video_id = metadata["video_id"]
                timestamp_sec = int(metadata["start_time"])  # 时间戳（秒）
                timestamp_display = self.format_seconds_to_time(timestamp_sec)  # 格式化：1分30秒
                
                # 构建映射：key=格式化时间（如“1分30秒”），value=视频ID+秒数
                video_info_map[timestamp_display] = {
                    "video_id": video_id,
                    "timestamp_sec": timestamp_sec
                }
                
                related_videos.append({
                    "video_id": video_id,
                    "title": metadata["title"],
                    "timestamp_seconds": timestamp_sec,
                    "thumbnail": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
                })

            # 4. 优化回答文本：插入“时间+视频ID”的隐藏标记
            raw_answer = result["answer"].strip()
            # 遍历映射，将回答中的“1分30秒”替换为“1分30秒{{video_id:xxx,timestamp:90}}”
            formatted_answer = raw_answer
            for timestamp_display, video_info in video_info_map.items():
                if timestamp_display in formatted_answer:
                    # 隐藏标记：用特殊符号包裹，前端解析后会移除标记，保留链接
                    # 修复：使用video_info中的video_id，避免变量作用域问题
                    marker = f"{{video_id:{video_info['video_id']},timestamp:{video_info['timestamp_sec']}}}"
                    formatted_answer = formatted_answer.replace(timestamp_display, f"{timestamp_display}{marker}")
            logger.info(f"后端生成的formatted_answer: {formatted_answer}")
            # 5. 返回结果：包含带隐藏标记的回答 + 原有related_videos
            return {
                "answer": formatted_answer,  # 带隐藏标记的回答（如“副歌在1分30秒{{video_id:xxx,timestamp:90}}开始”）
                "related_videos": related_videos
            }

        except Exception as e:
            logger.error(f"处理失败: {str(e)}", exc_info=True)
            return {
                "answer": f"查询出错: {str(e)}",
                "related_videos": []
            }

    # 新增辅助函数：将秒数转为“X分X秒”格式（如90秒→“1分30秒”）
    def format_seconds_to_time(self, seconds):
        minutes, secs = divmod(int(seconds), 60)
        if minutes > 0:
            return f"{minutes}分{secs}秒"
        return f"{secs}秒"
