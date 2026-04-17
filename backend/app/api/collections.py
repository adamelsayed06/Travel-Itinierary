from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.collection import Collection, CollectionStatus, Itinerary, Platform, Video
from app.services.fetcher import detect_platform, fetch_videos
from app.services.llm import generate_itinerary
from app.services.transcriber import transcribe_from_url

router = APIRouter()


class SubmitRequest(BaseModel):
    url: str


class CollectionResponse(BaseModel):
    id: int
    status: str
    platform: str

    class Config:
        from_attributes = True


@router.post("/collections", response_model=CollectionResponse, status_code=201)
def submit_collection(body: SubmitRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        platform = detect_platform(body.url)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    collection = Collection(url=body.url, platform=Platform(platform))
    db.add(collection)
    db.commit()
    db.refresh(collection)

    background_tasks.add_task(_process_collection, collection.id, body.url)

    return collection


@router.get("/collections/{collection_id}/status")
def get_status(collection_id: int, db: Session = Depends(get_db)):
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    return {
        "id": collection.id,
        "status": collection.status,
        "error": collection.error_message,
        "video_count": len(collection.videos),
    }


@router.get("/collections/{collection_id}/transcripts")
def get_transcripts(collection_id: int, db: Session = Depends(get_db)):
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    return [
        {"id": v.id, "title": v.title, "url": v.url, "transcript": v.transcript}
        for v in collection.videos
    ]


@router.get("/collections/{collection_id}/itinerary")
def get_itinerary(collection_id: int, db: Session = Depends(get_db)):
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    if collection.status != CollectionStatus.done:
        raise HTTPException(status_code=409, detail=f"Not ready — status is '{collection.status}'")
    if not collection.itinerary:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    return collection.itinerary.content


def _process_collection(collection_id: int, url: str):
    """Background task: fetch videos → transcribe → generate itinerary."""
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        collection = db.get(Collection, collection_id)
        collection.status = CollectionStatus.processing
        db.commit()

        # Step 1: Fetch videos + captions
        raw_videos = fetch_videos(url)

        # Step 2: Persist video rows, run Whisper fallback where needed
        video_data_for_llm = []
        for rv in raw_videos:
            transcript = rv["transcript"]
            if not transcript:
                transcript = transcribe_from_url(rv["url"])

            video = Video(
                collection_id=collection_id,
                url=rv["url"],
                title=rv["title"],
                transcript=transcript,
                raw_metadata=rv["raw_metadata"],
            )
            db.add(video)
            db.flush()

            video_data_for_llm.append(
                {
                    "title": rv["title"],
                    "transcript": transcript or "",
                    "raw_metadata": rv["raw_metadata"],
                }
            )

        db.commit()

        if not video_data_for_llm:
            raise ValueError("No videos found at the provided URL")

        # Step 3: Generate itinerary via Claude
        itinerary_content = generate_itinerary(video_data_for_llm)

        itinerary = Itinerary(collection_id=collection_id, content=itinerary_content)
        db.add(itinerary)

        collection.status = CollectionStatus.done
        db.commit()

    except Exception as e:
        db.rollback()
        collection = db.get(Collection, collection_id)
        if collection:
            collection.status = CollectionStatus.error
            collection.error_message = str(e)
            db.commit()
    finally:
        db.close()
