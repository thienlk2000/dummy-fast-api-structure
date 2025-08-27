from sqlalchemy.orm import Session
from datetime import datetime

from src.posts import models, schemas


def get_post(db: Session, post_id: int):
    return db.query(models.Post).filter(models.Post.id == post_id).first()


def get_posts(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Post).offset(skip).limit(limit).all()


def get_posts_by_owner(db: Session, owner_id: int, skip: int = 0, limit: int = 100):
    return db.query(models.Post).filter(
        models.Post.owner_id == owner_id
    ).offset(skip).limit(limit).all()


def create_post(db: Session, post: schemas.PostCreate, owner_id: int):
    db_post = models.Post(
        title=post.title,
        content=post.content,
        owner_id=owner_id
    )
    db.add(db_post)
    db.commit()
    db.refresh(db_post)
    return db_post


def update_post(db: Session, post_id: int, post: schemas.PostUpdate):
    db_post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if db_post:
        update_data = post.dict(exclude_unset=True)
        if update_data:
            update_data["updated_at"] = datetime.utcnow()
            for key, value in update_data.items():
                setattr(db_post, key, value)
            db.commit()
            db.refresh(db_post)
    return db_post


def delete_post(db: Session, post_id: int):
    db_post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if db_post:
        db.delete(db_post)
        db.commit()
    return db_post