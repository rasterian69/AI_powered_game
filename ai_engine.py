import requests
import json

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "mistral:latest"

def query_local_ollama(prompt, temperature=0.9):
    r = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "options": {"temperature": temperature}
        },
        stream=True,
        timeout=300,
    )
    r.raise_for_status()
    out = ""
    for line in r.iter_lines():
        if not line:
            continue
        data = json.loads(line.decode("utf-8"))
        if "response" in data:
            out += data["response"]
        if data.get("done"):
            break
    return out.strip()

def describe_battle(player, dmg_player, enemy, dmg_enemy):
    prompt = f"""
Generate a short cinematic battle moment (1–2 sentences).
Do NOT use numbers or stats.

Events:
- {player} lands a hit.
- {enemy} hits back.

Tone: vivid, fast, present tense.
"""

    return query_local_ollama(prompt)
