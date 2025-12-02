import random

def run_battle(player, enemy, ai_describe=None):
    """
    Returns:
        "player_dead" or "enemy_dead"
        and a list of AI-text battle narration lines
    """
    log = []

    while player["hp"] > 0 and enemy["hp"] > 0:

        # Hidden math
        dmg_to_enemy = random.randint(5, 15)
        dmg_to_player = random.randint(4, 12)

        enemy["hp"] -= dmg_to_enemy
        player["hp"] -= dmg_to_player

        # Cinematic narration (AI-generated)
        if ai_describe:
            line = ai_describe(
                player["name"], dmg_to_enemy,
                enemy["name"], dmg_to_player
            )
            log.append(line)
        else:
            log.append("The battle continues...")

        # End conditions
        if player["hp"] <= 0:
            log.append(f"{player['name']} collapses.")
            return "player_dead", log

        if enemy["hp"] <= 0:
            log.append(f"{enemy['name']} falls in defeat.")
            return "enemy_dead", log

    return "error", log
