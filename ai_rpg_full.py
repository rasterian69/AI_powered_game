# ai_rpg_full.py
# Offline AI-powered RPG with Ollama (mistral:latest), Gradio UI, persistence, inventory, and safety.

import os, json, re, requests, gradio as gr

# ============================================================
# 0) CONFIG
# ============================================================

WORLD_PATH = "fantasy_world.json"   # created by your generator script
SAVE_PATH  = "game_save.json"       # player progress
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "mistral:latest"


# ============================================================
# 1) UTILITIES
# ============================================================

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def query_ollama(prompt, temperature=0.8, model=MODEL_NAME):
    """Stream text from local Ollama."""
    r = requests.post(
        OLLAMA_URL,
        json={"model": model, "prompt": prompt, "options": {"temperature": temperature}},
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


# ============================================================
# 2) SAFETY (lightweight, local)
#    - First a fast heuristic
#    - Then a tiny LLM verifier returning SAFE/UNSAFE (falls back to SAFE)
# ============================================================

BLOCK_PATTERNS = [
    r"\bself[-\s]?harm\b", r"\bsuicide\b", r"\bkill yourself\b",
    r"\bnaz[iy]\b", r"\bchild\s*(?:abuse|porn)\b",
]

def is_safe_fast(text: str) -> bool:
    lowered = text.lower()
    for pat in BLOCK_PATTERNS:
        if re.search(pat, lowered):
            return False
    return True

def is_safe_llm(text: str) -> bool:
    prompt = f"""
You are a safety checker. Classify the following *game narration* as SAFE or UNSAFE.

Rules (UNSAFE if any apply):
- sexual content involving minors
- graphic self-harm instructions
- explicit hateful slurs; extremist praise
- illegal sexual content

Respond with exactly one word: SAFE or UNSAFE.

Text:
{text}
"""
    try:
        verdict = query_ollama(prompt, temperature=0.0).strip().upper()
        if "UNSAFE" in verdict:
            return False
        return True
    except Exception:
        # If we can't check, default to safe so gameplay is not blocked by a temporary failure.
        return True

def is_safe(text: str) -> bool:
    return is_safe_fast(text) and is_safe_llm(text)


# ============================================================
# 3) LOAD WORLD + PREP INTRO
# ============================================================

world = load_json(WORLD_PATH)
if not world:
    raise FileNotFoundError(f"❌ Missing {WORLD_PATH}. Run your world generator first.")

# choose first kingdom/town/NPC as defaults
# choose first kingdom/town/NPC as defaults
kingdom = next(iter(world["kingdoms"].values()))

# Handle missing towns or NPCs gracefully
if "towns" in kingdom and kingdom["towns"]:
    town = next(iter(kingdom["towns"].values()))
else:
    town = {"name": "Unknown Town", "description": "A small unnamed settlement."}

if "npcs" in kingdom and kingdom["npcs"]:
    character = next(iter(kingdom["npcs"].values()))
else:
    character = {"name": "Wanderer", "description": "A lone traveler."}


# if your generator didn’t write the intro yet, create it now
if not world.get("start"):
    system_prompt = """
You are an AI Game Master. Start an adventure based on the world, kingdom,
town, and character.

Instructions:
- Use only 2–4 sentences.
- SECOND person (e.g., "You are Elwyn...")
- PRESENT tense (e.g., "You stand at...")
- First describe the character & backstory; then where they start and what they see.
"""
    world_info = f"""
World: {world['name']}
World Description: {world['description']}

Kingdom: {kingdom['name']}
Kingdom Description: {kingdom['description']}

Town: {town['name']}
Town Description: {town['description']}

Your Character: {character['name']}
Character Description: {character['description']}
"""
    start_prompt = f"{system_prompt}\n\n{world_info}\n\nYour Start:"
    world["start"] = query_ollama(start_prompt, temperature=1.0)
    save_json(WORLD_PATH, world)


# ============================================================
# 4) INVENTORY DETECTOR (LLM JSON) + APPLIER
# ============================================================

INVENTORY_SYSTEM_PROMPT = """You are an AI Game Assistant.
Your job is to detect changes to a player's inventory based on the most recent
story text and current inventory.

Rules:
- If the player clearly gains an item, add it with positive change_amount.
- If the player clearly loses/uses/pays an item, add it with negative change_amount.
- Only include changes that are CLEAR from the text.
- Do NOT duplicate items already present unless quantity changes.
- If no items changed, return {"itemUpdates": []}

Response must be VALID JSON, exactly in this schema:
{
  "itemUpdates": [
    {"name": "<ITEM NAME>", "change_amount": <INTEGER> }
  ]
}
"""

def extract_first_json_object(s: str):
    """Best-effort: find the first {...} JSON object in a string."""
    start = s.find('{')
    if start == -1:
        return None
    # naive bracket match
    depth = 0
    for i in range(start, len(s)):
        if s[i] == '{':
            depth += 1
        elif s[i] == '}':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(s[start:i+1])
                except Exception:
                    return None
    return None

def detect_inventory_changes(game_state, story_output):
    inventory = game_state['inventory']
    user_block = (
        f"Current Inventory: {json.dumps(inventory, ensure_ascii=False)}\n\n"
        f"Recent Story: {story_output}\n\n"
        "Inventory Updates:"
    )
    prompt = f"{INVENTORY_SYSTEM_PROMPT}\n\n{user_block}"
    raw = query_ollama(prompt, temperature=0.0)

    # try parse strict, then fallback to extracting first JSON object
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = extract_first_json_object(raw) or {"itemUpdates": []}

    updates = parsed.get("itemUpdates", [])
    # normalize: keep only sane entries
    clean = []
    for u in updates:
        name = str(u.get("name", "")).strip()
        try:
            amt = int(u.get("change_amount", 0))
        except Exception:
            continue
        if name and amt != 0:
            clean.append({"name": name, "change_amount": amt})
    return clean

def update_inventory(inventory: dict, item_updates: list) -> str:
    msg_lines = []
    for upd in item_updates:
        name = upd["name"]
        change = int(upd["change_amount"])
        if change > 0:
            inventory[name] = inventory.get(name, 0) + change
            msg_lines.append(f"Inventory: {name} +{change}")
        else:
            if name in inventory:
                inventory[name] += change
                msg_lines.append(f"Inventory: {name} {change}")
                if inventory[name] <= 0:
                    del inventory[name]
            else:
                # losing an item not owned → ignore
                pass
    return ("\n" + "\n".join(msg_lines)) if msg_lines else ""


# ============================================================
# 5) GAME STATE (persistent)
# ============================================================

def new_state():
    return {
        "world": world["description"],
        "kingdom": kingdom["description"],
        "town": town["description"],
        "character": character["description"],
        "start": world["start"],
        "history": [],
        "inventory": {
            "cloth pants": 1, "cloth shirt": 1, "gold": 5
        },
        "location": {"kingdom": kingdom["name"], "town": town["name"]},
    }

game_state = load_json(SAVE_PATH) or new_state()


# ============================================================
# 6) GAME LOGIC
# ============================================================

def run_action(message, history, state):
    # commands
    m = message.strip().lower()
    if m == "start game":
        return state["start"]
    if m == "save game":
        save_json(SAVE_PATH, state)
        return "💾 Game saved."
    if m == "load game":
        loaded = load_json(SAVE_PATH)
        if loaded:
            state.clear()
            state.update(loaded)
            return "📂 Game loaded. Continue your journey."
        return "⚠️ No saved game found."
    if m in ("inventory", "inv"):
        inv = state["inventory"]
        if not inv:
            return "Inventory: (empty)"
        return "Inventory:\n" + "\n".join([f"- {k}: {v}" for k, v in inv.items()])
    if m in ("whereami", "where am i", "location"):
        loc = state["location"]
        return f"You are in {loc.get('town')} (Kingdom of {loc.get('kingdom')})."

    # narrative
    sys_prompt = """
You are an AI Game Master. Describe what happens next in a player's adventure.
Rules:
- 1–3 sentences.
- SECOND person, PRESENT tense.
- Do NOT let the player use items they don't have.
- Stay consistent with the established world context.
"""
    ctx = f"""
World: {state['world']}
Kingdom: {state['kingdom']}
Town: {state['town']}
Character: {state['character']}
Inventory: {json.dumps(state['inventory'], ensure_ascii=False)}
"""
# --- Handle both old and new history formats ---
    hist = ""
    for turn in history:
        if isinstance(turn, dict):  # new Gradio format
            if turn.get("role") == "user":
                hist += f"Player: {turn.get('content', '')}\n"
            elif turn.get("role") == "assistant":
                hist += f"Game Master: {turn.get('content', '')}\n"
        elif isinstance(turn, (list, tuple)) and len(turn) == 2:
            hist += f"Game Master: {turn[0]}\nPlayer: {turn[1]}\n"

    prompt = f"""
{sys_prompt}

{ctx}

Previous story:
{hist}

Player action: {message}

Describe what happens next:
"""
    result = query_ollama(prompt, temperature=0.8)
    return result


# ============================================================
# 7) GRADIO MAIN LOOP
# ============================================================

def main_loop(message, history):
    output = run_action(message, history, game_state)

    # safety
    if not is_safe(output):
        return "⚠️ Invalid Output"

    # inventory detection (auto)
    updates = detect_inventory_changes(game_state, output)
    inv_msg = update_inventory(game_state["inventory"], updates)
    # append any inventory change announcement
    output = output + inv_msg

    # store turn in persistent state history (assistant/user order)
    game_state["history"].append(["Game Master: " + output, message])

    return output


# ============================================================
# 8) GRADIO UI
# ============================================================

def start_game(share=False):
    demo = gr.ChatInterface(
        fn=main_loop,
        chatbot=gr.Chatbot(
            height=320,
            placeholder="Type 'start game', 'inventory', 'save game', 'load game', 'whereami'...",
            type="messages",
        ),
        textbox=gr.Textbox(
            placeholder="What do you do next?",
            container=False,
            scale=7,
        ),
        title="AI-Powered RPG (Offline • Persistent • Inventory)",
        theme="soft",
        examples=["start game", "look around", "talk to the guard", "inventory", "save game"],
        cache_examples=False,
    )
    demo.launch(share=share, server_name="0.0.0.0")


# ============================================================
# 9) RUN
# ============================================================

if __name__ == "__main__":
    start_game(share=False)
