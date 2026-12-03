from typing import Annotated

from fastapi import APIRouter, Body, Path, Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder

from .models import TaskModel, UpdateTaskModel

router = APIRouter()

TASK_EXAMPLE = {
    "_id": "9e46475a-2ea8-4fdc-a97f-bfd57e9df932",
    "name": "Buy groceries",
    "completed": False,
}
TASK_SCHEMA = {
    "type": "object",
    "required": ["_id", "name", "completed"],
    "properties": {
        "_id": {"type": "string", "description": "Task identifier."},
        "name": {"type": "string", "description": "Task name."},
        "completed": {"type": "boolean", "description": "Completion status."},
    },
}
TASK_RESPONSE = {
    "description": "Task returned, including its identifier.",
    "content": {"application/json": {"schema": TASK_SCHEMA, "example": TASK_EXAMPLE}},
}
NOT_FOUND_RESPONSE = {
    "description": "No task was found with the provided identifier.",
    "content": {
        "application/json": {
            "schema": {
                "type": "object",
                "required": ["detail"],
                "properties": {"detail": {"type": "string"}},
            },
            "example": {"detail": "Task nonexistent-id not found"},
        }
    },
}


def validation_response(example):
    return {
        "description": "Invalid body or missing required field.",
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
            "Task string identifier, corresponding to the _id field. "
            "The UUID format is not validated."
        ),
        examples=["9e46475a-2ea8-4fdc-a97f-bfd57e9df932"],
    ),
]


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
    description=(
        "Creates a task with a required `name`. `completed` is optional and defaults "
        "to `false`. `_id` is optional: if omitted, a UUID v4 is generated; you can "
        "also send your own string in `_id` or `id`, without UUID format validation. "
        "A duplicate identifier may cause a server error."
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
            "description": "Server error, for example, when using a duplicate identifier."
        },
    },
)
async def create_task(
    request: Request,
    task: TaskModel = Body(
        ...,
        openapi_examples={
            "generate_id": {
                "summary": "Generate identifier automatically",
                "value": {"name": "Buy groceries"},
            },
            "provide_id": {"summary": "Provide identifier", "value": TASK_EXAMPLE},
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
    summary="List tasks",
    description=(
        "Returns up to 100 tasks, with no guaranteed order and no pagination. "
        "If there are no tasks, returns an empty list."
    ),
    responses={
        200: {
            "description": "List of tasks, which may be empty.",
            "content": {
                "application/json": {
                    "schema": {"type": "array", "items": TASK_SCHEMA},
                    "examples": {
                        "tasks": {"summary": "One task", "value": [TASK_EXAMPLE]},
                        "empty": {"summary": "No tasks", "value": []},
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
    summary="Get a task",
    description="Retrieves a task by the exact identifier provided in the path.",
    responses={200: TASK_RESPONSE, 404: NOT_FOUND_RESPONSE},
)
async def show_task(id: TaskId, request: Request):
    if (task := await request.app.mongodb["tasks"].find_one({"_id": id})) is not None:
        return task

    raise HTTPException(status_code=404, detail=f"Task {id} not found")


@router.put(
    "/{id}",
    summary="Update a task",
    description=(
        "Partially updates `name` and/or `completed`. Omitted fields or fields with "
        "a `null` value are ignored. An empty object or an update with no changes "
        "returns the existing task; the identifier cannot be changed through this route."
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
            "complete": {"summary": "Complete task", "value": {"completed": True}},
            "no_changes": {"summary": "Keep task unchanged", "value": {}},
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
    summary="Delete a task",
    description=(
        "Permanently deletes the identified task. The intended response is 204, "
        "with no body. **Known issue:** currently, after deleting an existing task, "
        "building the response fails and may result in a 500. In that case the task "
        "has already been deleted; check before trying again."
    ),
    responses={
        204: {
            "description": "Intended response for a successful deletion, with no body."
        },
        404: NOT_FOUND_RESPONSE,
        500: {"description": "Known error after deleting an existing task."},
    },
)
async def delete_task(id: TaskId, request: Request):
    delete_result = await request.app.mongodb["tasks"].delete_one({"_id": id})

    if delete_result.deleted_count == 1:
        return JSONResponse(status_code=status.HTTP_204_NO_CONTENT)

    raise HTTPException(status_code=404, detail=f"Task {id} not found")
