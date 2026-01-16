"""
Wan2GP FastAPI Server
A REST API wrapper that provides direct video generation from prompts
"""

import os
import sys
import time
import json
import asyncio
from pathlib import Path
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Playwright for browser automation
try:
    from playwright.async_api import async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("⚠️  Playwright not installed")

# Add Wan2GP to path
WAN2GP_PATH = Path(__file__).parent.parent / "Wan2GP-main"
sys.path.insert(0, str(WAN2GP_PATH))

app = FastAPI(
    title="Wan2GP API",
    description="REST API for Wan2GP Text-to-Video Generation",
    version="1.0.0"
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store for tracking jobs
jobs = {}

class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    resolution: str = "832x480"
    video_length: int = 81  # frames (81 frames ≈ 5 seconds at 16fps)
    seed: int = -1
    num_inference_steps: int = 30
    guidance_scale: float = 5.0
    model: str = "t2v_1.3B"

class JobStatus(BaseModel):
    job_id: str
    status: str  # pending, running, completed, failed
    progress: float = 0.0
    message: str = ""
    video_path: Optional[str] = None
    video_url: Optional[str] = None


def get_outputs_dir():
    """Get the outputs directory"""
    return WAN2GP_PATH / "outputs"


def find_latest_video(before_time: float) -> Optional[Path]:
    """Find the most recent video created after before_time"""
    outputs_dir = get_outputs_dir()
    if not outputs_dir.exists():
        return None
    
    latest = None
    latest_time = before_time
    
    for f in outputs_dir.glob("*.mp4"):
        mtime = f.stat().st_mtime
        if mtime > latest_time:
            latest = f
            latest_time = mtime
    
    return latest


async def run_generation(job_id: str, request: GenerateRequest):
    """Run the video generation process using the new stateless API"""
    from gradio_client import Client
    import json as json_lib
    
    jobs[job_id]["status"] = "running"
    jobs[job_id]["message"] = "Connecting to Wan2GP..."
    
    try:
        client = Client("http://localhost:7870")
        
        # Record time before generation
        start_time = time.time()
        
        jobs[job_id]["message"] = "Calling stateless API..."
        jobs[job_id]["progress"] = 0.1
        
        # Use the new stateless API endpoint
        result = client.predict(
            request.prompt,              # prompt
            request.negative_prompt,     # negative_prompt
            request.resolution,          # resolution
            float(request.video_length), # video_length
            float(request.seed),         # seed
            float(request.num_inference_steps),  # num_inference_steps
            float(request.guidance_scale),       # guidance_scale
            5.0,                         # flow_shift
            6.0,                         # embedded_guidance_scale
            request.model,               # model
            api_name="/api_generate"
        )
        
        # Parse the result
        try:
            api_result = json_lib.loads(result)
            if api_result.get("success"):
                jobs[job_id]["message"] = "Generation started. Polling status..."
                jobs[job_id]["progress"] = 0.2
            else:
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["message"] = f"API Error: {api_result.get('message')}"
                return
        except:
            jobs[job_id]["message"] = "Generation started. Polling status..."
            jobs[job_id]["progress"] = 0.2
        
        # Poll the API status endpoint for progress
        max_wait = 600  # 10 minutes max
        poll_interval = 2
        elapsed = 0
        
        while elapsed < max_wait:
            await asyncio.sleep(poll_interval)
            elapsed += poll_interval
            
            # Poll Wan2GP's api_status endpoint
            try:
                status_result = client.predict(api_name="/api_status")
                status = json_lib.loads(status_result)
                
                # Update our job with Wan2GP's status
                progress = status.get("progress", 0) / 100.0
                jobs[job_id]["progress"] = max(0.2, progress)
                jobs[job_id]["message"] = status.get("message", f"Generating... ({elapsed}s)")
                
                # Check if generation is complete
                if not status.get("running", True) and status.get("progress", 0) >= 100:
                    video_path = status.get("video_path")
                    if video_path:
                        jobs[job_id]["status"] = "completed"
                        jobs[job_id]["progress"] = 1.0
                        jobs[job_id]["message"] = "Video generated successfully!"
                        jobs[job_id]["video_path"] = video_path
                        jobs[job_id]["video_url"] = f"/video/{job_id}"
                        return
                
                # Check for error
                if status.get("error"):
                    jobs[job_id]["status"] = "failed"
                    jobs[job_id]["message"] = f"Error: {status.get('error')}"
                    return
                    
                # Check if stopped without completion
                if not status.get("running", True) and status.get("progress", 0) < 100:
                    # Check for video file anyway
                    video = find_latest_video(start_time)
                    if video:
                        jobs[job_id]["status"] = "completed"
                        jobs[job_id]["progress"] = 1.0
                        jobs[job_id]["message"] = "Video generated!"
                        jobs[job_id]["video_path"] = str(video)
                        jobs[job_id]["video_url"] = f"/video/{job_id}"
                        return
                    else:
                        jobs[job_id]["status"] = "failed"
                        jobs[job_id]["message"] = status.get("message", "Generation stopped unexpectedly")
                        return
                        
            except Exception as poll_error:
                jobs[job_id]["message"] = f"Generating... ({elapsed}s) - polling..."
        
        # Timeout
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["message"] = "Generation timed out. Check Wan2GP UI."
        
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["message"] = f"Error: {str(e)}"


@app.get("/")
async def root():
    return {
        "service": "Wan2GP API",
        "version": "1.0.0",
        "endpoints": {
            "POST /generate": "Start video generation",
            "GET /status/{job_id}": "Check job status",
            "GET /video/{job_id}": "Download generated video",
            "GET /jobs": "List all jobs"
        }
    }


@app.post("/generate", response_model=JobStatus)
async def generate_video(request: GenerateRequest, background_tasks: BackgroundTasks):
    """Start a video generation job"""
    
    # Create job ID
    job_id = f"job_{int(time.time() * 1000)}"
    
    # Initialize job
    jobs[job_id] = {
        "job_id": job_id,
        "status": "pending",
        "progress": 0.0,
        "message": "Job queued",
        "video_path": None,
        "video_url": None,
        "request": request.dict(),
        "created_at": datetime.now().isoformat()
    }
    
    # Start generation in background
    background_tasks.add_task(run_generation, job_id, request)
    
    return JobStatus(**jobs[job_id])


@app.get("/status/{job_id}", response_model=JobStatus)
async def get_status(job_id: str):
    """Get the status of a generation job"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return JobStatus(**jobs[job_id])


@app.get("/video/{job_id}")
async def get_video(job_id: str):
    """Download the generated video"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Video not ready. Status: {job['status']}")
    
    video_path = job.get("video_path")
    if not video_path or not Path(video_path).exists():
        raise HTTPException(status_code=404, detail="Video file not found")
    
    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=Path(video_path).name
    )


@app.get("/jobs")
async def list_jobs():
    """List all jobs"""
    return {
        "total": len(jobs),
        "jobs": [
            {
                "job_id": j["job_id"],
                "status": j["status"],
                "progress": j["progress"],
                "message": j["message"],
                "created_at": j.get("created_at")
            }
            for j in jobs.values()
        ]
    }


@app.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """Delete a job from the list"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    del jobs[job_id]
    return {"message": f"Job {job_id} deleted"}


if __name__ == "__main__":
    print("\n" + "="*50)
    print("🎬 Wan2GP REST API Server")
    print("="*50)
    print("Make sure Wan2GP is running on http://localhost:7860")
    print("="*50 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8005)
