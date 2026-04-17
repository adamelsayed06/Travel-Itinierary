import enum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.database import Base


class Platform(str, enum.Enum):
    tiktok = "tiktok"
    instagram = "instagram"


class CollectionStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    error = "error"


class Collection(Base):
    __tablename__ = "collections"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, nullable=False)
    platform = Column(Enum(Platform), nullable=False)
    status = Column(Enum(CollectionStatus), default=CollectionStatus.pending, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    videos = relationship("Video", back_populates="collection", cascade="all, delete-orphan")
    itinerary = relationship("Itinerary", back_populates="collection", uselist=False, cascade="all, delete-orphan")


class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False)
    url = Column(String, nullable=False)
    title = Column(Text, nullable=True)
    transcript = Column(Text, nullable=True)
    raw_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    collection = relationship("Collection", back_populates="videos")


class Itinerary(Base):
    __tablename__ = "itineraries"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False, unique=True)
    content = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    collection = relationship("Collection", back_populates="itinerary")
