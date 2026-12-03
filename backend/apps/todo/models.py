from typing import Optional
import uuid
from pydantic import BaseModel, Field
from pydantic import ConfigDict


class TaskModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "_id": "9e46475a-2ea8-4fdc-a97f-bfd57e9df932",
                "name": "Buy groceries",
                "completed": False,
            }
        },
    )

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        alias="_id",
        description=(
            "Task identifier. When omitted, a UUID v4 is generated. "
            "It also accepts a client-provided string, without validating the UUID format."
        ),
        examples=["9e46475a-2ea8-4fdc-a97f-bfd57e9df932"],
    )
    name: str = Field(..., description="Task name.", examples=["Buy groceries"])
    completed: bool = Field(
        default=False,
        description="Indicates whether the task is completed; defaults to false.",
    )


class UpdateTaskModel(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Buy groceries",
                "completed": True,
            }
        }
    )

    name: Optional[str] = Field(
        default=None,
        description="New name; if omitted or null, it remains unchanged.",
        examples=["Buy groceries"],
    )
    completed: Optional[bool] = Field(
        default=None,
        description="New completion status; if omitted or null, it remains unchanged.",
    )
