import json
import random
from pathlib import Path

import pygame
import pymunk


BASE_DIR = Path(__file__).resolve().parent
SCENES_DIR = BASE_DIR / "scenes"
SIDEBAR_WIDTH = 330
HEADER_HEIGHT = 74
FOOTER_HEIGHT = 30
FIXED_STEP = 1 / 120
BACKGROUND = (10, 16, 29)
PANEL = (16, 25, 42)
PANEL_ALT = (21, 32, 52)
BORDER = (39, 54, 78)
TEXT = (226, 235, 248)
MUTED = (135, 153, 179)
ACCENT = (76, 194, 255)
ACCENT_DARK = (30, 118, 170)
ORANGE = (255, 174, 91)
GREEN = (100, 220, 169)


class PhysicsObject:
    def __init__(self, name, kind, body, shape, color, width=0, height=0, radius=0):
        self.name = name
        self.kind = kind
        self.body = body
        self.shape = shape
        self.color = tuple(color)
        self.width = width
        self.height = height
        self.radius = radius
        self.initial_position = tuple(body.position)
        self.initial_angle = body.angle
        self.initial_velocity = tuple(body.velocity)
        self.initial_angular_velocity = body.angular_velocity

    @property
    def is_static(self):
        return self.body.body_type == pymunk.Body.STATIC


class OrbitLab:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("OrbitLab | 2D Physics Sandbox")
        self.screen = pygame.display.set_mode((1440, 900), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("segoeui", 16)
        self.font_small = pygame.font.SysFont("segoeui", 13)
        self.font_large = pygame.font.SysFont("segoeui", 27, bold=True)
        self.space = pymunk.Space()
        self.space.gravity = (0, 950)
        self.mouse_body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        self.space.add(self.mouse_body)
        self.objects = []
        self.next_id = 1
        self.selected = None
        self.active_tool = "select"
        self.drag_constraint = None
        self.wall_start = None
        self.slider_drag = None
        self.ui_controls = []
        self.header_buttons = []
        self.paused = False
        self.single_step = False
        self.accumulator = 0.0
        self.gravity_y = 950.0
        self.force_strength = 700.0
        self.scene_name = "Gravity"
        self.status_message = "Ready. Select an object or choose a tool."
        self.status_time = pygame.time.get_ticks()
        self.canvas_rect = pygame.Rect(0, HEADER_HEIGHT, 1110, 796)
        self.running = True
        self.load_preset("gravity")

    def canvas_size(self):
        width, height = self.screen.get_size()
        return max(100, width - SIDEBAR_WIDTH), max(100, height - HEADER_HEIGHT - FOOTER_HEIGHT)

    def screen_to_world(self, point):
        return float(point[0]), float(point[1] - HEADER_HEIGHT)

    def world_to_screen(self, point):
        return int(point[0]), int(point[1] + HEADER_HEIGHT)

    def set_status(self, message):
        self.status_message = message
        self.status_time = pygame.time.get_ticks()

    def next_name(self, kind):
        number = self.next_id
        self.next_id += 1
        label = {"circle": "Circle", "rectangle": "Box", "wall": "Wall"}.get(kind, "Object")
        return f"{label} {number:02d}"

    def add_dynamic(self, kind, position, width, height, radius, mass, color, friction, elasticity, angle=0, velocity=(0, 0), angular_velocity=0, name=None):
        if kind == "circle":
            moment = pymunk.moment_for_circle(mass, 0, radius)
            body = pymunk.Body(mass, moment)
            shape = pymunk.Circle(body, radius)
        else:
            moment = pymunk.moment_for_box(mass, (width, height))
            body = pymunk.Body(mass, moment)
            shape = pymunk.Poly.create_box(body, (width, height))
        body.position = position
        body.angle = angle
        body.velocity = velocity
        body.angular_velocity = angular_velocity
        shape.friction = friction
        shape.elasticity = elasticity
        self.space.add(body, shape)
        obj = PhysicsObject(name or self.next_name(kind), kind, body, shape, color, width, height, radius)
        self.objects.append(obj)
        return obj

    def add_wall(self, position, width, height, color=(84, 108, 143), friction=0.85, elasticity=0.12, angle=0, name=None):
        body = pymunk.Body(body_type=pymunk.Body.STATIC)
        body.position = position
        body.angle = angle
        shape = pymunk.Poly.create_box(body, (width, height))
        shape.friction = friction
        shape.elasticity = elasticity
        self.space.add(body, shape)
        obj = PhysicsObject(name or self.next_name("wall"), "wall", body, shape, color, width, height, 0)
        self.objects.append(obj)
        return obj

    def spawn_object(self, kind):
        width, height = self.canvas_size()
        position = (width * 0.5 + random.randint(-65, 65), height * 0.18 + random.randint(-25, 25))
        color = random.choice([
            (80, 190, 255),
            (255, 174, 91),
            (133, 224, 174),
            (187, 157, 255),
            (255, 128, 151),
        ])
        if kind == "circle":
            radius = random.randint(20, 31)
            obj = self.add_dynamic(kind, position, 0, 0, radius, 2.5, color, 0.55, 0.48)
        else:
            box_width = random.randint(48, 76)
            box_height = random.randint(38, 62)
            obj = self.add_dynamic("rectangle", position, box_width, box_height, 0, 3.0, color, 0.58, 0.32, angle=random.uniform(-0.2, 0.2))
        self.select_object(obj)
        self.set_status(f"{obj.name} added to the scene.")
        self.active_tool = "select"

    def select_object(self, obj):
        self.selected = obj
        if obj:
            self.set_status(f"Selected {obj.name}. Adjust its material and mass in the inspector.")

    def hit_test(self, point):
        for obj in reversed(self.objects):
            try:
                if obj.shape.point_query(point).distance <= 0:
                    return obj
            except Exception:
                continue
        return None

    def detach_drag(self):
        if self.drag_constraint is not None:
            try:
                self.space.remove(self.drag_constraint)
            except Exception:
                pass
            self.drag_constraint = None

    def delete_selected(self):
        if self.selected is None:
            return
        self.detach_drag()
        obj = self.selected
        try:
            self.space.remove(obj.shape, obj.body)
        except Exception:
            pass
        if obj in self.objects:
            self.objects.remove(obj)
        self.selected = None
        self.set_status(f"{obj.name} deleted.")

    def reset_simulation(self):
        self.detach_drag()
        for obj in self.objects:
            if obj.is_static:
                continue
            obj.body.position = obj.initial_position
            obj.body.angle = obj.initial_angle
            obj.body.velocity = obj.initial_velocity
            obj.body.angular_velocity = obj.initial_angular_velocity
            obj.body.force = (0, 0)
            obj.body.torque = 0
            obj.body.activate()
        self.accumulator = 0
        self.paused = False
        self.single_step = False
        self.set_status("Simulation reset to the scene's starting positions.")

    def apply_force(self, direction):
        if self.selected is None or self.selected.is_static:
            self.set_status("Select a dynamic object before applying a force.")
            return
        vectors = {
            "up": (0, -self.force_strength),
            "right": (self.force_strength, 0),
            "left": (-self.force_strength, 0),
            "down": (0, self.force_strength),
        }
        self.selected.body.apply_force_at_local_point(vectors[direction], (0, 0))
        self.set_status(f"Applied {direction} force to {self.selected.name}.")

    def update_mass(self, value):
        obj = self.selected
        if obj is None or obj.is_static:
            return
        obj.body.mass = value
        if obj.kind == "circle":
            obj.body.moment = pymunk.moment_for_circle(value, 0, obj.radius)
        else:
            obj.body.moment = pymunk.moment_for_box(value, (obj.width, obj.height))
        obj.body.activate()

    def set_slider_value(self, key, value):
        if key == "gravity":
            self.gravity_y = value
            self.space.gravity = (0, value)
        elif key == "force":
            self.force_strength = value
        elif self.selected is not None:
            if key == "friction":
                self.selected.shape.friction = value
            elif key == "elasticity":
                self.selected.shape.elasticity = value
            elif key == "mass":
                self.update_mass(value)

    def clear_objects(self):
        self.detach_drag()
        for obj in list(self.objects):
            try:
                self.space.remove(obj.shape, obj.body)
            except Exception:
                pass
        self.objects.clear()
        self.selected = None
        self.next_id = 1

    def load_scene_data(self, data):
        self.clear_objects()
        width, height = self.canvas_size()
        minimum = min(width, height)
        self.gravity_y = float(data.get("gravity", 950))
        self.space.gravity = (0, self.gravity_y)
        self.scene_name = str(data.get("name", "Untitled Scene"))
        for item in data.get("objects", []):
            kind = item.get("type", "circle")
            pos = item.get("pos", [0.5, 0.5])
            position = (float(pos[0]) * width, float(pos[1]) * height)
            size = item.get("size", [0.06, 0.06])
            color = item.get("color", [100, 180, 240])
            friction = float(item.get("friction", 0.55))
            elasticity = float(item.get("elasticity", 0.35))
            angle = float(item.get("angle", 0))
            name = item.get("name")
            if kind == "wall":
                wall_width = max(12, float(size[0]) * width)
                wall_height = max(12, float(size[1]) * height)
                self.add_wall(position, wall_width, wall_height, color, friction, elasticity, angle, name)
            elif kind == "circle":
                radius = max(8, float(size[0]) * minimum * 0.5)
                mass = float(item.get("mass", 2.5))
                obj = self.add_dynamic("circle", position, 0, 0, radius, mass, color, friction, elasticity, angle, item.get("velocity", (0, 0)), float(item.get("angular_velocity", 0)), name)
                obj.initial_position = tuple(obj.body.position)
                obj.initial_angle = obj.body.angle
            else:
                box_width = max(14, float(size[0]) * width)
                box_height = max(14, float(size[1]) * height)
                mass = float(item.get("mass", 3.0))
                obj = self.add_dynamic("rectangle", position, box_width, box_height, 0, mass, color, friction, elasticity, angle, item.get("velocity", (0, 0)), float(item.get("angular_velocity", 0)), name)
                obj.initial_position = tuple(obj.body.position)
                obj.initial_angle = obj.body.angle
        self.paused = False
        self.accumulator = 0
        self.active_tool = "select"
        self.set_status(f"Loaded {self.scene_name} scene.")

    def load_preset(self, name):
        path = SCENES_DIR / f"{name}.json"
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.load_scene_data(data)
        except Exception as error:
            self.set_status(f"Could not load preset: {error}")

    def scene_to_data(self):
        width, height = self.canvas_size()
        minimum = min(width, height)
        items = []
        for obj in self.objects:
            x, y = obj.body.position
            item = {
                "type": obj.kind,
                "name": obj.name,
                "pos": [round(x / width, 6), round(y / height, 6)],
                "angle": round(obj.body.angle, 6),
                "color": list(obj.color),
                "friction": round(float(obj.shape.friction), 4),
                "elasticity": round(float(obj.shape.elasticity), 4),
            }
            if obj.kind == "circle":
                item["size"] = [round(obj.radius * 2 / minimum, 6), round(obj.radius * 2 / minimum, 6)]
            else:
                item["size"] = [round(obj.width / width, 6), round(obj.height / height, 6)]
            if not obj.is_static:
                item["mass"] = round(float(obj.body.mass), 4)
                item["velocity"] = [round(float(obj.body.velocity.x), 4), round(float(obj.body.velocity.y), 4)]
                item["angular_velocity"] = round(float(obj.body.angular_velocity), 4)
            items.append(item)
        return {"name": self.scene_name, "gravity": self.gravity_y, "objects": items}

    def save_scene(self):
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.asksaveasfilename(
                title="Save OrbitLab Scene",
                defaultextension=".json",
                initialfile=f"{self.scene_name.lower().replace(' ', '_')}.json",
                filetypes=[("OrbitLab scene", "*.json"), ("All files", "*.*")]
            )
            root.destroy()
            if not path:
                return
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(self.scene_to_data(), handle, indent=2)
            self.set_status(f"Scene saved to {Path(path).name}.")
        except Exception as error:
            self.set_status(f"Save failed: {error}")

    def open_scene(self):
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.askopenfilename(
                title="Load OrbitLab Scene",
                filetypes=[("OrbitLab scene", "*.json"), ("All files", "*.*")]
            )
            root.destroy()
            if not path:
                return
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.load_scene_data(data)
        except Exception as error:
            self.set_status(f"Load failed: {error}")

    def perform_action(self, action):
        if action == "circle":
            self.spawn_object("circle")
        elif action == "box":
            self.spawn_object("rectangle")
        elif action == "wall":
            self.active_tool = "select" if self.active_tool == "wall" else "wall"
            self.set_status("Drag on the canvas to create a static wall." if self.active_tool == "wall" else "Selection tool active.")
        elif action == "pause":
            self.paused = not self.paused
            self.set_status("Simulation paused." if self.paused else "Simulation resumed.")
        elif action == "step":
            if not self.paused:
                self.paused = True
            self.single_step = True
            self.set_status("Advanced one simulation frame.")
        elif action == "reset":
            self.reset_simulation()
        elif action == "save":
            self.save_scene()
        elif action == "load":
            self.open_scene()
        elif action == "delete":
            self.delete_selected()
        elif action == "force_up":
            self.apply_force("up")
        elif action == "force_right":
            self.apply_force("right")
        elif action == "force_left":
            self.apply_force("left")
        elif action == "force_down":
            self.apply_force("down")
        elif action.startswith("preset_"):
            self.load_preset(action.replace("preset_", ""))

    def add_header_button(self, x, label, action, width, active=False):
        rect = pygame.Rect(x, 16, width, 42)
        self.header_buttons.append({"rect": rect, "action": action})
        fill = ACCENT_DARK if active else PANEL_ALT
        if action == "pause" and self.paused:
            fill = (33, 103, 86)
        pygame.draw.rect(self.screen, fill, rect, border_radius=10)
        pygame.draw.rect(self.screen, BORDER, rect, 1, border_radius=10)
        text_surface = self.font_small.render(label, True, TEXT)
        self.screen.blit(text_surface, text_surface.get_rect(center=rect.center))
        return x + width + 7

    def draw_header(self):
        width = self.screen.get_width()
        pygame.draw.rect(self.screen, (13, 21, 36), (0, 0, width, HEADER_HEIGHT))
        pygame.draw.line(self.screen, BORDER, (0, HEADER_HEIGHT - 1), (width, HEADER_HEIGHT - 1), 1)
        pygame.draw.circle(self.screen, ACCENT, (29, 36), 10, 2)
        pygame.draw.circle(self.screen, ORANGE, (29, 36), 3)
        title = self.font_large.render("ORBITLAB", True, TEXT)
        self.screen.blit(title, (48, 20))
        subtitle = self.font_small.render("PHYSICS STUDIO", True, MUTED)
        self.screen.blit(subtitle, (50, 49))
        self.header_buttons = []
        x = 190
        x = self.add_header_button(x, "Circle", "circle", 72)
        x = self.add_header_button(x, "Box", "box", 62)
        x = self.add_header_button(x, "Wall", "wall", 66, self.active_tool == "wall")
        x = self.add_header_button(x, "Pause" if not self.paused else "Resume", "pause", 78)
        x = self.add_header_button(x, "Step", "step", 60)
        x = self.add_header_button(x, "Reset", "reset", 68)
        x = self.add_header_button(x, "Save", "save", 64)
        self.add_header_button(x, "Load", "load", 64)
        scene_label = self.font_small.render(self.scene_name.upper(), True, MUTED)
        scene_rect = scene_label.get_rect()
        scene_rect.topright = (width - SIDEBAR_WIDTH - 18, 29)
        if scene_rect.left > x + 12:
            self.screen.blit(scene_label, scene_rect)

    def draw_text(self, text, position, font=None, color=TEXT):
        surface = (font or self.font).render(str(text), True, color)
        self.screen.blit(surface, position)
        return surface.get_rect(topleft=position)

    def draw_section_title(self, text, x, y):
        self.draw_text(text.upper(), (x, y), self.font_small, ACCENT)
        return y + 25

    def draw_divider(self, x, y, width):
        pygame.draw.line(self.screen, BORDER, (x, y), (x + width, y), 1)

    def draw_slider(self, label, key, value, minimum, maximum, x, y, width, enabled=True, display=None):
        self.draw_text(label, (x, y), self.font_small, MUTED if enabled else (83, 97, 119))
        shown = display if display is not None else f"{value:.2f}"
        value_surface = self.font_small.render(shown, True, TEXT if enabled else MUTED)
        self.screen.blit(value_surface, value_surface.get_rect(topright=(x + width, y)))
        track = pygame.Rect(x, y + 23, width, 5)
        pygame.draw.rect(self.screen, (42, 55, 76), track, border_radius=4)
        ratio = 0 if maximum == minimum else max(0, min(1, (value - minimum) / (maximum - minimum)))
        fill = pygame.Rect(track.x, track.y, max(3, int(track.width * ratio)), track.height)
        pygame.draw.rect(self.screen, ACCENT if enabled else (76, 88, 108), fill, border_radius=4)
        knob_x = int(track.x + track.width * ratio)
        pygame.draw.circle(self.screen, TEXT if enabled else MUTED, (knob_x, track.centery), 7)
        if enabled:
            self.ui_controls.append({
                "kind": "slider",
                "key": key,
                "rect": pygame.Rect(x, y + 12, width, 26),
                "minimum": minimum,
                "maximum": maximum
            })
        return y + 47

    def draw_panel_button(self, rect, label, action, fill=PANEL_ALT, text_color=TEXT):
        pygame.draw.rect(self.screen, fill, rect, border_radius=9)
        pygame.draw.rect(self.screen, BORDER, rect, 1, border_radius=9)
        surface = self.font_small.render(label, True, text_color)
        self.screen.blit(surface, surface.get_rect(center=rect.center))
        self.ui_controls.append({"kind": "button", "action": action, "rect": rect})

    def draw_sidebar(self):
        width, height = self.screen.get_size()
        x0 = width - SIDEBAR_WIDTH
        panel_rect = pygame.Rect(x0, HEADER_HEIGHT, SIDEBAR_WIDTH, height - HEADER_HEIGHT - FOOTER_HEIGHT)
        pygame.draw.rect(self.screen, PANEL, panel_rect)
        pygame.draw.line(self.screen, BORDER, (x0, HEADER_HEIGHT), (x0, height - FOOTER_HEIGHT), 1)
        self.ui_controls = []
        x = x0 + 20
        content_width = SIDEBAR_WIDTH - 40
        y = HEADER_HEIGHT + 18

        y = self.draw_section_title("World settings", x, y)
        self.draw_text("Gravity strength", (x, y), self.font_small, MUTED)
        y += 21
        y = self.draw_slider("Vertical gravity", "gravity", self.gravity_y, 0, 1800, x, y, content_width, True, f"{self.gravity_y:.0f} px/s²")
        self.draw_divider(x, y + 2, content_width)
        y += 17

        y = self.draw_section_title("Object inspector", x, y)
        if self.selected is None:
            self.draw_text("Nothing selected", (x, y), self.font, TEXT)
            self.draw_text("Choose a body on the canvas to edit it.", (x, y + 23), self.font_small, MUTED)
            y += 51
            enabled = False
        else:
            self.draw_text(self.selected.name, (x, y), self.font, TEXT)
            kind_label = "STATIC WALL" if self.selected.is_static else self.selected.kind.upper()
            self.draw_text(kind_label, (x, y + 22), self.font_small, MUTED)
            y += 47
            enabled = True
        if enabled:
            y = self.draw_slider("Friction", "friction", float(self.selected.shape.friction), 0, 1.5, x, y, content_width, True)
            y = self.draw_slider("Elasticity", "elasticity", float(self.selected.shape.elasticity), 0, 1.2, x, y, content_width, True)
            if not self.selected.is_static:
                y = self.draw_slider("Mass", "mass", float(self.selected.body.mass), 0.5, 20, x, y, content_width, True, f"{self.selected.body.mass:.1f} kg")
            else:
                self.draw_text("Static bodies have infinite mass.", (x, y + 2), self.font_small, MUTED)
                y += 27
            delete_rect = pygame.Rect(x, y + 1, content_width, 31)
            self.draw_panel_button(delete_rect, "DELETE SELECTED OBJECT", "delete", (57, 38, 51), (255, 155, 165))
            y += 43
        else:
            y += 5
        self.draw_divider(x, y + 1, content_width)
        y += 17

        y = self.draw_section_title("Force lab", x, y)
        y = self.draw_slider("Force strength", "force", self.force_strength, 0, 2200, x, y, content_width, True, f"{self.force_strength:.0f} N")
        button_gap = 8
        button_width = (content_width - button_gap) // 2
        self.draw_panel_button(pygame.Rect(x, y, button_width, 32), "PUSH UP ↑", "force_up")
        self.draw_panel_button(pygame.Rect(x + button_width + button_gap, y, button_width, 32), "PUSH RIGHT →", "force_right")
        self.draw_panel_button(pygame.Rect(x, y + 38, button_width, 32), "PUSH LEFT ←", "force_left")
        self.draw_panel_button(pygame.Rect(x + button_width + button_gap, y + 38, button_width, 32), "PUSH DOWN ↓", "force_down")
        y += 82
        self.draw_divider(x, y, content_width)
        y += 16

        y = self.draw_section_title("Example scenes", x, y)
        gap = 8
        preset_width = (content_width - gap) // 2
        presets = [
            ("GRAVITY", "preset_gravity"),
            ("COLLISIONS", "preset_collisions"),
            ("BOUNCING", "preset_bouncing"),
            ("MOMENTUM", "preset_momentum")
        ]
        for index, (label, action) in enumerate(presets):
            row = index // 2
            col = index % 2
            rect = pygame.Rect(x + col * (preset_width + gap), y + row * 39, preset_width, 32)
            self.draw_panel_button(rect, label, action, (25, 42, 64))
        y += 88
        self.draw_divider(x, y, content_width)
        y += 15
        self.draw_text(f"{len(self.objects)} bodies in scene", (x, y), self.font_small, TEXT)
        y += 21
        self.draw_text("Drag bodies • Delete key removes selection", (x, y), self.font_small, MUTED)
        y += 18
        self.draw_text("Wall tool: drag to draw a static barrier", (x, y), self.font_small, MUTED)

    def draw_canvas_background(self):
        self.canvas_rect = pygame.Rect(0, HEADER_HEIGHT, self.screen.get_width() - SIDEBAR_WIDTH, self.screen.get_height() - HEADER_HEIGHT - FOOTER_HEIGHT)
        pygame.draw.rect(self.screen, BACKGROUND, self.canvas_rect)
        self.screen.set_clip(self.canvas_rect)
        grid_color = (22, 32, 49)
        for x in range(0, self.canvas_rect.width, 40):
            pygame.draw.line(self.screen, grid_color, (x, self.canvas_rect.top), (x, self.canvas_rect.bottom))
        for y in range(HEADER_HEIGHT, HEADER_HEIGHT + self.canvas_rect.height, 40):
            pygame.draw.line(self.screen, grid_color, (0, y), (self.canvas_rect.width, y))
        for x, y in [(90, 120), (280, 330), (610, 180), (840, 420), (1010, 250), (430, 600)]:
            if x < self.canvas_rect.width and y < self.canvas_rect.height:
                pygame.draw.circle(self.screen, (47, 63, 86), (x, HEADER_HEIGHT + y), 1)

    def draw_object(self, obj):
        center = self.world_to_screen(obj.body.position)
        color = obj.color
        if obj.kind == "circle":
            radius = max(2, int(obj.radius))
            pygame.draw.circle(self.screen, (5, 9, 17), (center[0] + 3, center[1] + 5), radius)
            pygame.draw.circle(self.screen, color, center, radius)
            pygame.draw.circle(self.screen, tuple(max(0, channel - 45) for channel in color), center, radius, 2)
            pygame.draw.circle(self.screen, tuple(min(255, channel + 45) for channel in color), (center[0] - radius // 3, center[1] - radius // 3), max(3, radius // 5))
            tip = self.world_to_screen(obj.body.local_to_world((radius * 0.72, 0)))
            pygame.draw.line(self.screen, (245, 248, 255), center, tip, 2)
            if self.selected is obj:
                pygame.draw.circle(self.screen, ACCENT, center, radius + 6, 2)
        else:
            half_width = obj.width * 0.5
            half_height = obj.height * 0.5
            local_points = [(-half_width, -half_height), (half_width, -half_height), (half_width, half_height), (-half_width, half_height)]
            points = [self.world_to_screen(obj.body.local_to_world(point)) for point in local_points]
            shadow = [(px + 3, py + 5) for px, py in points]
            pygame.draw.polygon(self.screen, (5, 9, 17), shadow)
            pygame.draw.polygon(self.screen, color, points)
            pygame.draw.polygon(self.screen, tuple(max(0, channel - 45) for channel in color), points, 2)
            if self.selected is obj:
                pygame.draw.polygon(self.screen, ACCENT, points, 3)
        if self.selected is obj:
            label = self.font_small.render(obj.name, True, TEXT)
            self.screen.blit(label, (center[0] + 14, center[1] - 28))

    def draw_wall_preview(self):
        if self.wall_start is None:
            return
        mouse = pygame.mouse.get_pos()
        start = self.world_to_screen(self.wall_start)
        end = mouse
        rect = pygame.Rect(min(start[0], end[0]), min(start[1], end[1]), abs(end[0] - start[0]), abs(end[1] - start[1]))
        if rect.width < 2:
            rect.width = 2
        if rect.height < 2:
            rect.height = 2
        preview = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        preview.fill((76, 194, 255, 55))
        self.screen.blit(preview, rect.topleft)
        pygame.draw.rect(self.screen, ACCENT, rect, 2, border_radius=3)

    def draw_canvas(self):
        self.draw_canvas_background()
        for obj in self.objects:
            self.draw_object(obj)
        self.draw_wall_preview()
        if self.active_tool == "wall":
            hint = self.font_small.render("WALL TOOL  •  DRAG TO DRAW", True, ACCENT)
            self.screen.blit(hint, (18, HEADER_HEIGHT + 15))
        self.screen.set_clip(None)

    def draw_footer(self):
        width, height = self.screen.get_size()
        y = height - FOOTER_HEIGHT
        pygame.draw.rect(self.screen, (13, 21, 36), (0, y, width, FOOTER_HEIGHT))
        pygame.draw.line(self.screen, BORDER, (0, y), (width, y), 1)
        status = self.status_message
        if pygame.time.get_ticks() - self.status_time > 6500:
            status = "OrbitLab ready"
        self.draw_text(status, (16, y + 7), self.font_small, MUTED)
        state = "PAUSED" if self.paused else "LIVE"
        state_color = ORANGE if self.paused else GREEN
        state_surface = self.font_small.render(state, True, state_color)
        self.screen.blit(state_surface, (width - SIDEBAR_WIDTH + 20, y + 7))
        fps = self.font_small.render(f"{self.clock.get_fps():.0f} FPS", True, MUTED)
        self.screen.blit(fps, (width - 76, y + 7))

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.draw_canvas()
        self.draw_header()
        self.draw_sidebar()
        self.draw_footer()
        pygame.display.flip()

    def update_slider_from_x(self, key, x):
        control = next((item for item in self.ui_controls if item["kind"] == "slider" and item["key"] == key), None)
        if control is None:
            return
        rect = control["rect"]
        ratio = max(0, min(1, (x - rect.left) / max(1, rect.width)))
        value = control["minimum"] + ratio * (control["maximum"] - control["minimum"])
        if key in ("gravity", "force"):
            value = round(value)
        elif key == "mass":
            value = round(value * 2) / 2
        else:
            value = round(value, 2)
        self.set_slider_value(key, value)

    def handle_ui_click(self, position):
        for button in reversed(self.header_buttons):
            if button["rect"].collidepoint(position):
                self.perform_action(button["action"])
                return True
        for control in reversed(self.ui_controls):
            if control["rect"].collidepoint(position):
                if control["kind"] == "button":
                    self.perform_action(control["action"])
                elif control["kind"] == "slider":
                    self.slider_drag = control["key"]
                    self.update_slider_from_x(self.slider_drag, position[0])
                return True
        return False

    def handle_mouse_down(self, event):
        if event.button != 1:
            return
        if self.handle_ui_click(event.pos):
            return
        if not self.canvas_rect.collidepoint(event.pos):
            return
        world_point = self.screen_to_world(event.pos)
        if self.active_tool == "wall":
            self.wall_start = world_point
            return
        obj = self.hit_test(world_point)
        self.selected = obj
        if obj is not None:
            self.set_status(f"Selected {obj.name}.")
            if not obj.is_static:
                self.mouse_body.position = world_point
                local_anchor = obj.body.world_to_local(world_point)
                self.drag_constraint = pymunk.PivotJoint(self.mouse_body, obj.body, (0, 0), local_anchor)
                self.drag_constraint.max_force = 65000
                self.drag_constraint.error_bias = pow(1.0 - 0.18, 60.0)
                self.drag_constraint.max_bias = 1200
                self.space.add(self.drag_constraint)
        else:
            self.set_status("No object selected.")

    def handle_mouse_up(self, event):
        if event.button != 1:
            return
        self.slider_drag = None
        if self.drag_constraint is not None:
            self.detach_drag()
        if self.wall_start is not None:
            end = self.screen_to_world(event.pos)
            x1, y1 = self.wall_start
            x2, y2 = end
            width = max(18, abs(x2 - x1))
            height = max(18, abs(y2 - y1))
            center = ((x1 + x2) * 0.5, (y1 + y2) * 0.5)
            self.add_wall(center, width, height)
            self.wall_start = None
            self.active_tool = "select"
            self.set_status("Static wall created.")

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode((max(1100, event.w), max(700, event.h)), pygame.RESIZABLE)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.handle_mouse_down(event)
        elif event.type == pygame.MOUSEBUTTONUP:
            self.handle_mouse_up(event)
        elif event.type == pygame.MOUSEMOTION:
            if self.slider_drag:
                self.update_slider_from_x(self.slider_drag, event.pos[0])
            if self.drag_constraint is not None:
                self.mouse_body.position = self.screen_to_world(event.pos)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.active_tool = "select"
                self.wall_start = None
                self.slider_drag = None
                self.detach_drag()
            elif event.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
                self.delete_selected()
            elif event.key == pygame.K_SPACE:
                self.perform_action("pause")
            elif event.key == pygame.K_c:
                self.spawn_object("circle")
            elif event.key == pygame.K_r:
                self.spawn_object("rectangle")
            elif event.key == pygame.K_w:
                self.perform_action("wall")

    def step_physics(self, elapsed):
        if self.paused:
            if self.single_step:
                self.space.step(FIXED_STEP)
                self.single_step = False
            return
        self.accumulator += min(elapsed, 0.05)
        while self.accumulator >= FIXED_STEP:
            self.space.step(FIXED_STEP)
            self.accumulator -= FIXED_STEP

    def run(self):
        while self.running:
            elapsed = self.clock.tick(120) / 1000
            for event in pygame.event.get():
                self.handle_event(event)
            self.step_physics(elapsed)
            self.draw()
        self.detach_drag()
        pygame.quit()


def main():
    try:
        app = OrbitLab()
        app.run()
    except Exception as error:
        pygame.quit()
        print(f"OrbitLab could not start: {error}")
        raise


if __name__ == "__main__":
    main()
