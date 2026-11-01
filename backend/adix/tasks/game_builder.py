import json
import zipfile
from pathlib import Path
from typing import Any, Dict


def generate_snake_game(title: str = "Cyber Snake 2026") -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>""" + title + """</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: #0b0f19;
      color: #38bdf8;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 100vh;
      overflow: hidden;
    }
    h1 { margin-bottom: 8px; font-size: 24px; text-transform: uppercase; letter-spacing: 2px; text-shadow: 0 0 10px #38bdf8; }
    .hud { display: flex; gap: 24px; margin-bottom: 12px; font-size: 16px; font-weight: bold; }
    canvas {
      border: 2px solid #38bdf8;
      box-shadow: 0 0 20px rgba(56, 189, 248, 0.3);
      border-radius: 8px;
      background: #050811;
    }
    .instructions { margin-top: 12px; font-size: 13px; color: #94a3b8; }
    .controls-btn {
      margin-top: 10px;
      display: none;
      gap: 8px;
    }
    button {
      background: #0284c7;
      border: none;
      color: white;
      padding: 8px 16px;
      border-radius: 6px;
      font-weight: bold;
      cursor: pointer;
    }
    button:hover { background: #0369a1; }
  </style>
</head>
<body>
  <h1>""" + title + """</h1>
  <div class="hud">
    <div>SCORE: <span id="score">0</span></div>
    <div>HIGH: <span id="highScore">0</span></div>
  </div>
  <canvas id="gameCanvas" width="400" height="400"></canvas>
  <div class="instructions">Use Arrow Keys or WASD to navigate. Press Space to restart.</div>
  <button id="restartBtn" onclick="resetGame()" style="margin-top: 10px;">Restart Game</button>

  <script>
    const canvas = document.getElementById('gameCanvas');
    const ctx = canvas.getContext('2d');
    const scoreEl = document.getElementById('score');
    const highScoreEl = document.getElementById('highScore');

    const gridSize = 20;
    const tileCount = canvas.width / gridSize;
    let snake = [{ x: 10, y: 10 }];
    let food = { x: 5, y: 5 };
    let dx = 0;
    let dy = 0;
    let score = 0;
    let highScore = localStorage.getItem('snake_high') || 0;
    highScoreEl.textContent = highScore;
    let gameOver = false;
    let gameLoop = null;

    function resetGame() {
      snake = [{ x: 10, y: 10 }];
      dx = 1;
      dy = 0;
      score = 0;
      scoreEl.textContent = score;
      gameOver = false;
      spawnFood();
      if (gameLoop) clearInterval(gameLoop);
      gameLoop = setInterval(draw, 100);
    }

    function spawnFood() {
      food.x = Math.floor(Math.random() * tileCount);
      food.y = Math.floor(Math.random() * tileCount);
      for (let segment of snake) {
        if (segment.x === food.x && segment.y === food.y) spawnFood();
      }
    }

    function draw() {
      if (gameOver) {
        ctx.fillStyle = 'rgba(11, 15, 25, 0.85)';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#ef4444';
        ctx.font = 'bold 28px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('SYSTEM BREACH (GAME OVER)', canvas.width / 2, canvas.height / 2 - 10);
        ctx.fillStyle = '#38bdf8';
        ctx.font = '16px sans-serif';
        ctx.fillText('Press SPACE or Restart to play again', canvas.width / 2, canvas.height / 2 + 25);
        return;
      }

      const head = { x: snake[0].x + dx, y: snake[0].y + dy };

      // Wall collision
      if (head.x < 0 || head.x >= tileCount || head.y < 0 || head.y >= tileCount) {
        endGame();
        return;
      }

      // Self collision
      for (let i = 0; i < snake.length; i++) {
        if (head.x === snake[i].x && head.y === snake[i].y) {
          endGame();
          return;
        }
      }

      snake.unshift(head);

      // Food collision
      if (head.x === food.x && head.y === food.y) {
        score += 10;
        scoreEl.textContent = score;
        if (score > highScore) {
          highScore = score;
          highScoreEl.textContent = highScore;
          localStorage.setItem('snake_high', highScore);
        }
        spawnFood();
      } else {
        snake.pop();
      }

      // Clear
      ctx.fillStyle = '#050811';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      // Grid lines
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.05)';
      for (let i = 0; i < canvas.width; i += gridSize) {
        ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, canvas.height); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(canvas.width, i); ctx.stroke();
      }

      // Food
      ctx.fillStyle = '#ef4444';
      ctx.shadowColor = '#ef4444';
      ctx.shadowBlur = 10;
      ctx.fillRect(food.x * gridSize + 2, food.y * gridSize + 2, gridSize - 4, gridSize - 4);
      ctx.shadowBlur = 0;

      // Snake
      for (let i = 0; i < snake.length; i++) {
        ctx.fillStyle = i === 0 ? '#38bdf8' : '#0284c7';
        ctx.fillRect(snake[i].x * gridSize + 1, snake[i].y * gridSize + 1, gridSize - 2, gridSize - 2);
      }
    }

    function endGame() {
      gameOver = true;
    }

    window.addEventListener('keydown', e => {
      if (e.code === 'ArrowUp' || e.code === 'KeyW') { if (dy === 0) { dx = 0; dy = -1; } }
      else if (e.code === 'ArrowDown' || e.code === 'KeyS') { if (dy === 0) { dx = 0; dy = 1; } }
      else if (e.code === 'ArrowLeft' || e.code === 'KeyA') { if (dx === 0) { dx = -1; dy = 0; } }
      else if (e.code === 'ArrowRight' || e.code === 'KeyD') { if (dx === 0) { dx = 1; dy = 0; } }
      else if (e.code === 'Space' && gameOver) { resetGame(); }
    });

    resetGame();
  </script>
</body>
</html>"""


def generate_breakout_game(title: str = "Cyber Breakout 2026") -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>""" + title + """</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #0b0f19; color: #a855f7; font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; }
    h1 { margin-bottom: 8px; font-size: 24px; text-shadow: 0 0 10px #a855f7; }
    .hud { display: flex; gap: 24px; margin-bottom: 12px; font-size: 16px; font-weight: bold; }
    canvas { border: 2px solid #a855f7; box-shadow: 0 0 20px rgba(168, 85, 247, 0.3); border-radius: 8px; background: #050811; }
    button { background: #9333ea; border: none; color: white; padding: 8px 16px; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 10px; }
  </style>
</head>
<body>
  <h1>""" + title + """</h1>
  <div class="hud">
    <div>SCORE: <span id="score">0</span></div>
    <div>LIVES: <span id="lives">3</span></div>
  </div>
  <canvas id="gameCanvas" width="480" height="360"></canvas>
  <button onclick="resetGame()">Restart Game</button>
  <div style="margin-top: 10px; font-size: 13px; color: #94a3b8;">Use Mouse or Left/Right Arrow keys to move paddle.</div>

  <script>
    const canvas = document.getElementById('gameCanvas');
    const ctx = canvas.getContext('2d');
    const scoreEl = document.getElementById('score');
    const livesEl = document.getElementById('lives');

    const paddleHeight = 12;
    const paddleWidth = 85;
    let paddleX = (canvas.width - paddleWidth) / 2;
    let rightPressed = false;
    let leftPressed = false;

    let ballRadius = 6;
    let x = canvas.width / 2;
    let y = canvas.height - 30;
    let dx = 3;
    let dy = -3;

    let score = 0;
    let lives = 3;
    let gameOver = false;

    const brickRowCount = 4;
    const brickColumnCount = 6;
    const brickWidth = 65;
    const brickHeight = 16;
    const brickPadding = 10;
    const brickOffsetTop = 30;
    const brickOffsetLeft = 20;

    let bricks = [];
    function initBricks() {
      bricks = [];
      for (let c = 0; c < brickColumnCount; c++) {
        bricks[c] = [];
        for (let r = 0; r < brickRowCount; r++) {
          bricks[c][r] = { x: 0, y: 0, status: 1 };
        }
      }
    }

    function resetGame() {
      score = 0;
      lives = 3;
      gameOver = false;
      scoreEl.textContent = score;
      livesEl.textContent = lives;
      x = canvas.width / 2;
      y = canvas.height - 30;
      dx = 3;
      dy = -3;
      paddleX = (canvas.width - paddleWidth) / 2;
      initBricks();
    }

    document.addEventListener('mousemove', e => {
      const rect = canvas.getBoundingClientRect();
      const relativeX = e.clientX - rect.left;
      if (relativeX > 0 && relativeX < canvas.width) {
        paddleX = relativeX - paddleWidth / 2;
      }
    });

    document.addEventListener('keydown', e => {
      if (e.key === 'Right' || e.key === 'ArrowRight' || e.key === 'd') rightPressed = true;
      else if (e.key === 'Left' || e.key === 'ArrowLeft' || e.key === 'a') leftPressed = true;
    });

    document.addEventListener('keyup', e => {
      if (e.key === 'Right' || e.key === 'ArrowRight' || e.key === 'd') rightPressed = false;
      else if (e.key === 'Left' || e.key === 'ArrowLeft' || e.key === 'a') leftPressed = false;
    });

    function collisionDetection() {
      for (let c = 0; c < brickColumnCount; c++) {
        for (let r = 0; r < brickRowCount; r++) {
          const b = bricks[c][r];
          if (b.status === 1) {
            if (x > b.x && x < b.x + brickWidth && y > b.y && y < b.y + brickHeight) {
              dy = -dy;
              b.status = 0;
              score += 10;
              scoreEl.textContent = score;
              if (score === brickRowCount * brickColumnCount * 10) {
                gameOver = true;
              }
            }
          }
        }
      }
    }

    function draw() {
      ctx.fillStyle = '#050811';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      if (gameOver) {
        ctx.fillStyle = score >= 240 ? '#22c55e' : '#ef4444';
        ctx.font = 'bold 24px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(score >= 240 ? 'CORE OVERCLOCK WIN!' : 'SYSTEM DESTROYED (GAME OVER)', canvas.width / 2, canvas.height / 2);
        requestAnimationFrame(draw);
        return;
      }

      // Draw bricks
      for (let c = 0; c < brickColumnCount; c++) {
        for (let r = 0; r < brickRowCount; r++) {
          if (bricks[c][r].status === 1) {
            const brickX = c * (brickWidth + brickPadding) + brickOffsetLeft;
            const brickY = r * (brickHeight + brickPadding) + brickOffsetTop;
            bricks[c][r].x = brickX;
            bricks[c][r].y = brickY;
            ctx.fillStyle = r % 2 === 0 ? '#a855f7' : '#ec4899';
            ctx.fillRect(brickX, brickY, brickWidth, brickHeight);
          }
        }
      }

      collisionDetection();

      // Draw ball
      ctx.beginPath();
      ctx.arc(x, y, ballRadius, 0, Math.PI * 2);
      ctx.fillStyle = '#38bdf8';
      ctx.fill();
      ctx.closePath();

      // Draw paddle
      ctx.fillStyle = '#c084fc';
      ctx.fillRect(paddleX, canvas.height - paddleHeight, paddleWidth, paddleHeight);

      // Bounce walls
      if (x + dx > canvas.width - ballRadius || x + dx < ballRadius) dx = -dx;
      if (y + dy < ballRadius) dy = -dy;
      else if (y + dy > canvas.height - ballRadius) {
        if (x > paddleX && x < paddleX + paddleWidth) {
          dy = -dy;
        } else {
          lives--;
          livesEl.textContent = lives;
          if (!lives) {
            gameOver = true;
          } else {
            x = canvas.width / 2;
            y = canvas.height - 30;
            dx = 3;
            dy = -3;
            paddleX = (canvas.width - paddleWidth) / 2;
          }
        }
      }

      if (rightPressed && paddleX < canvas.width - paddleWidth) paddleX += 6;
      else if (leftPressed && paddleX > 0) paddleX -= 6;

      x += dx;
      y += dy;
      requestAnimationFrame(draw);
    }

    resetGame();
    draw();
  </script>
</body>
</html>"""


def generate_space_shooter_game(title: str = "Cyber Space Defender 2026") -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>""" + title + """</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #050811; color: #10b981; font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; }
    h1 { margin-bottom: 8px; font-size: 24px; text-shadow: 0 0 10px #10b981; }
    canvas { border: 2px solid #10b981; box-shadow: 0 0 20px rgba(16, 185, 129, 0.3); border-radius: 8px; background: #000; }
    button { background: #059669; border: none; color: white; padding: 8px 16px; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 10px; }
  </style>
</head>
<body>
  <h1>""" + title + """</h1>
  <div style="margin-bottom: 8px; font-weight: bold;">SCORE: <span id="score">0</span></div>
  <canvas id="gameCanvas" width="400" height="500"></canvas>
  <button onclick="resetGame()">Restart Mission</button>
  <div style="margin-top: 10px; font-size: 13px; color: #94a3b8;">Use Arrow Keys/WASD to fly, SPACEBAR to fire plasma bolts.</div>

  <script>
    const canvas = document.getElementById('gameCanvas');
    const ctx = canvas.getContext('2d');
    const scoreEl = document.getElementById('score');

    let player = { x: 180, y: 440, w: 30, h: 30, speed: 5 };
    let bullets = [];
    let enemies = [];
    let stars = [];
    let score = 0;
    let gameOver = false;
    let keys = {};

    for (let i = 0; i < 50; i++) {
      stars.push({ x: Math.random() * canvas.width, y: Math.random() * canvas.height, s: Math.random() * 2 + 1 });
    }

    function resetGame() {
      player.x = 180;
      player.y = 440;
      bullets = [];
      enemies = [];
      score = 0;
      scoreEl.textContent = score;
      gameOver = false;
    }

    window.addEventListener('keydown', e => {
      keys[e.code] = true;
      if (e.code === 'Space' && !gameOver) {
        bullets.push({ x: player.x + player.w / 2 - 2, y: player.y, w: 4, h: 10 });
      }
    });
    window.addEventListener('keyup', e => { keys[e.code] = false; });

    function update() {
      if (gameOver) return;

      if ((keys['ArrowLeft'] || keys['KeyA']) && player.x > 0) player.x -= player.speed;
      if ((keys['ArrowRight'] || keys['KeyD']) && player.x < canvas.width - player.w) player.x += player.speed;
      if ((keys['ArrowUp'] || keys['KeyW']) && player.y > 0) player.y -= player.speed;
      if ((keys['ArrowDown'] || keys['KeyS']) && player.y < canvas.height - player.h) player.y += player.speed;

      // Update bullets
      for (let i = bullets.length - 1; i >= 0; i--) {
        bullets[i].y -= 8;
        if (bullets[i].y < 0) bullets.splice(i, 1);
      }

      // Spawn enemies
      if (Math.random() < 0.03) {
        enemies.push({ x: Math.random() * (canvas.width - 25), y: -25, w: 25, h: 25, speed: Math.random() * 2 + 2 });
      }

      // Update enemies
      for (let i = enemies.length - 1; i >= 0; i--) {
        enemies[i].y += enemies[i].speed;

        // Player collision
        if (
          player.x < enemies[i].x + enemies[i].w &&
          player.x + player.w > enemies[i].x &&
          player.y < enemies[i].y + enemies[i].h &&
          player.y + player.h > enemies[i].y
        ) {
          gameOver = true;
        }

        // Bullet collision
        for (let j = bullets.length - 1; j >= 0; j--) {
          if (
            bullets[j].x < enemies[i].x + enemies[i].w &&
            bullets[j].x + bullets[j].w > enemies[i].x &&
            bullets[j].y < enemies[i].y + enemies[i].h &&
            bullets[j].y + bullets[j].h > enemies[i].y
          ) {
            enemies.splice(i, 1);
            bullets.splice(j, 1);
            score += 20;
            scoreEl.textContent = score;
            break;
          }
        }

        if (enemies[i] && enemies[i].y > canvas.height) enemies.splice(i, 1);
      }
    }

    function render() {
      ctx.fillStyle = '#050811';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      // Starfield
      ctx.fillStyle = '#ffffff';
      for (let star of stars) {
        ctx.fillRect(star.x, star.y, star.s, star.s);
        star.y += star.s * 0.5;
        if (star.y > canvas.height) star.y = 0;
      }

      if (gameOver) {
        ctx.fillStyle = '#ef4444';
        ctx.font = 'bold 26px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('SHIP DESTROYED', canvas.width / 2, canvas.height / 2);
        ctx.font = '16px sans-serif';
        ctx.fillStyle = '#10b981';
        ctx.fillText('Press Restart Mission to play again', canvas.width / 2, canvas.height / 2 + 30);
        return;
      }

      // Draw player
      ctx.fillStyle = '#10b981';
      ctx.beginPath();
      ctx.moveTo(player.x + player.w / 2, player.y);
      ctx.lineTo(player.x, player.y + player.h);
      ctx.lineTo(player.x + player.w, player.y + player.h);
      ctx.closePath();
      ctx.fill();

      // Bullets
      ctx.fillStyle = '#38bdf8';
      for (let b of bullets) ctx.fillRect(b.x, b.y, b.w, b.h);

      // Enemies
      ctx.fillStyle = '#f43f5e';
      for (let e of enemies) ctx.fillRect(e.x, e.y, e.w, e.h);
    }

    function loop() {
      update();
      render();
      requestAnimationFrame(loop);
    }

    resetGame();
    loop();
  </script>
</body>
</html>"""


def create_game_project(game_type: str, title: str, output_dir: Path) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_type = game_type.lower().strip()

    if "breakout" in clean_type or "brick" in clean_type:
        html_code = generate_breakout_game(title)
        resolved_type = "breakout"
    elif "space" in clean_type or "shooter" in clean_type or "invader" in clean_type:
        html_code = generate_space_shooter_game(title)
        resolved_type = "space_shooter"
    else:
        # Default or snake
        html_code = generate_snake_game(title)
        resolved_type = "snake"

    index_html = output_dir / "index.html"
    index_html.write_text(html_code, encoding="utf-8")

    manifest = {
        "title": title,
        "type": resolved_type,
        "entry": "index.html",
        "tech": "HTML5 Canvas + ECMAScript Vanilla",
        "offline_playable": True,
        "files": ["index.html"],
    }
    (output_dir / "adix_game.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Generate zip archive
    zip_path = output_dir / f"{resolved_type}_game.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(index_html, arcname="index.html")
        zf.write(output_dir / "adix_game.json", arcname="adix_game.json")

    return {
        "success": True,
        "game_type": resolved_type,
        "title": title,
        "entry_html": str(index_html.resolve()),
        "zip_path": str(zip_path.resolve()),
        "file_size": index_html.stat().st_size,
        "preview_url": f"/api/projects/preview/{output_dir.name}/index.html",
    }
