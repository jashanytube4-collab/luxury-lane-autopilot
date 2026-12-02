"""Builds factory/scripts/abyssarchive/body-at-1000m.json v2 (~1,300 words). Old v1 (246 words) kept in work/keepbusy/packs.
Facts (no years in the voice-over): seawater adds ~1 atmosphere per 10 m (Boyle: lungs half size at 10 m, quarter at 30 m,
~1/100 at 1,000 m = ~101 atm, ~100 kg on every square cm); eardrum pain within the first few metres, rupture possible
without equalising; red light is absorbed in the first metres (blood looks green/dark at ~20-30 m); mammalian dive reflex
(cold water on the face slows the heart, blood shift into the chest; free-diver heart rates below 30 bpm reported);
nitrogen narcosis from ~30 m ('martini rule' = popular divers' rule of thumb); recreational scuba limit 40 m (PADI/SSI);
oxygen in air reaches the usual 1.4-1.6 bar limit at ~57-66 m; decompression sickness = dissolved nitrogen forming bubbles
on a fast ascent (soda bottle); deepest scuba dive Ahmed Gabr 332 m in the Red Sea (Guinness), ~15 min down, ~14 h up;
no-limits free-dive record Herbert Nitsch 214 m; his later 253 m attempt -> severe decompression sickness / strokes;
commercial saturation divers live under pressure for weeks; COMEX Hydra 8 = 534 m open-sea working dive on a
hydrogen-helium-oxygen mix, Hydra 10 = 701 m in a chamber; helium makes the voice squeaky; high-pressure nervous syndrome
(tremors) on helium below ~150 m; hard atmospheric diving suit (US Navy ADS 2000) rated ~610 m at surface pressure inside;
water barely compresses -> a body is not squashed flat, the danger is its air spaces (lungs, sinuses, middle ear);
sunlight fades by ~200 m, none below ~1,000 m (midnight zone); water at 1,000 m in most oceans ~4 C;
sperm whales dive past 2,000 m; Cuvier's beaked whale ~2,992 m and dives over 2 hours (Schorr et al. PLOS ONE; Quick et al.
J Exp Biol 222 min); elephant seals past 1,500 m; diving mammals exhale / let lungs collapse, store oxygen in myoglobin-rich
muscle, flexible rib cages; deep fish use TMAO to protect proteins, snailfish filmed ~8,300 m (Izu-Ogasawara Trench),
fish limit ~8,200-8,400 m (Yancey et al. PNAS); Challenger Deep ~10,900 m (~1,100 atm, >1 tonne per square cm);
crewed deep submersibles use thick steel/titanium spheres; Titan (carbon-fibre hull) imploded near the Titanic wreck
~3,800 m in a fraction of a second."""
import json
from pathlib import Path


def T(s, animal=None, **k):
    d = {"kind": "text", "text": s}
    if animal:
        d["animal"] = animal
    d.update(k)
    return d


def O(animal, cap=None, **k):
    d = {"kind": "ocean", "animal": animal}
    if cap:
        d["cap"] = cap
    d.update(k)
    return d


def BIG(n, cap, animal="diver", prefix="", suffix="", depth=.4, **k):
    d = {"kind": "big", "big": n, "prefix": prefix, "suffix": suffix, "caption": cap, "animal": animal, "depth": depth}
    d.update(k)
    return d


def DEPTH(to, marks, animal="diver", label="YOU"):
    return {"kind": "depth", "to": to, "marks": [{"d": d, "t": t} for d, t in marks], "animal": animal, "label": label}


def BARS(title, items, hl, unit="M"):
    return {"kind": "bars", "title": title, "unit": unit, "items": [{"label": a, "value": v} for a, v in items], "hl": [hl]}


def CARDS(title, cards, hl=0):
    return {"kind": "cards", "title": title, "hl": hl, "cards": [{"animal": a, "label": l} for a, l in cards]}


RED_SEA = {"kind": "pin", "title": "THE *RED SEA*", "region": [25, 5, 60, 35],
           "pins": [{"lon": 34.3, "lat": 27.9, "label": "DAHAB  332 M"}]}
TITANIC = {"kind": "pin", "title": "THE *TITANIC* WRECK", "region": [-75, 25, -20, 60],
           "pins": [{"lon": -49.9, "lat": 41.7, "label": "~3,800 M DOWN"}]}
MARIANA = {"kind": "pin", "title": "THE *MARIANA* TRENCH", "region": [100, -30, 200, 45],
           "pins": [{"lon": 142.2, "lat": 11.4, "label": "CHALLENGER DEEP  ~10,900 M"}]}

B = [
 # ---- hook: 2nd person, myth, 3 questions
 ("Take one breath. Now step off the boat and start sinking. No suit, no submarine. Just you, the water, and a thousand metres of darkness below your feet.",
  [O("diver", "ONE *BREATH*", len=.3, y=.5, depth=.15, label="YOU"),
   T("No suit. No *submarine*.", "diver", depth=.2),
   T("1,000 metres of *darkness*", "diver", depth=.35)]),
 ("Films have told you what happens next. Somewhere down there, the water crushes you flat, like a can under a boot.",
  [T("Crushed *flat*?", "diver", depth=.3), T("That is the *film* version", depth=.3)]),
 ("That is not quite what happens. The real story is stranger, and it starts hurting much sooner than you think.",
  [T("The real story is *stranger*", "diver", depth=.3), T("And it hurts *sooner*", depth=.3)]),
 ("Three questions. Where does your body start to fail? What actually breaks first? And how do some animals go three times deeper and come back up smiling?",
  [CARDS("THREE *QUESTIONS*", [("diver", "Where?"), ("fish", "What breaks?"), ("sperm_whale", "How do they?")], hl=0),
   T("Let's go *down*", "diver", depth=.25)]),
 # ---- the rule of pressure
 ("Here is the one rule you need. At the surface, the air above you presses on every part of your body. Scientists call that one atmosphere.",
  [T("Your *one* rule", depth=.15), BIG(1, "ATMOSPHERE AT THE *SURFACE*", depth=.1)]),
 ("Every ten metres of seawater adds one more atmosphere on top of that. Ten metres down, the squeeze is double. Thirty metres down, it is four times.",
  [BIG(10, "METRES = ONE MORE *ATMOSPHERE*", suffix=" M", depth=.2),
   DEPTH(40, [(10, "2X PRESSURE"), (30, "4X PRESSURE")])]),
 ("And anything filled with air shrinks to match. At ten metres your lungs are squeezed to half their size. At thirty metres, to a quarter.",
  [BARS("YOUR LUNGS (% OF SURFACE *SIZE*)", [("Surface", 100), ("10 m", 50), ("30 m", 25)], 2, unit="%"),
   T("Air *shrinks*. Water doesn't.", "diver", depth=.25)]),
 # ---- first metres: ears, colour
 ("You feel it almost at once. Within the first few metres, your ears start to ache, because the air behind each eardrum is being pushed inward.",
  [O("diver", "THE FIRST *METRES*", len=.3, y=.5, depth=.2, label="YOU", sub="~3 M"),
   T("Your *ears* go first", "diver", depth=.2)]),
 ("Divers fix this by pushing air up into their ears. Skip that, and an eardrum can tear before you are deeper than a swimming pool.",
  [T("*Equalise*. Or tear.", "diver", depth=.22), T("Torn in a *pool*", depth=.22)]),
 ("Then the colours go. Water swallows red light in the first few metres. By twenty or thirty metres, a cut on your hand would bleed something that looks dark green.",
  [T("*Red* disappears first", depth=.3), O("diver", "THE COLOURS *FADE*", len=.3, y=.5, depth=.35, label="20-30 M"), T("Your blood looks *green*", "diver", depth=.4)]),
 # ---- body reacts: dive reflex
 ("But your body is not helpless. The moment cold water hits your face, an ancient switch flips. Doctors call it the mammalian dive reflex.",
  [T("An ancient *switch*", "diver", depth=.3), T("The *dive* reflex", "sperm_whale", depth=.35)]),
 ("Your heart slows down to save oxygen. In trained free-divers it can drop below thirty beats a minute.",
  [BIG(30, "HEARTBEATS A MINUTE: *BELOW*", prefix="<", depth=.35),
   T("Save every drop of *oxygen*", "diver", depth=.35)]),
 ("Blood is pulled away from your hands and feet and pushed into your chest, filling the space your shrinking lungs leave behind. Your body is quietly turning you into a seal.",
  [T("Blood floods your *chest*", "diver", depth=.4), T("Filling the *gap*", depth=.4), T("You become a *seal*", "diver", depth=.4)]),
 # ---- 30-66 m: narcosis, scuba, oxygen
 ("Now say you came down with a scuba tank instead. At around thirty metres, a new problem arrives. The air you breathe starts to make you drunk.",
  [DEPTH(70, [(30, "NARCOSIS"), (40, "SCUBA LIMIT"), (66, "OXYGEN TOXIC")]),
   T("The air makes you *drunk*", "diver", depth=.45)]),
 ("It is called nitrogen narcosis. Divers joke that every ten metres past thirty feels like one more drink. Divers tell stories of trying to hand their mouthpiece to a passing fish.",
  [T("Nitrogen *narcosis*", "diver", depth=.45), T("One more *drink* every 10 m", depth=.45),
   O("fish", "OFFER THE FISH YOUR *AIR*?", len=.3, y=.5, depth=.45, diver=True)]),
 ("That is one reason most diving schools stop ordinary divers at forty metres.",
  [BIG(40, "THE *LIMIT* FOR ORDINARY SCUBA", suffix=" M", depth=.45)]),
 ("Go further on normal air and something stranger happens. Below about sixty-five metres, the oxygen that keeps you alive becomes poisonous. It can trigger a seizure underwater, with no warning.",
  [BIG(65, "AIR TURNS *POISONOUS*", prefix="~", suffix=" M", depth=.5),
   T("Oxygen becomes *poison*", "diver", depth=.5), T("A seizure. No *warning*.", depth=.5)]),
 # ---- the way up: the bends
 ("And the way up is just as dangerous as the way down. Under pressure, nitrogen soaks into your blood and tissues, like gas in a sealed bottle of soda.",
  [T("The way *up* can kill you", "diver", depth=.5), T("Nitrogen *soaks* in", "diver", depth=.5), T("Like a sealed *soda*", depth=.45)]),
 ("Rise too fast, and it is like opening that bottle. Bubbles form inside your joints, your spine and your brain. Divers call it the bends.",
  [T("Open the *bottle*...", depth=.4), T("Bubbles in your *blood*", "diver", depth=.4), T("The *bends*", "diver", depth=.4)]),
 # ---- record breakers
 ("So how deep has a human actually gone with a tank on their back? The record belongs to an Egyptian diver, Ahmed Gabr, in the Red Sea.",
  [T("The deepest *tank* dive", "diver", depth=.5), RED_SEA]),
 ("He reached three hundred and thirty-two metres. The trip down took about fifteen minutes. The trip back up, stopping again and again to let the gas leave his body, took around fourteen hours.",
  [BIG(332, "METRES ON A *TANK*", suffix=" M", depth=.6), T("Stop. Wait. *Stop* again.", "diver", depth=.55),
   BARS("THE *RECORD* DIVE (MINUTES)", [("Down", 15), ("Back up", 840)], 1, unit="MIN")]),
 ("Free-divers, on a single breath, are even more extreme. The official record for riding a weighted sled down and a balloon back up is two hundred and fourteen metres.",
  [T("On a single *breath*", "diver", depth=.5), BIG(214, "METRES ON ONE *BREATH*", suffix=" M", depth=.55),
   BARS("DEPTH IN *METRES*", [("Scuba limit", 40), ("One breath", 214), ("Tank record", 332)], 1)]),
 ("The same diver later went to two hundred and fifty-three metres. He came back up alive, but with the bends so severe he suffered a series of strokes and had to learn to walk again.",
  [BIG(253, "METRES: ONE DIVE TOO *FAR*", suffix=" M", depth=.6), T("Then a series of *strokes*", "diver", depth=.6), T("Learning to *walk* again", depth=.55)]),
 # ---- professionals
 ("The deepest working divers do something that sounds like science fiction. They live for weeks inside sealed chambers kept at the pressure of the sea floor, and commute to work in a diving bell.",
  [T("They *live* under pressure", "diver", depth=.5), T("For *weeks*", depth=.5),
   O("diver", "COMMUTING IN A *DIVING BELL*", len=.3, y=.5, depth=.6, label="SATURATION DIVER")]),
 ("They breathe helium instead of nitrogen, which keeps their heads clear but makes them sound like cartoon characters. And deeper than about one hundred and fifty metres, their hands can start to shake from the pressure itself.",
  [T("*Helium* instead of air", depth=.55), T("Cartoon *voices*", "diver", depth=.55), T("Hands that *shake*", "diver", depth=.6)]),
 ("A French team once sent divers to five hundred and thirty-four metres in the open sea, breathing a mix that even contained hydrogen. In a test chamber, they reached seven hundred and one.",
  [T("A mix with *hydrogen* in it", "diver", depth=.6), BIG(534, "METRES IN THE *OPEN SEA*", suffix=" M", depth=.62), BARS("DEEPEST *HUMANS* (METRES)", [("Free-dive", 214), ("Scuba", 332), ("Open sea", 534), ("Chamber", 701)], 3)]),
 ("Seven hundred metres. That is as far as the human body has ever been taken. Not one person has ever reached a thousand metres exposed to the water.",
  [BIG(701, "THE HUMAN *LIMIT* SO FAR", suffix=" M", depth=.65), T("Nobody has reached *1,000*", "diver", depth=.7)]),
 # ---- myth correction at 1,000 m
 ("So what would happen if you did? At a thousand metres, the pressure is about one hundred times the surface. That is roughly one hundred kilograms pushing on every square centimetre of your skin.",
  [T("So what *would* happen?", "diver", depth=.7), DEPTH(1000, [(200, "SUNLIGHT FADES"), (1000, "TOTAL DARKNESS")]),
   BIG(100, "KG ON EVERY SQUARE *CENTIMETRE*", prefix="~", depth=.75)]),
 ("Picture a grown man standing on your thumbnail. Now picture that on every patch of your body at once.",
  [T("A man on your *thumbnail*", "diver", depth=.75), T("Everywhere. At *once*.", depth=.8)]),
 ("And yet here is the twist. Your body would not be squashed flat. It is mostly water, and water barely squeezes at all. Your muscles, your bones and your blood would hold their shape.",
  [T("Here is the *twist*", depth=.8), T("You are mostly *water*", "diver", depth=.8), T("Water barely *squeezes*", depth=.8)]),
 ("What fails are the pockets of air. Your lungs would shrink to about one hundredth of their size. Your sinuses and middle ears would cave in. Fluid and blood would be pulled into the empty spaces.",
  [T("The *air* pockets fail", "diver", depth=.85), BIG(1, "OF YOUR LUNG SIZE LEFT", prefix="~", suffix="%", depth=.85),
   T("Sinuses. Ears. *Lungs*.", depth=.85)]),
 ("Long before that, you would have run out of breath in the cold. At a thousand metres, in most oceans, the water sits at around four degrees. And there is no light at all.",
  [T("Out of *breath*. In the cold.", "diver", depth=.85), BIG(4, "DEGREES. *NO* LIGHT.", prefix="~", suffix="°C", depth=.9),
   O("fish", "A WORLD OF *DARKNESS*", len=.3, y=.5, depth=.9, label="DEEP-SEA FISH", glow=True)]),
 ("To go there and live, a human needs a hard metal shell. The navy's rigid diving suits keep surface pressure inside, and are built for around six hundred metres.",
  [T("A hard metal *shell*", "diver", depth=.7), BIG(610, "METRES IN A *HARD SUIT*", prefix="~", suffix=" M", depth=.7), T("Surface pressure *inside*", depth=.7)]),
 # ---- animals that beat it
 ("Yet down here, in the dark, something is breathing out on purpose. Sperm whales dive past two thousand metres on one breath.",
  [T("Breathing out on *purpose*", "sperm_whale", depth=.85), O("sperm_whale", "IT *DIVES* HERE ON ONE BREATH", len=.65, y=.55, depth=.85, label="SPERM WHALE", sub="BELOW 2,000 M")]),
 ("The champion is a shy animal most people have never heard of. Cuvier's beaked whale has been tracked at almost three thousand metres, and can stay down for more than two hours.",
  [T("The *champion* diver", "sperm_whale", depth=.85), BIG(2992, "METRES: CUVIER'S *BEAKED* WHALE", suffix=" M", animal="sperm_whale", depth=.9),
   T("Over *two hours* down", depth=.85)]),
 ("Their trick is the opposite of yours. They let their lungs collapse on the way down, so there is almost no air left to cause trouble.",
  [T("Lungs that *collapse*", "sperm_whale", depth=.8), T("Less air, less *trouble*", depth=.8)]),
 ("Their oxygen is stored in their blood and in dark, dense muscle. And their rib cages fold, instead of breaking.",
  [T("Oxygen stored in *muscle*", "sperm_whale", depth=.75), T("Ribs that *fold*", depth=.75)]),
 ("Even seals beat us by miles. Elephant seals hunt past fifteen hundred metres, again and again, day and night.",
  [T("Seals beat us by *miles*", depth=.7), BARS("ON *ONE* BREATH (METRES)", [("Human", 214), ("Elephant seal", 1500), ("Sperm whale", 2000), ("Beaked whale", 2992)], 3)]),
 # ---- deeper still
 ("Below them, even fish hit a wall. Deep-sea fish fill their cells with a natural chemical that stops pressure from bending their proteins out of shape.",
  [O("fish", "FISH HIT A *WALL*", len=.3, y=.5, depth=.92, label="SNAILFISH", glow=True),
   T("A chemical *shield*", "fish", depth=.92)]),
 ("The deeper they live, the more they need. Somewhere past eight thousand metres, they would need so much that their cells would stop working. The deepest fish ever filmed swam at about eight thousand three hundred metres.",
  [T("More depth, more *shield*", "fish", depth=.94), T("Past 8,000 m, cells *fail*", depth=.94), BIG(8300, "METRES: THE DEEPEST *FISH*", prefix="~", suffix=" M", animal="fish", depth=.95)]),
 ("And the very bottom, the Challenger Deep in the Pacific, lies almost eleven thousand metres down. There, more than a tonne presses on every square centimetre.",
  [MARIANA, DEPTH(10900, [(1000, "TOTAL DARKNESS"), (6000, "HADAL ZONE"), (10900, "CHALLENGER DEEP")], label="A SUBMERSIBLE")]),
 ("The few crews who have reached it sat inside thick spheres of steel or titanium. The shape matters. A sphere shares the squeeze evenly. A weak spot does not.",
  [T("A sphere of *steel*", depth=.95), T("The shape *matters*", depth=.95), T("A weak spot *fails*", depth=.95)]),
 ("Near the Titanic wreck, at about three thousand eight hundred metres, a small submersible with a carbon-fibre hull gave way. It collapsed in a fraction of a second, faster than anyone inside could have noticed.",
  [TITANIC, T("A *carbon-fibre* hull", depth=.95), T("A fraction of a *second*", depth=.95)]),
 # ---- 3 lessons / outro
 ("So, three things to remember about the deep.",
  [CARDS("WHAT THE *DEEP* TAKES", [("diver", "Your air"), ("fish", "Your light"), ("sperm_whale", "Your limit")], hl=0)]),
 ("One. It is not the water that kills you first. It is the air inside you.",
  [T("Not the *water*", depth=.6), T("It is the *air* inside you", "diver", depth=.6)]),
 ("Two. The way up can be deadlier than the way down.",
  [T("The way *up* is deadlier", "diver", depth=.5)]),
 ("Three. The animals that rule the deep did not fight the pressure. They gave in to it, and let it fold them.",
  [T("They gave *in*", "sperm_whale", depth=.8), T("They let it *fold* them", "sperm_whale", depth=.8)]),
 ("The ocean does not hunt you. It simply waits, one atmosphere at a time.",
  [T("The ocean doesn't *hunt*.", depth=.9), T("It *waits*.", depth=.95)]),
 ("Subscribe to Abyss Archive, and next time we go even deeper.",
  [T("Subscribe to *Abyss Archive*", depth=.95)]),
]

DESC = ("What really happens to a human body as it sinks toward 1,000 metres: pressure, ears, lungs, nitrogen narcosis, "
        "oxygen toxicity, the bends, the deepest human dives, and the whales that go three times deeper.\n\n"
        "Sources: NOAA Ocean Service (pressure and depth, ocean zones); U.S. Navy Diving Manual (narcosis, oxygen toxicity, "
        "decompression sickness, atmospheric diving systems); Guinness World Records (deepest scuba dive, Ahmed Gabr); AIDA "
        "(no-limits free-dive record); COMEX (Hydra 8 and Hydra 10 deep-diving experiments); Schorr et al., PLOS ONE and "
        "Quick et al., Journal of Experimental Biology (Cuvier's beaked whale dives); Yancey et al., PNAS (fish depth limit, "
        "TMAO); Minderoo-UWA Deep Sea Research Centre (deepest fish filmed). All animal art is drawn procedurally; nothing to credit.\n\n"
        "Subscribe to Abyss Archive, and next time we go even deeper.")

pack = {
    "channel": "abyssarchive",
    "slug": "body-at-1000m",
    "title": "What Happens To Your Body 1,000 Metres Down",
    "description": DESC,
    "tags": ["ocean", "deep sea", "pressure", "deep diving", "the bends", "free diving", "scuba diving", "ocean depth",
             "human body", "sperm whale", "beaked whale", "Challenger Deep"],
    "thumb": {"text": "1,000 M DOWN", "query": "deep diving helmet underwater", "photo": "wp96639733", "layout": "right"},
    "beats": [{"text": t, "scene": s} for t, s in B],
}
out = Path("factory/scripts/abyssarchive/body-at-1000m.json")
old = json.loads(out.read_text(encoding="utf-8"))
if len(old["beats"]) < 30:
    Path("work/keepbusy/packs/body-at-1000m_v1.json").write_text(json.dumps(old, indent=1), encoding="utf-8")
out.write_text(json.dumps(pack, indent=1, ensure_ascii=False), encoding="utf-8")
n = sum(len(b["text"].split()) for b in pack["beats"])
print(len(pack["beats"]), "beats", n, "words", sum(len(b["scene"]) for b in pack["beats"]), "scenes")
for b in pack["beats"]:
    w = len(b["text"].split())
    if w / len(b["scene"]) > 14:
        print("  sparse:", w, "words /", len(b["scene"]), "scenes:", b["text"][:60])
