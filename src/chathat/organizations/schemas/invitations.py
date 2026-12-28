from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class InvitationAcceptance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Annotated[SecretStr, Field(min_length=43, max_length=43)]
    password: Annotated[SecretStr, Field(min_length=6, max_length=256)]
