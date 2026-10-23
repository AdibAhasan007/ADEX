"""Interactive 2D Game Builder for ADIX.

Scaffolds complete, playable, responsive 2D canvas games with retro-futuristic
neon aesthetics, procedural Web Audio sound synthesis, keyboard and touch controls,
scorekeeping with localStorage persistence, and scoped workspace delivery.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from adix.workspace.manager import WorkspaceManager


class GameBuilder:
    """Generates playable 2D browser games inside a scoped workspace."""

    SUPPORTED_TYPES = ["snake", "space_shooter", "breakout"]

    @classmethod
    def detect_game_type(cls, prompt: str) -> str:
        """Infers the most appropriate game genre from user prompt."""
        p = prompt.lower()
        if any(w in p for w in ["space", "ship", "invader", "shoot", "laser", "asteroid", "মহাকাশ", "স্পেস"]):
            return "space_shooter"
        if any(w in p for w in ["breakout", "brick", "ball", "paddle", "pong", "বল"]):
            return "breakout"
        return "snake"  # Default classic favorite

    @classmethod
    def scaffold(
        cls,
        manager: WorkspaceManager,
        project_id: str,
        title: str,
        prompt: str,
        game_type: Optional[str] = None,
    ) -> List[str]:
        """Scaffolds a playable 2D game project into the scoped workspace."""
        display_title = title.strip() or "ADIX Cyber Arcade"
        selected_type = game_type if game_type in cls.SUPPORTED_TYPES else cls.detect_game_type(prompt)

        html_content = cls._generate_html(display_title, selected_type)
        js_content = cls._generate_js(display_title, selected_type)
        css_content = cls._generate_css()

        manifest = {
            "project_id": project_id,
            "title": display_title,
            "type": "2d_game",
            "genre": selected_type,
            "game_type": selected_type,
            "target": "game",
            "viewports": ["desktop", "tablet", "mobile"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "playable": True,
            "features": [
                "HTML5 Canvas 60FPS loop",
                "Web Audio procedural sound synthesis (no external MP3/WAV required)",
                "Desktop keyboard + Mobile/Tablet responsive touch controls",
                "High score persistence with localStorage",
                "Particle burst effects and dynamic neon glow",
            ],
            "controls": {
                "desktop": "Arrow Keys / WASD to move, Space to start / action",
                "mobile": "On-screen directional buttons and touch swipe",
            },
        }

        created = []
        for name, content in [
            ("index.html", html_content),
            ("game.js", js_content),
            ("styles.css", css_content),
            ("manifest.json", json.dumps(manifest, indent=2)),
        ]:
            manager.write_file(project_id, name, content)
            created.append(name)

        return created

    @classmethod
    def _generate_html(cls, title: str, game_type: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>{title} · ADIX Arcade</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <div class="arcade-shell">
    <header class="arcade-header">
      <div class="logo">ADIX <span>ARCADE</span></div>
      <div class="game-info">
        <h1 class="game-title">{title}</h1>
        <span class="genre-tag">{game_type.upper().replace('_', ' ')}</span>
      </div>
      <div class="scoreboard">
        <div class="score-card">
          <span class="lbl">SCORE</span>
          <span class="val" id="scoreVal">0</span>
        </div>
        <div class="score-card">
          <span class="lbl">HIGH</span>
          <span class="val" id="highScoreVal">0</span>
        </div>
      </div>
    </header>

    <main class="canvas-wrapper">
      <canvas id="gameCanvas" width="600" height="480"></canvas>
      <div id="overlayScreen" class="overlay active">
        <div class="overlay-card">
          <h2 id="overlayTitle">{title}</h2>
          <p id="overlaySubtitle">Press <b>SPACE</b> or tap <b>START</b> to play.</p>
          <button id="startBtn" class="arcade-btn primary">START GAME</button>
        </div>
      </div>
    </main>

    <footer class="arcade-controls">
      <div class="control-hints desktop-only">
        <span><b>ARROWS / WASD:</b> Move</span>
        <span><b>SPACE:</b> Action / Restart</span>
        <span><b>M:</b> Sound Toggle</span>
      </div>

      <div class="mobile-controls touch-only" id="touchControls">
        <div class="dpad">
          <button class="t-btn up" id="btnUp" aria-label="Up">▲</button>
          <div class="dpad-middle">
            <button class="t-btn left" id="btnLeft" aria-label="Left">◀</button>
            <button class="t-btn down" id="btnDown" aria-label="Down">▼</button>
            <button class="t-btn right" id="btnRight" aria-label="Right">▶</button>
          </div>
        </div>
        <div class="action-buttons">
          <button class="t-btn action" id="btnAction" aria-label="Action">ACTION</button>
        </div>
      </div>
    </footer>
  </div>

  <script src="game.js"></script>
</body>
</html>"""

    @classmethod
    def _generate_css(cls) -> str:
        return """* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  user-select: none;
}

body {
  background: #04090d;
  color: #c9e8f0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  padding: 12px;
  overflow: hidden;
}

.arcade-shell {
  width: 100%;
  max-width: 680px;
  background: #08141b;
  border: 1px solid #143542;
  border-radius: 14px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.8), 0 0 30px rgba(68, 220, 226, 0.12);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.arcade-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 18px;
  background: #050c10;
  border-bottom: 1px solid #142a34;
}

.logo {
  font-weight: 800;
  font-size: 13px;
  letter-spacing: 1.5px;
  color: #44dce2;
}
.logo span {
  color: #f0c179;
}

.game-info {
  text-align: center;
}
.game-title {
  font-size: 15px;
  color: #eaf8fb;
  letter-spacing: 0.5px;
}
.genre-tag {
  font-size: 9px;
  font-weight: 700;
  color: #5bbcc6;
  background: #0d2630;
  padding: 2px 6px;
  border-radius: 3px;
  letter-spacing: 1px;
}

.scoreboard {
  display: flex;
  gap: 12px;
}
.score-card {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.score-card .lbl {
  font-size: 9px;
  color: #6a8c98;
  letter-spacing: 1px;
}
.score-card .val {
  font-size: 16px;
  font-weight: 700;
  color: #44dce2;
  font-family: Consolas, monospace;
}

.canvas-wrapper {
  position: relative;
  background: #020608;
  display: flex;
  justify-content: center;
  align-items: center;
}

canvas {
  display: block;
  width: 100%;
  height: auto;
  max-height: 480px;
  background: #03080b;
}

.overlay {
  position: absolute;
  inset: 0;
  background: rgba(3, 10, 14, 0.88);
  display: none;
  justify-content: center;
  align-items: center;
  backdrop-filter: blur(4px);
}
.overlay.active {
  display: flex;
}

.overlay-card {
  text-align: center;
  padding: 28px;
  background: #0a1b24;
  border: 1px solid #204c5c;
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.7);
  max-width: 320px;
}
.overlay-card h2 {
  font-size: 22px;
  color: #eaf8fb;
  margin-bottom: 8px;
}
.overlay-card p {
  font-size: 13px;
  color: #7b9da9;
  margin-bottom: 20px;
}

.arcade-btn {
  background: #113845;
  border: 1px solid #38b6c4;
  color: #dcf7fa;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 1px;
  padding: 10px 24px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}
.arcade-btn:hover {
  background: #1e5568;
  box-shadow: 0 0 15px rgba(68, 220, 226, 0.4);
}

.arcade-controls {
  padding: 10px 18px;
  background: #050c10;
  border-top: 1px solid #142a34;
}

.control-hints {
  display: flex;
  justify-content: center;
  gap: 16px;
  font-size: 11px;
  color: #6a8c98;
}
.control-hints b {
  color: #92b8c5;
}

.touch-only {
  display: none;
}

@media (pointer: coarse), (max-width: 600px) {
  .desktop-only {
    display: none;
  }
  .touch-only {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 6px;
  }
  .dpad {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
  }
  .dpad-middle {
    display: flex;
    gap: 4px;
  }
  .t-btn {
    width: 44px;
    height: 44px;
    background: #0e2430;
    border: 1px solid #234b5a;
    border-radius: 8px;
    color: #44dce2;
    font-size: 16px;
    font-weight: bold;
    display: flex;
    justify-content: center;
    align-items: center;
    cursor: pointer;
  }
  .t-btn:active {
    background: #235668;
  }
  .t-btn.action {
    width: 80px;
    height: 44px;
    font-size: 11px;
    letter-spacing: 1px;
  }
}
"""

    @classmethod
    def _generate_js(cls, title: str, game_type: str) -> str:
        if game_type == "space_shooter":
            return cls._space_shooter_js(title)
        if game_type == "breakout":
            return cls._breakout_js(title)
        return cls._snake_js(title)

    @classmethod
    def _snake_js(cls, title: str) -> str:
        return """// Cyberpunk Arcade Snake with Web Audio procedural synthesis
(function () {
  const canvas = document.getElementById("gameCanvas");
  const ctx = canvas.getContext("2d");
  const scoreVal = document.getElementById("scoreVal");
  const highScoreVal = document.getElementById("highScoreVal");
  const overlay = document.getElementById("overlayScreen");
  const overlayTitle = document.getElementById("overlayTitle");
  const overlaySub = document.getElementById("overlaySubtitle");
  const startBtn = document.getElementById("startBtn");

  // Audio Synthesizer
  const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  let soundEnabled = true;

  function playTone(freq, type, duration, gainVal = 0.1) {
    if (!soundEnabled || !audioCtx) return;
    try {
      if (audioCtx.state === "suspended") audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(gainVal, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + duration);
    } catch (e) {}
  }

  const GRID = 20;
  const COLS = canvas.width / GRID;
  const ROWS = canvas.height / GRID;

  let snake = [];
  let dir = { x: 1, y: 0 };
  let nextDir = { x: 1, y: 0 };
  let food = { x: 10, y: 10 };
  let score = 0;
  let highScore = parseInt(localStorage.getItem("adix_snake_hs") || "0", 10);
  highScoreVal.textContent = highScore;
  let gameState = "IDLE"; // IDLE, PLAYING, GAMEOVER
  let lastTime = 0;
  let moveInterval = 110;
  let moveTimer = 0;
  let particles = [];

  function resetGame() {
    snake = [
      { x: 5, y: 10 },
      { x: 4, y: 10 },
      { x: 3, y: 10 },
    ];
    dir = { x: 1, y: 0 };
    nextDir = { x: 1, y: 0 };
    score = 0;
    scoreVal.textContent = "0";
    spawnFood();
    particles = [];
    gameState = "PLAYING";
    overlay.classList.remove("active");
    playTone(520, "sine", 0.15, 0.15);
  }

  function spawnFood() {
    let valid = false;
    while (!valid) {
      food = {
        x: Math.floor(Math.random() * COLS),
        y: Math.floor(Math.random() * ROWS),
      };
      valid = !snake.some((s) => s.x === food.x && s.y === food.y);
    }
  }

  function spawnParticles(x, y, color) {
    for (let i = 0; i < 12; i++) {
      particles.push({
        x: x * GRID + GRID / 2,
        y: y * GRID + GRID / 2,
        vx: (Math.random() - 0.5) * 6,
        vy: (Math.random() - 0.5) * 6,
        life: 1.0,
        color: color,
      });
    }
  }

  function update(delta) {
    if (gameState !== "PLAYING") return;

    // Update particles
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.x += p.vx;
      p.y += p.vy;
      p.life -= delta * 0.002;
      if (p.life <= 0) particles.splice(i, 1);
    }

    moveTimer += delta;
    if (moveTimer < moveInterval) return;
    moveTimer = 0;

    dir = nextDir;
    const head = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };

    // Wall collision
    if (head.x < 0 || head.x >= COLS || head.y < 0 || head.y >= ROWS) {
      gameOver();
      return;
    }

    // Self collision
    if (snake.some((s) => s.x === head.x && s.y === head.y)) {
      gameOver();
      return;
    }

    snake.unshift(head);

    // Food collision
    if (head.x === food.x && head.y === food.y) {
      score += 10;
      scoreVal.textContent = score;
      if (score > highScore) {
        highScore = score;
        highScoreVal.textContent = highScore;
        localStorage.setItem("adix_snake_hs", highScore);
      }
      playTone(660, "sine", 0.08, 0.2);
      setTimeout(() => playTone(880, "sine", 0.12, 0.2), 70);
      spawnParticles(food.x, food.y, "#44dce2");
      spawnFood();
      moveInterval = Math.max(65, 110 - Math.floor(score / 50) * 5);
    } else {
      snake.pop();
    }
  }

  function gameOver() {
    gameState = "GAMEOVER";
    playTone(180, "sawtooth", 0.35, 0.3);
    spawnParticles(snake[0].x, snake[0].y, "#ff6575");
    overlayTitle.textContent = "GAME OVER";
    overlaySub.innerHTML = `Final Score: <b>${score}</b><br>Press <b>SPACE</b> or tap below to retry.`;
    startBtn.textContent = "PLAY AGAIN";
    overlay.classList.add("active");
  }

  function draw() {
    ctx.fillStyle = "#03080b";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Grid lines
    ctx.strokeStyle = "#071720";
    ctx.lineWidth = 1;
    for (let x = 0; x < canvas.width; x += GRID) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, canvas.height);
      ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += GRID) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(canvas.width, y);
      ctx.stroke();
    }

    // Food
    ctx.fillStyle = "#ff6575";
    ctx.shadowColor = "#ff6575";
    ctx.shadowBlur = 12;
    ctx.fillRect(food.x * GRID + 2, food.y * GRID + 2, GRID - 4, GRID - 4);
    ctx.shadowBlur = 0;

    // Snake
    snake.forEach((segment, idx) => {
      ctx.fillStyle = idx === 0 ? "#44dce2" : "#238e96";
      ctx.shadowColor = idx === 0 ? "#44dce2" : "transparent";
      ctx.shadowBlur = idx === 0 ? 10 : 0;
      ctx.fillRect(segment.x * GRID + 1, segment.y * GRID + 1, GRID - 2, GRID - 2);
    });
    ctx.shadowBlur = 0;

    // Particles
    particles.forEach((p) => {
      ctx.fillStyle = p.color;
      ctx.globalAlpha = Math.max(0, p.life);
      ctx.fillRect(p.x, p.y, 3, 3);
      ctx.globalAlpha = 1.0;
    });
  }

  function loop(timestamp) {
    const delta = timestamp - lastTime;
    lastTime = timestamp;
    update(delta);
    draw();
    requestAnimationFrame(loop);
  }

  // Keyboard controls
  window.addEventListener("keydown", (e) => {
    if (e.code === "Space") {
      if (gameState !== "PLAYING") resetGame();
      e.preventDefault();
      return;
    }
    if (e.code === "KeyM") {
      soundEnabled = !soundEnabled;
      return;
    }
    if (gameState !== "PLAYING") return;

    if ((e.code === "ArrowUp" || e.code === "KeyW") && dir.y === 0) {
      nextDir = { x: 0, y: -1 };
    } else if ((e.code === "ArrowDown" || e.code === "KeyS") && dir.y === 0) {
      nextDir = { x: 0, y: 1 };
    } else if ((e.code === "ArrowLeft" || e.code === "KeyA") && dir.x === 0) {
      nextDir = { x: -1, y: 0 };
    } else if ((e.code === "ArrowRight" || e.code === "KeyD") && dir.x === 0) {
      nextDir = { x: 1, y: 0 };
    }
  });

  // Touch & on-screen button controls
  startBtn.addEventListener("click", resetGame);
  document.getElementById("btnUp")?.addEventListener("click", () => {
    if (dir.y === 0) nextDir = { x: 0, y: -1 };
  });
  document.getElementById("btnDown")?.addEventListener("click", () => {
    if (dir.y === 0) nextDir = { x: 0, y: 1 };
  });
  document.getElementById("btnLeft")?.addEventListener("click", () => {
    if (dir.x === 0) nextDir = { x: -1, y: 0 };
  });
  document.getElementById("btnRight")?.addEventListener("click", () => {
    if (dir.x === 0) nextDir = { x: 1, y: 0 };
  });
  document.getElementById("btnAction")?.addEventListener("click", () => {
    if (gameState !== "PLAYING") resetGame();
  });

  requestAnimationFrame(loop);
})();"""

    @classmethod
    def _space_shooter_js(cls, title: str) -> str:
        return """// Neon Space Shooter with Web Audio procedural synthesis
(function () {
  const canvas = document.getElementById("gameCanvas");
  const ctx = canvas.getContext("2d");
  const scoreVal = document.getElementById("scoreVal");
  const highScoreVal = document.getElementById("highScoreVal");
  const overlay = document.getElementById("overlayScreen");
  const overlayTitle = document.getElementById("overlayTitle");
  const overlaySub = document.getElementById("overlaySubtitle");
  const startBtn = document.getElementById("startBtn");

  const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  function beep(freq, duration, type = "square") {
    try {
      if (audioCtx.state === "suspended") audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.12, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + duration);
    } catch(e) {}
  }

  let player = { x: 280, y: 420, w: 32, h: 24, speed: 6 };
  let lasers = [];
  let enemies = [];
  let stars = [];
  let particles = [];
  let score = 0;
  let highScore = parseInt(localStorage.getItem("adix_space_hs") || "0", 10);
  highScoreVal.textContent = highScore;
  let gameState = "IDLE";
  let keys = {};
  let spawnTimer = 0;

  for (let i = 0; i < 40; i++) {
    stars.push({ x: Math.random() * canvas.width, y: Math.random() * canvas.height, speed: 0.5 + Math.random() * 2 });
  }

  function resetGame() {
    player.x = canvas.width / 2 - 16;
    player.y = canvas.height - 40;
    lasers = [];
    enemies = [];
    particles = [];
    score = 0;
    scoreVal.textContent = "0";
    gameState = "PLAYING";
    overlay.classList.remove("active");
    beep(440, 0.1);
  }

  function fireLaser() {
    if (gameState !== "PLAYING") return;
    lasers.push({ x: player.x + player.w / 2 - 2, y: player.y, w: 4, h: 12 });
    beep(880, 0.08);
  }

  window.addEventListener("keydown", (e) => {
    keys[e.code] = true;
    if (e.code === "Space") {
      if (gameState !== "PLAYING") resetGame();
      else fireLaser();
      e.preventDefault();
    }
  });
  window.addEventListener("keyup", (e) => { keys[e.code] = false; });

  startBtn.addEventListener("click", resetGame);
  document.getElementById("btnAction")?.addEventListener("click", () => {
    if (gameState !== "PLAYING") resetGame();
    else fireLaser();
  });
  document.getElementById("btnLeft")?.addEventListener("mousedown", () => { keys["ArrowLeft"] = true; });
  document.getElementById("btnLeft")?.addEventListener("mouseup", () => { keys["ArrowLeft"] = false; });
  document.getElementById("btnRight")?.addEventListener("mousedown", () => { keys["ArrowRight"] = true; });
  document.getElementById("btnRight")?.addEventListener("mouseup", () => { keys["ArrowRight"] = false; });

  function update() {
    if (gameState !== "PLAYING") return;

    if ((keys["ArrowLeft"] || keys["KeyA"]) && player.x > 0) player.x -= player.speed;
    if ((keys["ArrowRight"] || keys["KeyD"]) && player.x < canvas.width - player.w) player.x += player.speed;

    // Lasers
    for (let i = lasers.length - 1; i >= 0; i--) {
      lasers[i].y -= 9;
      if (lasers[i].y < 0) lasers.splice(i, 1);
    }

    // Enemies
    spawnTimer++;
    if (spawnTimer % 45 === 0) {
      enemies.push({
        x: Math.random() * (canvas.width - 30),
        y: -30,
        w: 26,
        h: 26,
        speed: 2 + Math.random() * 2.5,
      });
    }

    for (let i = enemies.length - 1; i >= 0; i--) {
      const e = enemies[i];
      e.y += e.speed;

      // Laser hit
      for (let j = lasers.length - 1; j >= 0; j--) {
        const l = lasers[j];
        if (l.x < e.x + e.w && l.x + l.w > e.x && l.y < e.y + e.h && l.y + l.h > e.y) {
          enemies.splice(i, 1);
          lasers.splice(j, 1);
          score += 20;
          scoreVal.textContent = score;
          if (score > highScore) {
            highScore = score;
            highScoreVal.textContent = highScore;
            localStorage.setItem("adix_space_hs", highScore);
          }
          beep(220, 0.15, "sawtooth");
          break;
        }
      }

      // Player hit
      if (e.y + e.h > player.y && e.x < player.x + player.w && e.x + e.w > player.x) {
        gameState = "GAMEOVER";
        beep(110, 0.4, "sawtooth");
        overlayTitle.textContent = "HULL BREACHED";
        overlaySub.innerHTML = `Score: <b>${score}</b><br>Press SPACE to restart.`;
        startBtn.textContent = "DEPLOY AGAIN";
        overlay.classList.add("active");
      }
    }
  }

  function draw() {
    ctx.fillStyle = "#020609";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Stars
    ctx.fillStyle = "#2d5463";
    stars.forEach((s) => {
      s.y += s.speed;
      if (s.y > canvas.height) s.y = 0;
      ctx.fillRect(s.x, s.y, 2, 2);
    });

    if (gameState === "PLAYING") {
      // Ship
      ctx.fillStyle = "#44dce2";
      ctx.beginPath();
      ctx.moveTo(player.x + player.w / 2, player.y);
      ctx.lineTo(player.x, player.y + player.h);
      ctx.lineTo(player.x + player.w, player.y + player.h);
      ctx.closePath();
      ctx.fill();

      // Lasers
      ctx.fillStyle = "#f0c179";
      lasers.forEach((l) => ctx.fillRect(l.x, l.y, l.w, l.h));

      // Enemies
      ctx.fillStyle = "#ff6575";
      enemies.forEach((e) => ctx.fillRect(e.x, e.y, e.w, e.h));
    }
  }

  function loop() {
    update();
    draw();
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
})();"""

    @classmethod
    def _breakout_js(cls, title: str) -> str:
        return """// Cyberpunk Neon Breakout with Web Audio procedural synthesis
(function () {
  const canvas = document.getElementById("gameCanvas");
  const ctx = canvas.getContext("2d");
  const scoreVal = document.getElementById("scoreVal");
  const highScoreVal = document.getElementById("highScoreVal");
  const overlay = document.getElementById("overlayScreen");
  const overlayTitle = document.getElementById("overlayTitle");
  const overlaySub = document.getElementById("overlaySubtitle");
  const startBtn = document.getElementById("startBtn");

  const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  function beep(freq, duration = 0.08) {
    try {
      if (audioCtx.state === "suspended") audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.12, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + duration);
    } catch(e) {}
  }

  let paddle = { w: 90, h: 12, x: 255, speed: 7 };
  let ball = { x: 300, y: 380, r: 6, vx: 4, vy: -4 };
  let bricks = [];
  let score = 0;
  let highScore = parseInt(localStorage.getItem("adix_break_hs") || "0", 10);
  highScoreVal.textContent = highScore;
  let gameState = "IDLE";
  let keys = {};

  function initBricks() {
    bricks = [];
    const rows = 5;
    const cols = 8;
    const bW = 64;
    const bH = 18;
    const pad = 8;
    const offX = 16;
    const offY = 40;
    const colors = ["#ff6575", "#f0c179", "#44dce2", "#4ee3a1", "#9d65ff"];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        bricks.push({
          x: offX + c * (bW + pad),
          y: offY + r * (bH + pad),
          w: bW,
          h: bH,
          color: colors[r % colors.length],
          alive: true,
        });
      }
    }
  }

  function resetGame() {
    paddle.x = (canvas.width - paddle.w) / 2;
    ball = { x: 300, y: 380, r: 6, vx: (Math.random() > 0.5 ? 4 : -4), vy: -4 };
    score = 0;
    scoreVal.textContent = "0";
    initBricks();
    gameState = "PLAYING";
    overlay.classList.remove("active");
    beep(520, 0.1);
  }

  window.addEventListener("keydown", (e) => {
    keys[e.code] = true;
    if (e.code === "Space" && gameState !== "PLAYING") resetGame();
  });
  window.addEventListener("keyup", (e) => { keys[e.code] = false; });
  startBtn.addEventListener("click", resetGame);

  document.getElementById("btnLeft")?.addEventListener("mousedown", () => { keys["ArrowLeft"] = true; });
  document.getElementById("btnLeft")?.addEventListener("mouseup", () => { keys["ArrowLeft"] = false; });
  document.getElementById("btnRight")?.addEventListener("mousedown", () => { keys["ArrowRight"] = true; });
  document.getElementById("btnRight")?.addEventListener("mouseup", () => { keys["ArrowRight"] = false; });

  function update() {
    if (gameState !== "PLAYING") return;

    if ((keys["ArrowLeft"] || keys["KeyA"]) && paddle.x > 0) paddle.x -= paddle.speed;
    if ((keys["ArrowRight"] || keys["KeyD"]) && paddle.x < canvas.width - paddle.w) paddle.x += paddle.speed;

    ball.x += ball.vx;
    ball.y += ball.vy;

    // Walls
    if (ball.x - ball.r < 0 || ball.x + ball.r > canvas.width) {
      ball.vx = -ball.vx;
      beep(300);
    }
    if (ball.y - ball.r < 0) {
      ball.vy = -ball.vy;
      beep(300);
    }

    // Paddle hit
    if (ball.y + ball.r >= canvas.height - 24 && ball.x >= paddle.x && ball.x <= paddle.x + paddle.w) {
      ball.vy = -Math.abs(ball.vy);
      const hitSpot = (ball.x - (paddle.x + paddle.w / 2)) / (paddle.w / 2);
      ball.vx = hitSpot * 5.5;
      beep(450);
    }

    // Bottom loss
    if (ball.y - ball.r > canvas.height) {
      gameState = "GAMEOVER";
      beep(150, 0.3);
      overlayTitle.textContent = "BALL LOST";
      overlaySub.innerHTML = `Score: <b>${score}</b><br>Press SPACE to try again.`;
      startBtn.textContent = "REPLAY";
      overlay.classList.add("active");
    }

    // Brick hits
    let anyAlive = false;
    bricks.forEach((b) => {
      if (!b.alive) return;
      anyAlive = true;
      if (ball.x + ball.r > b.x && ball.x - ball.r < b.x + b.w && ball.y + ball.r > b.y && ball.y - ball.r < b.y + b.h) {
        b.alive = false;
        ball.vy = -ball.vy;
        score += 15;
        scoreVal.textContent = score;
        if (score > highScore) {
          highScore = score;
          highScoreVal.textContent = highScore;
          localStorage.setItem("adix_break_hs", highScore);
        }
        beep(750);
      }
    });

    if (!anyAlive) {
      gameState = "VICTORY";
      beep(900, 0.3);
      overlayTitle.textContent = "WALL CLEARED!";
      overlaySub.innerHTML = `Spectacular victory! Score: <b>${score}</b>`;
      startBtn.textContent = "NEXT ROUND";
      overlay.classList.add("active");
    }
  }

  function draw() {
    ctx.fillStyle = "#020609";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    if (gameState === "PLAYING") {
      // Paddle
      ctx.fillStyle = "#44dce2";
      ctx.fillRect(paddle.x, canvas.height - 24, paddle.w, paddle.h);

      // Ball
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2);
      ctx.fill();

      // Bricks
      bricks.forEach((b) => {
        if (!b.alive) return;
        ctx.fillStyle = b.color;
        ctx.fillRect(b.x, b.y, b.w, b.h);
      });
    }
  }

  function loop() {
    update();
    draw();
    requestAnimationFrame(loop);
  }
  initBricks();
  requestAnimationFrame(loop);
})();"""
