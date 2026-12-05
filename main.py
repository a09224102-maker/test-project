import heapq
import math
import random
import pygame

pygame.init()
pygame.display.set_caption("Frontline: Machine War")
TILE = 40
COLS, ROWS = 30, 20
MAP_W, MAP_H = COLS * TILE, ROWS * TILE
PANEL_W = 300
WIDTH, HEIGHT = MAP_W + PANEL_W, MAP_H
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()
FONT = pygame.font.SysFont("segoeui", 16)
SMALL = pygame.font.SysFont("segoeui", 13)
BIG = pygame.font.SysFont("segoeui", 22, bold=True)

GRASS, FOREST, MUD, WATER, BRIDGE, ROAD, TOWN = range(7)
TERRAIN_NAMES = ["Grass", "Forest", "Mud", "Water", "Bridge", "Road", "Town"]
TERRAIN_COLORS = [(99,121,80),(43,78,55),(118,91,64),(40,94,131),(181,154,112),(139,128,103),(119,118,107)]
UNIT_TYPES = {
 "Tank": dict(hp=115, attack=34, rng=3, move=3, cost=30, symbol="T", role="armor"),
 "Carrier": dict(hp=85, attack=24, rng=3, move=3, cost=24, symbol="C", role="armor"),
 "Anti-air": dict(hp=75, attack=28, rng=4, move=2, cost=26, symbol="A", role="anti_air"),
 "Artillery": dict(hp=70, attack=43, rng=7, move=1, cost=34, symbol="G", role="artillery"),
 "Jammer": dict(hp=65, attack=0, rng=0, move=2, cost=28, symbol="J", role="support"),
 "Scout": dict(hp=48, attack=15, rng=3, move=4, cost=18, symbol="S", role="scout"),
 "Drone": dict(hp=38, attack=24, rng=4, move=4, cost=22, symbol="D", role="air"),
 "Robot tank": dict(hp=100, attack=29, rng=3, move=2, cost=0, symbol="R", role="armor"),
 "Quadruped": dict(hp=58, attack=22, rng=2, move=3, cost=0, symbol="Q", role="scout"),
 "Strike drone": dict(hp=38, attack=25, rng=4, move=4, cost=0, symbol="U", role="air"),
 "Relay drone": dict(hp=44, attack=0, rng=0, move=3, cost=0, symbol="L", role="support"),
 "Rocket launcher": dict(hp=78, attack=37, rng=6, move=1, cost=0, symbol="M", role="artillery"),
 "Recovery bot": dict(hp=68, attack=14, rng=1, move=2, cost=0, symbol="W", role="support"),
}
units, logs = [], []
projectiles = []
terrain = [[GRASS for _ in range(COLS)] for _ in range(ROWS)]
bridge_hp = {}
turn, supplies, selected, mode, game_over, weather = 1, 95, None, "Move", False, "Clear"
sandbox = False
buttons = []
def log(message):
    logs.insert(0, f"T{turn}: {message}")
    del logs[12:]
def distance(a,b):
    return abs(a["x"]-b["x"]) + abs(a["y"]-b["y"])
def make_unit(kind, side, x, y):
    d=UNIT_TYPES[kind]
    u={"kind":kind,"side":side,"x":x,"y":y,"hp":d["hp"],"max_hp":d["hp"],"acted":False}
    units.append(u)
    return u
def at(x,y):
    return next((u for u in units if u["hp"]>0 and u["x"]==x and u["y"]==y),None)
def init():
    global turn,supplies,selected,mode,game_over,weather,sandbox
    sandbox = False
    units.clear(); logs.clear(); projectiles.clear(); bridge_hp.clear(); turn=1; supplies=95; selected=None; mode="Move"; game_over=False; weather="Clear"
    for y in range(ROWS):
        for x in range(COLS):
            t=GRASS
            if (x*17+y*29)%31==0: t=FOREST
            if (x*11+y*7)%47==0: t=MUD
            if x==15: t=WATER
            if x==15 and y in (4,15): t=BRIDGE
            if y==10 and 3<x<27 and x!=15: t=ROAD
            if 1<x<6 and 7<y<13: t=TOWN
            if t==BRIDGE: bridge_hp[(x,y)]=100
            terrain[y][x]=t
    for kind,x,y in [("Tank",2,4),("Tank",3,10),("Carrier",4,6),("Anti-air",2,8),("Artillery",2,13),("Jammer",5,9),("Scout",6,4),("Drone",5,2)]:
        make_unit(kind,"human",x,y)
    for kind,x,y in [("Robot tank",26,4),("Robot tank",26,14),("Quadruped",24,3),("Quadruped",24,9),("Strike drone",28,6),("Strike drone",28,12),("Relay drone",25,8),("Rocket launcher",27,17),("Recovery bot",24,17)]:
        make_unit(kind,"ai",x,y)
    log("Contact! Autonomous mechanized forces are advancing from the east.")
    log("Hold the river line. Bridges can be demolished; drones fly above the ground.")
def walkable(x,y,mover=None):
    if not (0<=x<COLS and 0<=y<ROWS): return False
    flying=mover is not None and mover["kind"] in ("Drone","Strike drone","Relay drone")
    return flying or terrain[y][x]!=WATER
def pathfind(start, goal, mover):
    start=(start["x"],start["y"]); goal=(goal[0],goal[1])
    frontier=[(0,start)]; came={start:None}; cost={start:0}
    while frontier:
        _,cur=heapq.heappop(frontier)
        if cur==goal: break
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nxt=(cur[0]+dx,cur[1]+dy)
            if not walkable(nxt[0],nxt[1],mover): continue
            other=at(*nxt)
            if other and other is not mover: continue
            step=2 if terrain[nxt[1]][nxt[0]]==MUD else 1
            new=cost[cur]+step
            if new<cost.get(nxt,99999):
                cost[nxt]=new; came[nxt]=cur
                heuristic=abs(nxt[0]-goal[0])+abs(nxt[1]-goal[1])
                heapq.heappush(frontier,(new+heuristic,nxt))
    if goal not in came: return []
    route=[]; cur=goal
    while cur!=start:
        route.append(cur); cur=came[cur]
    return list(reversed(route))
def pathfind_toward_enemy(mover,target):
    """Find the shortest route to a free tile from which mover can attack target."""
    attack_range=max(1,UNIT_TYPES[mover["kind"]]["rng"])
    candidates=[]
    for y in range(max(0,target["y"]-attack_range),min(ROWS,target["y"]+attack_range+1)):
        for x in range(max(0,target["x"]-attack_range),min(COLS,target["x"]+attack_range+1)):
            if abs(x-target["x"])+abs(y-target["y"])>attack_range: continue
            if not walkable(x,y,mover): continue
            occupant=at(x,y)
            if occupant and occupant is not mover: continue
            route=pathfind(mover,(x,y),mover)
            if route: candidates.append(route)
    if not candidates: return []
    return min(candidates,key=len)
def terrain_defense(u):
    t=terrain[u["y"]][u["x"]]
    return 0.18 if t==FOREST else 0.10 if t==TOWN else 0.05 if t==MUD else 0
def visible_enemy(u):
    # Fog of war is disabled: every unit is always visible.
    return True
    if u["side"]!="ai": return True
    viewers=[v for v in units if v["hp"]>0 and v["side"]=="human"]
    return any(distance(v,u)<= (8 if v["kind"]=="Scout" else 7 if v["kind"]=="Drone" else 5) for v in viewers)
def threat_value(target):
    d=UNIT_TYPES[target["kind"]]
    value=1.0 + d["attack"]/35 + (0.65 if d["role"]=="artillery" else 0)
    if target["kind"] in ("Artillery","Rocket launcher","Anti-air"): value+=0.35
    value += (1-target["hp"]/target["max_hp"])*0.2
    return value
def choose_target(ai):
    candidates=[u for u in units if u["hp"]>0 and u["side"]=="human" and visible_enemy(u)]
    if not candidates: return None
    # Score danger, distance, vulnerability and strategic role instead of blindly chasing the nearest unit.
    def score(t):
        d=UNIT_TYPES[ai["kind"]]
        dist=distance(ai,t)
        range_pressure=0 if dist<=d["rng"] else (dist-d["rng"])*0.20
        role_bonus=0.45 if t["kind"] in ("Artillery","Jammer","Anti-air") else 0
        wounded_bonus=(1-t["hp"]/t["max_hp"])*0.3
        return threat_value(t)+role_bonus+wounded_bonus-range_pressure-dist*0.055
    return max(candidates,key=score)
def best_attack_target(ai):
    d=UNIT_TYPES[ai["kind"]]
    targets=[u for u in units if u["hp"]>0 and u["side"]=="human" and visible_enemy(u) and distance(ai,u)<=d["rng"]]
    if not targets: return None
    return max(targets,key=lambda t: threat_value(t)+(1-t["hp"]/t["max_hp"])*0.4)
def damage_bridge(x,y,attacker):
    hp=bridge_hp.get((x,y),0)
    if hp<=0: return
    power=max(12,UNIT_TYPES[attacker["kind"]]["attack"])
    hp=max(0,hp-power)
    bridge_hp[(x,y)]=hp
    attacker["acted"]=not sandbox
    log(f"Bridge takes {power} damage ({hp}/100 durability).")
    if hp==0:
        terrain[y][x]=WATER
        log("BRIDGE DESTROYED! The river crossing has collapsed.")
def attack(attacker,target):
    d=UNIT_TYPES[attacker["kind"]]
    damage=max(1,round(d["attack"]*(1-terrain_defense(target))))
    old_hp=target["hp"]
    target["hp"]=max(0,target["hp"]-damage)
    actual=old_hp-target["hp"]
    attacker["acted"]=not sandbox
    sx=attacker["x"]*TILE+20; sy=attacker["y"]*TILE+20
    tx=target["x"]*TILE+20; ty=target["y"]*TILE+20
    shot_color=(93,235,245) if attacker["side"]=="ai" else (244,197,105)
    projectiles.append({"start":(sx,sy),"end":(tx,ty),"born":pygame.time.get_ticks(),"color":shot_color})
    log(f'{attacker["kind"]} deals {actual} damage to {target["kind"]} ({target["hp"]}/{target["max_hp"]} HP left).')
    if target["hp"]==0: log(f'{target["kind"]} destroyed.')
def ai_turn():
    global game_over
    if sandbox:
        log("Sandbox is active: AI turn skipped.")
        return
    ai_units=[u for u in units if u["hp"]>0 and u["side"]=="ai"]
    # High-impact units act first so the force can coordinate focus fire.
    ai_units.sort(key=lambda u: UNIT_TYPES[u["kind"]]["attack"],reverse=True)
    for ai in ai_units:
        if not any(u["hp"]>0 and u["side"]=="human" for u in units): break
        d=UNIT_TYPES[ai["kind"]]
        target=best_attack_target(ai)
        if target:
            attack(ai,target)
            continue
        target=choose_target(ai)
        if not target:
            remaining=[u for u in units if u["hp"]>0 and u["side"]=="human"]
            if not remaining: break
            target=min(remaining,key=lambda u:distance(ai,u))
        if d["move"]>0:
            route=pathfind_toward_enemy(ai,target)
            if route:
                steps=min(d["move"],len(route))
                x,y=route[steps-1]
                ai["x"],ai["y"]=x,y
                log(f'{ai["kind"]} advances toward {target["kind"]}.')
            else:
                # If the ideal firing ring is blocked, approach a free adjacent tile.
                neighbors=[]
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    x,y=target["x"]+dx,target["y"]+dy
                    if walkable(x,y,ai) and not at(x,y):
                        route2=pathfind(ai,(x,y),ai)
                        if route2: neighbors.append(route2)
                if neighbors:
                    route2=min(neighbors,key=len)
                    x,y=route2[min(d["move"],len(route2))-1]
                    ai["x"],ai["y"]=x,y
                    log(f'{ai["kind"]} maneuvers toward the human line.')
            target=best_attack_target(ai)
            if target: attack(ai,target)
    check_end()
def check_end():
    global game_over
    humans=any(u["hp"]>0 and u["side"]=="human" for u in units)
    robots=any(u["hp"]>0 and u["side"]=="ai" for u in units)
    if not humans or not robots:
        game_over=True
        log("HUMAN VICTORY" if humans else "AI VICTORY")
def end_turn():
    global turn,supplies,weather,selected
    if game_over: return
    selected=None
    weather="Rain" if random.random()<0.22 else "Clear"
    ai_turn()
    for u in units: u["acted"]=False
    turn+=1; supplies+=12
    check_end()
def draw_text(text,x,y,color=(235,243,247),font=FONT):
    screen.blit(font.render(str(text),True,color),(x,y))
def draw():
    screen.fill((16,24,32))
    # Subtle tactical-map frame.\n    pygame.draw.rect(screen,(20,29,35),(0,0,MAP_W,MAP_H),2)
    for y in range(ROWS):
        for x in range(COLS):
            t=terrain[y][x]; rect=pygame.Rect(x*TILE,y*TILE,TILE,TILE)
            pygame.draw.rect(screen,TERRAIN_COLORS[t],rect)
            if t==FOREST:
                pygame.draw.circle(screen,(28,56,40),(x*TILE+20,y*TILE+20),13)
                pygame.draw.circle(screen,(63,99,69),(x*TILE+29,y*TILE+27),8)
            elif t==ROAD:
                pygame.draw.line(screen,(180,166,139),(x*TILE,y*TILE+20),(x*TILE+40,y*TILE+20),2)
            elif t==BRIDGE:
                hp=bridge_hp.get((x,y),100)
                pygame.draw.rect(screen,(104,78,54),rect.inflate(-4,-5))
                for k in range(4):
                    pygame.draw.line(screen,(198,166,119),(x*TILE+5,y*TILE+5+k*8),(x*TILE+35,y*TILE+5+k*8),3)
                pygame.draw.line(screen,(67,52,42),(x*TILE+5,y*TILE+5),(x*TILE+35,y*TILE+35),2)
                pygame.draw.rect(screen,(25,25,25),(x*TILE+5,y*TILE+34,30,3))
                pygame.draw.rect(screen,(227,181,85),(x*TILE+5,y*TILE+34,round(30*hp/100),3))
            elif t==TOWN:
                pygame.draw.rect(screen,(83,91,88),rect.inflate(-12,-12))
            pygame.draw.rect(screen,(255,255,255,18),rect,1)
    now=pygame.time.get_ticks()
    for u in units:
        if u["hp"]<=0 or (u["side"]=="ai" and not visible_enemy(u)): continue
        cx=u["x"]*TILE+20; cy=u["y"]*TILE+20
        faction=(72,166,91) if u["side"]=="human" else (61,211,224)
        # Aim the hull toward the nearest visible opponent, giving the vehicles a battlefield-facing orientation.
        foes=[v for v in units if v["hp"]>0 and v["side"]!=u["side"] and (u["side"]=="human" or visible_enemy(v))]
        enemy=min(foes,key=lambda v:distance(u,v)) if foes else None
        angle=math.atan2(enemy["y"]-u["y"],enemy["x"]-u["x"]) if enemy else 0
        drone=u["kind"] in ("Drone","Strike drone","Relay drone")
        bob=math.sin(now/190+u["x"]*.7)*4 if drone else 0
        pygame.draw.ellipse(screen,(17,24,22),(cx-17,cy+8,34,10))
        if drone:
            # Four-rotor aircraft with a visible spinning rotor blur and altitude shadow.
            dy=round(bob); px,py=cx,cy-7+dy
            for dx,ddy in ((-13,-10),(13,-10),(-13,10),(13,10)):
                pygame.draw.line(screen,(35,43,44),(px,py),(px+dx,py+ddy),3)
                pygame.draw.circle(screen,(188,201,194),(px+dx,py+ddy),5,2)
                rotor=pygame.Surface((14,4),pygame.SRCALPHA)
                pygame.draw.ellipse(rotor,(205,218,209,125),(0,0,14,4))
                rotor=pygame.transform.rotate(rotor,(now/3+dx*ddy)%180)
                screen.blit(rotor,rotor.get_rect(center=(px+dx,py+ddy)))
            pygame.draw.ellipse(screen,(29,39,39),(px-9,py-6,18,13))
            pygame.draw.ellipse(screen,faction,(px-6,py-4,12,9))
            pygame.draw.circle(screen,(224,194,107),(px+2,py-1),2)
            if u["kind"]=="Strike drone":
                pygame.draw.line(screen,(53,58,53),(px,py+5),(px,py+13),3)
                pygame.draw.polygon(screen,(184,174,142),[(px-4,py+12),(px+4,py+12),(px,py+19)])
            elif u["kind"]=="Relay drone":
                pygame.draw.line(screen,(198,204,187),(px,py-7),(px,py-14),1)
                pygame.draw.circle(screen,(220,194,105),(px,py-15),2)
        else:
            # Build a detailed top-down armored silhouette, then rotate it toward its current target.
            sprite=pygame.Surface((54,46),pygame.SRCALPHA)
            dark=(28,34,31); metal=(75,112,76) if u["side"]=="human" else (104,137,143)
            light=(125,157,103) if u["side"]=="human" else (194,220,218)
            pygame.draw.rect(sprite,dark,(5,5,44,36),border_radius=5)
            for tx in (11,20,29,38):
                pygame.draw.circle(sprite,(112,119,103),(tx,8),3)
                pygame.draw.circle(sprite,(112,119,103),(tx,38),3)
            pygame.draw.rect(sprite,metal,(10,8,34,30),border_radius=4)
            pygame.draw.rect(sprite,light,(15,12,24,22),border_radius=3)
            pygame.draw.polygon(sprite,light,[(11,12),(18,8),(39,8),(47,16),(47,28),(39,36),(18,36),(11,30)])
            pygame.draw.circle(sprite,(49,57,48),(27,22),8)
            pygame.draw.circle(sprite,(67,218,229) if u["side"]=="ai" else (150,181,112),(27,22),5)
            pygame.draw.line(sprite,(38,47,43),(30,22),(53,22),4)
            pygame.draw.line(sprite,(183,194,179),(30,20),(49,20),1)
            if u["kind"]=="Carrier":
                pygame.draw.rect(sprite,(55,66,57),(13,11,28,24),border_radius=5)
                for wy in (15,21,27,33):
                    pygame.draw.line(sprite,(145,153,128),(17,wy),(37,wy),1)
            elif u["kind"]=="Anti-air":
                pygame.draw.circle(sprite,(55,62,53),(27,22),9)
                for off in (-5,5):
                    pygame.draw.line(sprite,(193,187,153),(27+off,18),(50,12+off),3)
            elif u["kind"] in ("Artillery","Rocket launcher"):
                pygame.draw.rect(sprite,(53,61,52),(14,12,26,20),border_radius=4)
                if u["kind"]=="Artillery":
                    pygame.draw.line(sprite,(36,42,38),(27,22),(53,22),5)
                else:
                    for off in (-6,0,6):
                        pygame.draw.line(sprite,(191,176,140),(17,22+off),(48,22+off),3)
            elif u["kind"] in ("Quadruped","Recovery bot"):
                sprite=pygame.Surface((54,46),pygame.SRCALPHA)
                for lx,ly in ((15,13),(39,13),(15,33),(39,33)):
                    pygame.draw.line(sprite,(49,57,51),(lx,ly),(lx+(-5 if lx<27 else 5),ly+(-5 if ly<23 else 5)),4)
                    pygame.draw.circle(sprite,(147,151,130),(lx,ly),3)
                pygame.draw.ellipse(sprite,metal,(17,13,20,20))
                pygame.draw.ellipse(sprite,light,(21,16,12,14))
                pygame.draw.circle(sprite,(215,185,105),(27,21),2)
            rotated=pygame.transform.rotate(sprite,-math.degrees(angle))
            screen.blit(rotated,rotated.get_rect(center=(cx,cy)))
        # Unit affiliation stripe and health bar remain readable at the current zoom.
        pygame.draw.rect(screen,(18,23,22),(cx-15,cy+14,30,4))
        pygame.draw.rect(screen,(113,207,130) if u["hp"]>u["max_hp"]*.5 else (225,167,77),(cx-15,cy+14,round(30*max(0,u["hp"]/u["max_hp"])),4))
        if u is selected:
            pygame.draw.circle(screen,(247,218,126),(cx,cy),23,2)
            pygame.draw.circle(screen,(247,218,126),(cx,cy),26,1)
    now=pygame.time.get_ticks()
    projectiles[:] = [p for p in projectiles if now-p["born"]<420]
    for p in projectiles:
        age=now-p["born"]
        progress=min(1,age/260)
        sx,sy=p["start"]; ex,ey=p["end"]
        px=sx+(ex-sx)*progress; py=sy+(ey-sy)*progress
        pygame.draw.line(screen,p["color"],(sx,sy),(px,py),3)
        pygame.draw.circle(screen,(255,239,177),(round(px),round(py)),3)
        if age>260: pygame.draw.circle(screen,(255,190,94),(ex,ey),max(2,8-(age-260)//25),1)
    panel=pygame.Rect(MAP_W,0,PANEL_W,HEIGHT); pygame.draw.rect(screen,(27,40,50),panel)
    draw_text("FRONTLINE: MACHINE WAR",MAP_W+16,16,(159,196,216),BIG)
    draw_text(f"TURN {turn}     SUPPLIES {supplies}",MAP_W+16,52)
    draw_text(f"HUMANS {sum(u['hp']>0 and u['side']=='human' for u in units)}",MAP_W+16,78,(93,181,235))
    draw_text(f"AI FORCES {sum(u['hp']>0 and u['side']=='ai' for u in units)}",MAP_W+16,101,(235,117,103))
    draw_text(f"WEATHER: {weather}",MAP_W+16,124,(190,199,205),SMALL)
    pygame.draw.line(screen,(66,86,99),(MAP_W+14,150),(WIDTH-14,150))
    draw_text("COMMAND",MAP_W+16,164,(159,196,216))
    if selected and selected["hp"]>0:
        draw_text(selected["kind"],MAP_W+16,192)
        d=UNIT_TYPES[selected["kind"]]
        draw_text(f"Health: {selected['hp']} / {selected['max_hp']}",MAP_W+16,218)
        draw_text(f"Attack: {d['attack']}  Range: {d['rng']}",MAP_W+16,242)
        draw_text(f"Move: {d['move']}  {'Spent' if selected['acted'] else 'Ready'}",MAP_W+16,266)
    else: draw_text("Select a blue unit.",MAP_W+16,194,(175,190,200),SMALL)
    draw_text("ORDERS",MAP_W+16,302,(159,196,216))
    labels=[("Move","1"),("Attack","2"),("End turn","3"),("New battle","4"),("Sandbox: ON" if sandbox else "Sandbox: OFF","5")]
    buttons.clear()
    for i,(label,key) in enumerate(labels):
        rect=pygame.Rect(MAP_W+16+(i%2)*132,330+(i//2)*42,120,32)
        pygame.draw.rect(screen,(58,83,101) if mode==label else (43,61,74),rect,border_radius=5)
        pygame.draw.rect(screen,(103,134,151),rect,1,border_radius=5)
        draw_text(f"{label} [{key}]",rect.x+8,rect.y+7,(244,247,249),SMALL)
        buttons.append((rect,label))
    draw_text("REINFORCEMENTS",MAP_W+16,462,(159,196,216))
    names=list(UNIT_TYPES)[:7]
    for i,name in enumerate(names):
        d=UNIT_TYPES[name]; rect=pygame.Rect(MAP_W+16+(i%2)*132,488+(i//2)*34,120,27)
        affordable=supplies>=d["cost"]
        pygame.draw.rect(screen,(47,67,79) if affordable else (38,47,54),rect,border_radius=4)
        draw_text(f"{name} {d['cost']}",rect.x+5,rect.y+6,(230,237,240) if affordable else (116,127,133),SMALL)
        buttons.append((rect,"buy:"+name))
    draw_text("BATTLE LOG",MAP_W+16,624,(159,196,216))
    for i,line in enumerate(logs[:5]): draw_text(line[:34],MAP_W+16,650+i*18,(191,204,211),SMALL)
    if game_over:
        shade=pygame.Surface((MAP_W,MAP_H),pygame.SRCALPHA); shade.fill((0,0,0,130)); screen.blit(shade,(0,0))
        result="HUMAN VICTORY" if any(u["hp"]>0 and u["side"]=="human" for u in units) else "AI VICTORY"
        msg=BIG.render(result,True,(255,235,170)); screen.blit(msg,msg.get_rect(center=(MAP_W//2,MAP_H//2)))
def human_move(x,y):
    global selected
    if not selected or (selected["acted"] and not sandbox): return
    if at(x,y): return
    route=pathfind(selected,(x,y),selected)
    d=UNIT_TYPES[selected["kind"]]
    if not route: log("No clear route."); return
    if len(route)>d["move"]: log("That destination is too far away."); return
    selected["x"],selected["y"]=x,y; selected["acted"]=not sandbox
    log(f'{selected["kind"]} moved into position.')
def recruit(kind):
    global supplies
    d=UNIT_TYPES[kind]
    if supplies<d["cost"]: log("Not enough supplies."); return
    spot=next(((1,y) for y in range(1,ROWS-1) if not at(1,y)),None)
    if not spot: log("Deployment zone is blocked."); return
    supplies-=d["cost"]; make_unit(kind,"human",*spot); log(f"{kind} deployed.")
def main():
    global selected,mode,sandbox
    init(); running=True
    while running:
        for event in pygame.event.get():
            if event.type==pygame.QUIT: running=False
            elif event.type==pygame.KEYDOWN:
                if event.key==pygame.K_ESCAPE: running=False
                elif event.key==pygame.K_1: mode="Move"
                elif event.key==pygame.K_2: mode="Attack"
                elif event.key==pygame.K_3: end_turn()
                elif event.key==pygame.K_4: init()
                elif event.key==pygame.K_5:
                    sandbox=not sandbox
                    log("Sandbox mode enabled." if sandbox else "Sandbox mode disabled.")
            elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                mx,my=event.pos
                if mx>=MAP_W:
                    for rect,action in buttons:
                        if rect.collidepoint(mx,my):
                            if action in ("Move","Attack"): mode=action
                            elif action=="End turn": end_turn()
                            elif action=="New battle": init()
                            elif action.startswith("Sandbox:"):
                                sandbox=not sandbox
                                log("Sandbox mode enabled." if sandbox else "Sandbox mode disabled.")
                            elif action.startswith("buy:"): recruit(action.split(":",1)[1])
                    continue
                x,y=mx//TILE,my//TILE
                hit=at(x,y)
                if mode=="Attack":
                    if selected and hit and hit["side"]!=selected["side"] and visible_enemy(hit) and distance(selected,hit)<=UNIT_TYPES[selected["kind"]]["rng"] and (sandbox or not selected["acted"]):
                        attack(selected,hit); check_end()
                    elif selected and terrain[y][x]==BRIDGE and distance(selected,{"x":x,"y":y})<=UNIT_TYPES[selected["kind"]]["rng"] and (sandbox or not selected["acted"]) and UNIT_TYPES[selected["kind"]]["attack"]>0:
                        damage_bridge(x,y,selected)
                    else: log("No valid enemy or bridge in range.")
                elif hit and (hit["side"]=="human" or sandbox): selected=hit
                elif hit and hit["side"]=="ai":
                    if selected and distance(selected,hit)<=UNIT_TYPES[selected["kind"]]["rng"] and (sandbox or not selected["acted"]):
                        attack(selected,hit); check_end()
                    elif selected:
                        log("Enemy is out of range, or this unit has already acted.")
                else: human_move(x,y)
        draw(); pygame.display.flip(); clock.tick(60)
    pygame.quit()
if __name__=="__main__": main()
