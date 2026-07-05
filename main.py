from fastapi import FastAPI, HTTPException, status, Request
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime, timezone
from enum import Enum
from typing import Any

app = FastAPI()

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

def ApiResponse(status_code: int, message: str, data: Any = None, error: Any = None, path: str = ""):
    return {
        "status_code": status_code,
        "message": message,
        "data": data,
        "error": error,
        "path": path,
        "timestamp": str(datetime.now(timezone.utc).isoformat())
    }

class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

class AssetBase(BaseModel):
    serial_number: str = Field(..., min_length=3, max_length=50)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: AssetStatus

class AssetCreate(AssetBase):
    pass

class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: EmailStr                  
    allocated_quantity: int = Field(..., gt=0)
    start_date: str
    duration_months: int = Field(..., ge=1, le=12)

@app.get("/assets", tags=["Assets"])
def get_assets(
    request: Request,
    keyword: str | None = None,
    status: AssetStatus | None = None,
    min_stock: int | None = None
):
    result = assets.copy()
    
    if keyword:
        k = keyword.lower()
        result = [a for a in result if k in a["serial_number"].lower() or k in a["model"].lower()]
    
    if status:
        result = [a for a in result if a["status"] == status]
    
    if min_stock is not None:
        result = [a for a in result if a["stock_available"] >= min_stock]
    
    return ApiResponse(
        status_code=status.HTTP_200_OK,
        message="Danh sách tài sản thiết bị",
        data=result,
        path=request.url.path
    )

@app.get("/assets/{asset_id}", tags=["Assets"])
def get_asset_by_id(asset_id: int, request: Request):
    for asset in assets:
        if asset["id"] == asset_id:
            return ApiResponse(
                status_code=status.HTTP_200_OK,
                message="Lấy thông tin tài sản thành công",
                data=asset,
                path=request.url.path
            )
    raise HTTPException(status_code=404, detail="Asset not found")

@app.post("/assets", status_code=status.HTTP_201_CREATED, tags=["Assets"])
def create_asset(asset: AssetCreate, request: Request):
    if any(a["serial_number"] == asset.serial_number for a in assets):
        raise HTTPException(409, "Serial number đã tồn tại")
    
    new_asset = {"id": len(assets) + 1, **asset.model_dump()}
    assets.append(new_asset)
    
    return ApiResponse(
        status_code=status.HTTP_201_CREATED,
        message="Thêm tài sản mới thành công",
        data=new_asset,
        path=request.url.path
    )

@app.put("/assets/{asset_id}", tags=["Assets"])
def update_asset(asset_id: int, asset: AssetBase, request: Request):
    for index, existing in enumerate(assets):
        if existing["id"] == asset_id:
            if asset.serial_number != existing["serial_number"]:
                if any(a["serial_number"] == asset.serial_number for a in assets):
                    raise HTTPException(409, "Serial number đã tồn tại")
            
            assets[index].update(asset.model_dump())
            return ApiResponse(
                status_code=status.HTTP_200_OK,
                message="Cập nhật tài sản thành công",
                data=assets[index],
                path=request.url.path
            )
    raise HTTPException(404, "Asset not found")

@app.delete("/assets/{asset_id}", tags=["Assets"])
def delete_asset(asset_id: int, request: Request):
    for index, asset in enumerate(assets):
        if asset["id"] == asset_id:
            assets.pop(index)
            return ApiResponse(
                status_code=status.HTTP_200_OK,
                message="Xóa tài sản thành công",
                data=assets,
                path=request.url.path
            )
    raise HTTPException(404, "Asset not found")

@app.post("/allocations", status_code=status.HTTP_201_CREATED, tags=["Allocations"])
def create_allocation(allocation: AllocationCreate, request: Request):
    asset = next((a for a in assets if a["id"] == allocation.asset_id), None)
    if not asset:
        raise HTTPException(404, "Asset not found")
    
    if asset["status"] != "READY":
        raise HTTPException(409, "Thiết bị phải ở trạng thái READY để cấp phát")
    
    if allocation.allocated_quantity > asset["stock_available"]:
        raise HTTPException(409, "Số lượng yêu cầu vượt quá tồn kho")
    
    new_allocation = {"id": len(allocations) + 1, **allocation.model_dump()}
    allocations.append(new_allocation)
    
    asset["stock_available"] -= allocation.allocated_quantity
    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"
    
    return ApiResponse(
        status_code=status.HTTP_201_CREATED,
        message="Cấp phát thiết bị thành công",
        data=new_allocation,
        path=request.url.path
    )

@app.get("/allocations", tags=["Allocations"])
def get_allocations(request: Request):
    return ApiResponse(
        status_code=status.HTTP_200_OK,
        message="Danh sách lịch sử cấp phát",
        data=allocations,
        path=request.url.path
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(exc: HTTPException, request: Request):
    return ApiResponse(
        status_code=exc.status_code,
        message=exc.detail,
        error=exc.detail,
        path=request.url.path
    )