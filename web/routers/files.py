"""File upload and download API."""

import pickle
import shutil
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from video2robot.config import DATA_DIR

router = APIRouter()


DOWNLOAD_PATTERNS = (
    "original.mp4",
    "world4d.glb",
    "world4d.mcs",
    "robot_motion*.pkl",
    "robot_motion_csv.zip",
)


def _file_kind(path: Path) -> str:
    if path.name == "original.mp4":
        return "video"
    if path.suffix == ".glb":
        return "scene"
    if path.suffix == ".mcs":
        return "meshcapade"
    if path.suffix == ".zip":
        return "csv_zip"
    if path.suffix == ".pkl":
        return "robot_motion"
    return "file"


def _safe_project_file(project_name: str, filename: str) -> Path:
    """Resolve a file under a project and reject traversal."""
    if ".." in filename or filename.startswith("/") or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    return DATA_DIR / project_name / filename


def _convert_motion_pkl_to_csv(pkl_path: Path, csv_path: Path) -> bool:
    """Convert a single robot motion PKL file to CSV format.

    CSV columns:
      root_pos(3), root_rot(4), dof_pos(N)
    """
    with open(pkl_path, "rb") as f:
        motion_data = pickle.load(f)

    if not isinstance(motion_data, dict):
        return False
    required_keys = {"root_pos", "root_rot", "dof_pos", "fps"}
    if not required_keys.issubset(motion_data.keys()):
        return False

    dof_pos = np.asarray(motion_data["dof_pos"], dtype=np.float32)
    root_pos = np.asarray(motion_data["root_pos"], dtype=np.float32)
    root_rot = np.asarray(motion_data["root_rot"], dtype=np.float32)
    frame_rate = float(motion_data["fps"])

    if dof_pos.ndim != 2 or root_pos.ndim != 2 or root_rot.ndim != 2:
        return False
    if root_pos.shape[0] != dof_pos.shape[0] or root_rot.shape[0] != dof_pos.shape[0]:
        return False

    motion = np.zeros((dof_pos.shape[0], dof_pos.shape[1] + 7), dtype=np.float32)
    motion[:, :3] = root_pos
    motion[:, 3:7] = root_rot
    motion[:, 7:] = dof_pos

    # Match GMR exporter behavior: normalize to 30 FPS for downstream tools.
    if frame_rate > 30:
        downsample_factor = frame_rate / 30.0
        indices = np.arange(0, motion.shape[0], downsample_factor).astype(int)
        motion = motion[indices]

    np.savetxt(csv_path, motion, delimiter=",")
    return True


@router.post("/upload/{project_name}")
async def upload_video(project_name: str, file: UploadFile = File(...)):
    """Upload a video file to a project."""
    project_dir = DATA_DIR / project_name
    
    if not project_dir.exists():
        project_dir.mkdir(parents=True, exist_ok=True)
    
    # Validate file type
    if not file.filename or not file.filename.lower().endswith((".mp4", ".mov", ".avi", ".webm")):
        raise HTTPException(status_code=400, detail="Invalid file type. Supported: mp4, mov, avi, webm")
    
    video_path = project_dir / "original.mp4"
    
    # Save file
    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    size_mb = video_path.stat().st_size / (1024 * 1024)
    
    return {
        "status": "uploaded",
        "project": project_name,
        "filename": "original.mp4",
        "size_mb": round(size_mb, 2),
    }


@router.get("/list/{project_name}")
async def list_files(project_name: str):
    """List downloadable files for a project."""
    project_dir = DATA_DIR / project_name
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")

    files: list[dict] = []
    seen: set[str] = set()
    for pattern in DOWNLOAD_PATTERNS:
        for path in sorted(project_dir.glob(pattern)):
            if not path.is_file() or path.name in seen:
                continue
            seen.add(path.name)
            files.append(
                {
                    "name": path.name,
                    "kind": _file_kind(path),
                    "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
                    "download_url": f"/api/files/download/{project_name}/{path.name}",
                }
            )

    csv_dir = project_dir / "csv"
    csv_count = len(list(csv_dir.glob("*.csv"))) if csv_dir.exists() else 0

    return {
        "project": project_name,
        "files": files,
        "has_csv_zip": (project_dir / "robot_motion_csv.zip").exists(),
        "csv_count": csv_count,
    }


@router.get("/video/{project_name}")
async def get_video(project_name: str):
    """Get the video file for a project."""
    video_path = DATA_DIR / project_name / "original.mp4"
    
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    
    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=f"{project_name}.mp4",
    )


@router.get("/robot-motion/{project_name}")
async def get_robot_motion(project_name: str, track: int = 1, twist: bool = False):
    """Get robot motion data as JSON."""
    project_dir = DATA_DIR / project_name
    
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Find motion file
    suffix = "_twist" if twist else ""
    if track == 1:
        motion_path = project_dir / f"robot_motion{suffix}.pkl"
        if not motion_path.exists():
            motion_path = project_dir / f"robot_motion_track_1{suffix}.pkl"
    else:
        motion_path = project_dir / f"robot_motion_track_{track}{suffix}.pkl"
    
    if not motion_path.exists():
        raise HTTPException(status_code=404, detail="Robot motion not found")
    
    import pickle
    import numpy as np
    
    with open(motion_path, "rb") as f:
        motion = pickle.load(f)
    
    # Convert numpy arrays to lists for JSON
    def to_json_serializable(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, dict):
            return {k: to_json_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [to_json_serializable(v) for v in obj]
        else:
            return obj
    
    return to_json_serializable(motion)


@router.post("/export-csv/{project_name}")
async def export_csv(project_name: str):
    """Convert robot motion PKL files to CSV and return a downloadable ZIP."""
    project_dir = DATA_DIR / project_name
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")

    pkl_files = sorted(project_dir.glob("robot_motion*.pkl"))
    if not pkl_files:
        raise HTTPException(status_code=400, detail="No robot motion PKL files found")

    csv_dir = project_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)

    converted_files: list[str] = []
    for pkl_file in pkl_files:
        csv_path = csv_dir / f"{pkl_file.stem}.csv"
        try:
            ok = _convert_motion_pkl_to_csv(pkl_file, csv_path)
            if ok:
                converted_files.append(csv_path.name)
        except Exception:
            continue

    if not converted_files:
        raise HTTPException(status_code=500, detail="Failed to convert PKL files to CSV")

    zip_name = "robot_motion_csv.zip"
    zip_path = project_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for csv_name in converted_files:
            csv_path = csv_dir / csv_name
            zf.write(csv_path, arcname=f"csv/{csv_name}")

    return {
        "status": "ok",
        "project": project_name,
        "converted_count": len(converted_files),
        "files": converted_files,
        "download_url": f"/api/files/download/{project_name}/{zip_name}",
    }


@router.get("/download/{project_name}/{filename}")
async def download_file(project_name: str, filename: str):
    """Download any file from a project."""
    file_path = _safe_project_file(project_name, filename)
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(file_path, filename=filename)
