import logging
from typing import List, Optional, Dict, Any
import asyncio
from sentence_transformers import SentenceTransformer
import numpy as np
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

from src.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating embeddings from text"""
    
    def __init__(self):
        self.model: Optional[SentenceTransformer] = None
        self.text_splitter: Optional[RecursiveCharacterTextSplitter] = None
        self._model_loaded = False
    
    async def initialize(self):
        """Initialize the embedding model"""
        try:
            logger.info(f"Loading embedding model: {settings.embedding_model}")
            
            # Load the sentence transformer model
            self.model = SentenceTransformer(settings.embedding_model)
            
            # Initialize text splitter
            self.text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", ". ", " ", ""]
            )
            
            self._model_loaded = True
            logger.info("Embedding model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize embedding model: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if the service is initialized"""
        return self._model_loaded and self.model is not None
    
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Run embedding generation in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None, 
                self.model.encode, 
                text
            )
            
            return embedding.tolist()
            
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise
    
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Run batch embedding generation in thread pool
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None,
                self.model.encode,
                texts
            )
            
            return embeddings.tolist()
            
        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            raise
    
    def chunk_text(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> List[Document]:
        """Split text into chunks with metadata"""
        if not self.text_splitter:
            self.text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", ". ", " ", ""]
            )
        
        try:
            # Create a document from the text
            doc = Document(page_content=text, metadata=metadata or {})
            
            # Split the document into chunks
            chunks = self.text_splitter.split_documents([doc])
            
            # Add chunk index to metadata
            for i, chunk in enumerate(chunks):
                chunk.metadata["chunk_index"] = i
                chunk.metadata["total_chunks"] = len(chunks)
            
            return chunks
            
        except Exception as e:
            logger.error(f"Failed to chunk text: {e}")
            raise
    
    async def embed_blog_post(self, blog_post: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Embed a blog post by chunking and generating embeddings
        
        Returns list of chunks with embeddings and metadata
        """
        try:
            # Prepare text content
            title = blog_post.get("title", "")
            content = blog_post.get("content", "")
            excerpt = blog_post.get("excerpt", "")
            
            # Combine title and content for embedding
            full_text = f"{title}\n\n{excerpt}\n\n{content}" if excerpt else f"{title}\n\n{content}"
            
            # Prepare metadata
            metadata = {
                "post_id": blog_post.get("id"),
                "title": title,
                "category": blog_post.get("category", {}).get("name") if blog_post.get("category") else None,
                "tags": [tag["name"] for tag in blog_post.get("tags", [])],
                "created_at": blog_post.get("created_at"),
                "updated_at": blog_post.get("updated_at"),
                "is_published": blog_post.get("is_published", False),
                "slug": blog_post.get("slug"),
                "view_count": blog_post.get("view_count", 0)
            }
            
            # Chunk the text
            chunks = self.chunk_text(full_text, metadata)
            
            # Generate embeddings for all chunks
            chunk_texts = [chunk.page_content for chunk in chunks]
            embeddings = await self.embed_texts(chunk_texts)
            
            # Combine chunks with embeddings
            embedded_chunks = []
            for chunk, embedding in zip(chunks, embeddings):
                embedded_chunks.append({
                    "text": chunk.page_content,
                    "embedding": embedding,
                    "metadata": chunk.metadata
                })
            
            logger.info(f"Generated {len(embedded_chunks)} chunks for blog post: {title}")
            return embedded_chunks
            
        except Exception as e:
            logger.error(f"Failed to embed blog post: {e}")
            raise
    
    async def embed_multiple_blog_posts(self, blog_posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Embed multiple blog posts
        
        Returns flattened list of all chunks with embeddings
        """
        try:
            all_chunks = []
            
            for blog_post in blog_posts:
                try:
                    chunks = await self.embed_blog_post(blog_post)
                    all_chunks.extend(chunks)
                except Exception as e:
                    logger.error(f"Failed to embed blog post {blog_post.get('id')}: {e}")
                    continue
            
            logger.info(f"Generated {len(all_chunks)} total chunks from {len(blog_posts)} blog posts")
            return all_chunks
            
        except Exception as e:
            logger.error(f"Failed to embed multiple blog posts: {e}")
            raise
    
    def cosine_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Calculate cosine similarity between two embeddings"""
        try:
            vec1 = np.array(embedding1)
            vec2 = np.array(embedding2)
            
            # Calculate cosine similarity
            dot_product = np.dot(vec1, vec2)
            norm1 = np.linalg.norm(vec1)
            norm2 = np.linalg.norm(vec2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            similarity = dot_product / (norm1 * norm2)
            return float(similarity)
            
        except Exception as e:
            logger.error(f"Failed to calculate cosine similarity: {e}")
            return 0.0
    
    async def find_similar_chunks(
        self, 
        query_embedding: List[float], 
        stored_chunks: List[Dict[str, Any]], 
        k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find most similar chunks to query embedding
        
        Returns top-k most similar chunks with similarity scores
        """
        try:
            similarities = []
            
            for chunk in stored_chunks:
                chunk_embedding = chunk.get("embedding", [])
                if not chunk_embedding:
                    continue
                
                similarity = self.cosine_similarity(query_embedding, chunk_embedding)
                similarities.append({
                    "chunk": chunk,
                    "similarity": similarity
                })
            
            # Sort by similarity (highest first)
            similarities.sort(key=lambda x: x["similarity"], reverse=True)
            
            # Return top-k results
            return similarities[:k]
            
        except Exception as e:
            logger.error(f"Failed to find similar chunks: {e}")
            return []
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current embedding model"""
        return {
            "model_name": settings.embedding_model,
            "embedding_dimension": settings.embedding_dimension,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "is_loaded": self._model_loaded
        }


# Global embedding service instance
embedding_service = EmbeddingService()