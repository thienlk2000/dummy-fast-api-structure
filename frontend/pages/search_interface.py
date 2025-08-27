import streamlit as st
import pandas as pd
from datetime import datetime, date
from typing import Dict, List, Optional
import plotly.express as px


def show_search_page(api_client):
    """Search interface for blog posts"""
    
    st.title("🔍 Search Blog Posts")
    
    # Search form
    with st.form("search_form", clear_on_submit=False):
        col1, col2 = st.columns([3, 1])
        
        with col1:
            search_query = st.text_input(
                "Search Query",
                value=st.session_state.get("last_search", ""),
                placeholder="Enter keywords to search for...",
                help="Search in title, content, and tags"
            )
        
        with col2:
            st.write("")  # Spacing
            st.write("")  # Spacing
            search_button = st.form_submit_button("🔍 Search", use_container_width=True)
    
    # Advanced filters
    with st.expander("🔧 Advanced Filters"):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Category filter
            categories = api_client.get_categories()
            category_options = ["All"] + [cat["name"] for cat in categories] if categories else ["All"]
            selected_category = st.selectbox("Category", category_options, key="search_category")
            
            # Tags filter
            tags = api_client.get_tags()
            tag_options = [tag["name"] for tag in tags] if tags else []
            selected_tags = st.multiselect("Tags", tag_options, key="search_tags")
        
        with col2:
            # Date range
            date_from = st.date_input("From Date", value=None, key="search_date_from")
            date_to = st.date_input("To Date", value=None, key="search_date_to")
        
        with col3:
            # Results limit
            results_limit = st.selectbox("Results Limit", [10, 20, 50, 100], index=1, key="search_limit")
            
            # Sort options
            sort_by = st.selectbox("Sort By", ["Relevance", "Date (Newest)", "Date (Oldest)", "Title"], key="search_sort")
    
    # Perform search
    if search_button or st.session_state.get("auto_search"):
        if search_query.strip():
            st.session_state.last_search = search_query
            show_search_results(api_client, search_query, selected_category, selected_tags, 
                              date_from, date_to, results_limit, sort_by)
        else:
            st.warning("Please enter a search query")
    
    # Search suggestions
    if search_query and len(search_query) >= 3:
        suggestions = api_client.get_search_suggestions(search_query)
        if suggestions:
            st.subheader("💡 Search Suggestions")
            
            # Display suggestions as clickable buttons
            cols = st.columns(min(len(suggestions), 4))
            for i, suggestion in enumerate(suggestions[:4]):
                with cols[i]:
                    if st.button(f"🔍 {suggestion}", key=f"suggestion_{i}"):
                        st.session_state.last_search = suggestion
                        st.session_state.auto_search = True
                        st.rerun()
    
    # Recent searches (stored in session state)
    if "search_history" not in st.session_state:
        st.session_state.search_history = []
    
    if st.session_state.search_history:
        st.subheader("🕒 Recent Searches")
        
        # Display recent searches as buttons
        cols = st.columns(min(len(st.session_state.search_history), 5))
        for i, recent_search in enumerate(st.session_state.search_history[:5]):
            with cols[i]:
                if st.button(f"🔍 {recent_search}", key=f"recent_{i}"):
                    st.session_state.last_search = recent_search
                    st.session_state.auto_search = True
                    st.rerun()


def show_search_results(api_client, query, category, tags, date_from, date_to, limit, sort_by):
    """Display search results"""
    
    # Add to search history
    if query not in st.session_state.search_history:
        st.session_state.search_history.insert(0, query)
        st.session_state.search_history = st.session_state.search_history[:10]  # Keep only last 10
    
    # Prepare search parameters
    search_params = {
        "query": query,
        "limit": limit
    }
    
    if category and category != "All":
        search_params["category"] = category
    
    if tags:
        search_params["tags"] = tags
    
    if date_from:
        search_params["date_from"] = date_from.isoformat()
    
    if date_to:
        search_params["date_to"] = date_to.isoformat()
    
    # Perform search
    with st.spinner("🔍 Searching..."):
        results = api_client.search_posts(**search_params)
    
    if results and results.get("hits"):
        hits = results["hits"]
        total_hits = results.get("total", len(hits))
        search_time = results.get("took", 0)
        
        # Search results header
        st.success(f"✅ Found {total_hits} results in {search_time}ms")
        
        # Sort results if needed (client-side sorting for non-relevance sorts)
        if sort_by == "Date (Newest)":
            hits.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        elif sort_by == "Date (Oldest)":
            hits.sort(key=lambda x: x.get("created_at", ""))
        elif sort_by == "Title":
            hits.sort(key=lambda x: x.get("title", "").lower())
        
        # Display results
        for i, hit in enumerate(hits):
            show_search_result_item(hit, query, i)
        
        # Search analytics
        if len(hits) > 5:
            show_search_analytics(hits, results)
    
    else:
        st.warning(f"No results found for '{query}'")
        
        # Suggest alternatives
        st.subheader("💡 Try these alternatives:")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Search tips:**")
            st.write("- Try different keywords")
            st.write("- Use shorter search terms")
            st.write("- Check spelling")
            st.write("- Remove filters")
        
        with col2:
            st.write("**Popular searches:**")
            popular_terms = ["python", "fastapi", "tutorial", "guide", "tips"]
            for term in popular_terms:
                if st.button(f"🔍 {term}", key=f"popular_{term}"):
                    st.session_state.last_search = term
                    st.session_state.auto_search = True
                    st.rerun()


def show_search_result_item(hit, query, index):
    """Display individual search result item"""
    
    with st.container():
        # Create expandable result item
        col1, col2 = st.columns([4, 1])
        
        with col1:
            # Title with highlighting
            title = hit.get("title", "Untitled")
            if "highlight" in hit and "title" in hit["highlight"]:
                title = hit["highlight"]["title"][0]  # Use highlighted version
            
            st.markdown(f"### {index + 1}. {title}")
            
            # Metadata
            meta_info = []
            
            # Category
            if hit.get("category"):
                meta_info.append(f"📂 {hit['category']['name']}")
            
            # Tags
            if hit.get("tags"):
                tag_names = [tag["name"] for tag in hit["tags"][:3]]  # Show first 3 tags
                meta_info.append(f"🏷️ {', '.join(tag_names)}")
            
            # Date
            if hit.get("created_at"):
                created_date = hit["created_at"].split("T")[0]
                meta_info.append(f"📅 {created_date}")
            
            # Views
            if hit.get("view_count") is not None:
                meta_info.append(f"👁️ {hit['view_count']} views")
            
            if meta_info:
                st.caption(" | ".join(meta_info))
            
            # Content preview with highlighting
            content_preview = ""
            if "highlight" in hit and "content" in hit["highlight"]:
                content_preview = hit["highlight"]["content"][0]  # Use highlighted snippet
            elif hit.get("excerpt"):
                content_preview = hit["excerpt"]
            elif hit.get("content"):
                content_preview = hit["content"][:200] + "..."
            
            if content_preview:
                st.markdown(content_preview, unsafe_allow_html=True)  # Allow HTML for highlighting
        
        with col2:
            # Relevance score (if available)
            if hit.get("_score"):
                st.metric("Relevance", f"{hit['_score']:.2f}")
            
            # Action buttons
            st.write("")  # Spacing
            
            if st.button("👁️ View", key=f"view_{hit.get('id', index)}"):
                show_post_details_modal(hit)
            
            if st.button("📝 Edit", key=f"edit_{hit.get('id', index)}"):
                st.session_state.edit_post_id = hit.get("id")
                st.switch_page("pages/blog_management.py")
        
        st.markdown("---")


def show_post_details_modal(post_data):
    """Show full post details in a modal"""
    
    with st.expander(f"📄 {post_data.get('title', 'Untitled')}", expanded=True):
        # Post metadata
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.write(f"**Status:** {'✅ Published' if post_data.get('is_published') else '📝 Draft'}")
            if post_data.get('category'):
                st.write(f"**Category:** {post_data['category']['name']}")
        
        with col2:
            if post_data.get('created_at'):
                created_date = post_data['created_at'].split('T')[0]
                st.write(f"**Created:** {created_date}")
            
            if post_data.get('view_count') is not None:
                st.write(f"**Views:** {post_data['view_count']}")
        
        with col3:
            if post_data.get('tags'):
                tag_names = [tag['name'] for tag in post_data['tags']]
                st.write(f"**Tags:** {', '.join(tag_names)}")
        
        # Post content
        st.markdown("---")
        
        if post_data.get('excerpt'):
            st.markdown(f"**Excerpt:** {post_data['excerpt']}")
            st.markdown("---")
        
        # Show content (truncated for modal)
        content = post_data.get('content', '')
        if len(content) > 1000:
            st.markdown(content[:1000] + "...")
            st.info("Content truncated. Click 'Edit' to view full post.")
        else:
            st.markdown(content)
        
        # SEO info
        if post_data.get('meta_description'):
            st.markdown("---")
            st.write(f"**SEO Description:** {post_data['meta_description']}")


def show_search_analytics(hits, search_results):
    """Show analytics for search results"""
    
    st.subheader("📊 Search Analytics")
    
    # Create analytics data
    categories = {}
    tags_count = {}
    dates = []
    
    for hit in hits:
        # Category distribution
        if hit.get("category"):
            cat_name = hit["category"]["name"]
            categories[cat_name] = categories.get(cat_name, 0) + 1
        
        # Tags distribution
        if hit.get("tags"):
            for tag in hit["tags"]:
                tag_name = tag["name"]
                tags_count[tag_name] = tags_count.get(tag_name, 0) + 1
        
        # Date distribution
        if hit.get("created_at"):
            date_str = hit["created_at"].split("T")[0]
            dates.append(date_str)
    
    # Display analytics
    col1, col2 = st.columns(2)
    
    with col1:
        # Category distribution
        if categories:
            st.write("**Results by Category**")
            cat_df = pd.DataFrame(list(categories.items()), columns=["Category", "Count"])
            fig_cat = px.pie(cat_df, values="Count", names="Category", title="Category Distribution")
            st.plotly_chart(fig_cat, use_container_width=True)
    
    with col2:
        # Top tags
        if tags_count:
            st.write("**Top Tags in Results**")
            # Sort tags by count and take top 10
            sorted_tags = sorted(tags_count.items(), key=lambda x: x[1], reverse=True)[:10]
            tags_df = pd.DataFrame(sorted_tags, columns=["Tag", "Count"])
            fig_tags = px.bar(tags_df, x="Count", y="Tag", orientation="h", title="Top Tags")
            st.plotly_chart(fig_tags, use_container_width=True)
    
    # Timeline
    if dates and len(set(dates)) > 1:
        st.write("**Results Timeline**")
        dates_df = pd.DataFrame({"Date": dates})
        dates_df["Date"] = pd.to_datetime(dates_df["Date"])
        dates_counts = dates_df["Date"].dt.date.value_counts().sort_index()
        
        timeline_df = pd.DataFrame({
            "Date": dates_counts.index,
            "Posts": dates_counts.values
        })
        
        fig_timeline = px.line(timeline_df, x="Date", y="Posts", title="Posts Over Time")
        st.plotly_chart(fig_timeline, use_container_width=True)
    
    # Search performance metrics
    if search_results:
        st.write("**Search Performance**")
        metrics_col1, metrics_col2, metrics_col3 = st.columns(3)
        
        with metrics_col1:
            st.metric("Total Results", search_results.get("total", 0))
        
        with metrics_col2:
            st.metric("Search Time", f"{search_results.get('took', 0)}ms")
        
        with metrics_col3:
            avg_score = sum(hit.get("_score", 0) for hit in hits) / len(hits) if hits else 0
            st.metric("Avg Relevance", f"{avg_score:.2f}")


def show_advanced_search_page(api_client):
    """Advanced search interface with more options"""
    
    st.title("🔍 Advanced Search")
    st.markdown("Use advanced search operators and filters for precise results.")
    
    # Search operators help
    with st.expander("ℹ️ Search Operators Help"):
        st.markdown("""
        **Search Operators:**
        - `"exact phrase"` - Search for exact phrase
        - `word1 AND word2` - Both words must be present
        - `word1 OR word2` - Either word can be present
        - `word1 NOT word2` - First word present, second word absent
        - `word*` - Wildcard search (e.g., "program*" matches "programming", "programmer")
        - `title:word` - Search only in titles
        - `content:word` - Search only in content
        
        **Examples:**
        - `"Python programming" AND tutorial`
        - `FastAPI OR Django NOT Flask`
        - `title:beginner content:python`
        """)
    
    # Advanced search form
    with st.form("advanced_search_form"):
        # Query builder
        st.subheader("🔧 Query Builder")
        
        # Multiple search terms
        col1, col2, col3 = st.columns(3)
        
        with col1:
            must_have = st.text_input("Must have (AND)", placeholder="python fastapi")
            should_have = st.text_input("Should have (OR)", placeholder="tutorial guide")
        
        with col2:
            must_not_have = st.text_input("Must not have (NOT)", placeholder="beginner")
            exact_phrase = st.text_input("Exact phrase", placeholder="step by step")
        
        with col3:
            title_words = st.text_input("In title only", placeholder="introduction")
            content_words = st.text_input("In content only", placeholder="example")
        
        # Build query
        query_parts = []
        
        if must_have:
            terms = must_have.split()
            query_parts.append(" AND ".join(terms))
        
        if should_have:
            terms = should_have.split()
            query_parts.append(f"({' OR '.join(terms)})")
        
        if must_not_have:
            terms = must_not_have.split()
            query_parts.append(" NOT " + " NOT ".join(terms))
        
        if exact_phrase:
            query_parts.append(f'"{exact_phrase}"')
        
        if title_words:
            terms = title_words.split()
            query_parts.extend([f"title:{term}" for term in terms])
        
        if content_words:
            terms = content_words.split()
            query_parts.extend([f"content:{term}" for term in terms])
        
        built_query = " ".join(query_parts)
        
        # Show built query
        if built_query:
            st.info(f"Generated Query: `{built_query}`")
        
        # Manual query override
        manual_query = st.text_area(
            "Manual Query (overrides builder)",
            value=built_query,
            placeholder="Enter your custom search query..."
        )
        
        # Advanced filters (same as regular search)
        st.subheader("🎛️ Filters")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            categories = api_client.get_categories()
            category_options = ["All"] + [cat["name"] for cat in categories] if categories else ["All"]
            selected_category = st.selectbox("Category", category_options)
            
            tags = api_client.get_tags()
            tag_options = [tag["name"] for tag in tags] if tags else []
            selected_tags = st.multiselect("Tags", tag_options)
        
        with col2:
            date_from = st.date_input("From Date", value=None)
            date_to = st.date_input("To Date", value=None)
            
            status_filter = st.selectbox("Status", ["All", "Published", "Draft"])
        
        with col3:
            results_limit = st.selectbox("Results Limit", [10, 20, 50, 100], index=2)
            sort_by = st.selectbox("Sort By", ["Relevance", "Date (Newest)", "Date (Oldest)", "Title"])
            
            include_drafts = st.checkbox("Include drafts")
        
        # Search button
        search_advanced = st.form_submit_button("🔍 Advanced Search", use_container_width=True)
    
    # Perform advanced search
    if search_advanced and (built_query or manual_query):
        final_query = manual_query if manual_query else built_query
        
        show_search_results(
            api_client, final_query, selected_category, selected_tags,
            date_from, date_to, results_limit, sort_by
        )
    elif search_advanced:
        st.warning("Please enter search criteria using the query builder or manual query.")