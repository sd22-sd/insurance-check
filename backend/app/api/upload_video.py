from fastapi import APIRouter, UploadFile, File, Form
from app.services.supabase_client import supabase
import uuid

router = APIRouter()

@router.post("/upload-video")
async def upload_video(session_id: str = Form(...), file: UploadFile = File(...)):
    try:
        video_bytes = await file.read()

        # 🔥 UNIQUE FILE NAME PER CLIP
        unique_name = f"{uuid.uuid4()}.webm"
        file_path = f"{session_id}/{unique_name}"

        supabase.storage.from_("interview-videos").upload(
            file_path,
            video_bytes,
            {"content-type": "video/webm"}
        )

        public_url = supabase.storage.from_("interview-videos")\
            .get_public_url(file_path)

        # 🔥 APPEND URL TO ARRAY INSTEAD OF OVERWRITING
        existing = supabase.table("interviews")\
            .select("videos")\
            .eq("id", session_id)\
            .execute()

        current_videos = existing.data[0]["videos"] or []

        current_videos.append(public_url)

        supabase.table("interviews")\
            .update({"videos": current_videos})\
            .eq("id", session_id)\
            .execute()

        print("Video uploaded successfully:", public_url)

        return {"status": "success", "url": public_url}

    except Exception as e:
        print("Upload error:", e)
        return {"status": "error", "message": str(e)}