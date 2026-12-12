"""Worked Example Scene: "Happy Morning Brush and Play" (20 bars @ 116 BPM, ~42 s).
Demonstrates the complete CoComelon 3D Preschool Formula in MelonKids-3D:
  - 3 Toyetic 3D Worlds: Sunny Playroom (Bars 1-4), Aqua Bathroom (Bars 5-14), Sunny Playground (Bars 15-21)
  - 3D Kinderschema Cast: Toddler Bibi, Sister Lala, Mama, and Duckling Kwek
  - Beat-locked 1-to-2-bar camera cuts, rhythmic bouncing, toothbrushing, bubbles, music notes, and star burst!
"""
from studio import *

# ------------------------------------------------------------------ 1. Build 3D Toyetic Worlds
PLAY = set_playroom(origin=(0, 0, 0))
BATH = set_bathroom(origin=(35, 0, 0))
PARK = set_playground(origin=(75, 0, 0))

# ------------------------------------------------------------------ 2. Spawn 3D Chibi Cast
bibi = char("bibi", at=PLAY["mat"] + V((-0.18, 0.0, 0.0)), yaw=6)
kwek = animal("kwek", at=PLAY["mat"] + V((0.45, -0.15, 0.0)), yaw=-16)
mama = char("mama", at=PLAY["mat"] + V((0.72, 0.32, 0.0)), yaw=-22)
lala = char("lala", at=BATH["center"] + V((-0.68, 0.35, 0.0)), yaw=14)

# ------------------------------------------------------------------ 3. Act 1: Playroom Morning Greeting (Bars 1 - 5)
# Bars 1-2: Intro Hook - Bibi waves & bounces on colorful playmat while Kwek flaps happily
t0, t1 = B.bars(1, 3)
bibi.expr(t0, "happy")
bibi.bounce_beat(t0, t1, amp=0.045)
bibi.wave(t0 + 0.15, t1 - 0.15, hand="R")
kwek.bounce_beat(t0, t1, amp=0.048)

# Bars 3-4: Line 0 - Mama greets Bibi ("Good morning Bibi, look at the sun!")
t0, t1 = B.bars(3, 5)
mama.expr(t0, "happy")
mama.sing(0)
mama.wave(t0 + 0.2, t0 + 1.5, hand="L")
mama.bounce_beat(t0, t1, amp=0.025)
bibi.expr(t0 + 0.4, "wonder")
bibi.turn(t0, t0 + 0.4, -18)
bibi.jump(B.bar(4, 1), height=0.16, dur=0.58)
kwek.waddle(t0, t1, PLAY["mat"] + V((0.25, -0.25, 0.0)))

# ------------------------------------------------------------------ 4. Act 2: Bathroom Toothbrushing & Sing-Along Chorus (Bars 5 - 15)
t_bath = B.bar(5)
bibi.place(t_bath, at=BATH["stool_top"], yaw=0)
lala.place(t_bath, at=BATH["center"] + V((-0.65, 0.38, 0.0)), yaw=14)
mama.place(t_bath, at=BATH["center"] + V((0.74, 0.42, 0.0)), yaw=-16)
kwek.place(t_bath, at=BATH["center"] + V((0.46, 0.05, 0.0)), yaw=-10)

# Bars 5-6: Line 1 - Bibi on green step-stool equips 3D toothbrush!
t0, t1 = B.bars(5, 7)
bibi.expr(t0, "happy")
bibi.sing(1)
bibi.brush_teeth(t0, B.bar(13), color="#FF4B6E")
kwek.bounce_beat(t0, B.bar(15), amp=0.042)
bubble_stream(BATH["sink"] + V((0, -0.35, 0.1)), t0, B.bar(9), count=12)

# Bars 7-8: Line 2 - Sister Lala cheers & brushes/claps along ("Brush up and down, round and round!")
t0, t1 = B.bars(7, 9)
lala.expr(t0, "laugh")
lala.sing(2)
lala.dance(t0, t1, style="clap_bounce")
mama.bounce_beat(t0, B.bar(15), amp=0.024)

# Bars 9-12: Chorus Lines 3 & 4 ("Brush, brush, happy teeth, shiny and clean! / Biggest bright smile...")
t0, t1 = B.bars(9, 13)
bibi.expr(t0, "laugh")
bibi.sing(3)
bibi.sing(4)
lala.sing(3)
lala.sing(4)
mama.sing(3)
mama.sing(4)
lala.dance(t0, t1, style="happy_sway")
mama.clap(t0, t1, every_beats=1.0)
floating_notes(BATH["stool_top"] + V((0, -0.1, 0.72)), t0, t1, count=7)

# Bars 13-14: Line 5 - Shiny clean teeth reward! ("Pop go the bubbles, hooray hooray!")
t0, t1 = B.bars(13, 15)
bibi.expr(t0, "proud")
bibi.sing(5)
bibi.jump(B.bar(13, 3), height=0.18, dur=0.60)
bubble_stream(BATH["stool_top"] + V((0, -0.25, 0.45)), t0, t1, count=14)
star_burst(BATH["stool_top"] + V((0, -0.2, 0.65)), B.bar(14, 1), count=8)

# ------------------------------------------------------------------ 5. Act 3: Sunny Park Playground Finale (Bars 15 - 21)
t_park = B.bar(15)
bibi.place(t_park, at=PARK["center"] + V((-0.75, 0.30, 0.0)), yaw=12)
lala.place(t_park, at=PARK["center"] + V((-1.45, 0.55, 0.0)), yaw=16)
mama.place(t_park, at=PARK["center"] + V((0.82, 0.55, 0.0)), yaw=-18)
kwek.place(t_park, at=PARK["pond"] + V((-0.95, -0.2, 0.0)), yaw=-22)

# Bars 15-16: Line 6 - Running onto the sunny green park lawn ("Now let us run to the park and play!")
t0, t1 = B.bars(15, 17)
mama.expr(t0, "happy")
mama.sing(6)
mama.wave(t0 + 0.2, t1 - 0.2, hand="L")
bibi.walk(t0, t1 - 0.2, to=PARK["center"] + V((-0.05, 0.15, 0.0)), hop=0.040)
bibi.turn(t1 - 0.2, t1, 0)
lala.walk(t0, t1 - 0.2, to=PARK["center"] + V((-0.72, 0.35, 0.0)), hop=0.036)
lala.turn(t1 - 0.2, t1, 10)
kwek.waddle(t0, t1, to=PARK["center"] + V((0.46, 0.0, 0.0)))

# Bars 17-21: Line 7 & Musical Outro - Group jump & dance under floating music notes and star burst!
t0, t1 = B.bars(17, 21)
bibi.expr(t0, "laugh")
lala.expr(t0, "laugh")
mama.expr(t0, "happy")
bibi.sing(7)
lala.sing(7)
mama.sing(7)

bibi.dance(t0, B.bar(19), style="jump_joy")
lala.dance(t0, B.bar(19), style="happy_sway")
mama.clap(t0, B.bar(19), every_beats=1.0)
kwek.bounce_beat(t0, t1, amp=0.050)

bibi.jump(B.bar(19, 1), height=0.21, dur=0.65)
lala.jump(B.bar(19, 1.5), height=0.20, dur=0.65)
bibi.wave(B.bar(19, 3), t1, hand="R")
lala.wave(B.bar(19, 3), t1, hand="L")

floating_notes(PARK["center"] + V((0, 0.2, 0.85)), B.bar(17), B.bar(20), count=8)
star_burst(PARK["center"] + V((0, 0.0, 0.78)), B.bar(19, 1), count=10)

# ------------------------------------------------------------------ 6. Beat-Locked Toddler Eye-Level Camera Cuts (Every 1-2 Bars!)
# Shot 0 (Bars 1-2): Playroom push-in on Toddler Bibi & Duckling Kwek
shot(*B.bars(1, 3), target=PLAY["mat"] + V((0.10, 0.0, 0.44)), yaw=-8, yaw_to=6, pitch=6, dist=2.15, dist_to=1.90, lens=40, look_name="playroom_bright")

# Shot 1 (Bars 3-4): Wider warm two-shot as Mama greets Bibi
shot(*B.bars(3, 5), target=PLAY["mat"] + V((0.26, 0.15, 0.66)), yaw=12, yaw_to=-4, pitch=5, dist=3.15, dist_to=2.85, lens=40)

# Shot 2 (Bars 5-6): Hard cut on downbeat to Aqua Bathroom - Bibi on step-stool starts brushing!
shot(*B.bars(5, 7), target=BATH["stool_top"] + V((0.0, 0.0, 0.45)), yaw=-10, yaw_to=8, pitch=5, dist=2.05, dist_to=1.82, lens=42, look_name="bath_clean")

# Shot 3 (Bars 7-8): Angle featuring Sister Lala clapping & Bibi brushing with floating bubbles
shot(*B.bars(7, 9), target=BATH["center"] + V((-0.30, 0.22, 0.56)), yaw=-16, yaw_to=-2, pitch=6, dist=2.75, dist_to=2.48, lens=40)

# Shot 4 (Bars 9-10): Chorus Beat 1! Full family trio + Kwek bouncing in sync
shot(*B.bars(9, 11), target=BATH["center"] + V((0.02, 0.25, 0.68)), yaw=10, yaw_to=-10, pitch=5, dist=3.35, dist_to=3.05, lens=38, sway=0.025)

# Shot 5 (Bars 11-12): Chorus close-up on Bibi's big happy brushing smile & floating 3D notes
shot(*B.bars(11, 13), target=BATH["stool_top"] + V((0.0, 0.0, 0.48)), yaw=12, yaw_to=-6, pitch=4, dist=1.95, dist_to=1.78, lens=42, sway=0.020)

# Shot 6 (Bars 13-14): Proud bubble pop & gold 3D star burst celebration!
shot(*B.bars(13, 15), target=BATH["stool_top"] + V((0.05, 0.0, 0.52)), yaw=-6, yaw_to=10, pitch=5, dist=2.25, dist_to=2.05, lens=40)

# Shot 7 (Bars 15-16): Hard cut to Sunny Playground! Tracking Bibi, Lala, and Kwek running in
shot(*B.bars(15, 17), target=PARK["center"] + V((-0.35, 0.30, 0.62)), target_to=PARK["center"] + V((0.05, 0.20, 0.62)), yaw=-14, yaw_to=6, pitch=7, dist=3.55, dist_to=3.15, lens=38, look_name="park_day")

# Shot 8 (Bars 17-18): Joyful group sunshine dance with slide, trees & pond behind
shot(*B.bars(17, 19), target=PARK["center"] + V((0.05, 0.20, 0.64)), yaw=8, yaw_to=-12, pitch=6, dist=3.20, dist_to=2.90, lens=40, sway=0.025)

# Shot 9 (Bars 19-21): Finale jump, star burst & goodbye wave!
shot(B.bar(19), T.dur, target=PARK["center"] + V((0.0, 0.18, 0.60)), yaw=-6, yaw_to=8, pitch=5, dist=2.85, dist_to=3.15, lens=40, look_name="golden_playtime")
