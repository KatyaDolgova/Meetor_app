from pydantic import BaseModel, ConfigDict


class CategoryRead(BaseModel):
    """Категория/подкатегория справочника (Т-20)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    sort_order: int
    children: list["CategoryRead"] = []


CategoryRead.model_rebuild()
