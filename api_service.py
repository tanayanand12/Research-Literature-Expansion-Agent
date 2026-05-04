import logging
from typing import Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks # type: ignore
from pydantic import BaseModel, Field # type: ignore
import uvicorn # type: ignore

from workflow_manager import WorkflowManager
from config import settings

# Configure logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Task storage
processing_tasks = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting Literature Expansion Service")
    yield
    logger.info("Shutting down Literature Expansion Service")

app = FastAPI(
    title="Research Literature Expansion Service",
    description="API for extracting citations and downloading research papers",
    version="1.0.0",
    lifespan=lifespan
)

class ExpansionRequest(BaseModel):
    """Request model for literature expansion."""
    model_config = {"protected_namespaces": ()}
    
    model_id: str = Field(..., description="Model identifier")

class ExpansionResponse(BaseModel):
    """Response model for expansion request."""
    task_id: str
    model_id: str
    status: str
    message: str

class StatusResponse(BaseModel):
    """Response model for status check."""
    model_id: str
    source_pdfs_count: int = 0
    expanded_pdfs_count: int = 0
    source_location: str = ""
    target_location: str = ""

def run_expansion_task(task_id: str, model_id: str):
    """Background task to run literature expansion."""
    try:
        processing_tasks[task_id] = {
            "status": "processing",
            "model_id": model_id,
            "results": None
        }
        
        workflow = WorkflowManager(
            bucket_name="intraintel-cloudrun-clinical-volume",
            credentials_path=settings.GCP_CREDENTIALS_PATH
        )
        
        results = workflow.process_model(model_id)
        
        processing_tasks[task_id] = {
            "status": "completed",
            "model_id": model_id,
            "results": results
        }
        
    except Exception as e:
        logger.error(f"Task {task_id} failed: {e}", exc_info=True)
        processing_tasks[task_id] = {
            "status": "failed",
            "model_id": model_id,
            "error": str(e)
        }

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Research Literature Expansion Service",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}

@app.post("/expand", response_model=ExpansionResponse)
async def expand_literature(
    request: ExpansionRequest,
    background_tasks: BackgroundTasks
):
    """
    Trigger literature expansion for a model.
    
    This endpoint starts a background task that:
    1. Downloads source PDFs from GCS
    2. Extracts citations (arXiv, DOI)
    3. Downloads cited papers
    4. Uploads expanded dataset to GCS
    """
    import uuid
    
    task_id = str(uuid.uuid4())
    
    # Add background task
    background_tasks.add_task(
        run_expansion_task,
        task_id,
        request.model_id
    )
    
    logger.info(f"Started expansion task {task_id} for model {request.model_id}")
    
    return ExpansionResponse(
        task_id=task_id,
        model_id=request.model_id,
        status="started",
        message=f"Literature expansion started for model {request.model_id}"
    )

@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str) -> Dict[str, Any]:
    """Get status of a processing task."""
    if task_id not in processing_tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return processing_tasks[task_id]

@app.get("/status/{model_id}", response_model=StatusResponse)
async def get_model_status(model_id: str):
    """Get current status of a model's literature."""
    try:
        workflow = WorkflowManager(
            bucket_name="intraintel-cloudrun-clinical-volume",
            credentials_path=settings.GCP_CREDENTIALS_PATH
        )
        status = workflow.get_status(model_id)
        return StatusResponse(**status)
        
    except Exception as e:
        logger.error(f"Error getting status for {model_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/tasks/{task_id}")
async def clear_task(task_id: str):
    """Clear a completed task from memory."""
    if task_id in processing_tasks:
        del processing_tasks[task_id]
        return {"message": f"Task {task_id} cleared"}
    raise HTTPException(status_code=404, detail="Task not found")

if __name__ == "__main__":
    uvicorn.run(
        "api_service:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False
    )