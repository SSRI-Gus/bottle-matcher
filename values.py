

NAMES = [
    "Sasha", "Alice", "Cassie", "Jane", "Jessy",
    "Maya", "Lydia", "Nora", "Zoe", "Elena",
    "Phoebe", "Hazel", "Hannah", "Adele", "Stella",
    "Audrey", "Vera", "Naomi", "Gina", "Maria",
    "Ruby", "Tabby", "Diane", "Bridget", "Clara",
    "Leo", "Garry", "Caleb", "Felix", "Julian",
    "Arthur", "Elias", "Noah", "Gaspard", "Henry",
    "Claude", "Graham", "Milo", "Samuel", "Simon",
    "Lucas", "Dorian", "James", "Daniel", "Owen",
    "Brandon", "Oliver", "Harvey", "Melvin", "Martin"
]

COORD = {
    "sfx_button": (1110, 36),
    "bgm_button": (1166, 36),
    "loscorebox": (160, 54),
    "rulebox": (160, 136),
    "title_card": (600, 320),
    "center": (600, 414),
    "pointer": (600, 425),
    "center_button": (600, 670),
    "corner_button": (1037, 725),

    "panels": (600, 75),
    "panel1": (200,75),
    "panel2": (466, 75),
    "panel3": (733, 75),
    "panel4": (1000, 75),
    "card1":  (600, 230),
    "card2": (738, 287),
    "card3": (795, 425),
    "card4": (738, 563),
    "card5": (600, 620),
    "card6": (462, 563),
    "card7": (405, 425),
    "card8": (462, 287),
    "tally": (600, 695),
    "text1": (600, 360),
    "text2": (600, 390),
    "text3": (600, 420),
    "text4": (600, 450),

}

# Access a coordinate directly
#pos = ANCHORS["center"]

# Or unpack into x and y
#x, y = ANCHORS["slot_1"]


#Pacing event
TIME = {
"tick" : 1,
"beat" : 12,
"comma" : 45,
"pause": 90,
"silence": 150,
"debug": 300,
}





#rules
INC_SPIN = 1
INC_GUESS = 2

def get_coord(key: str, fallback: tuple[int, int] = (0, 0)) -> tuple[int, int]:
    return COORD.get(key, fallback)
