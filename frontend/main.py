import streamlit as st
import requests
import json
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import plotly.express as px

from config import Settings
from api_client import FastAPIClient
from pages import (
    blog_management,
    search_interface,
    ai_tools,
    analytics_dashboard,
    settings_page
)

# Configure Streamlit page
st.set_page_config(
    page_title="FastAPI Blog Management",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize settings and API client
settings = Settings()
api_client = FastAPIClient(base_url=settings.fastapi_base_url)


def main():
    """Main Streamlit application"""
    
    # Sidebar navigation
    st.sidebar.title("📝 Blog Management")
    st.sidebar.markdown("---")
    
    # Navigation menu
    pages = {
        "🏠 Home": "home",
        "📝 Blog Management": "blog",
        "🔍 Search": "search", 
        "🤖 AI Tools": "ai",
        "📊 Analytics": "analytics",
        "⚙️ Settings": "settings"
    }
    
    selected_page = st.sidebar.selectbox(
        "Navigate to:",
        list(pages.keys())
    )
    
    page_key = pages[selected_page]
    
    # API Health Check
    with st.sidebar:
        st.markdown("---")
        st.subheader("System Status")
        
        # Check FastAPI health
        try:
            health = api_client.get("/health")
            if health and health.get("status") == "healthy":
                st.success("✅ FastAPI Connected")
            else:
                st.error("❌ FastAPI Disconnected")
        except Exception as e:
            st.error(f"❌ FastAPI Error: {str(e)[:50]}...")
        
        # Check AI service health
        try:
            ai_health = api_client.get("/ai/health")
            if ai_health and ai_health.get("status") == "healthy":
                st.success("✅ AI Service Active")
            else:
                st.warning("⚠️ AI Service Issues")
        except Exception:
            st.error("❌ AI Service Down")
        
        # Check search service
        try:
            search_health = api_client.get("/search/health")
            if search_health and search_health.get("status") == "healthy":
                st.success("✅ Search Active")
            else:
                st.warning("⚠️ Search Issues")
        except Exception:
            st.error("❌ Search Down")
    
    # Main content area
    if page_key == "home":
        show_home_page()
    elif page_key == "blog":
        blog_management.show_blog_management_page(api_client)
    elif page_key == "search":
        search_interface.show_search_page(api_client)
    elif page_key == "ai":
        ai_tools.show_ai_tools_page(api_client)
    elif page_key == "analytics":
        analytics_dashboard.show_analytics_page(api_client)
    elif page_key == "settings":
        settings_page.show_settings_page(api_client, settings)


def show_home_page():
    """Show the home/dashboard page"""
    st.title("🏠 Blog Management Dashboard")
    st.markdown("Welcome to your FastAPI Blog Management System!")
    
    # Quick stats
    col1, col2, col3, col4 = st.columns(4)
    
    try:
        # Get blog stats
        stats_response = api_client.get("/blog/stats")
        stats = stats_response if stats_response else {}
        
        with col1:
            st.metric(
                "Total Posts",
                stats.get("total_posts", "N/A"),
                delta=stats.get("posts_this_month", 0)
            )
        
        with col2:
            st.metric(
                "Published Posts", 
                stats.get("published_posts", "N/A")
            )
        
        with col3:
            st.metric(
                "Categories",
                stats.get("total_categories", "N/A")
            )
        
        with col4:
            st.metric(
                "Tags",
                stats.get("total_tags", "N/A")
            )
    
    except Exception as e:
        st.error(f"Failed to load blog statistics: {str(e)}")
    
    st.markdown("---")
    
    # Recent posts
    st.subheader("📄 Recent Posts")
    try:
        recent_posts = api_client.get("/blog/posts", params={"limit": 5, "skip": 0})
        
        if recent_posts and recent_posts.get("items"):
            posts_data = []
            for post in recent_posts["items"]:
                posts_data.append({
                    "Title": post.get("title", ""),
                    "Category": post.get("category", {}).get("name", "Uncategorized") if post.get("category") else "Uncategorized",
                    "Status": "Published" if post.get("is_published") else "Draft",
                    "Created": post.get("created_at", "").split("T")[0] if post.get("created_at") else "",
                    "ID": post.get("id")
                })
            
            df = pd.DataFrame(posts_data)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No blog posts found. Create your first post in the Blog Management section!")
    
    except Exception as e:
        st.error(f"Failed to load recent posts: {str(e)}")
    
    # Quick actions
    st.markdown("---")
    st.subheader("🚀 Quick Actions")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("📝 Create New Post", use_container_width=True):
            st.switch_page("pages/blog_management.py")
    
    with col2:
        if st.button("🔍 Search Content", use_container_width=True):
            st.switch_page("pages/search_interface.py")
    
    with col3:
        if st.button("🤖 AI Categorization", use_container_width=True):
            st.switch_page("pages/ai_tools.py")


if __name__ == "__main__":
    main()