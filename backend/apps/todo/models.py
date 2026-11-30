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
                "name": "Comprar alimentos",
                "completed": False,
            }
        },
    )

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        alias="_id",
        description=(
            "Identificador da tarefa. Quando omitido, um UUID v4 é gerado. "
            "Também aceita uma string informada pelo cliente, sem validar o formato UUID."
        ),
        examples=["9e46475a-2ea8-4fdc-a97f-bfd57e9df932"],
    )
    name: str = Field(
        ..., description="Nome da tarefa.", examples=["Comprar alimentos"]
    )
    completed: bool = Field(
        default=False,
        description="Indica se a tarefa foi concluída; por padrão, é false.",
    )


class UpdateTaskModel(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Comprar alimentos",
                "completed": True,
            }
        }
    )

    name: Optional[str] = Field(
        default=None,
        description="Novo nome; se omitido ou null, permanece inalterado.",
        examples=["Comprar alimentos"],
    )
    completed: Optional[bool] = Field(
        default=None,
        description="Novo estado de conclusão; se omitido ou null, permanece inalterado.",
    )
