from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.core.config import settings
from src.core.events import setup_event_handlers
from src.auth.router import router as auth_router
from src.users.router import router as users_router
from src.posts.router import router as posts_router
from src.blog.router import router as blog_router
from src.search.router import router as search_router
from src.ai.router import router as ai_router
from src.rag.router import router as rag_router
from src.agent.router import router as agent_router
from src.kafka.router import router as kafka_router
from src.scheduler.router import router as scheduler_router

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    description="A comprehensive FastAPI application with blog management, Elasticsearch-powered search, AI-powered categorization, and RAG-based chat capabilities",
)

# Setup event handlers (startup/shutdown)
setup_event_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(users_router, prefix="/api/v1/users", tags=["users"])
app.include_router(posts_router, prefix="/api/v1/posts", tags=["posts"])
app.include_router(blog_router, prefix="/api/v1/blog", tags=["blog"])
app.include_router(search_router, prefix="/api/v1/search", tags=["search"])
app.include_router(ai_router, prefix="/api/v1/ai", tags=["ai"])
app.include_router(rag_router, prefix="/api/v1/rag", tags=["rag"])
app.include_router(agent_router, prefix="/api/v1/agent", tags=["agent"])
app.include_router(kafka_router, prefix="/api/v1/kafka", tags=["kafka"])
app.include_router(scheduler_router, prefix="/api/v1/scheduler", tags=["scheduler"])


@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.app_name}"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}