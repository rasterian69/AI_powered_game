# npcs and json code added

import requests
import json

# === 1. Helper to talk to Ollama locally ===
def query_ollama(prompt: str, model: str = "llama3.1") -> str:
    """Send a prompt to local Ollama and return plain text output."""
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={"model": model, "prompt": prompt},
        stream=True
    )

    text = ""
    for line in response.iter_lines():
        if not line:
            continue
        data = json.loads(line.decode("utf-8"))
        if "response" in data:
            text += data["response"]
        if data.get("done"):
            break
    return text.strip()


# === 2. System Prompt ===
system_prompt = """
You are a creative world-building assistant for a fantasy RPG.
Rules:
- Keep descriptions short (3–5 sentences max).
- Output must always follow the requested text structure exactly.
- No markdown, no code blocks, only plain text.
"""

# === 3. Generate the World ===
world_prompt = f"""{system_prompt}

Create a unique fantasy world with an interesting concept around cities built
on the backs of massive beasts.

Output in this exact form:
World Name: <WORLD NAME>
World Description: <WORLD DESCRIPTION>

World Name:
"""

world_output = query_ollama(world_prompt)
print("\n=== Raw World Output ===")
print(world_output)

# Parse world
lines = [l.strip() for l in world_output.split("\n") if l.strip()]
world = {
    "name": lines[0].replace("World Name:", "").strip() if len(lines) > 0 else "",
    "description": " ".join(lines[1:]).replace("World Description:", "").strip() if len(lines) > 1 else ""
}
print("\n=== Parsed World ===")
print(world)


# === 4. Generate 3 Kingdoms ===
kingdom_prompt = f"""{system_prompt}

Create 3 kingdoms in this world.
Describe their culture, leadership, and history briefly.

Output format:
Kingdom 1 Name: <KINGDOM NAME>
Kingdom 1 Description: <KINGDOM DESCRIPTION>
Kingdom 2 Name: <KINGDOM NAME>
Kingdom 2 Description: <KINGDOM DESCRIPTION>
Kingdom 3 Name: <KINGDOM NAME>
Kingdom 3 Description: <KINGDOM DESCRIPTION>

World Name: {world['name']}
World Description: {world['description']}

Kingdom 1 Name:
"""

kingdoms_output = query_ollama(kingdom_prompt)
print("\n=== Raw Kingdoms Output ===")
print(kingdoms_output)

kingdoms = {}
chunks = [c.strip() for c in kingdoms_output.split("Kingdom") if c.strip()]

for chunk in chunks:
    lines = [l.strip() for l in chunk.split("\n") if "Name:" in l or "Description:" in l]
    if len(lines) >= 2:
        name = lines[0].split("Name:")[-1].strip()
        desc = lines[1].split("Description:")[-1].strip()
        kingdoms[name] = {
            "name": name,
            "description": desc,
            "towns": {},
            "npcs": {}
        }

world["kingdoms"] = kingdoms
print("\n=== Parsed Kingdoms ===")
for k in kingdoms.values():
    print(f'- {k["name"]}: {k["description"]}')


# === 5. Generate Towns ===
def get_town_prompt(world, kingdom):
    return f"""{system_prompt}

Create 3 towns in the kingdom below.
Describe their geography, important landmarks, and short history.

Output format:
Town 1 Name: <TOWN NAME>
Town 1 Description: <TOWN DESCRIPTION>
Town 2 Name: <TOWN NAME>
Town 2 Description: <TOWN DESCRIPTION>
Town 3 Name: <TOWN NAME>
Town 3 Description: <TOWN DESCRIPTION>

World Name: {world['name']}
Kingdom Name: {kingdom['name']}
Kingdom Description: {kingdom['description']}

Town 1 Name:
"""

def create_towns(world, kingdom):
    print(f"\nCreating towns for {kingdom['name']}...")
    towns_output = query_ollama(get_town_prompt(world, kingdom))
    print(towns_output)

    towns = {}
    chunks = [c.strip() for c in towns_output.split("Town") if c.strip()]
    for chunk in chunks:
        lines = [l.strip() for l in chunk.split("\n") if "Name:" in l or "Description:" in l]
        if len(lines) >= 2:
            name = lines[0].split("Name:")[-1].strip()
            desc = lines[1].split("Description:")[-1].strip()
            towns[name] = {
                "name": name,
                "description": desc
            }
    kingdom["towns"] = towns


# === 6. Generate NPCs ===
def get_npc_prompt(world, kingdom):
    return f"""{system_prompt}

Create 3 NPCs (non-player characters) for this kingdom.
Each should have a role, backstory, and motivation.

Output format:
NPC 1 Name: <NPC NAME>
NPC 1 Description: <NPC DESCRIPTION>
NPC 2 Name: <NPC NAME>
NPC 2 Description: <NPC DESCRIPTION>
NPC 3 Name: <NPC NAME>
NPC 3 Description: <NPC DESCRIPTION>

World Name: {world['name']}
Kingdom Name: {kingdom['name']}
Kingdom Description: {kingdom['description']}

NPC 1 Name:
"""

def create_npcs(world, kingdom):
    print(f"\nCreating NPCs for {kingdom['name']}...")
    npcs_output = query_ollama(get_npc_prompt(world, kingdom))
    print(npcs_output)

    npcs = {}
    chunks = [c.strip() for c in npcs_output.split("NPC") if c.strip()]
    for chunk in chunks:
        lines = [l.strip() for l in chunk.split("\n") if "Name:" in l or "Description:" in l]
        if len(lines) >= 2:
            name = lines[0].split("Name:")[-1].strip()
            desc = lines[1].split("Description:")[-1].strip()
            npcs[name] = {
                "name": name,
                "description": desc
            }
    kingdom["npcs"] = npcs


# === 7. Run towns and NPCs for each kingdom ===
for k in world["kingdoms"].values():
    create_towns(world, k)
    create_npcs(world, k)


# === 8. Save to JSON file ===
with open("fantasy_world.json", "w", encoding="utf-8") as f:
    json.dump(world, f, indent=2, ensure_ascii=False)

print("\n✅ World saved to fantasy_world.json")

# === 9. Final Summary ===
print("\n=== Final World Summary ===")
print(f"World: {world['name']}")
print(f"Description: {world['description']}\n")

for k in world["kingdoms"].values():
    print(f"Kingdom: {k['name']}")
    print(f"  {k['description']}")
    for t in k["towns"].values():
        print(f"   - Town: {t['name']} → {t['description']}")
    for n in k["npcs"].values():
        print(f"   - NPC: {n['name']} → {n['description']}")
    print()
