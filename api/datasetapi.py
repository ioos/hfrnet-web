"""Read-only dataset discovery routes for API and MCP clients."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from obstore.exceptions import BaseError as ObjectStoreError

from datasetcatalog import DatasetResults, DatasetSearch, discovery_options, search_datasets


router = APIRouter(prefix="/datasets", tags=["datasets"])
logger = logging.getLogger("uvicorn")


@router.get("/options")
async def get_discovery_options():
    """List supported selectors and search semantics, independently of availability."""
    return discovery_options()


@router.get("", response_model=DatasetResults)
async def get_datasets(query: Annotated[DatasetSearch, Query()]):
    """Find exact totals file revisions without downloading scientific arrays."""
    try:
        async with asyncio.timeout(30):
            return await search_datasets(query)
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Dataset discovery timed out") from None
    except (ObjectStoreError, OSError):
        logger.exception("Dataset discovery storage error")
        raise HTTPException(status_code=502, detail="Dataset storage is unavailable") from None
