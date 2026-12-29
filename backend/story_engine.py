"""Provider-neutral structured screenplay prompt builder."""
from __future__ import annotations

import json
import math
from typing import Any


def build_story_prompt(job: dict[str, Any]) -> dict[str, Any]:
    duration = int(job["target_duration_seconds"])
    scene_count = max(3, min(18, math.ceil(duration / 15)))
    base, remainder = divmod(duration, scene_count)
    durations = [base + (i < remainder) for i in range(scene_count)]
    contract = {
        "title": "string",
        "logline": "string",
        "synopsis": "string",
        "tone": ["string"],
        "character_bible": [{"name": "string", "age": "string",
            "appearance": "string", "wardrobe": "string",
            "personality": "string", "continuity_rules": ["string"]}],
        "environment_bible": [{"name": "string", "description": "string",
            "lighting": "string", "continuity_rules": ["string"]}],
        "scenes": [{"scene_number": "integer", "duration_seconds": "integer",
            "location": "string", "time_of_day": "string",
            "dramatic_purpose": "string", "visual_action": "string",
            "dialogue_or_voiceover": "string",
            "shot_list": [{"shot_number": "integer", "framing": "string",
                "camera_movement": "string", "subject_action": "string",
                "lighting_and_mood": "string"}],
            "image_prompt_en": "string", "image_to_video_prompt_en": "string",
            "sound_design": ["string"], "transition": "string"}],
        "ending": "string", "continuity_checklist": ["string"],
    }
    prompt = f"""Act as the lead screenwriter, director, and visual-development
artist for JOO HORROR FACTORY. Create a production-ready horror short-film
blueprint in natural Bahasa Indonesia. Image and video prompts must be English.

PROJECT
Title: {job['title']}
Premise: {job['idea']}
Duration: exactly {duration} seconds
Aspect ratio: {job['aspect_ratio']}
Visual direction: {job['visual_style']}

RULES
- Original, cinematic, suspenseful, feasible for a solo creator; no explicit gore.
- Maintain character, wardrobe, prop, location, lighting, and time continuity.
- Every scene needs visible action, dramatic purpose, and motivated camera motion.
- Avoid slideshow-like stillness. Describe stylized 3D cinematic appearance, but
  do not claim genuine 3D rendering.
- Indonesian dialogue/voice-over must sound natural.
- Scene durations must total exactly {duration} seconds.
- Use exactly {scene_count} scenes with durations (in order):
  {json.dumps(durations)} seconds.
- Return valid JSON only, without markdown fences.

JSON CONTRACT
{json.dumps(contract, ensure_ascii=False, indent=2)}

Fill all fields with concrete production detail. Repeat essential continuity
details in relevant shot prompts so each shot can be generated independently.
"""
    return {"provider_required": True, "provider_configured": False,
            "scene_count": scene_count, "scene_durations_seconds": durations,
            "output_contract": contract, "prompt": prompt}
