from typing import Annotated, Literal

from pydantic import UUID4, BaseModel, ConfigDict, Field


BlockFormat = Literal["paragraph", "heading", "bullets", "numbered", "code"]
Plan = Literal["basic", "premium"]
Revision = Annotated[int, Field(ge=0, le=2**53 - 1)]
BoardColor = Literal["#245db2", "#166454", "#a8402b", "#22334a"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    name: str = Field(min_length=1, max_length=24)
    password: str = Field(min_length=1, max_length=96)


class BlockInput(Input):
    block_id: UUID4
    format: BlockFormat
    text: str = Field(max_length=3500)


class AddBlock(BlockInput):
    type: Literal["add_block"]


class EditBlock(BlockInput):
    type: Literal["edit_block"]
    base_revision: Revision


class RemoveBlock(Input):
    type: Literal["remove_block"]
    block_id: UUID4
    base_revision: Revision


class MoveBlock(Input):
    type: Literal["move_block"]
    block_id: UUID4
    before_id: UUID4 | None
    base_order: Revision


class AddShape(Input):
    type: Literal["add_shape"]
    shape_id: UUID4
    tool: Literal["pen", "arrow", "box"]
    color: BoardColor
    points: list[tuple[Annotated[int, Field(ge=0, le=900)], Annotated[int, Field(ge=0, le=540)]]] = Field(
        min_length=2, max_length=192
    )


class RemoveShape(Input):
    type: Literal["remove_shape"]
    shape_id: UUID4


class SetPlan(Input):
    type: Literal["set_plan"]
    plan: Plan
    base_plan: Revision


class Change(Input):
    request_id: UUID4
    client_id: UUID4
    action: Annotated[
        AddBlock | EditBlock | RemoveBlock | MoveBlock | AddShape | RemoveShape | SetPlan,
        Field(discriminator="type"),
    ]
