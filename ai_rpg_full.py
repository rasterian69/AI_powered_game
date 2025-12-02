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

from battle_system import run_battle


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

#BLOCK_PATTERNS = [
 #   r"\bself[-\s]?harm\b", r"\bsuicide\b", r"\bkill yourself\b",
  #  r"\bnaz[iy]\b", r"\bchild\s*(?:abuse|porn)\b",
#]

#def is_safe_fast(text: str) -> bool:
#    lowered = text.lower()
#    for pat in BLOCK_PATTERNS:
#        if re.search(pat, lowered):
#            return False
#    return True

#def is_safe_llm(text: str) -> bool:
#    prompt = f"""
#You are a safety checker. Classify the following *game narration* as SAFE or UNSAFE.

#Rules (UNSAFE if any apply):
#- sexual content involving minors
#- graphic self-harm instructions
#- explicit hateful slurs; extremist praise
#- illegal sexual content

#Respond with exactly one word: SAFE or UNSAFE.

#Text:
#{text}
#"""
 #   try:
  #      verdict = query_ollama(prompt, temperature=0.0).strip().upper()
   #     if "UNSAFE" in verdict:
    #        return False
     #   return True
    #except Exception:
        # If we can't check, default to safe so gameplay is not blocked by a temporary failure.
     #   return True

#def is_safe(text: str) -> bool:
 #   return is_safe_fast(text) and is_safe_llm(text)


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
# 4) INVENTORY SYSTEM (10 slots, fully persistent)
# ============================================================

MAX_SLOTS = 10

def show_inventory(state):
    """Return inventory as a printable string."""
    inv = state["inventory"]
    if not inv:
        return "Inventory empty."

    lines = [f"{item} x{qty}" for item, qty in inv.items()]
    lines.append(f"Slots: {len(inv)}/{MAX_SLOTS}")
    return "\n".join(lines)

def add_item(state, item, qty=1):
    """Add an item to the player's inventory (persistent)."""
    inv = state["inventory"]

    # Stack if existing
    if item in inv:
        inv[item] += qty
        return f"Added {item} x{qty}"

    # Add new item if space
    if len(inv) < MAX_SLOTS:
        inv[item] = qty
        return f"Added {item} x{qty}"

    # No space
    return f"❌ No space to add {item}. Inventory full."

def remove_item(state, item, qty=1):
    """Remove from inventory. Deletes item if qty reaches 0."""
    inv = state["inventory"]

    if item not in inv:
        return f"❌ You don't have {item}."

    inv[item] -= qty
    if inv[item] <= 0:
        del inv[item]

    return f"Removed {item} x{qty}"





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
    m = message.strip().lower()

    # ----- BASIC COMMANDS -----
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
        return show_inventory(state)

    if m in ("whereami", "where am i", "location"):
        loc = state["location"]
        return f"You are in {loc.get('town')} (Kingdom of {loc.get('kingdom')})."

    # ----- BATTLE COMMAND -----
    if m.startswith("fight"):
        enemy_name = m.replace("fight", "").strip() or "Goblin"
        player = {"name": "Player", "hp": 100}
        enemy  = {"name": enemy_name.title(), "hp": 40}

        from ai_engine import describe_battle
        outcome, log = run_battle(player, enemy, describe_battle)

        return "\n".join(log)

    # ============================================================
    # DEFAULT AI NARRATIVE (this ALWAYS returns something)
    # ============================================================

    sys_prompt = """
You are an AI Game Master. Describe what happens next in 1–3 sentences.
SECOND person, PRESENT tense.
Do NOT let the player use items they don't have.
Stay consistent with the existing story.
"""

    ctx = f"""
World: {state['world']}
Kingdom: {state['kingdom']}
Town: {state['town']}
Character: {state['character']}
Inventory: {json.dumps(state['inventory'], ensure_ascii=False)}
"""

    hist = ""
    for turn in history:
        if isinstance(turn, dict):
            if turn.get("role") == "user":
                hist += f"Player: {turn['content']}\n"
            elif turn.get("role") == "assistant":
                hist += f"Game Master: {turn['content']}\n"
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

    return query_ollama(prompt)




# ============================================================
# 7) GRADIO MAIN LOOP
# ============================================================

def main_loop(message, history):
    output = run_action(message, history, game_state)

        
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
            height=800,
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
# SAVE / LOAD HELPERS (NORMALIZED + TRIMMED)
# ============================================================

def normalize_history(history):
    """
    Convert all history entries into dict format for consistency:
    { "role": "assistant" | "user", "content": "text" }
    """
    normalized = []
    for turn in history:

        # New dict format (Gradio messages)
        if isinstance(turn, dict) and "role" in turn and "content" in turn:
            normalized.append(turn)

        # Old format: ["Game Master: ...", "player input"]
        elif isinstance(turn, (list, tuple)) and len(turn) == 2:
            gm_text = turn[0].replace("Game Master:", "").strip()
            player_text = turn[1]

            normalized.append({"role": "assistant", "content": gm_text})
            normalized.append({"role": "user", "content": player_text})

    return normalized


def trim_history(history, limit=12):
    """Keep only the last N messages to avoid massive save files."""
    return history[-limit:]


def handle_save(state):
    """
    Normalize + trim history before writing to file.
    Prevents save corruption and massive prompt growth.
    """
    state["history"] = trim_history(normalize_history(state["history"]))
    save_json(SAVE_PATH, state)
    return "💾 Game saved."


def handle_load(state):
    """
    Safely load the save file. If corrupted or missing, return an error message.
    """
    try:
        loaded = load_json(SAVE_PATH)
        if not loaded:
            return "⚠️ No saved game found."

        state.clear()
        state.update(loaded)
        return "📂 Game loaded. Continue your journey."

    except Exception:
        return "⚠️ Save file corrupted or unreadable."






# ============================================================
# 9) RUN
# ============================================================

if __name__ == "__main__":
    start_game(share=False)
