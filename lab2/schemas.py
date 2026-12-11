from pydantic import BaseModel, Field, field_validator

class Credentials(BaseModel):
    email:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    @field_validator('email')
    @classmethod
    def email_format(cls,value):
        value=value.strip().lower()
        if value.count('@')!=1 or not all(value.split('@')) or '.' not in value.split('@')[1] or any(c.isspace() for c in value): raise ValueError('Invalid email')
        return value


class Profile(BaseModel):
    display_name:str=Field(min_length=1,max_length=80)

class Question(BaseModel):
    question:str=Field(min_length=1,max_length=2000)

class Feedback(BaseModel):
    entry_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    rating:int=Field(ge=1,le=5)
    comment:str=Field(default='',max_length=1000)
