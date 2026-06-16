"""Fullscreen Tetris game implemented with pygame.

Run with:
    python tetris.py

Controls:
    Left/Right  - move piece
    Down        - soft drop
    Up / X      - rotate clockwise
    Z           - rotate counter-clockwise
    Space       - hard drop
    P           - pause
    Esc         - quit
"""

from __future__ import annotations

import math
import random
import struct
from dataclasses import dataclass
from typing import Iterable

import pygame

BOARD_WIDTH = 10
BOARD_HEIGHT = 20
FPS = 60
LOCK_DELAY_MS = 500
BASE_FALL_MS = 650
MIN_FALL_MS = 90

# Exactly five block colours, as requested. Pieces receive a random colour from
# this palette, so a completed row can consist of one colour and award a bonus.
BLOCK_COLORS = [
    (239, 83, 80),   # red
    (66, 165, 245),  # blue
    (102, 187, 106), # green
    (255, 202, 40),  # yellow
    (171, 71, 188),  # purple
]
BACKGROUND = (13, 17, 23)
PANEL = (22, 27, 34)
GRID = (48, 54, 61)
TEXT = (240, 246, 252)
GHOST = (125, 133, 144)

SHAPES = {
    "I": [(0, 1), (1, 1), (2, 1), (3, 1)],
    "O": [(1, 0), (2, 0), (1, 1), (2, 1)],
    "T": [(1, 0), (0, 1), (1, 1), (2, 1)],
    "S": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "J": [(0, 0), (0, 1), (1, 1), (2, 1)],
    "L": [(2, 0), (0, 1), (1, 1), (2, 1)],
}


@dataclass
class Piece:
    name: str
    blocks: list[tuple[int, int]]
    x: int
    y: int
    color: tuple[int, int, int]

    def cells(self, dx: int = 0, dy: int = 0, blocks: Iterable[tuple[int, int]] | None = None) -> list[tuple[int, int]]:
        shape = self.blocks if blocks is None else blocks
        return [(self.x + bx + dx, self.y + by + dy) for bx, by in shape]

    def rotated(self, clockwise: bool = True) -> list[tuple[int, int]]:
        if self.name == "O":
            return self.blocks[:]
        if clockwise:
            rotated = [(y, 3 - x) for x, y in self.blocks]
        else:
            rotated = [(3 - y, x) for x, y in self.blocks]
        min_x = min(x for x, _ in rotated)
        min_y = min(y for _, y in rotated)
        return [(x - min_x, y - min_y) for x, y in rotated]


class Tetris:
    def __init__(self) -> None:
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.mixer.init()
        info = pygame.display.Info()
        self.screen = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN)
        pygame.display.set_caption("Tetris")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 28, bold=True)
        self.small_font = pygame.font.SysFont("arial", 20)
        self.big_font = pygame.font.SysFont("arial", 74, bold=True)

        self.cell_size = max(22, min(info.current_w // 32, info.current_h // 24))
        self.board_px = (BOARD_WIDTH * self.cell_size, BOARD_HEIGHT * self.cell_size)
        self.board_origin = ((info.current_w - self.board_px[0]) // 2 - self.cell_size * 3, (info.current_h - self.board_px[1]) // 2)
        self.panel_rect = pygame.Rect(
            self.board_origin[0] + self.board_px[0] + self.cell_size,
            self.board_origin[1],
            self.cell_size * 8,
            self.board_px[1],
        )

        self.line_sound = self._make_sound([(880, 0.055), (1320, 0.055), (1760, 0.08)], volume=0.55)
        self.game_over_sound = self._make_sound([(220, 0.2), (165, 0.25), (110, 0.35)], volume=0.45)
        self.music = self._make_music_loop()
        self.music.play(loops=-1)

        self.reset()

    def reset(self) -> None:
        self.board: list[list[tuple[int, int, int] | None]] = [[None for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]
        self.score = 0
        self.lines = 0
        self.level = 1
        self.paused = False
        self.game_over = False
        self.next_piece = self._new_piece()
        self.current = self._new_piece()
        self.fall_timer = 0
        self.lock_started: int | None = None

    def _new_piece(self) -> Piece:
        name = random.choice(list(SHAPES))
        return Piece(name, SHAPES[name][:], BOARD_WIDTH // 2 - 2, -1, random.choice(BLOCK_COLORS))

    def _make_sound(self, notes: list[tuple[int, float]], volume: float) -> pygame.mixer.Sound:
        sample_rate = 44100
        samples = bytearray()
        for freq, duration in notes:
            count = int(sample_rate * duration)
            for i in range(count):
                envelope = max(0.0, 1.0 - i / count)
                wave = math.sin(2 * math.pi * freq * i / sample_rate)
                samples.extend(struct.pack("<h", int(32767 * volume * envelope * wave)))
        return pygame.mixer.Sound(buffer=bytes(samples))

    def _make_music_loop(self) -> pygame.mixer.Sound:
        melody = [330, 247, 262, 294, 262, 247, 220, 220, 262, 330, 294, 262, 247]
        notes = [(freq, 0.22) for freq in melody]
        return self._make_sound(notes, volume=0.18)

    def valid(self, cells: Iterable[tuple[int, int]]) -> bool:
        for x, y in cells:
            if x < 0 or x >= BOARD_WIDTH or y >= BOARD_HEIGHT:
                return False
            if y >= 0 and self.board[y][x] is not None:
                return False
        return True

    def move(self, dx: int, dy: int) -> bool:
        if self.valid(self.current.cells(dx, dy)):
            self.current.x += dx
            self.current.y += dy
            self.lock_started = None
            return True
        return False

    def rotate(self, clockwise: bool = True) -> None:
        blocks = self.current.rotated(clockwise)
        for kick in (0, -1, 1, -2, 2):
            if self.valid(self.current.cells(kick, 0, blocks)):
                self.current.blocks = blocks
                self.current.x += kick
                self.lock_started = None
                return

    def hard_drop(self) -> None:
        while self.move(0, 1):
            self.score += 1
        self.lock_piece()

    def lock_piece(self) -> None:
        for x, y in self.current.cells():
            if y < 0:
                self.end_game()
                return
            self.board[y][x] = self.current.color
        self.clear_lines()
        self.current = self.next_piece
        self.next_piece = self._new_piece()
        self.lock_started = None
        if not self.valid(self.current.cells()):
            self.end_game()

    def clear_lines(self) -> None:
        full_rows = [i for i, row in enumerate(self.board) if all(row)]
        if not full_rows:
            return

        uniform_rows = 0
        for index in full_rows:
            row = self.board[index]
            colors = {cell for cell in row if cell is not None}
            if len(colors) == 1:
                uniform_rows += 1

        remaining = [row for i, row in enumerate(self.board) if i not in full_rows]
        self.board = [[None for _ in range(BOARD_WIDTH)] for _ in full_rows] + remaining

        cleared = len(full_rows)
        if cleared == 1:
            points = 5 if uniform_rows else 1
        else:
            points = 2 ** cleared + uniform_rows * 4
        self.score += points
        self.lines += cleared
        self.level = 1 + self.lines // 10
        self.line_sound.play()

    def end_game(self) -> None:
        self.game_over = True
        self.music.stop()
        self.game_over_sound.play()

    def ghost_cells(self) -> list[tuple[int, int]]:
        dy = 0
        while self.valid(self.current.cells(0, dy + 1)):
            dy += 1
        return self.current.cells(0, dy)

    def update(self, dt: int) -> None:
        if self.paused or self.game_over:
            return
        self.fall_timer += dt
        fall_ms = max(MIN_FALL_MS, BASE_FALL_MS - (self.level - 1) * 45)
        if self.fall_timer >= fall_ms:
            self.fall_timer = 0
            if not self.move(0, 1):
                now = pygame.time.get_ticks()
                if self.lock_started is None:
                    self.lock_started = now
                elif now - self.lock_started >= LOCK_DELAY_MS:
                    self.lock_piece()

    def draw_cell(self, x: int, y: int, color: tuple[int, int, int], inset: int = 2) -> None:
        px = self.board_origin[0] + x * self.cell_size
        py = self.board_origin[1] + y * self.cell_size
        rect = pygame.Rect(px + inset, py + inset, self.cell_size - 2 * inset, self.cell_size - 2 * inset)
        pygame.draw.rect(self.screen, color, rect, border_radius=5)
        highlight = tuple(min(255, c + 45) for c in color)
        pygame.draw.line(self.screen, highlight, rect.topleft, rect.topright, 2)
        pygame.draw.line(self.screen, highlight, rect.topleft, rect.bottomleft, 2)

    def draw_text(self, text: str, x: int, y: int, font: pygame.font.Font | None = None, color: tuple[int, int, int] = TEXT) -> None:
        surface = (font or self.small_font).render(text, True, color)
        self.screen.blit(surface, (x, y))

    def draw(self) -> None:
        self.screen.fill(BACKGROUND)
        board_rect = pygame.Rect(*self.board_origin, *self.board_px)
        pygame.draw.rect(self.screen, PANEL, board_rect, border_radius=8)
        for x in range(BOARD_WIDTH + 1):
            px = self.board_origin[0] + x * self.cell_size
            pygame.draw.line(self.screen, GRID, (px, self.board_origin[1]), (px, self.board_origin[1] + self.board_px[1]))
        for y in range(BOARD_HEIGHT + 1):
            py = self.board_origin[1] + y * self.cell_size
            pygame.draw.line(self.screen, GRID, (self.board_origin[0], py), (self.board_origin[0] + self.board_px[0], py))

        for y, row in enumerate(self.board):
            for x, color in enumerate(row):
                if color:
                    self.draw_cell(x, y, color)

        if not self.game_over:
            for x, y in self.ghost_cells():
                if y >= 0:
                    self.draw_cell(x, y, GHOST, inset=8)
            for x, y in self.current.cells():
                if y >= 0:
                    self.draw_cell(x, y, self.current.color)

        pygame.draw.rect(self.screen, PANEL, self.panel_rect, border_radius=10)
        x = self.panel_rect.x + 24
        y = self.panel_rect.y + 24
        self.draw_text("TETRIS", x, y, self.font)
        self.draw_text(f"Punkte: {self.score}", x, y + 60)
        self.draw_text(f"Zeilen: {self.lines}", x, y + 92)
        self.draw_text(f"Level: {self.level}", x, y + 124)
        self.draw_text("Nächster Stein:", x, y + 180)
        for bx, by in self.next_piece.blocks:
            rect = pygame.Rect(x + bx * self.cell_size, y + 220 + by * self.cell_size, self.cell_size - 4, self.cell_size - 4)
            pygame.draw.rect(self.screen, self.next_piece.color, rect, border_radius=5)

        help_y = self.panel_rect.bottom - 190
        for line in ["←/→ bewegen", "↓ schneller", "↑/X drehen", "Z zurückdrehen", "Leertaste fallen", "P Pause", "Esc Ende"]:
            self.draw_text(line, x, help_y)
            help_y += 24

        if self.paused:
            self.overlay("PAUSE", "P drücken zum Fortsetzen")
        if self.game_over:
            self.overlay("SPIEL VORBEI", f"Endstand: {self.score} Punkte  |  R Neustart  |  Esc Ende")
        pygame.display.flip()

    def overlay(self, title: str, subtitle: str) -> None:
        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))
        title_surface = self.big_font.render(title, True, TEXT)
        sub_surface = self.font.render(subtitle, True, TEXT)
        cx = self.screen.get_width() // 2
        cy = self.screen.get_height() // 2
        self.screen.blit(title_surface, title_surface.get_rect(center=(cx, cy - 45)))
        self.screen.blit(sub_surface, sub_surface.get_rect(center=(cx, cy + 35)))

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_ESCAPE:
                return False
            if self.game_over:
                if event.key == pygame.K_r:
                    self.music.play(loops=-1)
                    self.reset()
                continue
            if event.key == pygame.K_p:
                self.paused = not self.paused
            elif not self.paused:
                if event.key == pygame.K_LEFT:
                    self.move(-1, 0)
                elif event.key == pygame.K_RIGHT:
                    self.move(1, 0)
                elif event.key == pygame.K_DOWN:
                    if self.move(0, 1):
                        self.score += 1
                elif event.key in (pygame.K_UP, pygame.K_x):
                    self.rotate(True)
                elif event.key == pygame.K_z:
                    self.rotate(False)
                elif event.key == pygame.K_SPACE:
                    self.hard_drop()
        return True

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS)
            running = self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    Tetris().run()
