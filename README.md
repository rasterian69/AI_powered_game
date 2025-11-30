AI-Powered RPG (Offline Adventure Engine) 

Overview 

AI-Powered RPG is an offline, text-based adventure game powered by Llama 3.1 running locally through Ollama. The player explores an AI-generated fantasy world, interacts with locations and characters, and experiences evolving stories written in real time by the model. The system is built for creative experimentation, education, and offline AI integration. No external API keys or cloud dependencies are required. 

Key Features 

Offline AI engine: Uses the local Ollama runtime with the mistral:latest — no internet or API key required. 

Dynamic storytelling: The AI Game Master narrates each scene and reacts to player actions. 

Persistent world: World data is stored in fantasy_world.json, generated from a separate world-builder script. 

Save & load system: Progress, inventory, and story history are preserved in game_save.json. 

Automatic inventory tracking: The AI detects when items are gained or lost and updates the player’s inventory accordingly. 

Safety layer: A lightweight local safety checker filters unsafe or inappropriate content. 

Gradio chat interface: Clean browser-based UI for gameplay (http://127.0.0.1:7860). 

File Structure 

AI_powered_game/ 
├── ai_rpg_full.py              # Main game logic 
├── ai_powered_game.py      # World generator script 
├── fantasy_world.json          # Generated world data (input) 
├── game_save.json              # Player save file (output) 
 

Dependencies 

Python 3.10 or later 
mistral:latest 
Gradio 
Requests 

How to Run 

1. Start Ollama: 
   ollama pull mistral:latest
   ollama serve 
 
2. Generate a world: 
   python3 'ai_powered_game.py' 
 
3. Launch the game: 
   python3 ai_rpg_full.py 
 
Then open http://127.0.0.1:7860 

Gameplay Commands 

start game: Begin your adventure using the generated world intro. 
look around: Ask the Game Master to describe what happens next. 
inventory / inv: View all items you currently carry. 
save game: Save your progress, story, and inventory. 
load game: Resume from the most recent save. 
whereami / location: Display your current kingdom and town. 

How It Works 

1. World Context — Loads your generated world data and feeds it to mistral:latest. 
2. Game Loop — Each player action triggers story generation, safety validation, inventory detection, and persistence. 
3. Inventory Detection — The model outputs JSON describing gained or lost items, which is parsed and applied to the game state. 
4. Persistence — Player data is stored in game_save.json and can be reloaded anytime. 

Extending the Game 

You can expand the engine with: 
- Location travel system 
- Stats or leveling 
- Quests & achievements 
- Custom world loader 

Troubleshooting 

StopIteration error: World JSON has no towns; use the safe loader version. 
Connection refused: Ollama server not running. 
Model hangs: Reduce context size or confirm llama3.1 is installed. 
No inventory updates: Ensure the story clearly states item actions. 

Credits & License 

Inspired by DeepLearning.AI’s 'Building an AI-Powered Game' course. Offline adaptation and enhancements by Kevin Khan, 2025. 