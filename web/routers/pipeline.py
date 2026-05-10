"""Pipeline execution API."""

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from video2robot.config import DATA_DIR
from ..tasks import task_manager

router = APIRouter()


class GenerateVideoRequest(BaseModel):
    """Request to generate video."""
    project: str
    action: Optional[str] = None
    raw_prompt: Optional[str] = None
    model: str = "veo-3.1-fast"  # veo*, sora*, seedance*
    duration: int = 8


class ExtractPoseRequest(BaseModel):
    """Request to extract pose."""
    project: str
    static_camera: bool = False


class RetargetRequest(BaseModel):
    """Request to retarget to robot."""
    project: str
    robot_type: str = "unitree_g1"
    all_tracks: bool = True


class RunPipelineRequest(BaseModel):
    """Request to run full pipeline."""
    project: Optional[str] = None
    action: Optional[str] = None
    raw_prompt: Optional[str] = None
    video_path: Optional[str] = None
    model: str = "veo-3.1-fast"
    duration: int = 8
    robot_type: str = "unitree_g1"
    static_camera: bool = False


@router.get("/providers")
async def list_video_providers():
    """List video generation providers available to the web UI."""
    return {
        "models": [
            {"value": "veo-3.1-fast", "label": "Veo 3.1 Fast", "provider": "Google"},
            {"value": "veo-3.1", "label": "Veo 3.1", "provider": "Google"},
            {"value": "veo-3.0-fast", "label": "Veo 3.0 Fast", "provider": "Google"},
            {"value": "veo-3.0", "label": "Veo 3.0", "provider": "Google"},
            {"value": "veo-2.0", "label": "Veo 2.0", "provider": "Google"},
            {"value": "sora", "label": "Sora", "provider": "OpenAI"},
            {"value": "sora-pro", "label": "Sora Pro", "provider": "OpenAI"},
            {
                "value": "seedance",
                "label": "火山方舟 / Seedance",
                "provider": "Volcengine",
                "enabled": False,
                "reason": (
                    "Set ARK_API_KEY first"
                    if not os.environ.get("ARK_API_KEY")
                    else "Seedance API wiring is pending official endpoint access"
                ),
            },
        ],
        "ark_configured": bool(os.environ.get("ARK_API_KEY")),
    }


@router.post("/generate-video")
async def generate_video(request: GenerateVideoRequest):
    """Start video generation task."""
    if not request.action and not request.raw_prompt:
        raise HTTPException(status_code=400, detail="Either action or raw_prompt is required")
    if request.model.startswith("seedance"):
        raise HTTPException(
            status_code=400,
            detail="Seedance provider is prepared as a placeholder; wire the official Ark API before use.",
        )
    
    # Create project dir if needed
    project_dir = DATA_DIR / request.project
    project_dir.mkdir(parents=True, exist_ok=True)
    
    task = await task_manager.enqueue_generate_video(
        project=request.project,
        action=request.action,
        raw_prompt=request.raw_prompt,
        model=request.model,
        duration=request.duration,
    )
    
    return task.to_dict()


@router.post("/extract-pose")
async def extract_pose(request: ExtractPoseRequest):
    """Start pose extraction task."""
    project_dir = DATA_DIR / request.project
    
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    if not (project_dir / "original.mp4").exists():
        raise HTTPException(status_code=400, detail="Video not found. Upload or generate video first.")
    
    task = await task_manager.enqueue_extract_pose(
        project=request.project,
        static_camera=request.static_camera,
    )
    
    return task.to_dict()


@router.post("/retarget")
async def retarget(request: RetargetRequest):
    """Start robot retargeting task."""
    project_dir = DATA_DIR / request.project
    
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Check for pose data
    has_pose = (project_dir / "smplx.npz").exists() or (project_dir / "results.pkl").exists()
    if not has_pose:
        raise HTTPException(status_code=400, detail="Pose data not found. Extract pose first.")
    
    task = await task_manager.enqueue_retarget(
        project=request.project,
        robot_type=request.robot_type,
        all_tracks=request.all_tracks,
    )
    
    return task.to_dict()


@router.get("/tasks")
async def list_tasks(project: Optional[str] = None):
    """List all tasks."""
    tasks = task_manager.list_tasks(project)
    return [t.to_dict() for t in tasks]


@router.get("/tasks/{task_id}")
async def get_task(task_id: str):
    """Get task status."""
    task = task_manager.get_task(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return task.to_dict()
