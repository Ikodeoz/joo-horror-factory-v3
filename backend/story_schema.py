"""Validation for the generated screenplay contract."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Shot(BaseModel):
    model_config = ConfigDict(extra="allow")
    shot_number: int = Field(ge=1)
    framing: str = Field(min_length=1)
    camera_movement: str = Field(min_length=1)
    subject_action: str = Field(min_length=1)
    lighting_and_mood: str = Field(min_length=1)


class Scene(BaseModel):
    model_config = ConfigDict(extra="allow")
    scene_number: int = Field(ge=1)
    duration_seconds: int = Field(ge=1)
    location: str = Field(min_length=1)
    time_of_day: str = Field(min_length=1)
    dramatic_purpose: str = Field(min_length=1)
    visual_action: str = Field(min_length=1)
    dialogue_or_voiceover: str
    shot_list: list[Shot] = Field(min_length=1)
    image_prompt_en: str = Field(min_length=1)
    image_to_video_prompt_en: str = Field(min_length=1)
    sound_design: list[str]
    transition: str


class StoryPlan(BaseModel):
    model_config = ConfigDict(extra="allow")
    title: str = Field(min_length=1)
    logline: str = Field(min_length=1)
    synopsis: str = Field(min_length=1)
    tone: list[str] = Field(min_length=1)
    character_bible: list[dict]
    environment_bible: list[dict]
    scenes: list[Scene] = Field(min_length=1)
    ending: str = Field(min_length=1)
    continuity_checklist: list[str]

    @model_validator(mode="after")
    def validate_scene_sequence(self):
        numbers = [scene.scene_number for scene in self.scenes]
        if numbers != list(range(1, len(self.scenes) + 1)):
            raise ValueError("Scene numbers must be consecutive starting at 1")
        return self
