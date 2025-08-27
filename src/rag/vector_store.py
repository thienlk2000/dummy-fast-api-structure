import logging
import os
from typing import List, Dict, Any, Optional, Tuple
import json
import asyncio
from pathlib import Path
import chromadb
from chromadb.config import Settings as ChromaSettings
import uuid

from src.core.config import settings
from src.rag.embedding_service import embedding_service

logger = logging.getLogger(__name__)


class VectorStore:
    """Abstract base class for vector stores"""
    
    async def initialize(self):
        """Initialize the vector store"""
        raise NotImplementedError
    
    async def add_documents(self, chunks: List[Dict[str, Any]]) -> bool:
        """Add document chunks to the vector store"""
        raise NotImplementedError
    
    async def search(self, query_embedding: List[float], k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        raise NotImplementedError
    
    async def delete_documents(self, filter_criteria: Dict[str, Any]) -> bool:
        """Delete documents based on filter criteria"""
        raise NotImplementedError
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        raise NotImplementedError


class ChromaVectorStore(VectorStore):
    """ChromaDB vector store implementation"""
    
    def __init__(self):
        self.client: Optional[chromadb.Client] = None
        self.collection: Optional[chromadb.Collection] = None
        self.collection_name = f"{settings.app_name.lower().replace(' ', '_')}_blog_posts"
        self.initialized = False
    
    async def initialize(self):
        """Initialize ChromaDB"""
        try:
            # Create data directory if it doesn't exist
            db_path = Path(settings.chroma_db_path)
            db_path.mkdir(parents=True, exist_ok=True)
            
            # Initialize ChromaDB client
            chroma_settings = ChromaSettings(
                chroma_db_impl="duckdb+parquet",
                persist_directory=str(db_path)
            )
            
            self.client = chromadb.Client(chroma_settings)
            
            # Create or get collection
            try:
                self.collection = self.client.get_collection(name=self.collection_name)
                logger.info(f"Retrieved existing ChromaDB collection: {self.collection_name}")
            except Exception:
                # Collection doesn't exist, create it
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "Blog posts embeddings for RAG"}
                )
                logger.info(f"Created new ChromaDB collection: {self.collection_name}")
            
            self.initialized = True
            logger.info("ChromaDB vector store initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if the vector store is initialized"""
        return self.initialized and self.client is not None and self.collection is not None
    
    async def add_documents(self, chunks: List[Dict[str, Any]]) -> bool:
        """Add document chunks to ChromaDB"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            if not chunks:
                return True
            
            # Prepare data for ChromaDB
            ids = []
            embeddings = []
            documents = []
            metadatas = []
            
            for chunk in chunks:
                # Generate unique ID for each chunk
                chunk_id = str(uuid.uuid4())
                ids.append(chunk_id)
                
                # Extract embedding
                embeddings.append(chunk["embedding"])
                
                # Extract text content
                documents.append(chunk["text"])
                
                # Prepare metadata (ChromaDB requires all values to be strings, ints, floats, or bools)
                metadata = chunk.get("metadata", {})
                clean_metadata = {}
                
                for key, value in metadata.items():
                    if value is not None:
                        if isinstance(value, (str, int, float, bool)):
                            clean_metadata[key] = value
                        elif isinstance(value, list):
                            clean_metadata[key] = json.dumps(value)  # Convert lists to JSON strings
                        else:
                            clean_metadata[key] = str(value)
                
                metadatas.append(clean_metadata)
            
            # Add to ChromaDB collection
            self.collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            
            logger.info(f"Added {len(chunks)} document chunks to ChromaDB")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add documents to ChromaDB: {e}")
            return False
    
    async def search(self, query_embedding: List[float], k: int = 5, filter_criteria: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Search for similar documents in ChromaDB"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Prepare where clause for filtering
            where_clause = None
            if filter_criteria:
                where_clause = {}
                for key, value in filter_criteria.items():
                    if value is not None:
                        where_clause[key] = value
            
            # Query ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=where_clause
            )
            
            # Format results
            formatted_results = []
            
            if results["documents"] and len(results["documents"]) > 0:
                documents = results["documents"][0]
                metadatas = results["metadatas"][0]
                distances = results["distances"][0]
                
                for doc, metadata, distance in zip(documents, metadatas, distances):
                    # Convert distance to similarity score (ChromaDB returns distance, lower is better)
                    similarity = 1.0 - distance if distance <= 1.0 else 1.0 / (1.0 + distance)
                    
                    # Parse JSON fields back to lists
                    parsed_metadata = {}
                    for key, value in metadata.items():
                        if isinstance(value, str) and (key == "tags" or key.endswith("_list")):
                            try:
                                parsed_metadata[key] = json.loads(value)
                            except (json.JSONDecodeError, TypeError):
                                parsed_metadata[key] = value
                        else:
                            parsed_metadata[key] = value
                    
                    formatted_results.append({
                        "text": doc,
                        "metadata": parsed_metadata,
                        "similarity": similarity,
                        "distance": distance
                    })
            
            logger.info(f"Found {len(formatted_results)} similar documents")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Failed to search ChromaDB: {e}")
            return []
    
    async def delete_documents(self, filter_criteria: Dict[str, Any]) -> bool:
        """Delete documents from ChromaDB based on filter criteria"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Build where clause
            where_clause = {}
            for key, value in filter_criteria.items():
                if value is not None:
                    where_clause[key] = value
            
            if not where_clause:
                logger.warning("No filter criteria provided for document deletion")
                return False
            
            # Delete documents
            self.collection.delete(where=where_clause)
            
            logger.info(f"Deleted documents matching criteria: {filter_criteria}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete documents from ChromaDB: {e}")
            return False
    
    async def delete_by_post_id(self, post_id: int) -> bool:
        """Delete all chunks for a specific blog post"""
        return await self.delete_documents({"post_id": post_id})
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get ChromaDB collection statistics"""
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Get collection count
            count = self.collection.count()
            
            # Get a sample of documents to analyze metadata
            sample_size = min(10, count)
            sample_results = self.collection.query(
                query_embeddings=[[0.0] * settings.embedding_dimension],
                n_results=sample_size
            ) if count > 0 else {"metadatas": [[]]}
            
            # Analyze post distribution
            post_ids = set()
            categories = set()
            
            if sample_results["metadatas"]:
                for metadata in sample_results["metadatas"][0]:
                    if "post_id" in metadata:
                        post_ids.add(metadata["post_id"])
                    if "category" in metadata and metadata["category"]:
                        categories.add(metadata["category"])
            
            return {
                "total_chunks": count,
                "collection_name": self.collection_name,
                "estimated_posts": len(post_ids),
                "sample_categories": list(categories),
                "embedding_dimension": settings.embedding_dimension,
                "vector_db_type": "chroma",
                "db_path": settings.chroma_db_path
            }
            
        except Exception as e:
            logger.error(f"Failed to get ChromaDB stats: {e}")
            return {"error": str(e)}
    
    async def reset_collection(self) -> bool:
        """Reset (delete and recreate) the collection"""
        try:
            if self.client and self.collection_name:
                # Delete existing collection
                try:
                    self.client.delete_collection(name=self.collection_name)
                    logger.info(f"Deleted existing collection: {self.collection_name}")
                except Exception as e:
                    logger.warning(f"Could not delete collection: {e}")
                
                # Recreate collection
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "Blog posts embeddings for RAG"}
                )
                logger.info(f"Recreated collection: {self.collection_name}")
                
                return True
        except Exception as e:
            logger.error(f"Failed to reset collection: {e}")
            return False


class VectorStoreManager:
    """Manager class for vector store operations"""
    
    def __init__(self):
        self.vector_store: Optional[VectorStore] = None
    
    async def initialize(self):
        """Initialize the appropriate vector store based on configuration"""
        try:
            if settings.vector_db_type.lower() == "chroma":
                self.vector_store = ChromaVectorStore()
            else:
                raise ValueError(f"Unsupported vector database type: {settings.vector_db_type}")
            
            await self.vector_store.initialize()
            logger.info(f"Vector store manager initialized with {settings.vector_db_type}")
            
        except Exception as e:
            logger.error(f"Failed to initialize vector store manager: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if vector store is initialized"""
        return self.vector_store is not None and hasattr(self.vector_store, 'is_initialized') and self.vector_store.is_initialized()
    
    async def add_blog_post(self, blog_post: Dict[str, Any]) -> bool:
        """
        Process and add a blog post to the vector store
        
        This will:
        1. Generate embeddings for the blog post
        2. Store the chunks with embeddings in the vector store
        """
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Generate embeddings for the blog post
            chunks = await embedding_service.embed_blog_post(blog_post)
            
            if not chunks:
                logger.warning(f"No chunks generated for blog post {blog_post.get('id')}")
                return False
            
            # Add chunks to vector store
            success = await self.vector_store.add_documents(chunks)
            
            if success:
                logger.info(f"Successfully added blog post {blog_post.get('id')} to vector store")
            else:
                logger.error(f"Failed to add blog post {blog_post.get('id')} to vector store")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to add blog post to vector store: {e}")
            return False
    
    async def add_multiple_blog_posts(self, blog_posts: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Add multiple blog posts to the vector store
        
        Returns dict with success/failure counts
        """
        if not self.is_initialized():
            await self.initialize()
        
        result = {"success": 0, "failed": 0}
        
        try:
            # Generate embeddings for all blog posts
            all_chunks = await embedding_service.embed_multiple_blog_posts(blog_posts)
            
            if not all_chunks:
                logger.warning("No chunks generated from blog posts")
                return result
            
            # Add all chunks to vector store
            success = await self.vector_store.add_documents(all_chunks)
            
            if success:
                result["success"] = len(blog_posts)
                logger.info(f"Successfully added {len(blog_posts)} blog posts to vector store")
            else:
                result["failed"] = len(blog_posts)
                logger.error("Failed to add blog posts to vector store")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to add multiple blog posts to vector store: {e}")
            result["failed"] = len(blog_posts)
            return result
    
    async def search_similar_content(
        self, 
        query: str, 
        k: int = 5, 
        filter_criteria: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for content similar to the query
        
        Returns list of similar document chunks with metadata
        """
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Generate embedding for the query
            query_embedding = await embedding_service.embed_text(query)
            
            # Search vector store
            results = await self.vector_store.search(
                query_embedding=query_embedding,
                k=k,
                filter_criteria=filter_criteria
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to search similar content: {e}")
            return []
    
    async def delete_blog_post(self, post_id: int) -> bool:
        """Delete all chunks for a specific blog post"""
        if not self.is_initialized():
            await self.initialize()
        
        if hasattr(self.vector_store, 'delete_by_post_id'):
            return await self.vector_store.delete_by_post_id(post_id)
        else:
            return await self.vector_store.delete_documents({"post_id": post_id})
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        if not self.is_initialized():
            await self.initialize()
        
        return await self.vector_store.get_stats()
    
    async def reset_store(self) -> bool:
        """Reset the entire vector store"""
        if not self.is_initialized():
            await self.initialize()
        
        if hasattr(self.vector_store, 'reset_collection'):
            return await self.vector_store.reset_collection()
        else:
            logger.warning("Reset operation not supported by current vector store")
            return False


# Global vector store manager instance
vector_store_manager = VectorStoreManager()