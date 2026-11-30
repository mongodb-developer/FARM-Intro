from typing import Annotated

from fastapi import APIRouter, Body, Path, Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder

from .models import TaskModel, UpdateTaskModel

router = APIRouter()

TASK_EXAMPLE = {
    "_id": "9e46475a-2ea8-4fdc-a97f-bfd57e9df932",
    "name": "Comprar alimentos",
    "completed": False,
}
TASK_SCHEMA = {
    "type": "object",
    "required": ["_id", "name", "completed"],
    "properties": {
        "_id": {"type": "string", "description": "Identificador da tarefa."},
        "name": {"type": "string", "description": "Nome da tarefa."},
        "completed": {"type": "boolean", "description": "Estado de conclusão."},
    },
}
TASK_RESPONSE = {
    "description": "Tarefa retornada, incluindo seu identificador.",
    "content": {"application/json": {"schema": TASK_SCHEMA, "example": TASK_EXAMPLE}},
}
NOT_FOUND_RESPONSE = {
    "description": "Nenhuma tarefa foi encontrada com o identificador informado.",
    "content": {
        "application/json": {
            "schema": {
                "type": "object",
                "required": ["detail"],
                "properties": {"detail": {"type": "string"}},
            },
            "example": {"detail": "Task id-inexistente not found"},
        }
    },
}


def validation_response(example):
    return {
        "description": "Corpo inválido ou campo obrigatório ausente.",
        "content": {
            "application/json": {
                "schema": {
                    "type": "object",
                    "properties": {
                        "detail": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string"},
                                    "loc": {"type": "array", "items": {}},
                                    "msg": {"type": "string"},
                                    "input": {},
                                },
                            },
                        }
                    },
                },
                "example": {"detail": [example]},
            }
        },
    }


TaskId = Annotated[
    str,
    Path(
        description=(
            "Identificador string da tarefa, correspondente ao campo _id. "
            "O formato UUID não é validado."
        ),
        examples=["9e46475a-2ea8-4fdc-a97f-bfd57e9df932"],
    ),
]


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Criar uma tarefa",
    description=(
        "Cria uma tarefa com `name` obrigatório. `completed` é opcional e assume "
        "`false`. `_id` é opcional: se omitido, um UUID v4 é gerado; também é "
        "possível enviar uma string própria em `_id` ou `id`, sem validação do "
        "formato UUID. Um identificador duplicado pode causar erro do servidor."
    ),
    responses={
        201: TASK_RESPONSE,
        422: validation_response(
            {
                "type": "missing",
                "loc": ["body", "name"],
                "msg": "Field required",
                "input": {},
            }
        ),
        500: {
            "description": "Erro do servidor, por exemplo, ao usar um identificador duplicado."
        },
    },
)
async def create_task(
    request: Request,
    task: TaskModel = Body(
        ...,
        openapi_examples={
            "gerar_id": {
                "summary": "Gerar identificador automaticamente",
                "value": {"name": "Comprar alimentos"},
            },
            "informar_id": {"summary": "Informar identificador", "value": TASK_EXAMPLE},
        },
    ),
):
    task = jsonable_encoder(task)
    new_task = await request.app.mongodb["tasks"].insert_one(task)
    created_task = await request.app.mongodb["tasks"].find_one(
        {"_id": new_task.inserted_id}
    )

    return JSONResponse(status_code=status.HTTP_201_CREATED, content=created_task)


@router.get(
    "/",
    summary="Listar tarefas",
    description=(
        "Retorna até 100 tarefas, sem ordem garantida e sem paginação. "
        "Se não houver tarefas, retorna uma lista vazia."
    ),
    responses={
        200: {
            "description": "Lista de tarefas, que pode estar vazia.",
            "content": {
                "application/json": {
                    "schema": {"type": "array", "items": TASK_SCHEMA},
                    "examples": {
                        "tarefas": {"summary": "Uma tarefa", "value": [TASK_EXAMPLE]},
                        "vazia": {"summary": "Nenhuma tarefa", "value": []},
                    },
                }
            },
        }
    },
)
async def list_tasks(request: Request):
    tasks = []
    for doc in await request.app.mongodb["tasks"].find().to_list(length=100):
        tasks.append(doc)
    return tasks


@router.get(
    "/{id}",
    summary="Consultar uma tarefa",
    description="Busca uma tarefa pelo identificador exato informado no caminho.",
    responses={200: TASK_RESPONSE, 404: NOT_FOUND_RESPONSE},
)
async def show_task(id: TaskId, request: Request):
    if (task := await request.app.mongodb["tasks"].find_one({"_id": id})) is not None:
        return task

    raise HTTPException(status_code=404, detail=f"Task {id} not found")


@router.put(
    "/{id}",
    summary="Atualizar uma tarefa",
    description=(
        "Atualiza parcialmente `name` e/ou `completed`. Campos omitidos ou com "
        "valor `null` são ignorados. Um objeto vazio ou sem alterações retorna "
        "a tarefa existente; não é possível alterar o identificador por esta rota."
    ),
    responses={
        200: TASK_RESPONSE,
        404: NOT_FOUND_RESPONSE,
        422: validation_response(
            {
                "type": "bool_parsing",
                "loc": ["body", "completed"],
                "msg": "Input should be a valid boolean, unable to interpret input",
                "input": "invalid",
            }
        ),
    },
)
async def update_task(
    id: TaskId,
    request: Request,
    task: UpdateTaskModel = Body(
        ...,
        openapi_examples={
            "concluir": {"summary": "Concluir tarefa", "value": {"completed": True}},
            "sem_alteracoes": {"summary": "Manter tarefa inalterada", "value": {}},
        },
    ),
):
    task = {k: v for k, v in task.dict().items() if v is not None}

    if len(task) >= 1:
        update_result = await request.app.mongodb["tasks"].update_one(
            {"_id": id}, {"$set": task}
        )

        if update_result.modified_count == 1:
            if (
                updated_task := await request.app.mongodb["tasks"].find_one({"_id": id})
            ) is not None:
                return updated_task

    if (
        existing_task := await request.app.mongodb["tasks"].find_one({"_id": id})
    ) is not None:
        return existing_task

    raise HTTPException(status_code=404, detail=f"Task {id} not found")


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Excluir uma tarefa",
    description=(
        "Exclui permanentemente a tarefa identificada. A resposta pretendida é "
        "204, sem corpo. **Problema conhecido:** atualmente, após excluir uma "
        "tarefa existente, a construção da resposta falha e pode resultar em 500. "
        "Nesse caso a tarefa já foi excluída; consultar antes de tentar novamente."
    ),
    responses={
        204: {
            "description": "Resposta pretendida para exclusão bem-sucedida, sem corpo."
        },
        404: NOT_FOUND_RESPONSE,
        500: {"description": "Erro conhecido após a exclusão de uma tarefa existente."},
    },
)
async def delete_task(id: TaskId, request: Request):
    delete_result = await request.app.mongodb["tasks"].delete_one({"_id": id})

    if delete_result.deleted_count == 1:
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT)

    raise HTTPException(status_code=404, detail=f"Task {id} not found")
