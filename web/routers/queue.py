"""Task queue status API."""

from fastapi import APIRouter

from ..tasks import task_manager

router = APIRouter()


@router.get("")
async def get_queue_status():
    """Return current running, waiting, and recent tasks."""
    return await task_manager.queue_status()
