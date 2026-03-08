# from fastapi import APIRouter, WebSocket
# from app.services.stt import transcribe
# from app.services.tts import speak
# from app.core.schema import SCHEMA
# from app.services.supabase_client import supabase
# import uuid
# import requests

# router = APIRouter()

# def generate_question(field):
#     return f"Please provide your {field.replace('_', ' ')}."

# @router.websocket("/ws/audio")
# async def audio_ws(ws: WebSocket):
#     await ws.accept()

#     init = await ws.receive_json()
#     session_id = str(uuid.uuid4())

#     location = init.get("location") or {}

#     # 🔥 Reverse geocode in backend (correct way)
#     if location.get("latitude") and location.get("longitude"):
#         try:
#             response = requests.get(
#                 "https://nominatim.openstreetmap.org/reverse",
#                 params={
#                     "format": "json",
#                     "lat": location["latitude"],
#                     "lon": location["longitude"]
#                 },
#                 headers={
#                     "User-Agent": "ClaimSureAI/1.0"
#                 }
#             )
#             data = response.json()
#             location["full_address"] = data.get("display_name")

#             print("Full address:", location["full_address"])

#             # Send address back to frontend
#             await ws.send_json({
#                 "type": "location_update",
#                 "full_address": location["full_address"]
#             })

#         except Exception as e:
#             print("Reverse geocode failed:", e)
#             location["full_address"] = None

#     # 🔥 Create DB row immediately
#     supabase.table("interviews").insert({
#         "id": session_id,
#         "qa": [],
#         "location_text": location.get("full_address"),
#         "latitude": location.get("latitude"),
#         "longitude": location.get("longitude"),
#         "accuracy": location.get("accuracy"),
#         "videos": []
#     }).execute()

#     await ws.send_json({
#         "type": "session",
#         "session_id": session_id
#     })

#     index = 0
#     qa = []

#     question = generate_question(SCHEMA[index])
#     audio = await speak(question, init.get("language"))

#     await ws.send_json({
#         "type": "question",
#         "text": question,
#         "audio": audio
#     })

#     while True:
#         try:
#             audio_bytes = await ws.receive_bytes()
#         except:
#             break

#         transcript = transcribe(audio_bytes, init.get("language"))
#         print("User said:", transcript)

#         qa.append({
#             "question": generate_question(SCHEMA[index]),
#             "answer": transcript.strip()
#         })

#         index += 1

#         if index >= len(SCHEMA):
#             supabase.table("interviews")\
#                 .update({"qa": qa})\
#                 .eq("id", session_id)\
#                 .execute()

#             await ws.send_json({
#                 "type": "completed",
#                 "qa": qa
#             })
#             break

#         next_question = generate_question(SCHEMA[index])
#         audio = await speak(next_question, init.get("language"))

#         await ws.send_json({
#             "type": "question",
#             "text": next_question,
#             "audio": audio
#         })

from fastapi import APIRouter, WebSocket
from app.services.stt import transcribe
from app.services.tts import speak
from app.services.question_generator import generate_question
from app.core.schema import SCHEMA
from app.services.supabase_client import supabase
import uuid
import requests

router = APIRouter()


@router.websocket("/ws/audio")
async def audio_ws(ws: WebSocket):
    await ws.accept()

    init = await ws.receive_json()

    language = init.get("language")
    location = init.get("location") or {}

    session_id = str(uuid.uuid4())

    # Reverse geocode
    if location.get("latitude") and location.get("longitude"):
        try:
            response = requests.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={
                    "format": "json",
                    "lat": location["latitude"],
                    "lon": location["longitude"]
                },
                headers={"User-Agent": "ClaimSureAI/1.0"}
            )

            data = response.json()
            location["full_address"] = data.get("display_name")

            await ws.send_json({
                "type": "location_update",
                "full_address": location["full_address"]
            })

        except Exception as e:
            print("Reverse geocode failed:", e)
            location["full_address"] = None

    # Create interview row
    supabase.table("interviews").insert({
        "id": session_id,
        "qa": [],
        "location_text": location.get("full_address"),
        "latitude": location.get("latitude"),
        "longitude": location.get("longitude"),
        "accuracy": location.get("accuracy"),
        "videos": []
    }).execute()

    await ws.send_json({
        "type": "session",
        "session_id": session_id
    })

    index = 0
    qa = []

    # First Question
    question = generate_question(SCHEMA[index], language)
    audio = await speak(question, language)

    await ws.send_json({
        "type": "question",
        "text": question,
        "audio": audio
    })

    while True:
        try:
            audio_bytes = await ws.receive_bytes()
        except:
            break

        transcript = transcribe(audio_bytes, language)

        print("User said:", transcript)

        qa.append({
            "question": question,
            "answer": transcript.strip()
        })

        index += 1

        if index >= len(SCHEMA):

            supabase.table("interviews")\
                .update({"qa": qa})\
                .eq("id", session_id)\
                .execute()

            await ws.send_json({
                "type": "completed",
                "qa": qa
            })

            break

        # Next Question
        question = generate_question(SCHEMA[index], language)

        audio = await speak(question, language)

        await ws.send_json({
            "type": "question",
            "text": question,
            "audio": audio
        })