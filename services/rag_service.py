"""
RAG向量知识库服务
"""
import os
from typing import List, Dict
from sentence_transformers import SentenceTransformer
from faiss import IndexFlatL2
import faiss
import numpy as np
from config import (
    VECTOR_DB_PATH,
    EMBEDDING_MODEL,
    RAG_TOP_K,
    RAG_CHUNK_SIZE,
    RAG_CHUNK_OVERLAP,
    RAG_SEARCH_TYPE
)
from utils.logger import log

class RAGService:
    def __init__(self):
        self.embedding_model = None
        self.index = None
        self.chunks = []
        self._init_rag()
    
    def _init_rag(self):
        """
        初始化RAG服务
        """
        try:
            # 加载嵌入模型
            log.info(f"加载嵌入模型: {EMBEDDING_MODEL}")
            self.embedding_model = SentenceTransformer(EMBEDDING_MODEL)
            
            # 创建或加载向量数据库
            if os.path.exists(VECTOR_DB_PATH):
                self._load_vector_db()
            else:
                self._create_vector_db()
            
            log.info("RAG服务初始化完成")
        except Exception as e:
            log.error(f"RAG服务初始化失败: {str(e)}")
            raise
    
    def _create_vector_db(self):
        """
        创建新的向量数据库
        """
        os.makedirs(VECTOR_DB_PATH, exist_ok=True)
        # 创建空索引
        self.index = IndexFlatL2(self.embedding_model.get_sentence_embedding_dimension())
        self.chunks = []
        self._save_vector_db()
    
    def _load_vector_db(self):
        """
        加载已有的向量数据库
        """
        try:
            # 加载索引
            index_path = os.path.join(VECTOR_DB_PATH, "index.faiss")
            if os.path.exists(index_path):
                self.index = faiss.read_index(index_path)
            else:
                self._create_vector_db()
                return
            
            # 加载chunk数据
            chunks_path = os.path.join(VECTOR_DB_PATH, "chunks.npy")
            if os.path.exists(chunks_path):
                self.chunks = np.load(chunks_path, allow_pickle=True).tolist()
            else:
                self.chunks = []
            
            log.info(f"加载向量数据库: {len(self.chunks)} 个文档块")
        except Exception as e:
            log.error(f"加载向量数据库失败: {str(e)}")
            self._create_vector_db()
    
    def _save_vector_db(self):
        """
        保存向量数据库
        """
        os.makedirs(VECTOR_DB_PATH, exist_ok=True)
        index_path = os.path.join(VECTOR_DB_PATH, "index.faiss")
        chunks_path = os.path.join(VECTOR_DB_PATH, "chunks.npy")
        
        if self.index is not None:
            faiss.write_index(self.index, index_path)
        
        if self.chunks:
            np.save(chunks_path, np.array(self.chunks))
    
    def add_document(self, content: str, metadata: Dict = None):
        """
        添加文档到向量数据库
        """
        if not content.strip():
            return
        
        # 切片文档
        chunks = self._chunk_text(content)
        
        for chunk in chunks:
            # 生成嵌入向量
            embedding = self.embedding_model.encode(chunk)
            
            # 添加到索引
            if self.index is None:
                self.index = IndexFlatL2(len(embedding))
            
            self.index.add(np.array([embedding]))
            
            # 保存chunk信息
            self.chunks.append({
                "content": chunk,
                "metadata": metadata or {}
            })
        
        # 保存到磁盘
        self._save_vector_db()
        
        log.info(f"添加文档完成，生成 {len(chunks)} 个文档块")
    
    def _chunk_text(self, text: str) -> List[str]:
        """
        将文本切分为小块
        """
        chunks = []
        text = text.strip()
        words = text.split()
        
        for i in range(0, len(words), RAG_CHUNK_SIZE - RAG_CHUNK_OVERLAP):
            chunk = " ".join(words[i:i + RAG_CHUNK_SIZE])
            if chunk:
                chunks.append(chunk)
        
        return chunks
    
    def search(self, query: str, top_k: int = None) -> List[Dict]:
        """
        搜索相关文档
        """
        if not query.strip():
            return []
        
        if self.index is None or self.index.ntotal == 0:
            return []
        
        k = top_k or RAG_TOP_K
        
        try:
            # 生成查询嵌入
            query_embedding = self.embedding_model.encode(query)
            
            # 搜索
            distances, indices = self.index.search(np.array([query_embedding]), k)
            
            # 整理结果
            results = []
            for i, idx in enumerate(indices[0]):
                if idx >= 0 and idx < len(self.chunks):
                    results.append({
                        "content": self.chunks[idx]["content"],
                        "metadata": self.chunks[idx]["metadata"],
                        "score": float(distances[0][i])
                    })
            
            log.debug(f"RAG搜索完成，查询: {query[:50]}...，找到 {len(results)} 条结果")
            return results
        
        except Exception as e:
            log.error(f"RAG搜索失败: {str(e)}")
            return []
    
    def build_prompt_context(self, query: str) -> str:
        """
        构建包含RAG检索结果的prompt上下文
        """
        results = self.search(query)
        
        if not results:
            return ""
        
        context = "参考规则:\n"
        for i, result in enumerate(results, 1):
            context += f"{i}. {result['content']}\n"
        
        return context
    
    def get_stats(self) -> Dict:
        """
        获取RAG服务统计信息
        """
        return {
            "document_count": len(self.chunks),
            "vector_count": self.index.ntotal if self.index else 0,
            "embedding_model": EMBEDDING_MODEL,
            "top_k": RAG_TOP_K
        }

# 创建全局RAG服务实例
rag_service = RAGService()