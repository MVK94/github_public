import math
import random
import pygame
import os


WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60

BG_COLOR = (220, 226, 235)
FLOOR_COLOR = (195, 203, 216)
HUD_BG_COLOR = (40, 48, 62)
HUD_TEXT_COLOR = (255, 255, 255)
OPEN_DOOR_INNER = (32, 38, 48)
HIGHLIGHT_COLOR = (255, 190, 30)
WIN_COLOR = (30, 140, 70)
LOSE_COLOR = (195, 45, 45)


class Door:
    """Represents a single blue door on the stage."""

    def __init__(self, door_id: int, x: float, y: float, width: int, height: int):
        self.door_id = door_id
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.has_coin = False
        self.has_monster = False
        self.opened = False

    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def center(self) -> tuple[float, float]:
        return (self.x + self.width / 2, self.y + self.height / 2)


class Monster:
    """Represents a monster spawning in the bottom-right corner and hiding in a door."""

    def __init__(self, x: float, y: float, target_door: Door, delay: int, width: int, height: int):
        self.x = x
        self.y = y
        self.target_door = target_door
        self.delay = delay
        self.width = width
        self.height = height
        self.hidden = False

    def update(self, speed: float):
        if self.hidden:
            return
        if self.delay > 0:
            self.delay -= 1
            return

        cx, cy = self.target_door.center()
        tx = cx - self.width / 2
        ty = cy - self.height / 2
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)

        if dist <= speed:
            self.x = tx
            self.y = ty
            self.hidden = True
        else:
            self.x += (dx / dist) * speed
            self.y += (dy / dist) * speed


class ShellGame:
    """Main game controller managing levels, animations, input, and rendering."""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Door Shell Game")
        self.clock = pygame.time.Clock()

        self.font_hud = pygame.font.SysFont("Arial", 22, bold=True)
        self.font_status = pygame.font.SysFont("Arial", 24, bold=True)
        self.font_hint = pygame.font.SysFont("Arial", 18)

        self.load_images()
        self.reset_game()

    def load_images(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.robot_img = pygame.image.load(os.path.join(base_dir, "robot.png"))
        self.monster_img = pygame.image.load(os.path.join(base_dir, "monster.png"))
        self.door_img = pygame.image.load(os.path.join(base_dir, "door.png"))
        self.coin_img = pygame.image.load(os.path.join(base_dir, "coin.png"))

        self.robot_w, self.robot_h = self.robot_img.get_size()
        self.monster_w, self.monster_h = self.monster_img.get_size()
        self.door_w, self.door_h = self.door_img.get_size()
        self.coin_w, self.coin_h = self.coin_img.get_size()

    def reset_game(self):
        self.level = 1
        self.wins = 0
        self.losses = 0
        self.setup_level()

    def setup_level(self):
        # Level 1 starts with 4 doors; each level adds one more (capped at 10 for layout clarity)
        num_doors = min(10, 3 + self.level)
        self.doors = self.create_doors(num_doors)

        # Place robot at the bottom center
        self.robot_x = WINDOW_WIDTH / 2 - self.robot_w / 2
        self.robot_y = WINDOW_HEIGHT - self.robot_h - 35

        # Pick one random door to hold the coin
        self.coin_door = random.choice(self.doors)
        self.coin_door.has_coin = True

        # Prepare coin toss trajectory from robot to coin_door
        self.coin_start = (
            self.robot_x + self.robot_w / 2 - self.coin_w / 2,
            self.robot_y,
        )
        cx, cy = self.coin_door.center()
        self.coin_target = (cx - self.coin_w / 2, cy - self.coin_h / 2)
        self.coin_pos = list(self.coin_start)

        # Spawn monsters in the bottom-right corner for all other doors
        self.monsters: list[Monster] = []
        spawn_x = WINDOW_WIDTH - self.monster_w - 25
        spawn_y = WINDOW_HEIGHT - self.monster_h - 25
        delay_step = 0
        for door in self.doors:
            if not door.has_coin:
                door.has_monster = True
                self.monsters.append(
                    Monster(spawn_x, spawn_y, door, delay_step, self.monster_w, self.monster_h)
                )
                delay_step += 12

        # Shuffling parameters scale gently with level
        self.swaps_remaining = 4 + self.level * 2
        self.swap_speed = min(0.085, 0.025 + self.level * 0.005)
        self.swap_pair = None
        self.swap_t = 0.0

        self.selected_door = None
        self.attacker_start = (0.0, 0.0)
        self.attacker_pos = [0.0, 0.0]

        self.anim_t = 0.0
        self.state = "COIN_TOSS"

    def create_doors(self, count: int) -> list[Door]:
        doors = []
        if count <= 6:
            rows = [count]
            row_ys = [200]
        else:
            top_count = (count + 1) // 2
            bottom_count = count - top_count
            rows = [top_count, bottom_count]
            row_ys = [130, 265]

        door_id = 0
        for row_count, y in zip(rows, row_ys):
            spacing = min(130, (WINDOW_WIDTH - 140) / max(1, row_count))
            total_width = (row_count - 1) * spacing + self.door_w
            start_x = (WINDOW_WIDTH - total_width) / 2
            for i in range(row_count):
                x = start_x + i * spacing
                doors.append(Door(door_id, x, y, self.door_w, self.door_h))
                door_id += 1

        return doors

    def start_next_swap(self):
        door_a, door_b = random.sample(self.doors, 2)
        self.swap_pair = (
            door_a,
            door_b,
            (door_a.x, door_a.y),
            (door_b.x, door_b.y),
        )
        self.swap_t = 0.0

    def get_door_at(self, x: int, y: int) -> Door | None:
        for door in self.doors:
            if door.rect().collidepoint(x, y):
                return door
        return None

    def main_loop(self):
        running = True
        while running:
            running = self.handle_events()
            self.update()
            self.draw_window()
            self.clock.tick(FPS)
        pygame.quit()

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key == pygame.K_r:
                    self.reset_game()
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    if self.state == "REVEAL_WIN":
                        self.level += 1
                        self.setup_level()
                    elif self.state == "REVEAL_LOSE":
                        self.setup_level()

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == "PLAYER_CHOICE":
                    clicked_door = self.get_door_at(event.pos[0], event.pos[1])
                    if clicked_door is not None:
                        self.selected_door = clicked_door
                        self.state = "APPROACH_DOOR"
                elif self.state == "REVEAL_WIN":
                    self.level += 1
                    self.setup_level()
                elif self.state == "REVEAL_LOSE":
                    self.setup_level()

        return True

    def update(self):
        if self.state == "COIN_TOSS":
            self.update_coin_toss()
        elif self.state == "MONSTERS_HIDE":
            self.update_monsters_hide()
        elif self.state == "SHUFFLING":
            self.update_shuffling()
        elif self.state == "PLAYER_CHOICE":
            self.update_player_choice()
        elif self.state == "APPROACH_DOOR":
            self.update_approach_door()
        elif self.state == "REVEAL_WIN":
            self.update_reveal_win()
        elif self.state == "REVEAL_LOSE":
            self.update_reveal_lose()

    def update_coin_toss(self):
        self.anim_t = min(1.0, self.anim_t + 0.018)
        t = self.anim_t
        sx, sy = self.coin_start
        tx, ty = self.coin_target
        arc = 140 * 4 * t * (1 - t)
        self.coin_pos[0] = sx + (tx - sx) * t
        self.coin_pos[1] = sy + (ty - sy) * t - arc

        if self.anim_t >= 1.0:
            self.state = "MONSTERS_HIDE"

    def update_monsters_hide(self):
        all_hidden = True
        for monster in self.monsters:
            monster.update(speed=7.5)
            if not monster.hidden:
                all_hidden = False

        if all_hidden:
            self.state = "SHUFFLING"
            self.start_next_swap()

    def update_shuffling(self):
        if self.swap_pair is None:
            return

        door_a, door_b, start_a, start_b = self.swap_pair
        self.swap_t = min(1.0, self.swap_t + self.swap_speed)

        # Smooth ease-in-out with opposing vertical arcs like shell game cups
        s = self.swap_t * self.swap_t * (3 - 2 * self.swap_t)
        arc = 45 * 4 * self.swap_t * (1 - self.swap_t)

        door_a.x = start_a[0] + (start_b[0] - start_a[0]) * s
        door_a.y = start_a[1] + (start_b[1] - start_a[1]) * s - arc

        door_b.x = start_b[0] + (start_a[0] - start_b[0]) * s
        door_b.y = start_b[1] + (start_a[1] - start_b[1]) * s + arc

        if self.swap_t >= 1.0:
            door_a.x, door_a.y = start_b
            door_b.x, door_b.y = start_a
            self.swaps_remaining -= 1
            if self.swaps_remaining > 0:
                self.start_next_swap()
            else:
                self.swap_pair = None
                self.state = "PLAYER_CHOICE"

    def update_player_choice(self):
        mx, my = pygame.mouse.get_pos()
        target_x = max(10, min(WINDOW_WIDTH - self.robot_w - 10, mx - self.robot_w / 2))
        target_y = max(70, min(WINDOW_HEIGHT - self.robot_h - 10, my - self.robot_h / 2))
        self.robot_x += (target_x - self.robot_x) * 0.22
        self.robot_y += (target_y - self.robot_y) * 0.22

    def update_approach_door(self):
        if self.selected_door is None:
            return

        tx = self.selected_door.x + self.door_w / 2 - self.robot_w / 2
        ty = min(
            WINDOW_HEIGHT - self.robot_h - 10,
            self.selected_door.y + self.door_h + 6,
        )
        dx = tx - self.robot_x
        dy = ty - self.robot_y
        dist = math.hypot(dx, dy)

        if dist <= 9:
            self.robot_x = tx
            self.robot_y = ty
            self.selected_door.opened = True
            self.anim_t = 0.0

            if self.selected_door.has_coin:
                self.wins += 1
                self.coin_start = (
                    self.selected_door.x + self.door_w / 2 - self.coin_w / 2,
                    self.selected_door.y,
                )
                self.coin_pos = list(self.coin_start)
                self.state = "REVEAL_WIN"
            else:
                self.losses += 1
                cx, cy = self.selected_door.center()
                self.attacker_start = (cx - self.monster_w / 2, cy - self.monster_h / 2)
                self.attacker_pos = list(self.attacker_start)
                self.state = "REVEAL_LOSE"
        else:
            self.robot_x += (dx / dist) * 9
            self.robot_y += (dy / dist) * 9

    def update_reveal_win(self):
        self.anim_t = min(1.0, self.anim_t + 0.025)
        t = self.anim_t
        sx, sy = self.coin_start
        tx = self.robot_x + self.robot_w / 2 - self.coin_w / 2
        ty = self.robot_y + self.robot_h / 3 - self.coin_h / 2
        # Coin pops up above the door and lands on the robot
        bounce = 95 * 4 * t * (1 - t)
        self.coin_pos[0] = sx + (tx - sx) * t
        self.coin_pos[1] = sy + (ty - sy) * t - bounce

    def update_reveal_lose(self):
        self.anim_t = min(1.0, self.anim_t + 0.04)
        t = self.anim_t
        s = t * t * (3 - 2 * t)
        sx, sy = self.attacker_start
        tx = self.robot_x + self.robot_w / 2 - self.monster_w / 2
        ty = self.robot_y + self.robot_h / 2 - self.monster_h / 2
        jump = 45 * 4 * t * (1 - t)

        shake = math.sin(pygame.time.get_ticks() * 0.05) * 4 if t >= 1.0 else 0
        self.attacker_pos[0] = sx + (tx - sx) * s + shake
        self.attacker_pos[1] = sy + (ty - sy) * s - jump

        # Reveal where the coin actually was after the monster leaps out
        if t >= 0.6:
            self.coin_door.opened = True

    def draw_window(self):
        self.screen.fill(BG_COLOR)
        pygame.draw.rect(self.screen, FLOOR_COLOR, (0, 380, WINDOW_WIDTH, WINDOW_HEIGHT - 380))

        self.draw_hud()
        self.draw_doors()
        self.draw_entities()

        pygame.display.flip()

    def draw_hud(self):
        pygame.draw.rect(self.screen, HUD_BG_COLOR, (0, 0, WINDOW_WIDTH, 54))

        stats_text = (
            f"Level: {self.level}   |   Doors: {len(self.doors)}   |   "
            f"Wins: {self.wins}   |   Losses: {self.losses}"
        )
        stats_surf = self.font_hud.render(stats_text, True, HUD_TEXT_COLOR)
        self.screen.blit(stats_surf, (20, 14))

        hint_surf = self.font_hint.render("[R] Restart", True, (190, 200, 215))
        self.screen.blit(hint_surf, (WINDOW_WIDTH - hint_surf.get_width() - 20, 17))

        # Status / task prompt below the HUD bar
        messages = {
            "COIN_TOSS": ("Watch carefully! The robot tosses the coin into a door...", (45, 55, 72)),
            "MONSTERS_HIDE": ("Monsters are hiding inside the remaining doors!", (45, 55, 72)),
            "SHUFFLING": ("Keep your eyes on the coin door!", (45, 55, 72)),
            "PLAYER_CHOICE": ("Move the robot with the mouse and CLICK a door to open it!", (25, 95, 160)),
            "APPROACH_DOOR": ("Opening the selected door...", (45, 55, 72)),
            "REVEAL_WIN": (
                f"You found the coin! Click or press SPACE for Level {self.level + 1}",
                WIN_COLOR,
            ),
            "REVEAL_LOSE": (
                "A monster attacked you! Click or press SPACE to retry level",
                LOSE_COLOR,
            ),
        }
        msg_text, msg_color = messages[self.state]
        msg_surf = self.font_status.render(msg_text, True, msg_color)
        self.screen.blit(msg_surf, (WINDOW_WIDTH / 2 - msg_surf.get_width() / 2, 68))

    def draw_doors(self):
        mx, my = pygame.mouse.get_pos()
        hovered_door = self.get_door_at(mx, my) if self.state == "PLAYER_CHOICE" else None

        for door in self.doors:
            self.screen.blit(self.door_img, (door.x, door.y))

            # Draw dark interior when opened while keeping the "ULOS" label and frame visible
            if door.opened:
                inner_rect = pygame.Rect(
                    int(door.x + 6),
                    int(door.y + 18),
                    door.width - 12,
                    door.height - 22,
                )
                pygame.draw.rect(self.screen, OPEN_DOOR_INNER, inner_rect)

            if door is hovered_door:
                pygame.draw.rect(self.screen, HIGHLIGHT_COLOR, door.rect().inflate(8, 8), 3)

    def draw_entities(self):
        # Monsters running to doors during the hiding phase
        if self.state == "MONSTERS_HIDE":
            for monster in self.monsters:
                if not monster.hidden:
                    self.screen.blit(self.monster_img, (monster.x, monster.y))

        # Robot sprite
        self.screen.blit(self.robot_img, (self.robot_x, self.robot_y))

        # Coin during toss or victory jump
        if self.state in ("COIN_TOSS", "REVEAL_WIN"):
            self.screen.blit(self.coin_img, (self.coin_pos[0], self.coin_pos[1]))

        # On loss: reveal missed coin in its door and draw attacking monster on top of robot
        if self.state == "REVEAL_LOSE":
            if self.coin_door.opened:
                cx, cy = self.coin_door.center()
                self.screen.blit(
                    self.coin_img,
                    (cx - self.coin_w / 2, cy - self.coin_h / 2 + 4),
                )
            self.screen.blit(self.monster_img, (self.attacker_pos[0], self.attacker_pos[1]))


if __name__ == "__main__":
    game = ShellGame()
    game.main_loop()