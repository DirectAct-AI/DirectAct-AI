"""Browser-activity memory routes (JWT-protected, always scoped to the caller).

  GET    /memory/tasks              list my tasks (optional ?status=&limit=)
  GET    /memory/tasks/{task_id}    task detail: timeline events + artifacts
  DELETE /memory/tasks/{task_id}    delete a task with its events, memories and files
  GET    /memory/search?q=          search tasks + memory records (provenance-labelled)
  DELETE /memory/records/{id}       delete one memory record
  DELETE /memory?confirm=true       delete ALL of my memory
  POST   /memory/retention          delete tasks older than N days
  GET    /memory/artifacts            my documents and downloads
  GET    /memory/artifacts/{id}       one document with its extracted, page-tagged text
  GET    /memory/artifacts/{id}/file  original downloaded file (when still on disk)
"""
import os

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.auth_utils import get_current_user
from app.models.models import User
from app.services.memory_service import memory_service, task_to_dict

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/tasks")
async def list_tasks(status: str | None = None, limit: int = Query(50, ge=1, le=500),
                     user: User = Depends(get_current_user)):
    rows = await memory_service.list_tasks(user.id, limit=limit, status=status)
    return {"tasks": [task_to_dict(t) for t in rows]}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str, user: User = Depends(get_current_user)):
    detail = await memory_service.get_task(user.id, task_id)
    if detail is None:
        raise HTTPException(404, "Task not found")
    return detail


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, user: User = Depends(get_current_user)):
    if not await memory_service.delete_task(user.id, task_id):
        raise HTTPException(404, "Task not found")
    return {"deleted": True}


@router.get("/search")
async def search(q: str = Query(..., min_length=1, max_length=500), limit: int = Query(10, ge=1, le=50),
                 user: User = Depends(get_current_user)):
    hits = await memory_service.search(user.id, q, limit=limit)
    return {"query": q, "results": [h.to_dict() for h in hits]}


@router.delete("/records/{record_id}")
async def delete_record(record_id: str, user: User = Depends(get_current_user)):
    if not await memory_service.delete_memory(user.id, record_id):
        raise HTTPException(404, "Memory record not found")
    return {"deleted": True}


@router.delete("")
async def delete_all(confirm: bool = False, user: User = Depends(get_current_user)):
    if not confirm:
        raise HTTPException(400, "Pass confirm=true to delete all of your memory")
    n = await memory_service.delete_all(user.id)
    return {"deleted_tasks": n}


class RetentionIn(BaseModel):
    days: int = Field(..., ge=1, le=3650)


@router.post("/retention")
async def retention(body: RetentionIn, user: User = Depends(get_current_user)):
    return {"deleted_tasks": await memory_service.apply_retention(user.id, body.days)}


@router.get("/artifacts")
async def list_artifacts(limit: int = Query(200, ge=1, le=500), user: User = Depends(get_current_user)):
    return {"artifacts": await memory_service.list_artifacts(user.id, limit=limit)}


@router.get("/artifacts/{artifact_id}")
async def artifact_detail(artifact_id: str, user: User = Depends(get_current_user)):
    detail = await memory_service.artifact_detail(user.id, artifact_id)
    if detail is None:
        raise HTTPException(404, "Document not found")
    return detail


@router.get("/artifacts/{artifact_id}/file")
async def artifact_file(artifact_id: str, user: User = Depends(get_current_user)):
    art = await memory_service.get_artifact(user.id, artifact_id)
    if art is None:
        raise HTTPException(404, "Artifact not found")
    if not art.storage_path or not os.path.isfile(art.storage_path):
        raise HTTPException(410, "The original file is no longer stored; open its source URL instead")
    return FileResponse(art.storage_path, filename=art.filename)
