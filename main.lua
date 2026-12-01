-- gun and bullets logic
local guns = {}

local function spawnBullet(x, y, angle, speed, damage, life, penetration)
    table.insert(bullets, {
        x = x, y = y,
        angle = angle,
        speed = speed,
        penetration = penetration or 1,
        damage = damage,
        life = life or 1      -- seconds before it disappears
    })
end

guns.pistol = {
    name = "Pistol",
    damage = 10,
    maxAmmo = 6,
    penetration = 1,          -- how many enemies it can hit before disappearing
    cooldown = 0.25,          -- seconds between shots
    bulletSpeed = 2000,
    fire = function(self, x, y, angle)
        spawnBullet(x, y, angle, self.bulletSpeed, self.damage, 1, self.penetration)
    end
}

guns.shotgun = {
    name = "Shotgun",
    damage = 3,               -- per pellet
    maxAmmo = 2,
    penetration = 2,
    cooldown = 0.8,
    bulletSpeed = 1000,
    pellets = 7,
    spread = math.rad(30),    -- total cone width
    fire = function(self, x, y, angle)
        for i = 1, self.pellets do
            local offset = (math.random() - 0.5) * self.spread
            spawnBullet(x, y, angle + offset, self.bulletSpeed, self.damage, 0.4, self.penetration)
        end
    end
}

guns.hunting_rifle = {
    name = "Hunting Rifle",
    damage = 100,
    maxAmmo = 3,
    cooldown = 1.0,
    bulletSpeed = 5000,
    penetration = 3,
    fire = function(self, x, y, angle)
        spawnBullet(x, y, angle, self.bulletSpeed, self.damage, 1, self.penetration)
    end
}

local function newGun(template)
    local g = setmetatable({}, { __index = template })  -- falls back to template fields
    g.ammo = template.maxAmmo
    g.cooldownTimer = 0
    return g
end

local maps = {
    test = {
        file = 'map_test/testmap.lua',
        nextMap = 'cave',
        doorMap = 'church',
        spawn = { x = 6, y = 4 },
    },
    cave = {
        file = 'map_test/cave.lua',
        spawnOffset = 2,
        gateMap = 'test',
        exitSpawn = { x = 5, y = 4 },     -- where you land on the test map after leaving the cave
    },
    church = {
        file = 'map_test/church.lua',
        spawn = { x = 15, y = 27 },
        gateMap = 'test',
        exitSpawn = { x = 15, y = 7 },    -- in front of the church doors
    },
    saloon = {
        --file = 'map_test/saloon.lua',
        spawn = { x = 15, y = 27 },
        gateMap = 'test',
        exitSpawn = { x = 15, y = 7 },    -- in front of the saloon doors
    }
}

local pendingMap, pendingOpened = nil, false

local states = {cave_clear = false, church_clear = false, saloon_clear = false, boss = false}

function loadMap(name, spawnOverride)
    local def = maps[name]
    currentMap = name
    gameMap = sti(def.file)

    -- find the hole marker (tile 375) in Interactibles
    holeTile = nil
    local inter = gameMap.layers["Interactibles"]
    for y = 1, gameMap.height do
        for x = 1, gameMap.width do
            local t = inter.data[y] and inter.data[y][x]
            if t and t.gid == 375 then holeTile = { x = x, y = y } end
        end
    end

    -- where the player appears
    local spawn = spawnOverride or def.spawn
    if spawn then
        player.xtile, player.ytile = spawn.x, spawn.y
    else
        player.xtile = holeTile.x + def.spawnOffset
        player.ytile = holeTile.y
    end
    player.x = (player.xtile - 1) * 64 + 8
    player.y = (player.ytile - 1) * 64 - 4

    -- recreate the hole NPC on this map's marker
    if holeTile then
        hole = npc.new('sprites_test/player-sheet.png',
                       (holeTile.x - 1) * 64 + 8, (holeTile.y - 1) * 64 - 4, 0, 0)
        narrator:bindNPC(hole, charHole, "mysteriousHole")
    end

    bullets = {}
    pendingMap, pendingOpened = nil, false
    cam:lookAt(player.x + 24, player.y + 36)   -- snap camera, no sliding across the map
end

function love.load()
    anim8 = require 'libraries/anim8'
    camera = require 'libraries/camera'
    sti = require 'libraries/sti'
    npc = require 'libraries/npc'
    narrator = require 'libraries/narrator'
    enemies = require 'enemies'
    screens = {main = "game", current = "title", death = "death"}


    --load in all audio files
    music = love.audio.newSource("audio/background_main.mp3", "stream")
    music:setLooping(true)
    music:setVolume(0.3)
    --music:play()

    pistol_shot = love.audio.newSource("audio/Pistol02.ogg", "static")
    pistol_shot:setVolume(0.3)

    player_hit = love.audio.newSource("audio/hit_sound.mp3.mov", "static")
    player_hit:setVolume(0.3)

    title = love.graphics.newImage('sprites_test/title.png')

    player = {}
    player.x = 8
    player.xtile = 6
    player.y = 64
    player.ytile = 4
    player.test = 0
    player.looking = "left"
    player.sprite = love.graphics.newImage('sprites_test/slug.png')
    player.spriteSheet = love.graphics.newImage('sprites_test/player-sheet-resized.png')
    player.grid = anim8.newGrid(48, 72, player.spriteSheet:getWidth(), player.spriteSheet:getHeight())

    player.animations = {}
    player.animations.down  = anim8.newAnimation(player.grid('1-4', 1), 0.2)
    player.animations.left  = anim8.newAnimation(player.grid('1-4', 2), 0.2)
    player.animations.right = anim8.newAnimation(player.grid('1-4', 3), 0.2)
    player.animations.up    = anim8.newAnimation(player.grid('1-4', 4), 0.2)
    player.anim = player.animations.left

    cam = camera(player.x + 24, player.y + 36)

    narrator:init()

    charHole = narrator:newCharacter("Hole", "sprites_test/slug.png")

    loadMap("test") --load the first map

    background = love.graphics.newImage('sprites_test/background.png')
    bullets = {}

    reload = {
        active = false,
        phase = "enter",            -- "enter" or "load"
        enterSeq = { "lshift", "w" },    -- main sequence: starts reload mode
        loadSeq = { "a", "d" },     -- repeatable: +1 bullet each time
        closeKey = "q",        -- exits reload mode
        index = 1,
        timeout = 0.5,              -- max seconds between keys inside a sequence
        timer = 0
    }
    inventory = { newGun(guns.pistol), newGun(guns.shotgun), newGun(guns.hunting_rifle) }
    currentGunIndex = 1
    gun = inventory[currentGunIndex]  
    
    --load enemies
    enemies.load(player)

    enemies.onEnemyKilled = function(enemy)
        score = score + enemy.points
        kills = kills + 1
        if score > highscore then highscore = score end
    end

    score, kills, highscore = 0, 0, 0
    loadGame()

    enemies.onPlayerDeath = function(player)
        screens.current = "death"
        enemies.clean(player)
        saveGame()
        
    end
    states = {cave_clear = false, church_clear = false, saloon_clear = false, boss = false}
end

function love.quit()
    saveGame()

end

local function shoot()
    if screens.current ~= "game" then return end
    if not gun then return end
    if gun.ammo <= 0 or gun.cooldownTimer > 0 then return end

    -- sprite is 12x18 drawn at scale 4, so offset to roughly its center
    local px = player.x + 12 * 4 / 2
    local py = player.y + 18 * 4 / 2
    local mx, my = cam:mousePosition()
    local angle = math.atan2(my - py, mx - px)

    pistol_shot:play()
    gun:fire(px, py, angle) -- the gun decides what "firing" means
    gun.ammo = gun.ammo - 1
    gun.cooldownTimer = gun.cooldown

end

function love.mousepressed(x, y, button)
    if reload.active then return end
    if button == 1 and not gun.automatic then shoot() end
end

local function cancelReload()
    reload.active = false
    reload.index = 1
    reload.timer = 0
    reload.gun_closed = True
    reload.phase = "enter"
end

local function handleReloadKey(key)
    if reload.phase == "enter" then
        if key == reload.enterSeq[reload.index] then
            reload.index = reload.index + 1
            reload.timer = reload.timeout

            if reload.index > #reload.enterSeq then
                reload.phase = "load"
                reload.index = 1
                reload.timer = 0
            end
        else
            cancelReload()                 -- wrong key aborts entry
        end

    else -- "load" phase
        if key == reload.closeKey then
            cancelReload()                 -- keep the bullets already loaded
            return
        end

        if key == reload.loadSeq[reload.index] then
            reload.index = reload.index + 1
            reload.timer = reload.timeout

            if reload.index > #reload.loadSeq then
                gun.ammo = gun.ammo + 1  -- one bullet per completed sub-sequence
                reload.index = 1
                reload.timer = 0

                if gun.ammo >= gun.maxAmmo then
                    cancelReload()         -- full, exit automatically
                end
            end
        else
            reload.index = 1             -- typo resets the sub-sequence only
            reload.timer = 0
        end
    end
end

function obstacleAt(x, y)
    local layer = gameMap.layers["Collision"]
    return layer.data[y] and layer.data[y][x]
end 

local GATE_GIDS = { [387] = true, [388] = true, [405] = true, [406] = true, 
[89] = true, [90] = true, [91] = true, [92] = true, [105] = true, [106] = true, [107] = true, [108] = true }

function gateAt(x, y)
    local layer = gameMap.layers["Interactibles"]
    local t = layer.data[y] and layer.data[y][x]
    return t and GATE_GIDS[t.gid] or false
end

function love.keypressed(key)
    if key == "escape" then love.event.quit() end
    
    if screens.current ~= "game" then
        if key == "return" then
            screens.current = "game"
        end
        return
    end

    if key == "p" then gun.ammo = gun.maxAmmo end  -- cheat code for testing

    if reload.active then
            handleReloadKey(key)
            return
        end
            -- Start the sequence
    if key == reload.enterSeq[1] and gun.ammo < gun.maxAmmo then
        reload.active = true
        reload.phase = "enter"
        reload.index = 2
        reload.timer = reload.timeout
        return
    end

    local n = tonumber(key)
    if n and inventory[n] and not reload.active then
        currentGunIndex = n
        gun = inventory[n]
    end


    local talking = narrator:isOpen()

    local function tryMove(dx, dy, anim, look)
        player.anim = anim
        player.looking = look
        local nx, ny = player.xtile + dx, player.ytile + dy
        if nx >= 1 and nx <= gameMap.width and ny >= 1 and ny <= gameMap.height
        and not obstacleAt(nx, ny) then
            player.xtile, player.ytile = nx, ny
        end
    end

    if not talking then
        if key == "w" then tryMove(0, -1, player.animations.up, 0) end
        if key == "a" then tryMove(-1, 0, player.animations.left, 1) end
        if key == "s" then tryMove(0, 1, player.animations.down, 2) end
        if key == "d" then tryMove(1, 0, player.animations.right, 3) end
    end

    local xLook, yLook = player.xtile, player.ytile
    if player.looking == 0 then yLook = yLook - 1 end
    if player.looking == 1 then xLook = xLook - 1 end
    if player.looking == 2 then yLook = yLook + 1 end
    if player.looking == 3 then xLook = xLook + 1 end

    if key == "e" and not talking and holeTile
    and xLook == holeTile.x and yLook == holeTile.y then
        narrator:startScript(hole)
        pendingMap = maps[currentMap].nextMap   -- nil on the cave = nothing happens
    end

    local doorTarget = maps[currentMap].doorMap
    if key == "e" and not talking and doorTarget and gateAt(xLook, yLook) then
        loadMap(doorTarget)
        return
    end

    local gateTarget = maps[currentMap].gateMap
    local isClear = (currentMap == "cave" and cave_clear) or (currentMap == "church" and church_clear) or (currentMap == "saloon" and saloon_clear)
    if key == "e" and not talking and gateTarget and (gateAt(xLook, yLook) or gateAt(player.xtile, player.ytile)) and isClear then
        loadMap(gateTarget, maps[currentMap].exitSpawn)
        return
    end

    if narrator:isOpen() then
        if key == "space" then narrator:onAction() end
        if key == "w" then narrator:prevOption() end
        if key == "s" then narrator:nextOption() end
    end
            
end

local function updateCamera(dt)
    local smoothness = 5   -- try 5-12; higher = snappier
    local t = 1 - math.exp(-smoothness * dt)

    -- target = center of the sprite
    local tx = player.x + 24
    local ty = player.y + 36
    cam:move((tx - cam.x) * t, (ty - cam.y) * t)

    -- clamp to map bounds
    local w, h = love.graphics.getDimensions()
    local mapW = gameMap.width * gameMap.tilewidth
    local mapH = gameMap.height * gameMap.tileheight

    local cx, cy = cam.x, cam.y
    if mapW > w then cx = math.max(w/2, math.min(cx, mapW - w/2)) else cx = mapW / 2 end
    if mapH > h then cy = math.max(h/2, math.min(cy, mapH - h/2)) else cy = mapH / 2 end
    cam:lookAt(cx, cy)
end


function love.update(dt)
    if screens.current ~= "game" then return end

    if pendingMap then
        if narrator:isOpen() then
            pendingOpened = true
        elseif pendingOpened then
            loadMap(pendingMap)     -- dialogue just closed: go to the cave
            return
        end
    end

    local isMoving = false
    player.x = (player.xtile-1)*64 + 8
    player.y = (player.ytile-1)*64 - 4
    updateCamera(dt)
    if narrator:isOpen() then
        return
    end

    for i = #bullets, 1, -1 do
        local b = bullets[i]
        b.x = b.x + math.cos(b.angle) * b.speed * dt
        b.y = b.y + math.sin(b.angle) * b.speed * dt
        b.life = b.life - dt
        if b.life <= 0 then table.remove(bullets, i) end
    end

    local cleared = (currentMap == "cave" and cave_clear) or (currentMap == "church" and church_clear) or (currentMap == "saloon" and saloon_clear)
    if (not cleared and currentMap ~= "test") or boss == true then
        enemies.update(dt, player, bullets, gameMap)
    end

    if reload.active then
        local timing = (reload.phase == "enter") or (reload.index > 1)
        if timing then
            reload.timer = reload.timer - dt
            if reload.timer <= 0 then
                if reload.phase == "enter" then
                    cancelReload()         -- took too long to enter
                else
                    reload.index = 1     -- drop the half-typed sub-sequence
                end
            end
        end
        return  -- don't move while reloading
    end 

    if gun.cooldownTimer > 0 then
        gun.cooldownTimer = gun.cooldownTimer - dt
    end

    --I love being offset yipee
    player.x=(player.xtile-1)*64+8
    player.y=(player.ytile-1)*64-4

    if not isMoving then
        player.anim:gotoFrame(2)
    end
    

    player.anim:update(dt)
    hole:update(dt)
    narrator:update(dt)

    --handlle room clearing
    if currentMap == "cave" and kills >= 10 then
        enemies.clean(player)
        cave_clear = true
        saveGame()
        kills = 0
    end

    if currentMap == "church" and kills >= 10 then
        enemies.clean(player)
        church_clear = true
        saveGame()
        kills = 0
    end

    if currentMap == "saloon" and kills >= 10 then
        enemies.clean(player)
        saloon_clear = true
        saveGame()
        kills = 0
    end
end

--save game state to file
local SAVE_FILE = "saves/high_score.txt"

function saveGame()
    love.filesystem.createDirectory("saves")   -- no-op if it already exists
        local data = string.format("score=%d\nkills=%d\nhighscore=%d\n",
                                score, kills, highscore)
        local ok, err = love.filesystem.write(SAVE_FILE, data)
        if not ok then print("save failed: " .. tostring(err)) end
end

function loadGame()
    if not love.filesystem.getInfo(SAVE_FILE) then return end   -- first run

    local data = {}
    for line in love.filesystem.lines(SAVE_FILE) do
        local key, value = line:match("^(%w+)=(%-?%d+)$")
        if key then data[key] = tonumber(value) end
    end
    highscore = data.highscore or 0
end

function love.draw()
    local w = love.graphics.getWidth()
    local h = love.graphics.getHeight()

    -- Get image dimensions
    local imgW = title:getWidth()
    local imgH = title:getHeight()

    -- Calculate scaling factors to fit the image to the window
    local scaleX = w / imgW
    local scaleY = h / imgH

    if screens.current == "title" then
        love.graphics.draw(title, 0, 0, 0 , scaleX, scaleY)
        love.graphics.print("Press Enter to Start", 350, 500)
        return
    end

    if screens.current == "death" then
        love.graphics.print("DIED", 350, 300)
        return
    end
    
    cam:attach()
    gameMap:drawLayer(gameMap.layers["Tile Layer 1"])
    gameMap:drawLayer(gameMap.layers["Collision"])
    gameMap:drawLayer(gameMap.layers["Interactibles"])
    if gameMap.layers["Decor"] then
        gameMap:drawLayer(gameMap.layers["Decor"])
    end
    --love.graphics.draw(background, 0, 0)
    player.anim:draw(player.spriteSheet, player.x, player.y, nil, 1)
    --hole:draw()
    for _, b in ipairs(bullets) do
        love.graphics.circle("fill", b.x, b.y, 5)
    end

    enemies.draw()
    cam:detach()

    love.graphics.print("Ammo: " .. gun.ammo .. " (shift W to reload - a d to add bullets)", 10, 10)
    love.graphics.print("switch gun with 1-3", 10, 30)
    love.graphics.print("current gun: " .. inventory[currentGunIndex].name, 10, 50)
    love.graphics.print("xtile: " .. player.xtile .. "ytile: " .. player.ytile, 10, 70)
    love.graphics.print("(x, y): (".. player.x .. ", " .. player.y .. ")", 10, 90)
    love.graphics.print("Score: " .. score .. "  Kills: " .. kills .. "  Best: " .. highscore, 10, 190)
    love.graphics.print("Health: " .. player.hp, 10, 210)
    love.graphics.print("church cleared: " .. (church_clear and "Yes" or "No"), 10, 230)
    love.graphics.print("cave cleared: " .. (cave_clear and "Yes" or "No"), 10, 250)
    love.graphics.print("current: " .. currentMap, 10, 270)
--    local px = player.x + 12 * 4 / 2a`
 --   local py = player.y + 18 * 4 / 2
 --   local mx, my = love.mouse.getPosition()
 --   local angle = math.atan2(my - 300, mx - 400) * 57.29578
 --   love.graphics.print("(x, y): (".. mx .. ", " .. my .. ")", 10, 110)
 --   love.graphics.print("(x, y): (".. 400 .. ", " .. 300 .. ")", 10, 130)
    love.graphics.print("looking: " .. player.looking, 10, 150)
    
    -- love.graphics.print("xLook: " .. player.test, 10, 130)
    narrator:draw()
end

