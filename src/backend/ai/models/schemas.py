from pydantic import BaseModel


class ModelInitConfig(BaseModel):
    repo_name: str
    filename: str
