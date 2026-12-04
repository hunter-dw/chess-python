import asyncio
import os
import random

import pygame

pygame.init()
pygame.font.init()

# ---------------------------------------------------------------- Экран
WIDTH, HEIGHT = 950, 700
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Шахматы (Chess)")

# ---------------------------------------------------------------- Цвета
COLOR_BG = (34, 40, 49)
COLOR_CARD = (45, 52, 63)
COLOR_TEXT = (238, 238, 238)
COLOR_BTN = (0, 173, 181)
COLOR_BTN_HOVER = (0, 216, 227)
COLOR_ACCENT = (255, 211, 105)
COLOR_DANGER = (255, 75, 75)

COLOR_LIGHT_SQ = (240, 217, 181)
COLOR_DARK_SQ = (181, 136, 99)
COLOR_BOARD_BG = (28, 33, 41)

COLOR_WHITE_PIECE = (250, 250, 250)
COLOR_BLACK_PIECE = (15, 15, 15)

# ---------------------------------------------------------------- Шрифты
# В браузере нет системных шрифтов. Положите DejaVuSans.ttf рядом с main.py:
# в нём есть и кириллица, и шахматные символы.
FONT_FILE = "DejaVuSans.ttf"


def load_font(size, bold=False, symbols=False):
    if os.path.exists(FONT_FILE):
        return pygame.font.Font(FONT_FILE, size)
    name = "Segoe UI Symbol" if symbols else "Segoe UI"
    return pygame.font.SysFont(name, size, bold=bold)


FONT_TITLE = load_font(38, bold=True)
FONT_BTN = load_font(18, bold=True)
FONT_SUB = load_font(18)
FONT_PIECE = load_font(52, symbols=True)

UNICODE_PIECES = {
    'K': '♚', 'Q': '♛', 'R': '♜', 'B': '♝', 'N': '♞', 'P': '♟',
    'k': '♚', 'q': '♛', 'r': '♜', 'b': '♝', 'n': '♞', 'p': '♟',
}

PIECE_VALUES = {
    'P': 10, 'N': 30, 'B': 30, 'R': 50, 'Q': 90, 'K': 900,
    'p': -10, 'n': -30, 'b': -30, 'r': -50, 'q': -90, 'k': -900
}

SQ = 70  # размер клетки

# ---------------------------------------------------------------- Кэш поверхностей


def make_overlay(color):
    s = pygame.Surface((SQ, SQ), pygame.SRCALPHA)
    s.fill(color)
    return s


OVERLAY_SELECTED = make_overlay((255, 255, 100, 150))
OVERLAY_VALID = make_overlay((100, 255, 100, 150))
OVERLAY_CHECK = make_overlay((255, 0, 0, 180))
OVERLAY_DOT = make_overlay((100, 255, 100, 150))
pygame.draw.circle(OVERLAY_DOT, (0, 0, 0, 90), (SQ // 2, SQ // 2), 8)

PIECE_CACHE = {}


def get_piece_surface(piece):
    if piece in PIECE_CACHE:
        return PIECE_CACHE[piece]
    symbol = UNICODE_PIECES[piece]
    is_white = piece.isupper()
    main_color = COLOR_WHITE_PIECE if is_white else COLOR_BLACK_PIECE
    outline_color = (20, 20, 20) if is_white else (230, 230, 230)
    w, h = FONT_PIECE.size(symbol)
    surf = pygame.Surface((w + 6, h + 6), pygame.SRCALPHA)
    center = surf.get_rect().center
    outline = FONT_PIECE.render(symbol, True, outline_color)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        surf.blit(outline, outline.get_rect(center=(center[0] + dx, center[1] + dy)))
    main = FONT_PIECE.render(symbol, True, main_color)
    surf.blit(main, main.get_rect(center=center))
    PIECE_CACHE[piece] = surf
    return surf


# ---------------------------------------------------------------- Кнопка
class Button:
    def __init__(self, x, y, width, height, text, callback, color=COLOR_BTN):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.callback = callback
        self.color = color
        self.is_hovered = False

    def draw(self, surface):
        draw_color = COLOR_BTN_HOVER if self.is_hovered else self.color
        shadow_rect = pygame.Rect(self.rect.x + 3, self.rect.y + 3, self.rect.width, self.rect.height)
        pygame.draw.rect(surface, (20, 24, 30), shadow_rect, border_radius=10)
        pygame.draw.rect(surface, draw_color, self.rect, border_radius=10)
        text_surf = FONT_BTN.render(self.text, True, (20, 24, 30) if self.is_hovered else COLOR_TEXT)
        surface.blit(text_surf, text_surf.get_rect(center=self.rect.center))

    def check_hover(self, pos):
        self.is_hovered = self.rect.collidepoint(pos)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.callback:
                self.callback()
                return True
        return False


# ---------------------------------------------------------------- Доска
class ChessBoard:
    def __init__(self, x_offset, y_offset, sq_size=SQ):
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.sq_size = sq_size
        self.grid = self.get_initial_board()
        self.selected_sq = None
        self.valid_moves = []
        self.white_to_move = True
        self.game_over = False
        self.winner = None
        self.king_pos = {'W': (7, 4), 'B': (0, 4)}
        self.is_check = False
        self.moved_status = {
            'K': False, 'k': False,
            'R_left': False, 'R_right': False,
            'r_left': False, 'r_right': False
        }

    def clone(self):
        nb = ChessBoard.__new__(ChessBoard)
        nb.x_offset = self.x_offset
        nb.y_offset = self.y_offset
        nb.sq_size = self.sq_size
        nb.grid = [row[:] for row in self.grid]
        nb.selected_sq = None
        nb.valid_moves = []
        nb.white_to_move = self.white_to_move
        nb.game_over = self.game_over
        nb.winner = self.winner
        nb.king_pos = self.king_pos.copy()
        nb.is_check = self.is_check
        nb.moved_status = self.moved_status.copy()
        return nb

    def get_initial_board(self):
        board = [[None for _ in range(8)] for _ in range(8)]
        back_rank = ['r', 'n', 'b', 'q', 'k', 'b', 'n', 'r']
        for c in range(8):
            board[0][c] = back_rank[c]
            board[1][c] = 'p'
        back_rank_w = ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R']
        for c in range(8):
            board[7][c] = back_rank_w[c]
            board[6][c] = 'P'
        return board

    def handle_click(self, pos):
        if self.game_over:
            return
        x, y = pos
        col = (x - self.x_offset) // self.sq_size
        row = (y - self.y_offset) // self.sq_size
        if 0 <= col < 8 and 0 <= row < 8:
            if self.selected_sq and (row, col) in self.valid_moves:
                self.execute_move(self.selected_sq, (row, col))
                self.selected_sq = None
                self.valid_moves = []
                self.check_game_status()
            else:
                piece = self.grid[row][col]
                if piece and piece.isupper() == self.white_to_move:
                    self.selected_sq = (row, col)
                    self.valid_moves = self.get_filtered_valid_moves(row, col)
                else:
                    self.selected_sq = None
                    self.valid_moves = []

    def execute_move(self, start, end):
        sr, sc = start
        er, ec = end
        piece = self.grid[sr][sc]

        # Рокировка: король прыгает на 2 клетки, ладья переносится
        if piece.upper() == 'K' and abs(ec - sc) == 2:
            rook_col = 0 if ec < sc else 7
            new_rook_col = 3 if ec < sc else 5
            self.grid[er][new_rook_col] = self.grid[er][rook_col]
            self.grid[er][rook_col] = None

        # Статусы для рокировки (ладья ушла или была съедена)
        if piece == 'K':
            self.moved_status['K'] = True
        if piece == 'k':
            self.moved_status['k'] = True
        corners = {(7, 0): 'R_left', (7, 7): 'R_right', (0, 0): 'r_left', (0, 7): 'r_right'}
        for sq in (start, end):
            if sq in corners:
                self.moved_status[corners[sq]] = True

        self.grid[er][ec] = piece
        self.grid[sr][sc] = None

        if piece.upper() == 'K':
            self.king_pos['W' if piece.isupper() else 'B'] = (er, ec)

        if piece == 'P' and er == 0:
            self.grid[er][ec] = 'Q'
        if piece == 'p' and er == 7:
            self.grid[er][ec] = 'q'

        self.white_to_move = not self.white_to_move
        kr, kc = self.king_pos['W' if self.white_to_move else 'B']
        self.is_check = self.is_square_attacked(kr, kc, not self.white_to_move)

    def get_raw_moves(self, r, c, grid=None, include_castling=True):
        if grid is None:
            grid = self.grid
        piece = grid[r][c]
        if not piece:
            return []
        moves = []
        p_type = piece.lower()
        is_white = piece.isupper()

        if p_type == 'p':
            direction = -1 if is_white else 1
            if 0 <= r + direction < 8 and grid[r + direction][c] is None:
                moves.append((r + direction, c))
                start_row = 6 if is_white else 1
                if r == start_row and grid[r + 2 * direction][c] is None:
                    moves.append((r + 2 * direction, c))
            for dc in (-1, 1):
                nr, nc = r + direction, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    target = grid[nr][nc]
                    if target and target.isupper() != is_white:
                        moves.append((nr, nc))
        elif p_type == 'r':
            moves.extend(self.get_linear_moves(r, c, ROOK_DIRS, is_white, grid))
        elif p_type == 'b':
            moves.extend(self.get_linear_moves(r, c, BISHOP_DIRS, is_white, grid))
        elif p_type == 'q':
            moves.extend(self.get_linear_moves(r, c, ROOK_DIRS + BISHOP_DIRS, is_white, grid))
        elif p_type == 'n':
            for dr, dc in KNIGHT_JUMPS:
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    target = grid[nr][nc]
                    if target is None or target.isupper() != is_white:
                        moves.append((nr, nc))
        elif p_type == 'k':
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        target = grid[nr][nc]
                        if target is None or target.isupper() != is_white:
                            moves.append((nr, nc))
            if include_castling and grid is self.grid:
                moves.extend(self.get_castling_moves(r, c, is_white))

        return moves

    def get_castling_moves(self, r, c, is_white):
        moves = []
        if self.is_check:
            return moves
        g = self.grid
        if is_white:
            if r == 7 and c == 4 and g[7][4] == 'K' and not self.moved_status['K']:
                if (not self.moved_status['R_right'] and g[7][7] == 'R'
                        and g[7][5] is None and g[7][6] is None):
                    if not self.is_square_attacked(7, 5, False) and not self.is_square_attacked(7, 6, False):
                        moves.append((7, 6))
                if (not self.moved_status['R_left'] and g[7][0] == 'R'
                        and g[7][1] is None and g[7][2] is None and g[7][3] is None):
                    if not self.is_square_attacked(7, 3, False) and not self.is_square_attacked(7, 2, False):
                        moves.append((7, 2))
        else:
            if r == 0 and c == 4 and g[0][4] == 'k' and not self.moved_status['k']:
                if (not self.moved_status['r_right'] and g[0][7] == 'r'
                        and g[0][5] is None and g[0][6] is None):
                    if not self.is_square_attacked(0, 5, True) and not self.is_square_attacked(0, 6, True):
                        moves.append((0, 6))
                if (not self.moved_status['r_left'] and g[0][0] == 'r'
                        and g[0][1] is None and g[0][2] is None and g[0][3] is None):
                    if not self.is_square_attacked(0, 3, True) and not self.is_square_attacked(0, 2, True):
                        moves.append((0, 2))
        return moves

    def get_linear_moves(self, r, c, directions, is_white, grid):
        moves = []
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                target = grid[nr][nc]
                if target is None:
                    moves.append((nr, nc))
                elif target.isupper() != is_white:
                    moves.append((nr, nc))
                    break
                else:
                    break
                nr += dr
                nc += dc
        return moves

    def get_filtered_valid_moves(self, r, c):
        raw_moves = self.get_raw_moves(r, c)
        filtered = []
        piece = self.grid[r][c]
        is_white = piece.isupper()
        for mr, mc in raw_moves:
            temp_grid = [row[:] for row in self.grid]
            temp_grid[mr][mc] = piece
            temp_grid[r][c] = None
            k_pos = self.king_pos['W' if is_white else 'B']
            if piece.upper() == 'K':
                k_pos = (mr, mc)
            if not self.is_square_attacked(k_pos[0], k_pos[1], not is_white, temp_grid):
                filtered.append((mr, mc))
        return filtered

    def is_square_attacked(self, r, c, by_white, grid=None):
        """Быстрая проверка: смотрим от клетки наружу, а не перебираем все фигуры."""
        if grid is None:
            grid = self.grid

        # Пешки
        pr = r + 1 if by_white else r - 1
        pawn = 'P' if by_white else 'p'
        if 0 <= pr < 8:
            for dc in (-1, 1):
                pc = c + dc
                if 0 <= pc < 8 and grid[pr][pc] == pawn:
                    return True

        # Кони
        knight = 'N' if by_white else 'n'
        for dr, dc in KNIGHT_JUMPS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8 and grid[nr][nc] == knight:
                return True

        # Король
        king = 'K' if by_white else 'k'
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < 8 and 0 <= nc < 8 and grid[nr][nc] == king:
                    return True

        # Ладья / ферзь по прямым
        rook = 'R' if by_white else 'r'
        queen = 'Q' if by_white else 'q'
        for dr, dc in ROOK_DIRS:
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = grid[nr][nc]
                if p is not None:
                    if p == rook or p == queen:
                        return True
                    break
                nr += dr
                nc += dc

        # Слон / ферзь по диагоналям
        bishop = 'B' if by_white else 'b'
        for dr, dc in BISHOP_DIRS:
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = grid[nr][nc]
                if p is not None:
                    if p == bishop or p == queen:
                        return True
                    break
                nr += dr
                nc += dc

        return False

    def check_game_status(self):
        has_moves = False
        for r in range(8):
            for c in range(8):
                piece = self.grid[r][c]
                if piece and piece.isupper() == self.white_to_move:
                    if self.get_filtered_valid_moves(r, c):
                        has_moves = True
                        break
            if has_moves:
                break
        if not has_moves:
            self.game_over = True
            if self.is_check:
                self.winner = "ЧЕРНЫЕ" if self.white_to_move else "БЕЛЫЕ"
            else:
                self.winner = "НИЧЬЯ"

    def draw(self, surface):
        margin = 30
        pygame.draw.rect(
            surface, COLOR_BOARD_BG,
            (self.x_offset - margin, self.y_offset - margin,
             self.sq_size * 8 + margin * 2, self.sq_size * 8 + margin * 2),
            border_radius=15)
        king_sq = self.king_pos['W' if self.white_to_move else 'B']
        for r in range(8):
            for c in range(8):
                x = self.x_offset + c * self.sq_size
                y = self.y_offset + r * self.sq_size
                rect = pygame.Rect(x, y, self.sq_size, self.sq_size)
                color = COLOR_LIGHT_SQ if (r + c) % 2 == 0 else COLOR_DARK_SQ
                pygame.draw.rect(surface, color, rect)
                if self.is_check and (r, c) == king_sq:
                    surface.blit(OVERLAY_CHECK, rect.topleft)
                if self.selected_sq == (r, c):
                    surface.blit(OVERLAY_SELECTED, rect.topleft)
                if (r, c) in self.valid_moves:
                    if self.grid[r][c] is None:
                        surface.blit(OVERLAY_DOT, rect.topleft)
                    else:
                        surface.blit(OVERLAY_VALID, rect.topleft)
                piece = self.grid[r][c]
                if piece:
                    ps = get_piece_surface(piece)
                    surface.blit(ps, ps.get_rect(center=rect.center))


ROOK_DIRS = [(0, 1), (0, -1), (1, 0), (-1, 0)]
BISHOP_DIRS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
KNIGHT_JUMPS = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]


# ---------------------------------------------------------------- ИИ
HARD_DEPTH = 1  # в браузере безопасно 1; на ПК можно поставить 2


class AI:
    @staticmethod
    def all_moves(board):
        result = []
        for r in range(8):
            for c in range(8):
                piece = board.grid[r][c]
                if piece and piece.isupper() == board.white_to_move:
                    for m in board.get_filtered_valid_moves(r, c):
                        result.append(((r, c), m))
        return result

    @staticmethod
    def get_move(board, level):
        moves = AI.all_moves(board)
        if not moves:
            return None

        if level == "EASY":
            return random.choice(moves)

        white = board.white_to_move
        best_score = -99999 if white else 99999
        best_moves = []

        for start, end in moves:
            if level == "MEDIUM":
                score = AI.evaluate_move(board, start, end)
            else:
                tb = board.clone()
                tb.execute_move(start, end)
                score = AI.minimax(tb, HARD_DEPTH, -100000, 100000)

            if white:
                better = score > best_score
            else:
                better = score < best_score
            if better:
                best_score = score
                best_moves = [(start, end)]
            elif score == best_score:
                best_moves.append((start, end))

        return random.choice(best_moves)

    @staticmethod
    def evaluate_move(board, start, end):
        target = board.grid[end[0]][end[1]]
        if not target:
            return 0
        return -PIECE_VALUES.get(target, 0)

    @staticmethod
    def evaluate_board(board):
        score = 0
        for row in board.grid:
            for p in row:
                if p:
                    score += PIECE_VALUES.get(p, 0)
        return score

    @staticmethod
    def minimax(board, depth, alpha, beta):
        if depth == 0:
            return AI.evaluate_board(board)

        moves = AI.all_moves(board)
        maximizing = board.white_to_move

        if not moves:
            if board.is_check:
                # мат: сторона, чей ход, проиграла (быстрый мат лучше)
                return -(10000 + depth) if maximizing else (10000 + depth)
            return 0

        if maximizing:
            best = -100000
            for start, end in moves:
                tb = board.clone()
                tb.execute_move(start, end)
                best = max(best, AI.minimax(tb, depth - 1, alpha, beta))
                alpha = max(alpha, best)
                if beta <= alpha:
                    break
            return best
        else:
            best = 100000
            for start, end in moves:
                tb = board.clone()
                tb.execute_move(start, end)
                best = min(best, AI.minimax(tb, depth - 1, alpha, beta))
                beta = min(beta, best)
                if beta <= alpha:
                    break
            return best


# ---------------------------------------------------------------- Приложение
class ChessApp:
    def __init__(self):
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = "MENU"
        self.game_mode = None
        self.ai_level = "MEDIUM"
        self.bot_timer = None
        self.board = ChessBoard(60, 70)

        self.menu_btns = [
            Button(WIDTH // 2 - 180, 280, 360, 65, "ИГРАТЬ ПРОТИВ БОТА", lambda: self.set_state("AI_SELECT")),
            Button(WIDTH // 2 - 180, 365, 360, 65, "ИГРАТЬ С ЧЕЛОВЕКОМ", lambda: self.start_game("HUMAN")),
        ]
        self.ai_btns = [
            Button(WIDTH // 2 - 180, 250, 360, 60, "ЛЕГКИЙ (СЛУЧАЙНЫЙ)", lambda: self.start_game("BOT", "EASY")),
            Button(WIDTH // 2 - 180, 325, 360, 60, "СРЕДНИЙ (ЖАДНЫЙ)", lambda: self.start_game("BOT", "MEDIUM")),
            Button(WIDTH // 2 - 180, 400, 360, 60, "СЛОЖНЫЙ (MINIMAX)", lambda: self.start_game("BOT", "HARD")),
            Button(WIDTH // 2 - 180, 500, 360, 50, "<- НАЗАД", lambda: self.set_state("MENU"), (100, 110, 120)),
        ]
        self.game_btns = [
            Button(680, 560, 230, 45, "НОВАЯ ИГРА", self.reset_game, COLOR_ACCENT),
            Button(680, 615, 230, 45, "В МЕНЮ", lambda: self.set_state("MENU"), (100, 110, 120)),
        ]

    def set_state(self, s):
        self.state = s

    def start_game(self, mode, level="MEDIUM"):
        self.game_mode = mode
        self.ai_level = level
        self.state = "GAME"
        self.reset_game()

    def reset_game(self):
        self.board = ChessBoard(60, 70)
        self.bot_timer = None

    def current_buttons(self):
        if self.state == "MENU":
            return self.menu_btns
        if self.state == "AI_SELECT":
            return self.ai_btns
        return self.game_btns

    def update_bot(self):
        b = self.board
        if self.state == "GAME" and self.game_mode == "BOT" and not b.white_to_move and not b.game_over:
            now = pygame.time.get_ticks()
            if self.bot_timer is None:
                self.bot_timer = now
            elif now - self.bot_timer > 500:
                move = AI.get_move(b, self.ai_level)
                if move:
                    b.execute_move(move[0], move[1])
                    b.check_game_status()
                self.bot_timer = None

    async def run(self):
        while self.running:
            m_pos = pygame.mouse.get_pos()
            btns = self.current_buttons()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    continue
                handled = False
                for b in btns:
                    if b.handle_event(event):
                        handled = True
                        break
                if handled:
                    break  # состояние могло смениться, остальные события обработаем в следующем кадре
                if (self.state == "GAME" and not self.board.game_over
                        and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
                    # против бота человек ходит только белыми
                    if self.game_mode == "HUMAN" or self.board.white_to_move:
                        self.board.handle_click(event.pos)

            self.update_bot()

            btns = self.current_buttons()
            for b in btns:
                b.check_hover(m_pos)

            SCREEN.fill(COLOR_BG)
            if self.state == "MENU":
                t = FONT_TITLE.render("PYTHON CHESS", True, COLOR_ACCENT)
                SCREEN.blit(t, t.get_rect(center=(WIDTH // 2, 140)))
                for b in self.menu_btns:
                    b.draw(SCREEN)
            elif self.state == "AI_SELECT":
                t = FONT_TITLE.render("ВЫБЕРИТЕ УРОВЕНЬ БОТА", True, COLOR_ACCENT)
                SCREEN.blit(t, t.get_rect(center=(WIDTH // 2, 140)))
                for b in self.ai_btns:
                    b.draw(SCREEN)
            else:
                self.draw_game_screen()

            pygame.display.flip()
            self.clock.tick(60)
            await asyncio.sleep(0)  # без этой строки вкладка браузера зависнет

        pygame.quit()

    def draw_game_screen(self):
        pygame.draw.rect(SCREEN, COLOR_CARD, (650, 0, 300, HEIGHT))
        mode_text = f"Бот ({self.ai_level})" if self.game_mode == "BOT" else "С человеком"
        SCREEN.blit(FONT_SUB.render(f"Режим: {mode_text}", True, COLOR_ACCENT), (680, 40))
        if self.board.game_over:
            is_draw = self.board.winner == "НИЧЬЯ"
            SCREEN.blit(FONT_TITLE.render("ПАТ!" if is_draw else "МАТ!", True, COLOR_DANGER), (680, 80))
            msg = "Ничья" if is_draw else f"Победа: {self.board.winner}"
            SCREEN.blit(FONT_SUB.render(msg, True, COLOR_TEXT), (680, 140))
        else:
            side = "БЕЛЫХ" if self.board.white_to_move else "ЧЕРНЫХ"
            SCREEN.blit(FONT_TITLE.render(f"ХОД {side}", True, COLOR_TEXT), (680, 80))
            if self.board.is_check:
                SCREEN.blit(FONT_SUB.render("ШАХ!", True, COLOR_DANGER), (680, 140))
        self.board.draw(SCREEN)
        for b in self.game_btns:
            b.draw(SCREEN)


async def main():
    app = ChessApp()
    await app.run()


asyncio.run(main())