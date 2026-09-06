"""云端重排序服务：调用 rerank API（SiliconFlow / Jina / Cohere 兼容协议）。

接口约定：POST {RERANKER_API_BASE_URL}/rerank，payload {"model", "query", "documents"}，
响应 {"results": [{"index": int, "relevance_score": float}, ...]}。
API 未配置或调用失败时返回 success=False，由调用方按原顺序 + similarity 0 降级。
"""
import httpx
from app.core.logger_handler import logger
from app.core.settings import settings
class RerankerService:
    """文档重排序服务（云端rerank API）"""
    def __init__(self, http_client_factory=None):
        self.api_base_url = (settings.RERANKER_API_BASE_URL or "").rstrip("/")
        self.api_key = settings.RERANKER_API_KEY
        self.model = settings.RERANKER_MODEL
        self.http_client_factory = http_client_factory or httpx.AsyncClient


    async def _rerank(self,query:str, documents:list) -> list[float]:
        """调用 rerank API，返回文档相关度分数"""
        async with self.http_client_factory(timeout=10.0) as client:
            resp = await client.post(
                f"{self.api_base_url}/rerank",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"query": query, "documents": documents},
            )
            resp.raise_for_status()
            data = resp.json()
        results = sorted(data.get("results",[]), key=lambda x: x.get("index",0)) # 按索引排序
        return [x.get("relevance_score",0.0) for x in results]

    async def reorder_documents(self,query:str, documents:list,thinking_callback=None) -> dict:
        """
        对文档进行重排序
        :param query: 查询语句
        :param documents: 文档列表
        :param thinking_callback: 思考过程回调函数
        :return: 包含重排序结果的字典，格式为：
                 {"success": bool, "documents": List[Dict], "error": str}
        """
        try:
            if not documents:
                return {"success": False, "documents": [], "error": ""}
            if thinking_callback:
                await thinking_callback({"type":"thinking","stage":"rerank","content":"开始重排序文档..."})

            scores = await self._rerank(query, documents)
            #构建结构列表
            sorted_documents = []
            for doc,score in zip(documents,scores):
                sorted_documents.append({"document":doc,"similarity":score})
                logger.info(f"文档 {doc} 相似度 {score:.4f}")

            if thinking_callback:
                score_details = []
                for i, (doc, score) in enumerate(zip(documents, scores), 1):
                    score_details.append(
                        {"index": i, "score": round(score, 4), "preview": doc[:100] + "..." if len(doc) > 100 else doc})
                await thinking_callback(
                    {"type": "thinking", "stage": "reorder",
                     "content": f"已计算完成 {len(documents)} 个文档的相关性分数，按分数降序排序",
                     "details": {"scores": score_details}}
                )
            sorted_docs = sorted(sorted_documents, key=lambda x: x["similarity"], reverse=True)
            logger.info(f"重排序后的文档列表：{sorted_docs}")
        except Exception as e:
            error = str(e)
            logger.error(f"重排序文档时出错：{error}")
            return {"success": False, "documents": [], "error": error}
    @staticmethod
    async def format_reorder_result(sorted_docs:list)->dict:
        """
        格式化重排序结果
        :param sorted_docs: 重排序后的文档列表
        :return: 格式化后的重排序结果字典
        """
        formatted_results = "重排序后的文档列表：\n\n"
        for i, doc in enumerate(sorted_docs):
            formatted_results+=f"{i+1}. 相似度：{doc['similarity']:.4f}\n"
            formatted_results+=f" 内容：{doc['document']}\n\n"
        return formatted_results

reorder_service = RerankerService()
