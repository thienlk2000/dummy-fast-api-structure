import streamlit as st
import pandas as pd
from datetime import datetime, date
from typing import Dict, List, Optional
import json


def show_blog_management_page(api_client):
    """Blog management interface"""
    
    st.title("📝 Blog Management")
    
    # Tabs for different blog management functions
    tabs = st.tabs(["📋 Posts List", "✍️ Create/Edit Post", "📂 Categories", "🏷️ Tags"])
    
    with tabs[0]:
        show_posts_list(api_client)
    
    with tabs[1]:
        show_post_editor(api_client)
    
    with tabs[2]:
        show_categories_management(api_client)
    
    with tabs[3]:
        show_tags_management(api_client)


def show_posts_list(api_client):
    """Show list of blog posts with management options"""
    
    st.subheader("📋 Blog Posts")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Get categories for filter
        categories = api_client.get_categories()
        category_options = ["All"] + [cat["name"] for cat in categories] if categories else ["All"]
        selected_category = st.selectbox("Filter by Category", category_options)
    
    with col2:
        status_filter = st.selectbox("Filter by Status", ["All", "Published", "Draft"])
    
    with col3:
        posts_per_page = st.selectbox("Posts per page", [10, 20, 50], index=1)
    
    # Pagination
    if "page" not in st.session_state:
        st.session_state.page = 0
    
    # Get posts
    category_id = None
    if selected_category != "All" and categories:
        category_id = next((cat["id"] for cat in categories if cat["name"] == selected_category), None)
    
    published_only = status_filter == "Published"
    
    posts_response = api_client.get_blog_posts(
        skip=st.session_state.page * posts_per_page,
        limit=posts_per_page,
        category_id=category_id,
        published_only=published_only if status_filter != "All" else False
    )
    
    if posts_response and posts_response.get("items"):
        posts = posts_response["items"]
        total_posts = posts_response.get("total", len(posts))
        
        # Display posts in a table
        posts_data = []
        for post in posts:
            posts_data.append({
                "ID": post.get("id"),
                "Title": post.get("title", "")[:50] + "..." if len(post.get("title", "")) > 50 else post.get("title", ""),
                "Category": post.get("category", {}).get("name", "Uncategorized") if post.get("category") else "Uncategorized",
                "Status": "✅ Published" if post.get("is_published") else "📝 Draft",
                "Views": post.get("view_count", 0),
                "Created": post.get("created_at", "").split("T")[0] if post.get("created_at") else "",
                "Updated": post.get("updated_at", "").split("T")[0] if post.get("updated_at") else ""
            })
        
        df = pd.DataFrame(posts_data)
        
        # Display with selection
        selected_rows = st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row"
        )
        
        # Action buttons
        col1, col2, col3, col4, col5 = st.columns(5)
        
        if selected_rows and selected_rows["selection"]["rows"]:
            selected_post_idx = selected_rows["selection"]["rows"][0]
            selected_post_id = posts_data[selected_post_idx]["ID"]
            
            with col1:
                if st.button("📝 Edit"):
                    st.session_state.edit_post_id = selected_post_id
                    st.rerun()
            
            with col2:
                if st.button("👁️ View"):
                    post_details = api_client.get_blog_post(selected_post_id)
                    if post_details:
                        show_post_preview(post_details)
            
            with col3:
                if st.button("🗑️ Delete", type="primary"):
                    if st.session_state.get("confirm_delete") == selected_post_id:
                        # Perform delete
                        result = api_client.delete_blog_post(selected_post_id)
                        if result:
                            st.success("Post deleted successfully!")
                            st.session_state.pop("confirm_delete", None)
                            st.rerun()
                    else:
                        st.session_state.confirm_delete = selected_post_id
                        st.warning("Click Delete again to confirm")
            
            with col4:
                if st.button("🤖 AI Categorize"):
                    post_details = api_client.get_blog_post(selected_post_id)
                    if post_details:
                        show_ai_categorization_dialog(api_client, post_details)
        
        # Pagination controls
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col1:
            if st.button("⬅️ Previous", disabled=st.session_state.page == 0):
                st.session_state.page -= 1
                st.rerun()
        
        with col2:
            total_pages = (total_posts - 1) // posts_per_page + 1
            st.write(f"Page {st.session_state.page + 1} of {total_pages} ({total_posts} total posts)")
        
        with col3:
            if st.button("➡️ Next", disabled=(st.session_state.page + 1) * posts_per_page >= total_posts):
                st.session_state.page += 1
                st.rerun()
    
    else:
        st.info("No blog posts found. Create your first post using the Create/Edit Post tab!")


def show_post_editor(api_client):
    """Post creation and editing interface"""
    
    st.subheader("✍️ Create/Edit Blog Post")
    
    # Check if editing existing post
    edit_post_id = st.session_state.get("edit_post_id")
    post_data = {}
    
    if edit_post_id:
        st.info(f"Editing Post ID: {edit_post_id}")
        post_data = api_client.get_blog_post(edit_post_id)
        if not post_data:
            st.error("Failed to load post data")
            st.session_state.pop("edit_post_id", None)
            st.stop()
        
        if st.button("📋 Back to Posts List"):
            st.session_state.pop("edit_post_id", None)
            st.rerun()
    
    # Form for post creation/editing
    with st.form("post_form"):
        col1, col2 = st.columns([2, 1])
        
        with col1:
            title = st.text_input(
                "Title *",
                value=post_data.get("title", ""),
                placeholder="Enter blog post title"
            )
            
            content = st.text_area(
                "Content *",
                value=post_data.get("content", ""),
                height=400,
                placeholder="Write your blog post content here..."
            )
            
            excerpt = st.text_area(
                "Excerpt",
                value=post_data.get("excerpt", ""),
                height=100,
                placeholder="Brief description of the post (optional)"
            )
        
        with col2:
            # Categories
            categories = api_client.get_categories()
            category_options = ["None"] + [cat["name"] for cat in categories] if categories else ["None"]
            current_category = post_data.get("category", {}).get("name", "None") if post_data.get("category") else "None"
            
            selected_category = st.selectbox(
                "Category",
                category_options,
                index=category_options.index(current_category) if current_category in category_options else 0
            )
            
            # Tags (multi-select)
            tags = api_client.get_tags()
            tag_options = [tag["name"] for tag in tags] if tags else []
            current_tags = [tag["name"] for tag in post_data.get("tags", [])] if post_data.get("tags") else []
            
            selected_tags = st.multiselect(
                "Tags",
                tag_options,
                default=current_tags
            )
            
            # Meta fields
            slug = st.text_input(
                "Slug",
                value=post_data.get("slug", ""),
                placeholder="url-friendly-slug"
            )
            
            meta_description = st.text_input(
                "Meta Description",
                value=post_data.get("meta_description", ""),
                placeholder="SEO meta description"
            )
            
            featured_image = st.text_input(
                "Featured Image URL",
                value=post_data.get("featured_image", ""),
                placeholder="https://example.com/image.jpg"
            )
            
            # Status
            is_published = st.checkbox(
                "Published",
                value=post_data.get("is_published", False)
            )
            
            is_featured = st.checkbox(
                "Featured",
                value=post_data.get("is_featured", False)
            )
        
        # AI assistance buttons
        st.markdown("---")
        st.subheader("🤖 AI Assistance")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.form_submit_button("🎯 Auto Categorize", use_container_width=True):
                if title and content:
                    result = api_client.categorize_post(title, content)
                    if result:
                        suggested_category = result.get("suggested_category")
                        st.success(f"Suggested category: {suggested_category}")
                        # Auto-select if category exists
                        if suggested_category in category_options:
                            selected_category = suggested_category
        
        with col2:
            if st.form_submit_button("🏷️ Suggest Tags", use_container_width=True):
                if title and content:
                    result = api_client.suggest_tags(title, content)
                    if result and result.get("suggested_tags"):
                        suggested_tags = [tag["name"] for tag in result["suggested_tags"]]
                        st.success(f"Suggested tags: {', '.join(suggested_tags[:5])}")
        
        with col3:
            if st.form_submit_button("📝 Generate Meta", use_container_width=True):
                if title and content:
                    result = api_client.generate_meta_description(title, content[:500])
                    if result:
                        meta_description = result.get("meta_description", "")
                        st.success("Meta description generated!")
        
        # Submit buttons
        st.markdown("---")
        col1, col2 = st.columns(2)
        
        with col1:
            submit_draft = st.form_submit_button("💾 Save as Draft", use_container_width=True)
        
        with col2:
            submit_publish = st.form_submit_button("🚀 Publish", use_container_width=True, type="primary")
        
        # Handle form submission
        if submit_draft or submit_publish:
            if not title or not content:
                st.error("Title and content are required!")
            else:
                # Prepare data
                category_id = None
                if selected_category != "None" and categories:
                    category_id = next((cat["id"] for cat in categories if cat["name"] == selected_category), None)
                
                tag_ids = []
                if selected_tags and tags:
                    tag_ids = [tag["id"] for tag in tags if tag["name"] in selected_tags]
                
                post_payload = {
                    "title": title,
                    "content": content,
                    "excerpt": excerpt or None,
                    "slug": slug or None,
                    "meta_description": meta_description or None,
                    "featured_image": featured_image or None,
                    "is_published": submit_publish or is_published,
                    "is_featured": is_featured,
                    "category_id": category_id,
                    "tag_ids": tag_ids
                }
                
                # Create or update post
                if edit_post_id:
                    result = api_client.update_blog_post(edit_post_id, post_payload)
                    action = "updated"
                else:
                    result = api_client.create_blog_post(post_payload)
                    action = "created"
                
                if result:
                    status = "published" if (submit_publish or is_published) else "saved as draft"
                    st.success(f"Post {action} and {status} successfully!")
                    
                    if edit_post_id:
                        st.session_state.pop("edit_post_id", None)
                    
                    # Clear form by rerunning
                    st.balloons()
                    st.rerun()


def show_categories_management(api_client):
    """Categories management interface"""
    
    st.subheader("📂 Categories Management")
    
    # Display existing categories
    categories = api_client.get_categories()
    
    if categories:
        st.write("### Existing Categories")
        
        categories_data = []
        for cat in categories:
            categories_data.append({
                "ID": cat.get("id"),
                "Name": cat.get("name", ""),
                "Slug": cat.get("slug", ""),
                "Description": cat.get("description", "")[:50] + "..." if len(cat.get("description", "")) > 50 else cat.get("description", ""),
                "Posts": cat.get("posts_count", 0)
            })
        
        df = pd.DataFrame(categories_data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No categories found.")
    
    # Create new category
    st.write("### Create New Category")
    
    with st.form("category_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            cat_name = st.text_input("Category Name *", placeholder="Enter category name")
            cat_slug = st.text_input("Slug", placeholder="url-friendly-slug (auto-generated if empty)")
        
        with col2:
            cat_description = st.text_area("Description", placeholder="Category description (optional)")
            cat_color = st.color_picker("Color", "#007bff")
        
        if st.form_submit_button("➕ Create Category", use_container_width=True):
            if not cat_name:
                st.error("Category name is required!")
            else:
                category_data = {
                    "name": cat_name,
                    "description": cat_description or None,
                    "color": cat_color
                }
                
                if cat_slug:
                    category_data["slug"] = cat_slug
                
                result = api_client.create_category(category_data)
                if result:
                    st.success("Category created successfully!")
                    st.rerun()


def show_tags_management(api_client):
    """Tags management interface"""
    
    st.subheader("🏷️ Tags Management")
    
    # Display existing tags
    tags = api_client.get_tags()
    
    if tags:
        st.write("### Existing Tags")
        
        tags_data = []
        for tag in tags:
            tags_data.append({
                "ID": tag.get("id"),
                "Name": tag.get("name", ""),
                "Slug": tag.get("slug", ""),
                "Posts": tag.get("posts_count", 0)
            })
        
        df = pd.DataFrame(tags_data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No tags found.")
    
    # Create new tags
    st.write("### Create New Tags")
    
    with st.form("tag_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            tag_names = st.text_area(
                "Tag Names *",
                placeholder="Enter tag names, one per line or comma-separated",
                help="You can enter multiple tags at once"
            )
        
        with col2:
            tag_color = st.color_picker("Default Color", "#6c757d")
        
        if st.form_submit_button("➕ Create Tags", use_container_width=True):
            if not tag_names:
                st.error("Tag names are required!")
            else:
                # Parse tag names (support both newlines and commas)
                names = tag_names.replace(",", "\n").split("\n")
                names = [name.strip() for name in names if name.strip()]
                
                success_count = 0
                for name in names:
                    tag_data = {
                        "name": name,
                        "color": tag_color
                    }
                    
                    result = api_client.create_tag(tag_data)
                    if result:
                        success_count += 1
                
                if success_count > 0:
                    st.success(f"Created {success_count} tags successfully!")
                    st.rerun()


def show_post_preview(post_data):
    """Show post preview in a modal-like dialog"""
    
    with st.expander(f"👁️ Preview: {post_data.get('title', 'Untitled')}", expanded=True):
        # Post metadata
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.write(f"**Status:** {'✅ Published' if post_data.get('is_published') else '📝 Draft'}")
            st.write(f"**Category:** {post_data.get('category', {}).get('name', 'Uncategorized')}")
        
        with col2:
            st.write(f"**Created:** {post_data.get('created_at', '').split('T')[0]}")
            st.write(f"**Views:** {post_data.get('view_count', 0)}")
        
        with col3:
            tags = post_data.get('tags', [])
            if tags:
                tag_names = [tag['name'] for tag in tags]
                st.write(f"**Tags:** {', '.join(tag_names)}")
        
        # Post content
        st.markdown("---")
        st.markdown(f"# {post_data.get('title', 'Untitled')}")
        
        if post_data.get('excerpt'):
            st.markdown(f"*{post_data['excerpt']}*")
            st.markdown("---")
        
        st.markdown(post_data.get('content', ''))
        
        # Meta information
        if post_data.get('meta_description'):
            st.markdown("---")
            st.write(f"**Meta Description:** {post_data['meta_description']}")


def show_ai_categorization_dialog(api_client, post_data):
    """Show AI categorization dialog for existing post"""
    
    with st.expander(f"🤖 AI Categorization: {post_data.get('title', 'Untitled')}", expanded=True):
        st.write("Analyze this post using AI to suggest the best category.")
        
        col1, col2 = st.columns(2)
        
        with col1:
            provider = st.selectbox("LLM Provider", ["openai", "anthropic"], key="ai_cat_provider")
            use_external = st.checkbox("Use external validation", key="ai_cat_external")
        
        with col2:
            enrich_content = st.checkbox("Enrich with external data", key="ai_cat_enrich")
        
        if st.button("🎯 Analyze with AI", key="ai_categorize_btn"):
            with st.spinner("Analyzing post with AI..."):
                if use_external or enrich_content:
                    result = api_client.categorize_post_enhanced(
                        post_data["title"],
                        post_data["content"],
                        validate_externally=use_external,
                        enrich_with_external_data=enrich_content,
                        provider=provider
                    )
                else:
                    result = api_client.categorize_post(
                        post_data["title"],
                        post_data["content"],
                        provider=provider
                    )
                
                if result:
                    st.success("✅ AI Analysis Complete!")
                    
                    # Show results
                    st.write(f"**Suggested Category:** {result.get('suggested_category')}")
                    
                    if result.get('confidence_score'):
                        st.write(f"**Confidence:** {result['confidence_score']:.2%}")
                    
                    if result.get('reasoning'):
                        st.write(f"**Reasoning:** {result['reasoning']}")
                    
                    if result.get('alternative_categories'):
                        st.write(f"**Alternatives:** {', '.join(result['alternative_categories'])}")
                    
                    # External validation results
                    if result.get('external_validation'):
                        ext_val = result['external_validation']
                        st.write(f"**External Validation:** {'✅ Relevant' if ext_val.get('is_relevant') else '❌ Not Relevant'}")
                        st.write(f"**Relevance Score:** {ext_val.get('relevance_score', 0):.2%}")
                    
                    # Enrichment data
                    if result.get('enrichment_data') and result['enrichment_data'].get('enriched'):
                        enrich = result['enrichment_data']
                        if enrich.get('suggested_keywords'):
                            st.write(f"**Suggested Keywords:** {', '.join(enrich['suggested_keywords'][:10])}")
                else:
                    st.error("Failed to analyze post with AI.")