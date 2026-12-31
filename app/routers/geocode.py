from fastapi import APIRouter, Depends

from app.auth.dependencies import require_dispatcher
from app.schemas.map import AddressMatch, AddressSearch
from app.services.geocoder import find_address

router = APIRouter(
    prefix="/geocode",
    tags=["Map"],
    dependencies=[Depends(require_dispatcher)],
)


# POST, because an address in the URL would end up in the server logs
@router.post("/", response_model=list[AddressMatch])
def search_address(data: AddressSearch):
    return find_address(data.address)
